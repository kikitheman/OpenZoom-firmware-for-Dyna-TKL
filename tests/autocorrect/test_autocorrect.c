// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of the keyboard side of auto-correct: zd_autocorrect.c itself with a pretended PC, clock, radio and flash (inc/).
// Run by pc-app/tests/test_autocorrect.py, which makes the lists: test LISTS.bin OWN.bin ("teh" -> "the", "adn" -> "and"; own "brb" ->
// "be right back"). By hand: gcc -Wall -Iinc -I$K -o t test_autocorrect.c, K=../../firmware/qmk/keyboards/meletrix/zoom_dyna
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include "quantum.h"
static uint8_t flash[256 * 1024];
#define AC_FLASH(sector) ((const uint8_t *)flash + (sector) * 2048u)
#define ZD_SMART_EEPROM_ADDR 3440
#define ZD_SMART_EEPROM_BYTES 64
#include "zd_autocorrect.c"

uint32_t      now_ms = 1000;
unsigned char ee[4096];
BaseFlash     EFLD1;
static uint32_t last_key;
static bool     air, busy, game, caps;
static uint8_t  channel = 1;
static uint8_t  mods, weak, sent_mods;
static bool     down[256];
static char     screen[400];
static int      at, reports, lamp = -1, flash_ops;

uint32_t last_matrix_activity_elapsed(void) { return now_ms - last_key; }
uint8_t  get_mods(void) { return mods; }
uint8_t  get_oneshot_mods(void) { return 0; }
void     set_mods(uint8_t m) { mods = m; }
void     clear_mods(void) { mods = 0; }
void     set_weak_mods(uint8_t m) { weak = m; }
void     clear_weak_mods(void) { weak = 0; }
void     send_keyboard_report(void) { sent_mods = mods | weak; }
bool     is_caps_word_on(void) { return false; }
led_t    host_keyboard_led_state(void) { return (led_t){caps}; }
bool     zw_output_is_wireless(void) { return air; }
uint8_t  zw_radio_channel(void) { return channel; }
bool     radio_tx_idle(void) { return !busy; }
bool     zd_appmap_replaces(const keyrecord_t *r) { (void)r; return false; }
bool     zd_extras_overrides(uint8_t k, uint8_t m) { (void)k; (void)m; return false; }
bool     zd_game_on(void) { return game; }
bool     zd_steer_on(void) { return false; }
bool     zd_socd_active(void) { return false; }
uint32_t zd_cyc(void) { return 0; }
void     zd_stall_since(uint8_t id, uint32_t t0) { (void)id; (void)t0; }
void     zd_game_flash(uint8_t col, bool on) { assert(col == 1); lamp = on; }
flash_error_t flashStartEraseSector(BaseFlash *f, uint32_t s) { (void)f; assert(s >= 72 && s < 104); memset(flash + s * 2048, 0xFF, 2048); flash_ops++; return 0; }
flash_error_t flashProgram(BaseFlash *f, uint32_t a, uint32_t n, const uint8_t *d) { (void)f; assert(a >= 72 * 2048 && a + n <= 104 * 2048); memcpy(flash + a, d, n); flash_ops++; return 0; }

void register_code(uint8_t k) {
    static uint32_t last;
    assert(!typing || !air || now_ms - last >= 8 || !last); // over the air never faster
    last = now_ms;
    if (k >= 0xE0) {
        mods |= MOD_BIT(k);
        send_keyboard_report();
        return;
    }
    down[k] = true;
    send_keyboard_report();
    reports++;
    bool big = (sent_mods & MOD_MASK_SHIFT) != 0;
    if (sent_mods & ~MOD_MASK_SHIFT) return;
    if (k == KC_BSPC) at -= at > 0;
    else if (k >= 4 && k < 30) screen[at++] = (big ? 'A' : 'a') + k - 4;
    else if (k == KC_SPC) screen[at++] = ' ';
    else if (k == KC_ENT) screen[at++] = '\n';
    else if (k == 30) screen[at++] = big ? '!' : '1';
    else if (k == 0x37) screen[at++] = '.';
    screen[at] = 0;
}
void unregister_code(uint8_t k) {
    if (k >= 0xE0) mods &= ~MOD_BIT(k);
    down[k] = false;
    send_keyboard_report();
}
// As QMK does after the keyboard's own code let the key pass.
void process_record(keyrecord_t *r) {
    if (!zd_autocorrect_process(r->keycode, r)) return;
    if (r->keycode > 0xFF) return;
    (r->event.pressed ? register_code : unregister_code)(r->keycode);
}

static void pass(uint32_t ms) {
    while (ms--) {
        now_ms++;
        zd_autocorrect_task();
    }
}
static void key(uint16_t k, bool pressed) {
    last_key = now_ms;
    weak     = 0; // action_exec() does this at every press
    process_record(&(keyrecord_t){.event = {.pressed = pressed}, .keycode = k});
}
static void tap(uint16_t k) {
    key(k, true);
    pass(8);
    key(k, false);
    pass(8);
}
static void type(const char *s) { // a key every 16 ms, faster than anybody types
    for (; *s; s++) {
        char c = *s;
        bool big = (c >= 'A' && c <= 'Z') || c == '!';
        if (big) key(KC_LSFT, true);
        tap(c == ' ' ? KC_SPC : c == '\n' ? KC_ENT : c == '!' || c == '1' ? 30 : c == '.' ? 0x37 : (c | 32) - 'a' + 4);
        if (big) key(KC_LSFT, false);
    }
}
#define expect(s) expect_(s, __LINE__)
static void expect_(const char *s, int from) {
    pass(3000);
    if (strcmp(screen, s)) printf("line %d: screen '%s', expected '%s'\n", from, screen, s);
    assert(!strcmp(screen, s) && !mods && !weak && !w_n && !typing);
    for (int i = 0; i < 256; i++) assert(!down[i]);
    screen[at = 0] = 0;
    tap(KC_ENT); // the next line starts afresh
    pass(100);
    screen[at = 0] = 0;
}
static bool set(uint8_t sub, const uint8_t *d, int n) {
    uint8_t in[28] = {0};
    memcpy(in, d, n);
    return zd_autocorrect_set(sub, in);
}
static bool upload(uint8_t area, const uint8_t *b, uint32_t n) {
    assert(set(1, &area, 1));
    for (uint32_t s = 0; s * 2048 < n; s++) {
        uint8_t sector[2048 + 26];
        memset(sector, 0xFF, sizeof sector);
        memcpy(sector, b + s * 2048, n - s * 2048 < 2048 ? n - s * 2048 : 2048);
        for (int c = 0; c < 79; c++) {
            uint8_t d[28] = {s, c};
            memcpy(d + 2, sector + c * 26, 26);
            assert(set(2, d, 28));
        }
        uint32_t crc = zc_crc(0, sector, 2048);
        uint8_t  d[6] = {area, s, crc, crc >> 8, crc >> 16, crc >> 24}, bad[6];
        memcpy(bad, d, 6);
        bad[2] ^= 1;
        assert(!set(3, bad, 6) && set(3, d, 6) && !set(3, d, 6)); // busy now
        pass(1000);
        uint8_t out[28];
        zd_autocorrect_get(0, out);
        assert(out[3] == 0);
    }
    return set(4, &area, 1);
}
static uint32_t load(const char *path, uint8_t *b) {
    FILE *f = fopen(path, "rb");
    assert(f);
    uint32_t n = fread(b, 1, 60000, f);
    fclose(f);
    return n;
}
static uint8_t status(int i) {
    uint8_t out[28];
    assert(zd_autocorrect_get(0, out) && !zd_autocorrect_get(1, out));
    return out[i];
}

int main(int argc, char **argv) {
    setvbuf(stdout, NULL, _IONBF, 0);
    assert(argc == 3);
    static uint8_t lb[60000], ob[60000];
    uint32_t       ln = load(argv[1], lb), on = load(argv[2], ob);

    memset(flash, 0xFF, sizeof flash);
    zd_autocorrect_load();
    zd_autocorrect_key();
    assert(lamp == 1);
    type("teh ");
    expect("teh "); // no list yet
    zd_autocorrect_key();
    assert(lamp == 0 && status(1) == 0);

    assert(upload(0, lb, ln) && upload(1, ob, on) && status(4) == 2 && status(10) == 1);
    type("teh ");
    expect("teh "); // off
    zd_autocorrect_key();

    type("teh adn Teh TEH the ");
    expect("the and The THE the ");
    type("teh!teh.teh brb ");  // no space after . and !: left alone
    expect("the!teh.teh be right back ");
    type("teh adn teh adn teh adn brb teh adn teh adn teh adn "); // goes on typing during every correction
    expect("the and the and the and be right back the and the and the and ");
    assert(status(18) == 19);

    air = true;
    tap(KC_ENT);
    type("teh adn brb teh adn teh ");
    expect("\nthe and be right back the and the "); // the Enter after the change of host
    air = false;
    tap(KC_ENT);
    screen[at = 0] = 0;

    // undo with Backspace, once, and only right after
    type("teh ");
    pass(50);
    tap(KC_BSPC);
    pass(50);
    type("x ");
    expect("teh x ");
    type("teh ");
    pass(6000);
    tap(KC_BSPC);
    expect("the");
    type("teh a");
    tap(KC_BSPC);
    tap(KC_BSPC);
    expect("the");

    // Shift still down when the word ends with !, and released while the correction is typed
    type("te");
    key(11, true);
    key(KC_LSFT, true);
    key(30, true); // "!" with h still down
    key(11, false);
    pass(1);
    key(KC_LSFT, false);
    key(30, false);
    tap(KC_A);
    expect("the!a");

    // pauses and things that are not typing
    type("te");
    pass(4000);
    type("h ");
    expect("teh ");
    type("te");
    key(KC_LCTL, true);
    key(KC_LCTL, false);
    type("h ");
    expect("teh ");
    type("te");
    tap(KC_LEFT);
    type("h teh ");
    expect("teh the ");
    type("te1h ");
    expect("te1h ");
    game = true;
    type("teh ");
    assert(status(2) == 4);
    expect("teh ");
    game = false;
    set(6, (uint8_t[]){1}, 1);
    type("teh ");
    expect("teh ");
    assert(status(2) == 1);
    pass(60000); // the app is gone: the pause ends by itself
    assert(status(2) == 0);
    type("teh ");
    expect("the ");

    // Enter only with its switch
    type("teh\n");
    expect("teh\n");
    assert(set(0, (uint8_t[]){3}, 1) && !set(0, (uint8_t[]){4}, 1));
    type("teh\n");
    expect("the\n");
    zd_autocorrect_save();

    // the radio stops taking reports: no key is lost or stays down
    air = true;
    tap(KC_ENT);
    busy = true;
    type("teh ab");
    pass(5000);
    assert(!typing && !w_n);
    busy = false;
    pass(100);
    for (int i = 0; i < 256; i++) assert(!down[i]);
    air = false;
    tap(KC_ENT);
    screen[at = 0] = 0;

    // another host in the middle of a correction gets nothing of the rest
    for (int kind = 0; kind < 2; kind++) {
        air = kind;
        tap(KC_ENT);
        screen[at = 0] = 0;
        type("brb");
        key(KC_SPC, true);
        key(KC_SPC, false);
        while (!at || strlen(screen) >= 3) pass(1);
        assert(typing);
        int was = at;
        if (kind) channel = 2;
        else air = true;
        pass(500);
        assert(!typing && !w_n && at <= was + 1); // the space of the owner, nothing else
        for (int i = 0; i < 256; i++) assert(!down[i]);
    }
    air = false;
    tap(KC_ENT);
    screen[at = 0] = 0;

    // very many keys during a long text: releases always find a place
    type("brb ");
    for (int i = 0; i < 100; i++) { key(KC_A, true); key(KC_A, false); }
    pass(3000);
    assert(!down[KC_A] && !w_n);
    screen[at = 0] = 0;
    tap(KC_ENT);

    // typing goes before storing
    uint8_t area = 1;
    flash_ops = 0;
    assert(set(5, &area, 1));
    for (int i = 0; i < 100; i++) tap(KC_A);
    assert(!flash_ops && status(3) == 1);
    pass(2000);
    assert(!status(3) && !status(10) && flash[100 * 2048] == 0xFF);
    screen[at = 0] = 0;
    tap(KC_ENT);
    screen[at = 0] = 0;
    type("brb teh ");
    expect("brb the ");

    // after a restart everything is there; after a factory reset it is off and the own words are gone from the flash
    assert(upload(1, ob, on));
    memset(&lists, 0, sizeof lists);
    flags = 0;
    zd_autocorrect_load();
    assert(status(1) == 3 && status(4) == 2 && status(10) == 1);
    memset(ee, 0, sizeof ee);
    memset(&lists, 0, sizeof lists);
    flags = 0;
    zd_autocorrect_load();
    assert(!status(1) && status(4) == 2 && status(10) == 0);
    zd_autocorrect_save();
    assert(ee[3450] != 'A'); // not before they are gone
    pass(3000);
    for (int i = 100 * 2048; i < 104 * 2048; i++) assert(flash[i] == 0xFF);
    assert(ee[3450] == 'A');

    // damaged lists are no lists
    flash[72 * 2048 + 355] ^= 1;
    memset(&lists, 0, sizeof lists);
    zd_autocorrect_load();
    assert(status(4) == 0);
    puts("ok");
    return 0;
}
