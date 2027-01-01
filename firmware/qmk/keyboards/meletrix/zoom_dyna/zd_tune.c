// SPDX-License-Identifier: GPL-3.0-or-later
// Meletrix web configurator "Tool" page, protocol read from the page's script:
//   set  07 00 04 <sub> <value>    get  08 00 04 <sub>    save  09 00
//   sub 0 USB rate 1..8 (kHz), 1 debounce ms, 2 debounce mode, 4 "onLine RGB"
// OpenZoom additions: sub 5 deep sleep minutes on battery (0 = build default, 1..240); sub 6 lights-off (x5 s), sub 7 screen-off
// minutes, sub 8 Bluetooth dim seconds (all 0 = build default; stored in their own EEPROM block)
// "onLine RGB" is not implemented (meaning unknown) and answers "unhandled".
// Debounce applies at once; the USB rate applies at the next enumeration.
// Defaults (latency work): USB 8 kHz for the keyboard endpoints (bInterval 1 = 125 us at high speed), eager debounce 5 ms.
#include "quantum.h"
#include "usb_descriptor.h"
#include "usb_main.h"
#include <hal.h>
#include "zd_tune.h"
#include "zd_socd.h"
#include "zd_extras.h"
#include "zd_appmap.h"
#include "zd_autocorrect.h"
#include "zd_layerlight.h"
#include "zd_themelight.h"
#include "zd_game.h"
#include "zd_lamps.h"
#include "zd_steer.h"
#include "zd_xpad.h"
#include "wireless_radio.h"
#include "zd_batlog.h"
#include "zd_health.h"
#include "zd_smart.h"
#include "zd_blocks.h"
#include "zd_proglight.h"
#include "zoom_dyna.h"
#include "eeprom.h"
#include "bootloader.h"
#include "timer.h"

#ifdef VIA_ENABLE
#    include "via.h"
#    include "dynamic_keymap.h"
#endif

// Raise this whenever keymap.c changes: VIA keeps its own copy of the keymap in
// flash, which otherwise overrides the new one. The reset happens once per version.
#define ZD_KEYMAP_VERSION 14

// 0x5B: new defaults (eager debounce, 8 kHz USB); settings saved by older firmware (0x5A) are ignored once.
#define TUNE_MAGIC 0x5B
#define TUNE_VALUE_ID 4
#define EXTRAS_VALUE_ID 6 // OpenZoom: tap dance, combos, leader, key overrides, see zd_extras.h
#define APPMAP_VALUE_ID 7 // OpenZoom: per-program key replacements (RAM only), see zd_appmap.h
#define LAYERLIGHT_VALUE_ID 8 // OpenZoom: lighting per layer, see zd_layerlight.h
#define THEMELIGHT_VALUE_ID 9 // OpenZoom: the picture of the theme on the screen for the lights, see zd_themelight.h
#define GAME_VALUE_ID 10 // OpenZoom: game mode, see zd_game.h
#define STEER_VALUE_ID 11 // OpenZoom: smooth steering, see zd_steer.h
#define BATLOG_VALUE_ID 12 // OpenZoom: battery log (read only), see zd_batlog.h
#define SMART_VALUE_ID 13 // OpenZoom: switch health, macros, cat mode, Mod-Tap, see zd_smart.h
#define LAMPS_VALUE_ID 14 // OpenZoom: the three lamps above the arrow keys show what the app does, see zd_lamps.h
#define AUTOCORRECT_VALUE_ID 15 // OpenZoom: auto-correct, see zd_autocorrect.h
#define BLOCKS_VALUE_ID 16 // OpenZoom: settings blocks found damaged at start (read only), see zd_blocks.h
#define PROGLIGHT_VALUE_ID 17 // OpenZoom: a program's lighting profile is on, see zd_proglight.h
#define BATPROBE_VALUE_ID 18 // test builds only (ZD_BATPROBE=yes): set [which guess, percent]; get -> [state]
#define SOCD_VALUE_ID 5 // OpenZoom: SOCD cleaning, see zd_socd.h

typedef struct {
    uint8_t magic, usb_rate, debounce_mode, debounce_ms;
} tune_t;

static tune_t tune = {TUNE_MAGIC, 8, ZD_DEBOUNCE_EAGER, 5};

// Deep sleep minutes live in their own byte of the VIA custom area (offset 5; 0..3 tune_t, 4 keymap version). 0 = build default.
#define DEEP_OFFSET 5
#define DEEP_MAX 240
static uint8_t deep_min;

uint8_t zd_tune_deep_minutes(void) {
    return deep_min;
}

// Timers block at ZD_TIMERS_EEPROM_ADDR: 'T', version, lights (x5 s), screen (min), BT dim (s), checksum. 0 = build default.
#define TM_BYTES 8
#define TM_LIGHTS_MAX 255
#define TM_SCREEN_MAX 240
static uint8_t tm_lights, tm_screen, tm_dim;

static uint8_t tm_sum(uint8_t a, uint8_t b, uint8_t c) {
    return (uint8_t)(0x5A ^ a ^ (uint8_t)(b + 1) ^ (uint8_t)(c + 2));
}

static void tm_load(void) {
    uint8_t b[TM_BYTES];
    eeprom_read_block(b, (void *)(uintptr_t)ZD_TIMERS_EEPROM_ADDR, TM_BYTES);
    if (b[0] == 'T' && b[1] == 1 && b[5] != tm_sum(b[2], b[3], b[4])) zd_blocks_bad |= ZD_BAD_TIMERS;
    if (b[0] == 'T' && b[1] == 1 && b[5] == tm_sum(b[2], b[3], b[4]) && b[3] <= TM_SCREEN_MAX) {
        tm_lights = b[2];
        tm_screen = b[3];
        tm_dim    = b[4];
    }
}

static void tm_save(void) {
    uint8_t b[TM_BYTES] = {'T', 1, tm_lights, tm_screen, tm_dim, tm_sum(tm_lights, tm_screen, tm_dim)};
    eeprom_update_block(b, (void *)(uintptr_t)ZD_TIMERS_EEPROM_ADDR, TM_BYTES);
}

uint32_t zd_tune_lights_ms(void) {
    return tm_lights ? (uint32_t)tm_lights * 5000UL : (uint32_t)ZW_LIGHTS_MS;
}
uint32_t zd_tune_screen_ms(void) {
    return (uint32_t)tm_screen * 60000UL; // 0 = caller keeps its own default
}
uint32_t zd_tune_bt_dim_ms(void) {
    return tm_dim ? (uint32_t)tm_dim * 1000UL : (uint32_t)ZD_BT_DIM_MS;
}

#define DFU_SUB 9
#define DFU_MAGIC 0xD5
static uint32_t dfu_at; // timer_read32() + 300 ms, 0 = none

void zd_tune_task(void) {
    if (dfu_at && timer_expired32(timer_read32(), dfu_at)) {
        dfu_at = 0;
        zd_health_flush();
        bootloader_jump();
    }
}

void zd_tune_load(void) {
#ifdef VIA_ENABLE
    tune_t saved;
    via_read_custom_config(&saved, 0, sizeof(saved));
    if (saved.magic == TUNE_MAGIC && saved.usb_rate >= 1 && saved.usb_rate <= 8 && saved.debounce_mode <= ZD_DEBOUNCE_DEFER) {
        tune = saved;
    }
#endif
    zd_debounce_set(tune.debounce_mode, tune.debounce_ms);
#ifdef VIA_ENABLE
    uint8_t d = 0;
    via_read_custom_config(&d, DEEP_OFFSET, 1);
    deep_min = (d >= 1 && d <= DEEP_MAX) ? d : 0;
#endif
    tm_load();
}

#ifdef VIA_ENABLE
// VIA throws the saved keymap, macros and settings away whenever the build date changed, so at every firmware update. Their
// place in the EEPROM is the same in all versions from keymap version 10 on: such a set is kept, and zd_tune_keymap_check()
// below brings it up to date.
void via_init_kb(void) {
    uint8_t version = 0;
    via_read_custom_config(&version, 4, 1);
    if (version >= 10 && version <= ZD_KEYMAP_VERSION && !via_eeprom_is_valid()) via_eeprom_set_valid(true);
}

static void give_key(uint8_t row, uint8_t col, uint16_t kc) { // on the Fn layer, unless the owner put something there
    if (dynamic_keymap_get_keycode(1, row, col) == KC_TRNS) dynamic_keymap_set_keycode(1, row, col, kc);
}
static void give_turn(bool clockwise, uint16_t was, uint16_t kc) { // Fn + knob: the volume keys up to version 12, unless the owner chose something else
    uint16_t now = dynamic_keymap_get_encoder(1, 0, clockwise);
    if (now == was || now == KC_TRNS) dynamic_keymap_set_encoder(1, 0, clockwise, kc);
}
#endif

void zd_tune_keymap_check(void) {
#ifdef VIA_ENABLE
    uint8_t version = 0;
    via_read_custom_config(&version, 4, 1);
    if (version != ZD_KEYMAP_VERSION) {
        bool keep = version >= 10 && version <= 13; // 11 to 14 only add keys: keep the owner's keymap
        if (version >= 10 && version <= 12) {
            give_turn(false, KC_VOLD, SCR_UP);
            give_turn(true, KC_VOLU, SCR_DOWN);
        }
        if (version == 10 || version == 11) {
            give_key(3, 5, ZD_GAME);
            give_key(3, 7, ZD_STEER);
            give_key(4, 6, ZD_CAT);
            give_key(4, 8, ZD_RETRO);
            give_key(4, 9, QK_MACRO_15);
        }
        if (keep) give_key(3, 1, ZD_AC);
        else dynamic_keymap_reset();
        version = ZD_KEYMAP_VERSION;
        via_update_custom_config(&version, 4, 1);
    }
#endif
}

#ifdef VIA_ENABLE
void via_custom_value_command_kb(uint8_t *data, uint8_t length) {
    // data = [command, channel, value id, sub id, value]
    if (data[1] == id_custom_channel) {
        if (data[0] == id_custom_save) {
            via_update_custom_config(&tune, 0, sizeof(tune));
            via_update_custom_config(&deep_min, DEEP_OFFSET, 1);
            tm_save();
            zd_socd_save();
            zd_extras_save();
            zd_layerlight_save();
            zd_game_save();
            zd_steer_save();
            zd_smart_save();
            zd_autocorrect_save();
            zd_blocks_bad &= ZD_BAD_PERKEY; // written afresh (the key colours have their own save)
            return;
        }
        if (data[2] == BLOCKS_VALUE_ID && data[0] == id_custom_get_value) {
            data[4] = zd_blocks_bad;
            return;
        }
        if (data[2] == PROGLIGHT_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_proglight_set(data[3], &data[4]) : zd_proglight_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == EXTRAS_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_extras_set(data[3], &data[4]) : zd_extras_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == GAME_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_game_set(data[3], &data[4]) : zd_game_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == STEER_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_steer_set(data[3], &data[4]) : zd_steer_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == BATLOG_VALUE_ID) {
            if (data[0] == id_custom_get_value && zd_batlog_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
#ifdef ZD_BATPROBE
        if (data[2] == BATPROBE_VALUE_ID) {
            if (data[0] == id_custom_get_value) data[3] = radio_bat_probe_state();
            else if (data[0] != id_custom_set_value || !radio_bat_probe(data[3], data[4])) data[0] = id_unhandled;
            return;
        }
#endif
        if (data[2] == SMART_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_smart_set(data[3], &data[4]) : zd_smart_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == LAMPS_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_lamps_set(data[3], &data[4]) : zd_lamps_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == AUTOCORRECT_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_autocorrect_set(data[3], &data[4]) : zd_autocorrect_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == LAYERLIGHT_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_layerlight_set(data[3], &data[4]) : zd_layerlight_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == THEMELIGHT_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_themelight_set(data[3], &data[4]) : zd_themelight_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == APPMAP_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_appmap_set(data[3], &data[4]) : zd_appmap_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == SOCD_VALUE_ID) {
            if (data[0] == id_custom_set_value ? zd_socd_set(data[3], &data[4]) : zd_socd_get(data[3], &data[4])) return;
            data[0] = id_unhandled;
            return;
        }
        if (data[2] == TUNE_VALUE_ID && data[0] == id_custom_set_value && data[3] == DFU_SUB) {
            if (data[4] != DFU_MAGIC) {
                data[0] = id_unhandled;
                return;
            }
            dfu_at = timer_read32() + 300;
            if (dfu_at == 0) dfu_at = 1;
            return;
        }
        if (data[2] == TUNE_VALUE_ID) {
            bool     set   = data[0] == id_custom_set_value;
            uint8_t *value = data[3] == 0 ? &tune.usb_rate : data[3] == 1 ? &tune.debounce_ms : data[3] == 2 ? &tune.debounce_mode : data[3] == 5 ? &deep_min : data[3] == 6 ? &tm_lights : data[3] == 7 ? &tm_screen : data[3] == 8 ? &tm_dim : NULL;
            if (value != NULL) {
                if (!set) {
                    data[4] = *value;
                    return;
                }
                uint8_t v  = data[4];
                bool    ok = data[3] == 0 ? (v >= 1 && v <= 8) : data[3] == 2 ? v <= ZD_DEBOUNCE_DEFER : data[3] == 5 ? v <= DEEP_MAX : data[3] == 7 ? v <= TM_SCREEN_MAX : true;
                if (ok) {
                    *value = v;
                    if (data[3] == 1 || data[3] == 2) zd_debounce_set(tune.debounce_mode, tune.debounce_ms);
                    return;
                }
            }
        }
    }
    data[0] = id_unhandled;
}
#endif

// High-speed USB polls every 2^(bInterval-1) x 125 us, so only 1, 2, 4 and
// 8 kHz exist; other choices round down. At full speed bInterval is in ms.
static uint8_t usb_interval(uint8_t rate) {
    if ((USB_DRIVER.otg->DSTS & DSTS_ENUMSPD_MASK) != DSTS_ENUMSPD_HS_480) return 1;
    if (rate >= 8) return 1; // 8 kHz
    if (rate >= 4) return 2; // 4 kHz
    if (rate >= 2) return 3; // 2 kHz
    return 4;                // 1 kHz
}

// Linked with --wrap=get_usb_descriptor (rules.mk): hand out a RAM copy of the
// configuration descriptor with the chosen interval on the keyboard's interrupt IN endpoints (boot keyboard
// and the shared endpoint that carries NKRO) and on both raw HID endpoints: uploads to the screen are many small reports, and at 1 kHz
// they took most of the time (docs/screen-transfer-speed.md). The other endpoints stay at 1 kHz, so the host does not poll all interfaces at
// 8 kHz for nothing. An empty poll is answered by the USB hardware alone; the processor does not notice it.
uint16_t __real_get_usb_descriptor(const uint16_t wValue, const uint16_t wIndex, const uint16_t wLength, const void **const address);

uint16_t __wrap_get_usb_descriptor(const uint16_t wValue, const uint16_t wIndex, const uint16_t wLength, const void **const address) {
    static uint8_t copy[512];
    uint16_t       size = __real_get_usb_descriptor(wValue, wIndex, wLength, address);

    if ((wValue >> 8) != DTYPE_Configuration || size == NO_DESCRIPTOR || size > sizeof(copy)) return zd_xpad_descriptor(wValue, size, address, copy, sizeof(copy), 0);
    memcpy(copy, *address, size);
    for (uint16_t i = 0; i + 1 < size && copy[i] != 0; i += copy[i]) {
        if (copy[i + 1] == DTYPE_Endpoint && i + 6 < size && (copy[i + 3] & 0x03) == 0x03) {
            uint8_t addr = copy[i + 2];
            bool    kbd  = addr == (0x80 | KEYBOARD_IN_EPNUM) || addr == (0x80 | SHARED_IN_EPNUM);
            bool    raw  = addr == (0x80 | RAW_IN_EPNUM) || addr == RAW_OUT_EPNUM;
            copy[i + 6]  = usb_interval(raw ? 8 : kbd ? tune.usb_rate : 1);
        }
    }
    *address = copy;
    return zd_xpad_descriptor(wValue, size, address, copy, sizeof(copy), usb_interval(1));
}
