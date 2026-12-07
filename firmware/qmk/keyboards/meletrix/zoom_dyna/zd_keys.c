// SPDX-License-Identifier: GPL-3.0-or-later
// Stock-style key behaviours (docs/keybindings.md). Built only, not tested on hardware.
//
//  - Bottom light (underglow, LEDs 92..99): Fn + Left Shift + the main light keys control it separately.
//    Mode 0 FOLLOW leaves the LEDs to the main effect / per-key colours (as before). Modes 1..3 are drawn here.
//  - Fn+Q / Fn+W held 5 s: Windows / Mac layout (Alt and GUI swapped, saved by QMK's keymap config).
//  - Fn+Left Shift+R held 5 s: factory reset (clears the whole settings EEPROM, then restarts).
//  - Space+Z / Space+X held while the USB cable is plugged in: deep sleep after 10 / 60 min. The Z key (10 min, green)
//    or X key (60 min, blue) blinks twice to confirm.
//  - NKRO: on by default (keyboard.json host.default.nkro); Fn+N (NK_TOGG) or Shift+Shift+N toggles it; the N key flashes
//    green (on) or red (off) for 0.5 s when the setting changes.
//
// EEPROM: 16 bytes at ZD_SETTINGS_EEPROM_ADDR (config.h): 'U','G', version, checksum, then
//   on, value, speed, hue, saturation, mode, sleep minutes, 5 reserved.
#include "zd_keys.h"
#include "eeprom.h"
#include "zoom_dyna.h"

#ifndef ZD_SETTINGS_EEPROM_ADDR
#    error "ZD_SETTINGS_EEPROM_ADDR missing (config.h)"
#endif

#define UG_FIRST 92
#define UG_LAST 99
#define UG_MODES 4 // 0 follow, 1 solid, 2 breathing, 3 rainbow
#define ST_VERSION 1
#define ST_BYTES 16
#define ST_PAYLOAD 12 // bytes 4..15 are covered by the checksum
#define LAYOUT_HOLD_MS 5000
#define RESET_HOLD_MS 5000
#define NKRO_FLASH_MS 500
#define SLEEP_FLASH_MS 2000
#define SAVE_IDLE_MS 2000

typedef struct {
    uint8_t on, val, speed, hue, sat, mode, sleep_min;
} zd_ug_t;

static zd_ug_t ug = {1, 128, 128, 0, 255, 0, 10};
static bool    loaded, dirty;

static uint8_t checksum(const uint8_t *d) {
    uint8_t x = 0xA5;
    for (uint8_t i = 0; i < ST_PAYLOAD; i++) x ^= (uint8_t)(d[4 + i] + i);
    return x;
}

static void load(void) {
    if (loaded) return;
    loaded = true;
    uint8_t b[ST_BYTES];
    eeprom_read_block(b, (void *)(uintptr_t)ZD_SETTINGS_EEPROM_ADDR, ST_BYTES);
    if (b[0] == 'U' && b[1] == 'G' && b[2] == ST_VERSION && b[3] == checksum(b) && b[9] < UG_MODES && (b[10] == 10 || b[10] == 60)) {
        ug = (zd_ug_t){b[4], b[5], b[6], b[7], b[8], b[9], b[10]};
    }
}

static void save(void) {
    uint8_t b[ST_BYTES] = {'U', 'G', ST_VERSION, 0, ug.on, ug.val, ug.speed, ug.hue, ug.sat, ug.mode, ug.sleep_min};
    b[3]                = checksum(b);
    eeprom_update_block(b, (void *)(uintptr_t)ZD_SETTINGS_EEPROM_ADDR, ST_BYTES); // changed bytes only
    dirty = false;
}

static bool left_shift(void) {
    return matrix_is_on(4, 0) || matrix_is_on(4, 1);
}

// Stock "Fn+Shift": either Shift key (with Fn the right Shift also selects layer 2, which falls through to layer 1).
static bool any_shift(void) {
    return left_shift() || matrix_is_on(4, 12) || matrix_is_on(4, 13);
}

bool zd_is_mac(void) {
    return keymap_config.swap_lalt_lgui;
}

static uint32_t sleep_flash;     // start of the Space+Z / Space+X confirmation flash, 0 = none
static uint8_t  sleep_flash_min; // 10 or 60

uint32_t zd_sleep_ms(uint32_t base_ms) {
    load();
    return ug.sleep_min == 60 ? base_ms * 6 : base_ms;
}

void zd_keys_usb_plugged(void) {
    load();
    bool space = matrix_is_on(5, 3) || matrix_is_on(5, 6) || matrix_is_on(5, 7);
    if (!space) return;
    uint8_t want = matrix_is_on(4, 2) ? 10 : matrix_is_on(4, 3) ? 60 : 0; // Z = 10 min, X = 60 min
    if (want && want != ug.sleep_min) {
        ug.sleep_min = want;
        dirty        = true;
    }
    if (want) { // confirmation, also when the value was already set: the Z (10 min) or X (60 min) key lights up
        sleep_flash     = timer_read32() | 1;
        sleep_flash_min = want;
    }
}

// ---------------------------------------------------------------- bottom light

static bool ug_key(uint16_t kc) {
    load();
    bool visual = false; // a colour/brightness/speed key: leave FOLLOW so the change is visible
    switch (kc) {
        case RM_TOGG:
            ug.on = !ug.on;
            break;
        case RM_NEXT:
            ug.mode = (ug.mode + 1) % UG_MODES;
            break;
        case RM_VALU:
            ug.val  = ug.val > 223 ? 255 : ug.val + 32;
            visual = true;
            break;
        case RM_VALD:
            ug.val  = ug.val < 48 ? 16 : ug.val - 32;
            visual = true;
            break;
        case RM_SPDU:
            ug.speed = ug.speed > 239 ? 255 : ug.speed + 16;
            visual  = true;
            break;
        case RM_SPDD:
            ug.speed = ug.speed < 16 ? 0 : ug.speed - 16;
            visual  = true;
            break;
        case RM_HUEU:
            ug.hue += 8;
            visual = true;
            break;
        case RM_HUED:
            ug.hue -= 8;
            visual = true;
            break;
        case RM_SATU:
            ug.sat  = ug.sat > 239 ? 255 : ug.sat + 16;
            visual = true;
            break;
        case RM_SATD:
            ug.sat  = ug.sat < 16 ? 0 : ug.sat - 16;
            visual = true;
            break;
        default:
            return false;
    }
    if (visual && ug.on && ug.mode == 0) ug.mode = 1;
    dirty = true;
    return true;
}

static rgb_t ug_color(uint8_t i) {
    static uint32_t last, phase;
    uint32_t        now = timer_read32();
    if (now != last) { // advance once per frame, not once per LED chunk
        phase += (now - last) * (ug.speed + 16u);
        last = now;
    }
    uint8_t v = (uint16_t)ug.val * RGB_MATRIX_MAXIMUM_BRIGHTNESS / 255;
    hsv_t   c = {ug.hue, ug.sat, v};
    if (ug.mode == 2) { // breathing: triangle wave, period 6 s (slow) .. 1 s (fast)
        uint32_t period = 6000 - (uint32_t)ug.speed * 19;
        uint16_t p      = (now % period) * 512 / period;
        uint8_t  tri    = p < 256 ? p : 511 - p;
        c.v             = (uint16_t)v * tri / 255;
    } else if (ug.mode == 3) { // rainbow: spread over the 8 LEDs, drifting with the speed
        c.h = (uint8_t)((phase >> 12) + i * 32);
    }
    return hsv_to_rgb_nocie(c); // same curve as the main lights (zoom_dyna.c), max brightness is a hard limit
}

// ---------------------------------------------------------------- long presses

static uint16_t layout_key;
static uint32_t layout_t;
static bool     layout_done;
static bool     reset_held;
static uint32_t nkro_flash; // start time of the N key feedback, 0 = none
static uint32_t reset_t;

static void set_layout(bool mac) {
    keymap_config.swap_lalt_lgui = mac;
    keymap_config.swap_ralt_rgui = mac;
    eeconfig_update_keymap(&keymap_config);
    clear_keyboard(); // modifiers held now would change meaning
}

bool zd_keys_process_record(uint16_t keycode, keyrecord_t *record) {
    bool pressed = record->event.pressed;
    switch (keycode) {
        case ZD_WIN:
        case ZD_MAC:
            if (pressed) {
                layout_key  = keycode;
                layout_t    = timer_read32();
                layout_done = false;
            } else if (layout_key == keycode) {
                bool tap = !layout_done; // released before 5 s: the key keeps its plain Q / W meaning
                layout_key = 0;
                if (tap) tap_code(keycode == ZD_WIN ? KC_Q : KC_W);
            }
            return false;
        case ZD_FRESET:
            if (pressed && left_shift()) {
                reset_held = true;
                reset_t    = timer_read32();
            } else if (!pressed) {
                reset_held = false;
            } else {
                tap_code(KC_R); // Fn+R without Left Shift: plain R, as before
            }
            return false;
        default:
            break;
    }
    // Bottom light: Fn + Shift (either) + a main-light key. Without Left Shift the main light keys work as before.
    if (pressed && IS_LAYER_ON(1) && any_shift() && ug_key(keycode)) return false;
    return true;
}

void zd_keys_task(void) {
    // Feedback when NKRO is toggled by Fn+N or by the Shift+Shift+N command (USB boot protocol always uses 6 keys).
    static bool nkro_seen, nkro_last;
    if (!nkro_seen) {
        nkro_seen = true;
        nkro_last = keymap_config.nkro;
    } else if (keymap_config.nkro != nkro_last) {
        nkro_last  = keymap_config.nkro;
        nkro_flash = timer_read32() | 1;
    }
    if (nkro_flash && timer_elapsed32(nkro_flash) >= NKRO_FLASH_MS) nkro_flash = 0;
    if (sleep_flash && timer_elapsed32(sleep_flash) >= SLEEP_FLASH_MS) sleep_flash = 0;
    if (layout_key && !layout_done && timer_elapsed32(layout_t) >= LAYOUT_HOLD_MS) {
        layout_done = true;
        set_layout(layout_key == ZD_MAC);
    }
    if (reset_held) {
        if (!left_shift()) {
            reset_held = false;
        } else if (timer_elapsed32(reset_t) >= RESET_HOLD_MS) {
            reset_held = false;
            eeconfig_disable(); // same as QK_CLEAR_EEPROM: the next start erases and re-creates all settings
            soft_reset_keyboard();
        }
    }
    load();
    if (dirty && last_input_activity_elapsed() > SAVE_IDLE_MS) save(); // flash write only after typing paused
}

void zd_keys_indicators(uint8_t led_min, uint8_t led_max) {
    load();
    if (!(ug.on && ug.mode == 0)) {
        for (uint8_t i = UG_FIRST; i <= UG_LAST; i++) {
            if (i < led_min || i >= led_max) continue;
            rgb_t c = {0, 0, 0};
            if (ug.on) c = ug_color(i - UG_FIRST);
            rgb_matrix_set_color(i, c.r, c.g, c.b);
        }
    }
    if (nkro_flash) {
        uint8_t led = g_led_config.matrix_co[4][7];
        if (led != NO_LED && led >= led_min && led < led_max) {
            if (keymap_config.nkro) rgb_matrix_set_color(led, 0, RGB_MATRIX_MAXIMUM_BRIGHTNESS, 0);
            else rgb_matrix_set_color(led, RGB_MATRIX_MAXIMUM_BRIGHTNESS, 0, 0);
        }
    }
    if (sleep_flash) { // Space+Z = 10 min (green), Space+X = 60 min (blue); blinks twice
        uint8_t led = g_led_config.matrix_co[4][sleep_flash_min == 60 ? 3 : 2];
        if (led != NO_LED && led >= led_min && led < led_max && (timer_elapsed32(sleep_flash) / 250) % 2 == 0) {
            if (sleep_flash_min == 60) rgb_matrix_set_color(led, 0, 0, RGB_MATRIX_MAXIMUM_BRIGHTNESS);
            else rgb_matrix_set_color(led, 0, RGB_MATRIX_MAXIMUM_BRIGHTNESS, 0);
        }
    }
    if (reset_held) { // warning while the factory reset combo is held: R key flashes red
        uint8_t led = g_led_config.matrix_co[2][4];
        if (led != NO_LED && led >= led_min && led < led_max) {
            uint8_t v = (timer_read32() / 100) % 2 ? RGB_MATRIX_MAXIMUM_BRIGHTNESS : 0;
            rgb_matrix_set_color(led, v, 0, 0);
        }
    }
}
