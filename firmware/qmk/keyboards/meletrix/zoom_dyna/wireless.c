// SPDX-License-Identifier: GPL-3.0-or-later
// Connection management: output selection, mode keys, host driver, power pins.

#include <hal.h>
#include <string.h>
#include "wireless.h"
#include "zd_trace.h"
#include "wireless_radio.h"
#include "host.h"
#include "host_driver.h"
#include "wait.h"
#include "usb_main.h"
#include "zd_screen.h"
#include "zd_keys.h"
#include "zd_tune.h"
#include "zd_game.h"

#define VBUS_PIN A9   // high = USB power present
#define CHARGE_PIN A0 // low = charging (inferred)
#define PAIR_HOLD_MS 3000
#define SWITCH_DRAIN_MS 100
#define REMOTE_WAKEUP_ENABLED 2U // GET_STATUS bit set by the host

static uint8_t        selected      = ZW_CH_USB; // ZW_CH_USB = cable only, even with no cable
static uint8_t        last_wireless = ZW_CH_BT1;
static bool           auto_wireless;  // switched to wireless because the cable was pulled
static bool           chose_wireless; // a wireless key was used since boot
static bool           out_wireless;
static host_driver_t *usb_driver;

// held mode key (0 = none)
static uint16_t held_key;
static uint32_t held_time;

// channel change waiting for the key-release reports to leave on the old link
static bool     switch_pending, switch_pair;
static uint8_t  switch_channel;
static uint32_t switch_time;

static bool    vbus, charging;
static bool    usb_fresh; // cable just plugged in or booted on the cable: the first USB connection starts with no key down
static uint8_t hi_keys[6]; // NKRO usages above the module's bitmap

void last_matrix_activity_trigger(void); // quantum/keyboard.c

__attribute__((weak)) void zw_status_changed_kb(void) {}

uint8_t zw_battery_percent(void) {
    return radio_battery_percent();
}
uint16_t zw_battery_millivolts(void) {
    return radio_battery_mv();
}
bool zw_is_charging(void) {
    return charging;
}
bool zw_usb_power(void) {
    return vbus;
}
uint8_t zw_selected_channel(void) {
    return selected;
}
uint8_t zw_radio_channel(void) {
    return radio_channel();
}
bool zw_output_is_wireless(void) {
    return out_wireless;
}
zw_link_t zw_link_state(void) {
    return radio_link();
}
bool zw_user_chose_wireless(void) {
    return chose_wireless;
}

// ---------------------------------------------------------------- host driver

static uint8_t zw_keyboard_leds(void) {
    if (out_wireless) return radio_host_leds();
    return usb_driver->keyboard_leds();
}

// A macro makes its reports in one go, without coming back to the main loop, and the radio's queue drops the oldest when full:
// letters went missing over Bluetooth and 2.4 GHz. So the radio is given time to send while the queue is nearly full.
#define ROOM_KEPT 4     // places left for what cannot wait (all keys up, the other report types)
#define ROOM_WAIT_MS 200 // a radio that takes nothing for this long is not waited for again until it has taken something
static void make_room(void) {
    static bool stuck;
    uint32_t    start = timer_read32();
    while (radio_tx_room() <= ROOM_KEPT && radio_link() == ZW_LINK_UP) {
        uint8_t before = radio_tx_room();
        radio_task(); // also when stuck, once: a macro does not come back to the main loop, so nothing else would send
        if (radio_tx_room() > before) {
            stuck = false;
            start = timer_read32();
            continue;
        }
        if (timer_elapsed32(start) >= ROOM_WAIT_MS) stuck = true;
        if (stuck) return;
        wait_us(100);
    }
}

static void zw_send_keyboard(report_keyboard_t *r) {
    if (!out_wireless) {
        usb_driver->send_keyboard(r);
        return;
    }
    uint8_t d[7];
    d[0] = r->mods;
    memcpy(&d[1], r->keys, 6);
    make_room();
    radio_send(ZW_FRAME_KEYBOARD, d, sizeof(d));
}

// The module's NKRO report is 14 bytes: modifiers and usages 0x00..0x67.
// Higher usages (F13 is 0x68) go in a 6-key report next to it.
static void zw_send_nkro(report_nkro_t *r) {
    if (!out_wireless) {
        usb_driver->send_nkro(r);
        return;
    }
    uint8_t d[1 + ZW_NKRO_BYTES];
    d[0] = r->mods;
    memcpy(&d[1], r->bits, ZW_NKRO_BYTES);
    make_room();
    radio_send(ZW_FRAME_NKRO, d, sizeof(d));

    uint8_t hi[6] = {0};
    uint8_t n     = 0;
    for (uint16_t code = ZW_NKRO_BYTES * 8; code < NKRO_REPORT_BITS * 8 && n < 6; code++) {
        if (r->bits[code / 8] & (1 << (code % 8))) hi[n++] = code;
    }
    if (memcmp(hi, hi_keys, sizeof(hi))) {
        uint8_t k[7] = {0};
        memcpy(hi_keys, hi, sizeof(hi));
        memcpy(&k[1], hi, sizeof(hi));
        radio_send(ZW_FRAME_KEYBOARD, k, sizeof(k));
    }
}

static void zw_send_mouse(report_mouse_t *r) {
    if (!out_wireless) {
        usb_driver->send_mouse(r);
        return;
    }
    int16_t x = r->x, y = r->y;
    uint8_t d[7] = {r->buttons, x & 0xFF, (x >> 8) & 0xFF, y & 0xFF, (y >> 8) & 0xFF, (uint8_t)r->v, (uint8_t)r->h};
    radio_send(ZW_FRAME_MOUSE, d, sizeof(d));
}

static void zw_send_extra(report_extra_t *r) {
    if (!out_wireless) {
        usb_driver->send_extra(r);
        return;
    }
    make_room(); // a macro can hold media keys too
    if (r->report_id == REPORT_ID_SYSTEM) {
        uint8_t d = r->usage & 0xFF;
        radio_send(ZW_FRAME_SYSTEM, &d, 1);
    } else if (r->report_id == REPORT_ID_CONSUMER) {
        uint8_t d[6] = {r->usage & 0xFF, r->usage >> 8, 0, 0, 0, 0};
        radio_send(ZW_FRAME_CONSUMER, d, sizeof(d));
    }
}

#ifdef RAW_ENABLE
// VIA stays on USB; the module's raw-data path is not implemented.
static void zw_send_raw_hid(uint8_t *data, uint8_t length) {
    usb_driver->send_raw_hid(data, length);
}
#endif

static host_driver_t zw_driver = {
    .keyboard_leds = zw_keyboard_leds,
    .send_keyboard = zw_send_keyboard,
    .send_nkro     = zw_send_nkro,
    .send_mouse    = zw_send_mouse,
    .send_extra    = zw_send_extra,
#ifdef RAW_ENABLE
    .send_raw_hid = zw_send_raw_hid,
#endif
};

// ---------------------------------------------------------------- output selection

// Tell one output's host that nothing is pressed: keyboard, NKRO, consumer, system and mouse buttons.
// clear_keyboard() only reaches the output that is active at that moment, and a wireless frame is lost when the link is
// not up. So every mode change also calls this for the NEW output, and again when that output becomes usable
// (wireless link up, USB configured), so no host is left with a key it thinks is still down.
static void send_all_up(bool wireless) {
    if (wireless) {
        uint8_t kb[7] = {0};
        uint8_t nk[1 + ZW_NKRO_BYTES] = {0};
        uint8_t cons[6] = {0};
        uint8_t sys = 0;
        uint8_t mouse[7] = {0};
        radio_send(ZW_FRAME_KEYBOARD, kb, sizeof(kb));
        radio_send(ZW_FRAME_NKRO, nk, sizeof(nk));
        radio_send(ZW_FRAME_CONSUMER, cons, sizeof(cons));
        radio_send(ZW_FRAME_SYSTEM, &sys, 1);
        radio_send(ZW_FRAME_MOUSE, mouse, sizeof(mouse));
    } else if (usb_driver && USB_DRIVER.state == USB_ACTIVE) {
        report_keyboard_t kb = {0};
        report_nkro_t     nk = {0};
        report_mouse_t    m  = {0};
        report_extra_t    sys = {.report_id = REPORT_ID_SYSTEM, .usage = 0};
        report_extra_t    con = {.report_id = REPORT_ID_CONSUMER, .usage = 0};
        usb_driver->send_keyboard(&kb);
        usb_driver->send_nkro(&nk);
        usb_driver->send_extra(&sys);
        usb_driver->send_extra(&con);
        usb_driver->send_mouse(&m);
    }
}

// Called on every connection mode change (mode keys, cable in or out) and when the new output comes up.
static void clear_all_keys(void) {
    clear_keyboard(); // releases on the output that is still active
    memset(hi_keys, 0, sizeof(hi_keys));
}

static void set_output(bool wireless) {
    if (wireless == out_wireless) return;
    clear_all_keys(); // release everything on the old output
    out_wireless = wireless;
    send_all_up(wireless); // and tell the new one that nothing is pressed
    if (wireless) radio_wake();
    zw_status_changed_kb();
}

// ---------------------------------------------------------------- settings

// One 32-bit keyboard word: magic, last wireless channel, selected channel.
#define SETTINGS_MAGIC 0x5A570000u

static bool channel_valid(uint8_t ch) {
    return (ch >= ZW_CH_BT1 && ch <= ZW_CH_BT3) || ch == ZW_CH_24G;
}

static void settings_load(void) {
    uint32_t v = eeconfig_read_kb();
    if ((v & 0xFFFF0000u) != SETTINGS_MAGIC) return;
    if (channel_valid((v >> 8) & 0xFF)) last_wireless = (v >> 8) & 0xFF;
    if (channel_valid(v & 0xFF)) selected = v & 0xFF;
}

static void settings_save(void) {
    eeconfig_update_kb(SETTINGS_MAGIC | ((uint32_t)last_wireless << 8) | selected);
}

// ---------------------------------------------------------------- mode keys

static void request_channel(uint8_t ch, bool pair) {
    auto_wireless  = false; // any manual choice ends the automatic mode
    chose_wireless = true;
    clear_all_keys();
    switch_pending = true;
    switch_channel = ch;
    switch_pair    = pair;
    switch_time    = timer_read32();
}

static uint8_t key_channel(uint16_t keycode) {
    switch (keycode) {
        case ZW_BT1:
            return ZW_CH_BT1;
        case ZW_BT2:
            return ZW_CH_BT2;
        case ZW_BT3:
            return ZW_CH_BT3;
        case ZW_24G:
            return ZW_CH_24G;
        default:
            return ZW_CH_USB;
    }
}

// Tap = switch to that host, hold 3 s = pair.
bool zw_process_record(uint16_t keycode, keyrecord_t *record) {
    if (keycode == ZW_USB) {
        if (record->event.pressed) {
            clear_all_keys();
            auto_wireless  = false;
            switch_pending = false;
            selected       = ZW_CH_USB;
            settings_save();
            zw_status_changed_kb();
        }
        return false;
    }
    if (key_channel(keycode) == ZW_CH_USB) return true;

    if (record->event.pressed) {
        held_key  = keycode;
        held_time = timer_read32();
    } else if (held_key == keycode) {
        held_key = 0;
        request_channel(key_channel(keycode), false);
    }
    return false;
}

static void switch_task(void) {
    if (held_key && timer_elapsed32(held_time) >= PAIR_HOLD_MS) {
        request_channel(key_channel(held_key), true);
        held_key = 0;
    }
    if (!switch_pending) return;
    if (out_wireless && !radio_tx_idle() && timer_elapsed32(switch_time) < SWITCH_DRAIN_MS) return;

    switch_pending = false;
    bool same      = !switch_pair && switch_channel == radio_channel() && (radio_link() == ZW_LINK_UP || radio_link() == ZW_LINK_CONNECTING); // keep a standby connect going
    selected = last_wireless = switch_channel;
    settings_save();
    set_output(true);
    memset(hi_keys, 0, sizeof(hi_keys));
    if (!same) radio_select(switch_channel, switch_pair);
    zw_status_changed_kb();
}

// ---------------------------------------------------------------- power / USB

static void power_task(void) {
    static uint32_t sample_time, vbus_time, charge_time;
    static bool     vbus_raw, charge_raw;
    if (timer_elapsed32(sample_time) < 5) return;
    sample_time = timer_read32();

    bool v = gpio_read_pin(VBUS_PIN);
    bool c = !gpio_read_pin(CHARGE_PIN);
    if (v != vbus_raw) {
        vbus_raw  = v;
        vbus_time = sample_time;
    }
    if (c != charge_raw) {
        charge_raw  = c;
        charge_time = sample_time;
    }

    bool changed = false;
    if (vbus_raw != vbus && timer_elapsed32(vbus_time) >= 100) {
        vbus = vbus_raw;
        if (vbus) usb_fresh = true;
        // Unplugging counts as activity: the idle timer must not already be
        // running out, or lights and screen would blank the moment the cable leaves.
        last_matrix_activity_trigger();
        zd_screen_diag.vbus_edges++;
        if (!vbus && selected == ZW_CH_USB && !switch_pending) {
            // Cable pulled while on USB: carry on over the last wireless host.
            request_channel(last_wireless, false);
            auto_wireless = true;
        } else if (vbus && selected != ZW_CH_USB) {
            // Cable plugged in: always switch to USB.
            auto_wireless = false;
            clear_all_keys();
            switch_pending = false;
            selected       = ZW_CH_USB;
            settings_save();
        }
        changed = true;
    }
    if (charge_raw != charging && timer_elapsed32(charge_time) >= 200) {
        charging = charge_raw;
        changed  = true;
    }
    if (changed) {
        radio_power_changed();
        zw_status_changed_kb();
    }
}

// Replaces the remote wakeup that QMK's suspend loop would have done.
static void usb_wakeup_task(void) {
    static uint32_t last;
    if (out_wireless || !vbus || USB_DRIVER.state != USB_SUSPENDED || !(USB_DRIVER.status & REMOTE_WAKEUP_ENABLED)) return;
    if (timer_elapsed32(last) < 500) return;
    for (uint8_t row = 0; row < MATRIX_ROWS; row++) {
        if (matrix_get_row(row)) {
            last = timer_read32();
            usbWakeupHost(&USB_DRIVER);
            return;
        }
    }
}

// ---------------------------------------------------------------- entry points

#ifdef ZD_STAGGER_START
static uint8_t radio_ch;
static bool    radio_started;
#endif

void zw_init(void) {
    gpio_set_pin_input_low(VBUS_PIN);
    gpio_set_pin_input_high(CHARGE_PIN);
    wait_us(50);
    vbus     = gpio_read_pin(VBUS_PIN);
    usb_fresh = vbus;
    charging = !gpio_read_pin(CHARGE_PIN);
    settings_load();
    if (selected == ZW_CH_USB && !vbus) {
        // Started with no cable (battery): use the last wireless host.
        selected      = last_wireless;
        auto_wireless = true;
    }
    if (selected != ZW_CH_USB && vbus) {
        // Started with the cable in: use USB (not saved, the wireless choice is kept).
        last_wireless = selected;
        selected      = ZW_CH_USB;
    }
#ifdef ZD_STAGGER_START
    radio_ch = selected == ZW_CH_USB ? last_wireless : selected; // radio starts later, see zw_task
#else
    radio_init(selected == ZW_CH_USB ? last_wireless : selected);
#endif
}

void zw_task(void) {
    // QMK installs its USB driver after keyboard init, so wrap it from here.
    if (!usb_driver) {
        usb_driver = host_get_driver();
        if (!usb_driver) return;
        host_set_driver(&zw_driver);
    }
    power_task();
    switch_task();

    // Only the mode keys choose the output: no automatic fallback to wireless.
    if (!switch_pending) set_output(selected != ZW_CH_USB);
    usb_wakeup_task();
#ifdef ZD_STAGGER_START
    if (!radio_started && timer_read32() >= 1000) {
        radio_started = true;
        radio_init(radio_ch);
        zd_trace_stage(ZD_STAGE_RADIO_INIT);
    }
    if (radio_started) {
        uint32_t t0 = zd_cyc();
        radio_task();
        zd_stall_since(ZD_STALL_RADIO, t0);
    }
#else
    {
        uint32_t t0 = zd_cyc();
        radio_task();
        zd_stall_since(ZD_STALL_RADIO, t0);
    }
#endif

    if (zw_battery_deep_idle()) radio_sleep();

    // The output just became usable (link up, USB configured): make sure its host sees all keys up.
    {
        static bool link_up_seen, usb_active_seen;
        bool        up = out_wireless && radio_link() == ZW_LINK_UP;
        if (up && !link_up_seen) send_all_up(true);
        link_up_seen = up;
        bool act = !out_wireless && USB_DRIVER.state == USB_ACTIVE;
        if (act && !usb_active_seen) {
            // First connection after plugging in (or booting on the cable) with a key held down: that key was registered
            // before the host existed. Drop it from the key state, or the host sees it pressed and repeats it. The key
            // stays down physically; it is ignored until released and works again when pressed anew.
            if (usb_fresh) {
                clear_keyboard();
                usb_fresh = false;
            }
            send_all_up(false);
        }
        usb_active_seen = act;
    }

    // Right after boot, on cable: drop key state the host may still hold. Shifts held from
    // the DFU entry combo are the known case: the host sees them pressed but their release
    // can be lost before USB is up. Clear once after 1 s (if no key is down) and again when
    // the keys that were down at boot are let go. Only in the first 30 s, only on USB.
    static bool cleared, had_down;
    if (vbus && !out_wireless && USB_DRIVER.state == USB_ACTIVE && timer_read32() < 30000) {
        bool down = false;
        for (uint8_t r = 0; r < MATRIX_ROWS; r++) down |= matrix_get_row(r) != 0;
        if (down) {
            if (timer_read32() < 5000) had_down = true;
        } else if (had_down || (!cleared && timer_read32() >= 1000)) {
            clear_keyboard();
            cleared  = true;
            had_down = false;
        }
    }
}

// Fn+Caps: sleep now. Only on battery; any other key press cancels it (and wakes from sleep).
static bool sleep_requested;
void        zw_request_sleep(bool on) {
    sleep_requested = on;
    if (on && zd_trace.sleep_reqs != 0xFF) zd_trace.sleep_reqs++;
}

bool zw_sleep_requested(void) {
    return sleep_requested;
}

bool zw_on_battery(void) {
    return !vbus && !charging && USB_DRIVER.state != USB_ACTIVE;
}

bool zw_bt_on_battery(void) {
    return zw_on_battery() && selected >= ZW_CH_BT1 && selected <= ZW_CH_BT3;
}

// Idle time before processor and radio deep sleep: the PC app setting, or the build default.
static uint32_t deep_ms(void) {
    uint8_t  m = zd_tune_deep_minutes();
    uint32_t d = m ? (uint32_t)m * 60000UL : (uint32_t)ZW_DEEP_MS;
    if (d && d < ZD_GAME_AWAKE_MS && zd_game_awake()) d = ZD_GAME_AWAKE_MS;
    return d;
}

uint32_t zw_deep_seconds(void) {
    return deep_ms() / 1000UL;
}

// The screen goes off at the normal time, or at the deep sleep time when that is shorter (the processor only sleeps after the
// screen is off).
static uint32_t screen_off_ms(uint32_t normal) {
    uint32_t d = deep_ms();
    uint32_t u = zd_tune_screen_ms(); // PC app setting overrides the normal time
    if (u) normal = u;
    return (d && d < normal) ? d : normal;
}

bool zw_battery_idle(void) {
    if (vbus || charging) sleep_requested = false; // a cable ends the request
    if (sleep_requested) return true;
#if ZW_BT_SCREEN_MS > 0
    if (zw_bt_on_battery() && last_input_activity_elapsed() > screen_off_ms(ZW_BT_SCREEN_MS)) return true; // Bluetooth only: screen off earlier
#endif
#if ZW_SLEEP_MS > 0
    return !vbus && !charging && USB_DRIVER.state != USB_ACTIVE && last_input_activity_elapsed() > screen_off_ms(ZW_SLEEP_MS);
#else
    return false;
#endif
}

bool zw_battery_lights_idle(void) {
    if (zw_battery_idle()) return true;
#if ZW_LIGHTS_MS > 0
    return !vbus && !charging && USB_DRIVER.state != USB_ACTIVE && last_input_activity_elapsed() > zd_tune_lights_ms();
#else
    return false;
#endif
}

// Counted from the last input also after Fn+Caps (which switches lights and screen off at once): a radio that was put to sleep
// has to restart and find its receiver again, and that delay would hit every key press that ends a short sleep.
bool zw_battery_deep_idle(void) {
    uint32_t d = deep_ms();
    return d > 0 && !vbus && !charging && USB_DRIVER.state != USB_ACTIVE && last_input_activity_elapsed() > d;
}

// The radio module sleeps while the processor does (zw_ready_for_mcu_sleep). Waking it takes the reset sequence and the
// start-up script (hundreds of ms), which otherwise starts only when the first key frame is queued, a scan pass later.
// Same call that radio_send() makes, only earlier: the activity timer is restarted by the caller, so the module is not
// put back to sleep before the idle time has run out again.
void zw_wake_hint(void) {
    if (selected != ZW_CH_USB && !vbus) radio_wake();
}

bool zw_ready_for_mcu_sleep(void) {
    zw_link_t link = radio_link();
    return zw_battery_deep_idle() && !gpio_read_pin(VBUS_PIN) && !switch_pending && !held_key && (link == ZW_LINK_ASLEEP || link == ZW_LINK_NO_RADIO);
}
