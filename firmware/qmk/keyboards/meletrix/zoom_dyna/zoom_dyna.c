// SPDX-License-Identifier: GPL-3.0-or-later
// Glue between the keyboard hooks and the screen, RGB and wireless modules.
#include "zoom_dyna.h"
#include "usb_device_state.h"
#include "bootloader.h"
#include "wireless.h"
#include "wireless_radio.h"
#include "zd_autocorrect.h"
#include "zd_screen.h"
#include "zd_screen_keep.h"
#include "zd_trace.h"
#include "zd_sleep.h"
#include "zd_tune.h"
#include "zd_keys.h"
#include "zd_socd.h"
#include "zd_proglight.h"
#include "zd_extras.h"
#include "zd_appmap.h"
#include "zd_layerlight.h"
#include "zd_themelight.h"
#include "zd_game.h"
#include "zd_lamps.h"
#include "zd_steer.h"
#include "zd_batlog.h"
#include "zd_cat.h"
#include "zd_health.h"
#include "zd_retro.h"
#include "zd_smart.h"
#include "zd_taphold.h"
#include "zd_provision.h"
#include "zd_nav.h"
#include "ws2812.h"
#include <hal.h>
#include "usb_main.h"

// Flash settings storage: fail the build if the sector geometry or region is wrong.
_Static_assert(AT32_FLASH_SECTOR_SIZE == 2048, "AT32F405xC has 2 KB sectors; check boards/ override");
_Static_assert(AT32_FLASH_SECTORS_PER_BANK == 128, "AT32F405xC has 128 sectors");
_Static_assert(WEAR_LEVELING_EFL_FIRST_SECTOR * 2048 == 240 * 1024, "must match flash0 len in ld/");
_Static_assert(WEAR_LEVELING_EFL_FIRST_SECTOR * 2048 + WEAR_LEVELING_BACKING_SIZE <= 248 * 1024, "sectors 124-127 are reserved");

// ---------------------------------------------------------------- RGB power

extern ws2812_led_t ws2812_leds[WS2812_LED_COUNT]; // defined in the PWM driver (also used by zd_rgb_flush.c)

// No CIE curve, so max_brightness is a hard limit on the PWM level.
rgb_t rgb_matrix_hsv_to_rgb(hsv_t hsv) {
    return hsv_to_rgb_nocie(hsv);
}

// The data pin is parked low while the supply is off to avoid back-powering.
static void led_power_off(void) {
    gpio_set_pin_output(WS2812_DI_PIN);
    gpio_write_pin_low(WS2812_DI_PIN);
    gpio_write_pin_low(LED_POWER_PIN);
    // Nothing is listening: stop the data timer (its overflow paces the DMA loop over the frame buffer) and its clock.
    WS2812_PWM_DRIVER.tmr->CTRL1 &= ~AT32_TMR_CTRL1_TMREN;
    crmDisableTMR10();
}

static void led_power_on(void) {
    crmEnableTMR10(true); // registers kept their contents; the DMA goes on where it stopped
    WS2812_PWM_DRIVER.tmr->CTRL1 |= AT32_TMR_CTRL1_TMREN;
    palSetLineMode(WS2812_DI_PIN, PAL_MODE_ALTERNATE(WS2812_PWM_PAL_MODE) | PAL_OUTPUT_TYPE_PUSHPULL | PAL_OUTPUT_SPEED_HIGHEST | PAL_PUPDR_FLOATING);
    gpio_write_pin_high(LED_POWER_PIN);
}

// ---------------------------------------------------------------- sleep

// QMK's own suspend loop is off (NO_USB_STARTUP_CHECK, needed for battery
// use), so lights and screen are blanked here: when the PC sleeps on USB, or
// after a long idle on battery. On battery the processor then sleeps too.
static bool sleeping; // for the reset log

static void sleep_task(void) {
    static bool asleep = false;
    bool        want   = (zw_usb_power() && !zw_output_is_wireless() && USB_DRIVER.state == USB_SUSPENDED) || zw_battery_idle();

    // A key press wakes lights and screen for 30 s even while the host keeps the bus
    // suspended (PC shut down but USB power still on): nothing else would wake them.
    static uint32_t key_wake;
    static bool     key_woke;
    // Only with USB power present: on battery there is no host, and the bus always looks suspended.
    if (want && zw_usb_power() && USB_DRIVER.state == USB_SUSPENDED) {
        for (uint8_t row = 0; row < MATRIX_ROWS; row++) {
            if (matrix_get_row(row)) {
                key_wake = timer_read32();
                key_woke = true;
            }
        }
        if (key_woke && timer_elapsed32(key_wake) < 30000) {
            want = false;
        }
    } else {
        key_woke = false;
    }
    // After a wake the screen follows the lights and the radio by 2 s: waking everything at once on
    // battery was followed by quick resets (2026-12-07), as at start-up before it was staggered.
    static uint32_t screen_wake_at;
    if (screen_wake_at && !asleep && timer_elapsed32(screen_wake_at) >= 2000) {
        screen_wake_at = 0;
        if (!zd_screen_user_off()) {
            zd_screen_wake();
            zd_screen_on();
        }
    }
    // Lights go off earlier than the screen on battery (the screen stays on until deep sleep).
    static bool lights_off = false;
    bool        want_lights_off = want || zw_battery_lights_idle();
    // Lights switched off by the user: on battery cut the supply too, the LEDs draw current even when black.
    if (zw_on_battery() && !rgb_matrix_is_enabled()) want_lights_off = true;
    if (want_lights_off != lights_off) {
        lights_off = want_lights_off;
        if (lights_off) {
            rgb_matrix_set_suspend_state(true);
            led_power_off();
        } else {
            led_power_on();
            rgb_matrix_set_suspend_state(false);
        }
    }
    if (want == asleep) {
        zd_sleep_task(asleep);
        return;
    }
    asleep   = want;
    sleeping = want;
    if (asleep) {
        screen_wake_at = 0;
        zd_screen_diag.blank_count++;
        if (zd_trace.blanks != 0xFF) zd_trace.blanks++;
        zd_trace.blank_ctx = (zw_usb_power() ? 1 : 0) | (zw_is_charging() ? 2 : 0) | (zw_output_is_wireless() ? 4 : 0) | (USB_DRIVER.state == USB_SUSPENDED ? 8 : 0) | (USB_DRIVER.state == USB_ACTIVE ? 16 : 0) | (zw_sleep_requested() ? 32 : 0) | (zd_screen_is_on() ? 64 : 0);
        // Stock never blanks the screen while USB power is present (except Fn+Del): a screen left off
        // for ~10 s resets the keyboard (docs/investigation-sleep-reset.md). Lights still blank.
        if (zw_usb_power()) {
            if (zd_trace.off_skip_usb != 0xFF) zd_trace.off_skip_usb++;
        } else {
            if (!zd_screen_is_on() && zd_trace.off_skip_state != 0xFF) zd_trace.off_skip_state++;
            // Plain off. The stock-style deep off (00 04) was tried 2026-12-06 and made it worse (reset
            // within ~1 s even when the screen was woken at once). The processor sleeps only after the
            // screen has been off for ZD_SLEEP_SETTLE_MS, with the keep-alive pulses running (zd_sleep.c).
            zd_screen_off();
        }
    } else {
        screen_wake_at = timer_read32() | 1;
    }
}

// ---------------------------------------------------------------- screen

// Offsets were found by observing the screen (docs/lcd.md).
void zd_screen_status_user(uint8_t status[ZD_SCREEN_STATUS_LEN]) {
    uint8_t percent = zw_battery_percent();
    if (zd_is_mac()) status[15] = 2; // 2 = Mac icon (INFERRED from the screen firmware, not seen on hardware)
    status[13]      = zw_is_charging() ? 2 : (zw_usb_power() ? 1 : 0);
    status[14]      = percent == ZW_BATTERY_UNKNOWN ? 0 : percent;
    status[18]      = host_keyboard_led_state().raw; // host lock LEDs (bit 1 = Caps Lock) for the OpenZoom screen
                                                     // firmware; the stock screen firmware does not read byte 18
    status[19]      = get_current_wpm() > 255 ? 255 : (uint8_t)get_current_wpm(); // OpenZoom screen firmware: words per minute
    status[20]      = (keymap_config.no_gui || zd_game_blocks_win()) ? 1 : 0;       // bit 0: Windows key locked
    zd_trace.run[0].batt_percent = percent;
    if (zw_output_is_wireless()) {
        uint8_t channel = zw_radio_channel();
        status[16]      = channel == ZW_CH_24G ? 4 : channel;
    } else {
        status[16] = 5;
    }
}

// ---------------------------------------------------------------- hooks

#ifdef DFU_FALLBACK_MS
// Safety net for test builds: if USB power or a host is present but nothing
// configured us in time, jump to ROM DFU. Checked once; skipped on battery and
// after a wireless mode key.
static void dfu_fallback_task(void) {
    static bool done      = false;
    static bool host_seen = false;
    if (done) return;
    if (USB_DRIVER.address != 0) host_seen = true;
    if (usb_device_state_get_configure_state() == USB_DEVICE_STATE_CONFIGURED) {
        done = true;
    } else if (timer_read32() > DFU_FALLBACK_MS) {
        done = true;
        // A saved wireless mode on a charger is normal use; a host that started
        // talking to us and never configured is still a fault.
        bool suspect = host_seen || (zw_usb_power() && zw_selected_channel() == ZW_CH_USB);
        if (suspect && !zw_user_chose_wireless()) {
            zd_trace_mark(ZD_MARK_DFU_FALLBACK);
            bootloader_jump();
        }
    }
}
#endif

void keyboard_pre_init_kb(void) {
    zd_trace_boot();
    zd_tune_load();
    zd_socd_load();
    zd_game_load();
    zd_steer_load();
    zd_batlog_load();
    zd_smart_load();
    zd_health_load();
    zd_extras_load();
    zd_layerlight_load();
    zd_themelight_load();
    zd_autocorrect_load();
    gpio_set_pin_output(LED_POWER_PIN);
    gpio_write_pin_low(LED_POWER_PIN);
    keyboard_pre_init_user();
}

void keyboard_post_init_kb(void) {
    zd_trace_stage(ZD_STAGE_POST_INIT);
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk; // cycle counter for loop_max_us (housekeeping_task_kb)
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
    zd_ertc_init(); // clock for the sleep time (needs the cycle counter above)
    zd_tune_keymap_check();
    led_power_on();
    zd_trace_stage(ZD_STAGE_LED_POWER);
#ifndef ZD_STAGGER_START
    zd_screen_init();
    zd_trace_stage(ZD_STAGE_SCREEN_INIT);
#endif
    zw_init();
#ifndef ZD_STAGGER_START
    zd_trace_stage(ZD_STAGE_RADIO_INIT);
#endif
    keyboard_post_init_user();
}

// Matrix scan: see zd_matrix.c (ZD_FAST_SCAN, default on, 0 = QMK's reader).

// Shift keys in the matrix (row 4: left at columns 0/1, right at 12/13).
static bool left_shift_down(void) {
    return matrix_is_on(4, 0) || matrix_is_on(4, 1);
}
static bool right_shift_down(void) {
    return matrix_is_on(4, 12) || matrix_is_on(4, 13);
}

unsigned char zd_shifts_held(void) {
    return left_shift_down() && right_shift_down();
}

// After a reset the Shifts sometimes stay pressed in software although no Shift key is
// down (cause not found). Release a Shift that nothing holds. Only while no key at all is down: Shift may also lie on another
// key (Caps Lock remapped, Mod-Tap, a macro of the PC app), and there it must last as long as that key is held.
static void stuck_shift_task(void) {
    static uint32_t last;
    if (timer_elapsed32(last) < 250) return;
    for (uint8_t row = 0; row < MATRIX_ROWS; row++) {
        if (matrix_get_row(row)) return;
    }
    last         = timer_read32();
    uint8_t drop = 0;
    if ((get_mods() & MOD_BIT(KC_LSFT)) && !left_shift_down()) drop |= MOD_BIT(KC_LSFT);
    if ((get_mods() & MOD_BIT(KC_RSFT)) && !right_shift_down()) drop |= MOD_BIT(KC_RSFT);
    if (drop) {
        del_mods(drop);
        send_keyboard_report();
        zd_screen_diag.stuck_shift_fixes++;
    }
}

// Diagnostic watchdog (ZD_WDT=1): if the main loop hangs the keyboard restarts itself and the
// reset log shows WDT. Not for builds with MCU sleep (the counter would reset a sleeping MCU).
#ifndef ZD_WDT
#    define ZD_WDT 0
#endif
#if ZD_WDT && !ZD_DIAG
#    error "ZD_WDT needs ZD_DIAG (the PC sampler lives in zd_trace.c)"
#endif
#if ZD_WDT
static void wdt_feed(void) {
    static bool started;
    volatile uint32_t *wdt = (volatile uint32_t *)0x40003000; // CMD, DIV, RLD
    if (!started) {
        wdt[0] = 0xCCCC; // start (LICK ~40 kHz)
        wdt[0] = 0x5555; // unlock DIV/RLD
        wdt[1] = 4;      // divider /64 -> ~625 Hz
        wdt[2] = 1900;   // ~3 s
        started = true;
        zd_pcs_start();
    }
    wdt[0] = 0xAAAA;
}
#endif

// Opt-in (default 0 = every pass, as before): on cable with USB active, run the slow housekeeping (radio, screen,
// sleep, stuck-Shift) only every ZD_HK_PERIOD_US microseconds, so most main-loop passes are just scan + report.
// Needs the DWT cycle counter; if it is not running every pass runs everything. Test builds only (docs/latency.md).
#ifndef ZD_HK_PERIOD_US
#    define ZD_HK_PERIOD_US 0
#endif
#if ZD_HK_PERIOD_US
static bool hk_due(void) {
    static uint32_t last;
    if (!(DWT->CTRL & DWT_CTRL_CYCCNTENA_Msk) || !zw_usb_power() || USB_DRIVER.state != USB_ACTIVE) return true;
    uint32_t cyc = DWT->CYCCNT;
    if (cyc - last < (uint32_t)(CPU_CLOCK / 1000000UL) * ZD_HK_PERIOD_US) return false;
    last = cyc;
    return true;
}
#endif

static void nav_task(void);

void housekeeping_task_kb(void) {
#if ZD_WDT
    wdt_feed();
#endif
    static uint32_t loop_t0;
    static uint16_t loop_n;
    static uint32_t cyc_last, cyc_max;
    // Pass time = CPU cycles between two calls (DWT cycle counter, 216 MHz). Longest pass per second goes
    // to the trace (loop_max_us). The counter is switched on in keyboard_post_init_kb; if the chip does not run it, it stays 0.
    uint32_t cyc = DWT->CYCCNT;
    if (cyc - cyc_last > cyc_max) cyc_max = cyc - cyc_last;
    cyc_last = cyc;
    loop_n++;
    if (timer_elapsed32(loop_t0) >= 1000) {
        zd_trace.loops_per_s = loop_n;
        zd_trace.loop_max_us = cyc_max / (CPU_CLOCK / 1000000UL) > 0xFFFF ? 0xFFFF : cyc_max / (CPU_CLOCK / 1000000UL);
        cyc_max              = 0;
        loop_n               = 0;
        loop_t0              = timer_read32();
    }
    zd_keys_task();
    zd_prov_task();
    zd_trace_task((zw_usb_power() ? 1 : 0) | (zw_output_is_wireless() ? 2 : 0) | ((get_mods() & MOD_MASK_SHIFT) ? 4 : 0) | (zd_screen_is_on() ? 8 : 0) | (sleeping ? 16 : 0) | (USB_DRIVER.state == USB_SUSPENDED ? 32 : 0));
#ifdef ZD_STAGGER_START
    static bool screen_started;
    if (!screen_started && timer_read32() >= 2000) {
        screen_started = true;
        zd_screen_init();
        zd_trace_stage(ZD_STAGE_SCREEN_INIT);
    }
#endif
#if ZD_HK_PERIOD_US
    if (hk_due())
#endif
    {
        uint32_t t0 = zd_cyc(), t1 = t0;
        stuck_shift_task();
        zw_task();
        zd_stall_since(ZD_STALL_ZW, t1);
        t1 = zd_cyc();
        zd_screen_task();
        zd_stall_since(ZD_STALL_SCREEN, t1);
        t1 = zd_cyc();
        sleep_task();
        zd_stall_since(ZD_STALL_SLEEP, t1);
        zd_stall_since(ZD_STALL_HK, t0);
    }
#ifdef DFU_FALLBACK_MS
    dfu_fallback_task();
#endif
    zd_tune_task(); // Enter DFU from the PC app
    zd_layerlight_task();
    zd_themelight_task();
    zd_autocorrect_task();
    zd_game_task();
    zd_steer_task();
    zd_batlog_task();
    zd_health_task();
    zd_retro_task();
    zd_cat_task();
    zd_lamps_task();
    nav_task();
    housekeeping_task_user();

#if ZD_IDLE_YIELD
    // Battery only: after ZD_IDLE_FAST_MS of no input let the processor sleep (idle thread, WFI) 1 ms
    // between scans instead of spinning. Not on cable (USB timing).
    // Bluetooth on battery only: starts sooner (ZD_BT_IDLE_FAST_MS) and sleeps longer after a long idle (ZD_BT_IDLE_SLOW_*).
    if (!zw_usb_power() && USB_DRIVER.state != USB_ACTIVE && !(zd_game_awake() && last_input_activity_elapsed() < ZD_GAME_AWAKE_MS)) {
        uint32_t idle     = last_input_activity_elapsed();
        uint32_t fast_ms  = ZD_IDLE_FAST_MS;
        uint32_t sleep_us = (zw_output_is_wireless() && zw_radio_channel() == ZW_CH_24G) ? ZD_IDLE_SLEEP_24G_US : ZD_IDLE_SLEEP_US;
#    if ZD_BT_IDLE_FAST_MS > 0
        if (zw_bt_on_battery()) {
            fast_ms = ZD_BT_IDLE_FAST_MS;
#        if ZD_BT_IDLE_SLOW_MS > 0
            if (idle >= ZD_BT_IDLE_SLOW_MS) sleep_us = ZD_BT_IDLE_SLOW_US;
#        endif
        }
#    endif
        bool waited = false;
#    if ZD_KEY_WAKE_US > 0
        // A key press ends this wait at once, so it may start right after the last key is released. The radio's transmit
        // gaps are timed in the main loop: not while it still has something to send.
        if (radio_tx_idle()) waited = zd_key_wait(idle >= fast_ms && sleep_us > ZD_KEY_WAKE_US ? sleep_us : ZD_KEY_WAKE_US);
#    endif
        if (!waited && idle >= fast_ms && sleep_us) chThdSleepMicroseconds(sleep_us);
    }
#endif
}

// Where the knob's press lies in the matrix (kbd_layout.py: KNOB_CELL).
#define ZD_KNOB_ROW 5
#define ZD_KNOB_COL 10

static zd_nav_t nav;

static void nav_task(void) {
    uint8_t go = zd_nav_task(&nav, timer_read32());
    if (go) zd_screen_nav(go);
    go = zd_nav_roll(&nav, timer_read32(), zd_screen_nav_ready());
    if (go) zd_screen_nav(go);
}

static bool batt_show;      // true while the battery key is held
static bool batt_forced_on; // the battery key switched the RGB matrix on (it was off); only the battery LEDs are lit then

// Runs before QMK looks at the key at all.
bool pre_process_record_kb(uint16_t keycode, keyrecord_t *record) {
    if (!zd_cat_event(record)) return false;
    zd_taphold_event(keycode, record);
    return pre_process_record_user(keycode, record);
}

// Runs for keys that went to the PC as themselves.
void post_process_record_kb(uint16_t keycode, keyrecord_t *record) {
    zd_retro_typed(keycode, record);
    post_process_record_user(keycode, record);
}

static void key_wakes(void) {
    zw_request_sleep(false); // any key but the sleep key cancels a pending sleep
    zd_screen_key_wake();    // and brings a blank screen back at once
}

bool process_record_kb(uint16_t keycode, keyrecord_t *record) {
    if (!zd_autocorrect_process(keycode, record)) return false; // a correction is being typed: this key comes again after it
    zd_taphold_decided(keycode, record);
    if (zd_appmap_process(record)) return false; // key replaced for the program in front (PC app)
    if (!process_record_user(keycode, record)) return false;
    if (keycode == ZD_SOCD) {
        if (record->event.pressed) zd_socd_toggle();
        return false;
    }
    if (keycode == ZD_GAME || keycode == ZD_STEER) {
        if (record->event.pressed) keycode == ZD_GAME ? zd_game_key() : zd_steer_key();
        return false;
    }
    if (keycode == ZD_AC) {
        if (record->event.pressed) zd_autocorrect_key();
        return false;
    }
    if (keycode == ZD_CAT || keycode == ZD_RETRO) {
        if (record->event.pressed) keycode == ZD_CAT ? zd_cat_lock(true) : zd_retro_key();
        return false;
    }
    if (record->event.pressed && (IS_RGB_MATRIX_KEYCODE(keycode) || IS_UNDERGLOW_KEYCODE(keycode))) { // these keys change and save the user's own lighting
        zd_layerlight_own(false);
        zd_proglight_key();
    }
    if (!zd_steer_process(keycode, record->event.pressed) || !zd_socd_process(keycode, record->event.pressed)) {
        if (record->event.pressed) key_wakes();
        return false;
    }
    // The screen from the knob, with Fn (keymap.c): turn = up / down, press = select, hold = back, hold on = home (zd_nav.h).
    if (IS_ENCODEREVENT(record->event)) zd_nav_turned(&nav);
    if (keycode == SCR_BACK || (keycode == SCR_ENT && IS_KEYEVENT(record->event) && record->event.key.row == ZD_KNOB_ROW && record->event.key.col == ZD_KNOB_COL)) {
        uint8_t go = (keycode == SCR_BACK ? zd_nav_back : zd_nav_knob)(&nav, record->event.pressed, timer_read32());
        if (go) zd_screen_nav(go);
        return false;
    }
    if (keycode >= SCR_UP && keycode < SCR_BACK) {
        // Screen directions: 1 up, 2 down, 3 enter (4 back, 5 home: above).
        if (record->event.pressed) zd_screen_nav(keycode - SCR_UP + 1);
        if (keycode != SCR_ENT && IS_KEYEVENT(record->event)) zd_nav_page(&nav, keycode - SCR_UP + 1, record->event.pressed, timer_read32());
        return false;
    }
    if (record->event.pressed && keycode >= QK_KB_0 && keycode <= QK_KB_31) zd_screen_diag.last_kb_key = keycode - QK_KB_0;
    if (keycode == ZD_SLEEP) {
        if (record->event.pressed) zw_request_sleep(true);
        return false;
    }
    if (record->event.pressed) {
        key_wakes();
    }
    zd_screen_extra_key(keycode, record->event.pressed);
    if (keycode == ZD_TMR || keycode == ZD_POMO || keycode == ZD_TMRX) return false;
    if (keycode == ZD_SCRB_DN || keycode == ZD_SCRB_UP) { // after the wake above: a blank screen comes back first
        zd_screen_bright_key(keycode == ZD_SCRB_UP ? 1 : -1, record->event.pressed); // steps, repeats while held
        return false;
    }
    if (!zd_game_process(keycode, record->event.pressed)) return false;
    if (!zd_keys_process_record(keycode, record)) return false;
    if (!zd_retro_process(keycode, record)) return false;
    if (keycode == ZD_BATT) {
        batt_show = record->event.pressed;
        // The battery display overrides the RGB settings: with the lights switched off nothing would be drawn
        // (QMK skips the indicators while the matrix is off), so switch it on for as long as the key is held.
        if (record->event.pressed) {
            if (!rgb_matrix_is_enabled()) {
                rgb_matrix_enable_noeeprom();
                batt_forced_on = true;
            }
        } else if (batt_forced_on) {
            rgb_matrix_disable_noeeprom();
            batt_forced_on = false;
        }
        return false;
    }
    if (keycode == SCR_TOG) {
        if (record->event.pressed) zd_screen_diag.tog_presses++;
        if (record->event.pressed) zd_screen_toggle();
        return false;
    }
    return zw_process_record(keycode, record);
}

bool shutdown_kb(bool jump_to_bootloader) {
    if (!shutdown_user(jump_to_bootloader)) return false;
    zd_trace_mark(ZD_MARK_SHUTDOWN);
    led_power_off();
    return true;
}

// ---------------------------------------------------------------- link lights

#ifndef ZD_CAPS_CELLS
#    define ZD_CAPS_CELLS {0} // row 3 col 1 is the A key's LED (owner 2026-12-07)
#endif

// The key of the selected host (Fn+Z/X/C = BT1-3, Fn+V = 2.4 GHz) flashes green
// until the radio reports a connection, then returns to its normal colour.
bool rgb_matrix_indicators_advanced_kb(uint8_t led_min, uint8_t led_max) {
    if (!rgb_matrix_indicators_advanced_user(led_min, led_max)) return false;

    // Lights were off: show nothing but the battery level.
    if (batt_forced_on) {
        for (uint8_t i = led_min; i < led_max; i++) rgb_matrix_set_color(i, 0, 0, 0);
    }

    zd_game_indicators(led_min, led_max);
    zd_keys_indicators(led_min, led_max); // bottom light (before the dim below, so the dim applies to it)

#if ZD_BT_DIM_MS > 0
    // Bluetooth on battery only: dim everything after a short idle (lights go off at ZW_LIGHTS_MS). Done before the
    // battery, Caps and link indicators below so those stay at full brightness. The first key restores the next frame.
    if (zw_bt_on_battery() && last_input_activity_elapsed() > zd_tune_bt_dim_ms()) {
        for (uint8_t i = led_min; i < led_max && i < WS2812_LED_COUNT; i++) {
            ws2812_leds[i].r = (uint8_t)((ws2812_leds[i].r * ZD_BT_DIM_PERCENT) / 100);
            ws2812_leds[i].g = (uint8_t)((ws2812_leds[i].g * ZD_BT_DIM_PERCENT) / 100);
            ws2812_leds[i].b = (uint8_t)((ws2812_leds[i].b * ZD_BT_DIM_PERCENT) / 100);
        }
    }
#endif

    // Battery level: the ten number-row keys are ten percent each (1 = first 10 %).
    if (batt_show) {
        {
            uint8_t percent = zw_battery_percent();
            for (uint8_t i = 0; i < 10; i++) {
                uint8_t led = g_led_config.matrix_co[1][i + 1];
                if (led == NO_LED || led < led_min || led >= led_max) continue;
                uint8_t full = RGB_MATRIX_MAXIMUM_BRIGHTNESS;
                if (percent == ZW_BATTERY_UNKNOWN) {
                    rgb_matrix_set_color(led, full, full, full); // level not known yet
                } else if (percent >= i * 10 + 5) {
                    // low battery (20 % or less) red, otherwise green, charging blue
                    if (zw_is_charging()) rgb_matrix_set_color(led, 0, 0, full);
                    else if (percent <= 20) rgb_matrix_set_color(led, full, 0, 0);
                    else rgb_matrix_set_color(led, 0, full, 0);
                } else {
                    rgb_matrix_set_color(led, 0, 0, 0);
                }
            }
        }
    }

    // Caps Lock indicator (owner request 2026-12-07): the LEDs under the Caps key glow white while
    // Caps Lock is on. ZD_CAPS_LEDS lists the LED indices; which of the two matrix cells [3,0]/[3,1]
    // really sit under the key is still to be confirmed on hardware.
    if (host_keyboard_led_state().caps_lock) {
        static const uint8_t caps_cells[] = ZD_CAPS_CELLS; // matrix columns in row 3
        for (uint8_t i = 0; i < sizeof(caps_cells); i++) {
            uint8_t led = g_led_config.matrix_co[3][caps_cells[i]];
            if (led != NO_LED && led >= led_min && led < led_max) {
                rgb_matrix_set_color(led, RGB_MATRIX_MAXIMUM_BRIGHTNESS, RGB_MATRIX_MAXIMUM_BRIGHTNESS, RGB_MATRIX_MAXIMUM_BRIGHTNESS);
            }
        }
    }

    zd_retro_indicators(led_min, led_max);
    zd_lamps_indicators(led_min, led_max);
    zd_cat_indicators(led_min, led_max);

    zw_link_t link = zw_link_state();
    // Once connected the key goes back to the owner's own colour (2026-12-07).
    if (!zw_output_is_wireless() || link == ZW_LINK_ASLEEP || link == ZW_LINK_NO_RADIO || link == ZW_LINK_UP) return true;

    uint8_t channel = zw_radio_channel();
    uint8_t col     = channel == ZW_CH_24G ? 5 : channel + 1; // Z X C V are row 4, cols 2-5
    if (col < 2 || col > 5) return true;
    uint8_t led = g_led_config.matrix_co[4][col];
    if (led != NO_LED && led >= led_min && led < led_max) {
        // Pairing (hold the key 3 s): fast blue flash. Connecting: slow green flash.
        bool pairing = link == ZW_LINK_PAIRING;
        bool lit     = (timer_read32() / (pairing ? 120 : 250)) % 2 == 0;
        uint8_t v    = lit ? RGB_MATRIX_MAXIMUM_BRIGHTNESS : 0;
        if (pairing) rgb_matrix_set_color(led, 0, 0, v);
        else rgb_matrix_set_color(led, 0, v, 0);
    }
    return true;
}
