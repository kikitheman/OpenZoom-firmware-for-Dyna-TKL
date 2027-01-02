// SPDX-License-Identifier: GPL-3.0-or-later
// Switch health, Mod-Tap memory, macros after the fact and cat mode, all together: random keys, random app packets, restarts and
// power cuts, and what has to survive a restart. The flash area is mapped where the chip has it.
//   cd tests/fuzz && gcc -g -fsanitize=address,undefined -fno-sanitize-recover -Ismartinc -I../autocorrect/inc -I$K -o /tmp/f fuzz_smart.c && /tmp/f
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include "quantum.h"
#include <hal.h>
#define ZD_SMART_EEPROM_ADDR 3440
#define ZD_SMART_EEPROM_BYTES 64
#include "zd_smart.c"
#define key hl_key // zd_taphold.c has an array of that name too
#include "zd_health.c"
#undef key
#include "zd_taphold.c"
#include "zd_retro.c"
#undef IMAGE_MAX
#include "zd_cat.c"

static uint32_t rnd(uint32_t n) { return (uint32_t)rand() % n; }
static uint32_t     now_ms = 1000, last_input;
static uint8_t     *chip, mods, macros[2048];
static matrix_row_t down[MATRIX_ROWS];
static bool         lights = true;
unsigned char       ee[4096];
uint8_t             zd_blocks_bad;
BaseFlash           EFLD1;
led_config_t        g_led_config;

uint32_t timer_read32(void) { return now_ms; }
uint32_t timer_elapsed32(uint32_t t) { return now_ms - t; }
uint32_t last_input_activity_elapsed(void) { return now_ms - last_input; }
uint8_t  get_mods(void) { return mods; }
matrix_row_t matrix_get_row(uint8_t r) { return down[r]; }
void     clear_keyboard(void) { mods = 0; }
bool     is_flow_tap_key(uint16_t k) { return (k & 0xFF) < 0x30; }
bool     rgb_matrix_is_enabled(void) { return lights; }
void     rgb_matrix_enable_noeeprom(void) { lights = true; }
void     rgb_matrix_disable_noeeprom(void) { lights = false; }
void     rgb_matrix_set_color(int i, uint8_t r, uint8_t g, uint8_t b) { (void)i, (void)r, (void)g, (void)b; }
bool     zd_game_on(void) { return false; }
void     zd_game_flash_at(uint8_t r, uint8_t c, bool ok) { (void)r, (void)c, (void)ok; }
uint32_t zd_cyc(void) { return 0; }
void     zd_stall_since(uint8_t what, uint32_t t0) { (void)what, (void)t0; }
uint16_t dynamic_keymap_get_keycode(uint8_t l, uint8_t r, uint8_t c) { (void)l; return 4 + (r * 16 + c) % 60; }
uint16_t dynamic_keymap_macro_get_buffer_size(void) { return sizeof macros; }
void     dynamic_keymap_macro_get_buffer(uint16_t at, uint16_t n, uint8_t *d) { assert(at + n <= sizeof macros); memcpy(d, macros + at, n); }
void     dynamic_keymap_macro_set_buffer(uint16_t at, uint16_t n, uint8_t *d) { assert(at + n <= sizeof macros); memcpy(macros + at, d, n); }
void     send_string_with_delay_impl(char (*get)(void *), void *arg, uint8_t ms) {
    (void)ms;
    for (int i = 0; i < 5000; i++)
        if (!get(arg)) return;
    assert(!"a macro without an end");
}
flash_error_t flashStartEraseSector(BaseFlash *f, uint32_t s) {
    (void)f;
    assert(s >= HL_FIRST && s < HL_FIRST + ZH_PLACES * ZH_PLACE / ZH_SECTOR);
    memset(chip + s * 2048, 0xFF, 2048);
    return 0;
}
flash_error_t flashProgram(BaseFlash *f, uint32_t at, uint32_t n, const uint8_t *d) {
    (void)f;
    assert(at >= HL_OFFSET && at + n <= HL_OFFSET + ZH_PLACES * ZH_PLACE);
    for (uint32_t i = 0; i < n; i++) assert(chip[at + i] == 0xFF); // a place is written once
    memcpy(chip + at, d, n);
    return 0;
}

bool zd_shifts_held(void) { return rnd(2); }

static void quiet(void) { // nobody types for a moment: everything pending is written
    now_ms += 1000;
    for (int i = 0; i < 64; i++) zd_health_task(), now_ms += 1;
}
static void restart(void) { // RAM is gone, flash and EEPROM stay
    memset(hl_key, 0, sizeof hl_key), memset(key, 0, sizeof key), memset(shown, 0, sizeof shown), memset(now_, 0, sizeof now_), memset(&log_, 0, sizeof log_), memset(down, 0, sizeof down);
    memset(&last, 0, sizeof last), last.key = 0xFF;
    at = ZH_PLACE, soon = erase = broken = false, edges = saved_at = 0, waiting = go_on = tab_down = esc_down = locked = false;
    zd_smart = (zd_smart_t){ZD_HEALTH_COUNT | ZD_HEALTH_FILTER, 0, 15, 0, 1};
    zd_smart_load();
    zd_health_load();
}
static void press(uint16_t code, uint8_t col, bool pressed, uint8_t taps) {
    keyrecord_t r = {.event = {.key = {col % MATRIX_COLS, col / MATRIX_COLS % MATRIX_ROWS}, .time = (uint16_t)now_ms, .type = KEY_EVENT, .pressed = pressed}, .tap = {taps}};
    last_input    = now_ms;
    if (pressed) down[r.event.key.row] |= 1u << r.event.key.col;
    else down[r.event.key.row] &= ~(1u << r.event.key.col);
    zd_cat_event(&r);
    zd_taphold_event(code, &r);
    zd_taphold_decided(code, &r);
    zd_retro_typed(code, &r);
    zd_retro_process(code, &r);
    get_tapping_term(code, &r), get_permissive_hold(code, &r), get_flow_tap_term(code, &r, code);
    zd_health_edge(r.event.key.row, r.event.key.col, pressed, true, 0);
}
static void mod_tap(uint16_t code, uint32_t ms) {
    press(code, 20, true, 1);
    now_ms += ms;
    press(code, 20, false, 1);
    now_ms += 50;
}
static bool learned(uint16_t code) {
    for (uint8_t i = 0; i < ZT_KEYS; i++)
        if (key[i].code == code && key[i].taps) return true;
    return false;
}

static void persistence(void) {
    for (int count = 0; count < 2; count++) { // switch health counting off, then on
        memset(chip, 0xFF, 256 * 1024), memset(ee, 0, sizeof ee);
        restart();
        zd_smart.health = count ? ZD_HEALTH_COUNT : 0;
        zd_smart_save();
        for (int i = 0; i < 200; i++) mod_tap(0x2204, 90);
        now_ms += HL_EVERY_MS;
        quiet();
        restart();
        assert(learned(0x2204)); // what Mod-Tap learned survives a restart
        zd_taphold_forget();
        quiet();
        restart();
        assert(!learned(0x2204)); // and stays forgotten once it was forgotten
    }
}

int main(void) {
    chip = mmap((void *)0x08000000, 256 * 1024, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0);
    assert(chip == (void *)0x08000000);
    for (int i = 0; i < 128; i++) g_led_config.point[i].x = (i % 16) * 13, g_led_config.point[i].y = (i / 16) * 13;
    for (int r = 0; r < MATRIX_ROWS; r++)
        for (int c = 0; c < MATRIX_COLS; c++) g_led_config.matrix_co[r][c] = r * 16 + c < 98 ? r * 16 + c : NO_LED;
    persistence();

    srand(1);
    memset(chip, 0xFF, 256 * 1024), memset(ee, 0, sizeof ee);
    restart();
    long restarts = 0;
    for (int i = 0; i < 600000; i++) {
        uint8_t in[28], out[32] = {0};
        for (int k = 0; k < 28; k++) in[k] = rnd(3) ? rnd(4) : rnd(256);
        switch (rnd(10)) {
            case 0:
                if (rnd(20) == 0) zd_smart_set((uint8_t)rnd(7), in);
                else zd_smart_get((uint8_t)rnd(6), out + 4), assert(out[28] == 0 && out[31] == 0);
                break;
            case 1:
                if (rnd(8) == 0) { // a macro typed after the fact, saved over a place that may hold anything
                    zd_smart.retro_slot = rnd(16), zd_smart.retro_s = 1 + rnd(3);
                    zd_retro_key();
                }
                if (rnd(50) == 0)
                    for (unsigned k = 0; k < sizeof macros; k++) macros[k] = rnd(3) ? rnd(8) : rnd(256);
                if (rnd(200) == 0) memset(macros, 0, sizeof macros);
                break;
            case 2:
                if (rnd(5) == 0) press((uint16_t)(QK_MACRO + rnd(16)), rnd(96), true, 0);
                break;
            case 3:
                zd_retro_task(), zd_cat_task(), zd_cat_indicators(0, 98), zd_retro_indicators(0, 98);
                break;
            case 4:
                mods = rnd(6) ? 0 : rnd(256);
                break;
            case 5:
                if (rnd(2000) == 0) restart(), restarts++; // also in the middle of a write
                break;
            case 6:
                now_ms += rnd(10) ? rnd(300) : rnd(4000000);
                zd_health_task();
                break;
            default: {
                uint16_t code = rnd(3) == 0 ? 0x2200 + rnd(30) : rnd(8) == 0 ? KC_BSPC : rnd(8) == 0 ? 0xE0 + rnd(8) : rnd(8) == 0 ? KC_TAB : rnd(64);
                press(code, (uint8_t)rnd(96), rnd(2), (uint8_t)rnd(2));
                now_ms += rnd(120);
                for (int k = 0; k < 2; k++) zd_health_task();
            }
        }
    }
    printf("ok: kept over restarts; 600000 random steps with %ld restarts, no memory error\n", restarts);
    return 0;
}
