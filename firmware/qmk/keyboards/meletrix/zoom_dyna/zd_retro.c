// SPDX-License-Identifier: GPL-3.0-or-later
// Macros after the fact and macros with blanks, see zd_retro.h and zd_retro_core.h.
#include "quantum.h"
#include "dynamic_keymap.h"
#include "send_string.h"
#include "zd_game.h"
#include "zd_retro.h"
#include "zd_retro_core.h"
#include "zd_smart.h"

#define IMAGE_MAX 4096
#define WAIT_MS 60000 // a blank nobody fills
#ifndef DYNAMIC_KEYMAP_MACRO_DELAY
#    define DYNAMIC_KEYMAP_MACRO_DELAY TAP_CODE_DELAY // as in quantum/dynamic_keymap.c
#endif

// ---------------------------------------------------------------- the last keys

static zr_log_t log_;
static uint32_t last_at;

void zd_retro_forget(void) {
    zr_forget(&log_);
}

void zd_retro_typed(uint16_t keycode, keyrecord_t *record) {
    if (!zd_smart.retro_s || record->event.type != KEY_EVENT) return;
    bool    pressed = record->event.pressed;
    uint8_t key = 0, with = 0;
    if (IS_QK_MOD_TAP(keycode)) {
        if (record->tap.count) key = QK_MOD_TAP_GET_TAP_KEYCODE(keycode); // held: the modifier shows in the strokes after it
    } else if (IS_QK_LAYER_TAP(keycode)) {
        if (record->tap.count) key = QK_LAYER_TAP_GET_TAP_KEYCODE(keycode);
    } else if (IS_QK_MODS(keycode)) {
        uint8_t m = QK_MODS_GET_MODS(keycode);
        with      = m & 0x10 ? m << 4 : m;
        key       = QK_MODS_GET_BASIC_KEYCODE(keycode);
    } else if (keycode <= 0xFF) {
        key = keycode;
    }
    if (key < 4 || (key > 0xA4 && key < 0xE0) || key > 0xE7) return; // keyboard keys only, no media keys
    uint8_t mods = get_mods() | with;
    if (key >= 0xE0) mods &= ~(1 << (key - 0xE0));
    zr_event(&log_, key, pressed, mods);
    last_at = timer_read32();
}

// false = nothing to save, no room, or the place holds a macro made by hand
static bool save(void) {
    static uint8_t image[IMAGE_MAX], macro[ZR_MACRO_MAX];
    uint16_t       size = dynamic_keymap_macro_get_buffer_size(), len = zr_macro(&log_, macro);
    if (!len || size > sizeof image) return false;
    dynamic_keymap_macro_get_buffer(0, size, image);
    uint16_t at = 0, old = 0;
    for (uint8_t s = zd_smart.retro_slot; s; s--) {
        while (at < size && image[at]) at++;
        if (++at >= size) return false;
    }
    while (at + old < size && image[at + old]) old++;
    bool ok = !old || zr_sum(image + at, old) == zd_smart_retro_sum;
    if (ok) ok = zr_replace(image, size, zd_smart.retro_slot, macro, len);
    if (ok) {
        dynamic_keymap_macro_set_buffer(0, size, image); // changed bytes only
        zd_smart_retro_sum = zr_sum(macro, len);
        zd_smart_save();
    }
    memset(image, 0, sizeof image);
    memset(macro, 0, sizeof macro);
    return ok;
}

void zd_retro_key(void) {
    bool ok = save();
    zd_retro_forget();
    zd_game_flash_at(4, 8, ok); // M
}

// ---------------------------------------------------------------- blanks

typedef struct {
    uint16_t next; // place in the macro memory
    bool     code; // the byte before was the start of a code: this one says which
    bool     blank;
} reader_t;

static bool     waiting, tab_down, esc_down, go_on;
static uint16_t resume;
static uint32_t wait_at;

static uint8_t byte_at(uint16_t at) {
    uint8_t b = 0;
    if (at < dynamic_keymap_macro_get_buffer_size()) dynamic_keymap_macro_get_buffer(at, 1, &b);
    return b;
}

static char next_byte(void *arg) {
    reader_t *r = arg;
    uint8_t   b = byte_at(r->next);
    if (b == 1 && !r->code && byte_at(r->next + 1) == 5) {
        r->next += 2;
        r->blank = true;
        return 0;
    }
    r->code = b == 1 && !r->code;
    r->next++;
    return b;
}

static void play(uint16_t from) {
    reader_t r = {.next = from};
    send_string_with_delay_impl(next_byte, &r, DYNAMIC_KEYMAP_MACRO_DELAY);
    waiting = r.blank;
    resume  = r.next;
    wait_at = timer_read32();
}

bool zd_retro_waiting(void) {
    return waiting;
}

void zd_retro_task(void) {
    if (log_.n + log_.alone && timer_elapsed32(last_at) >= zd_smart.retro_s * 1000UL) zd_retro_forget();
    if (waiting && timer_elapsed32(wait_at) >= WAIT_MS) waiting = false;
    if (go_on) {
        go_on = false;
        play(resume);
    }
}

bool zd_retro_process(uint16_t keycode, keyrecord_t *record) {
    bool pressed = record->event.pressed;
    if (!pressed) {
        if (keycode == KC_TAB && tab_down) return tab_down = false;
        if (keycode == KC_ESC && esc_down) return esc_down = false;
        return true;
    }
    if (keycode >= QK_MACRO && keycode < QK_MACRO + DYNAMIC_KEYMAP_MACRO_COUNT) {
        uint16_t size = dynamic_keymap_macro_get_buffer_size(), at = 0;
        waiting = false;
        if (byte_at(size - 1)) return false; // half written, as QMK does
        for (uint8_t s = keycode - QK_MACRO; s; s--) {
            while (at < size && byte_at(at)) at++;
            at++;
        }
        if (at < size) play(at);
        return false;
    }
    if (!waiting) return true;
    wait_at = timer_read32();
    if (keycode == KC_TAB && !get_mods()) {
        waiting = false;
        go_on   = true;
        return !(tab_down = true);
    }
    if (keycode == KC_ESC) {
        waiting = false;
        return !(esc_down = true);
    }
    return true;
}

void zd_retro_indicators(uint8_t led_min, uint8_t led_max) {
    if (!waiting) return;
    uint8_t led = g_led_config.matrix_co[2][0]; // Tab
    if (led == NO_LED || led < led_min || led >= led_max) return;
    uint8_t v = (timer_read32() / 300) % 2 ? RGB_MATRIX_MAXIMUM_BRIGHTNESS : 0;
    rgb_matrix_set_color(led, v, v, v);
}
