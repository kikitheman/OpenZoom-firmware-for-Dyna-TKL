// SPDX-License-Identifier: GPL-3.0-or-later
// Auto-correct in the keyboard, see zd_autocorrect.h and zd_autocorrect_core.h.
#include <string.h>
#include <hal.h>
#include "quantum.h"
#include "eeprom.h"
#include "wireless.h"
#include "wireless_radio.h"
#include "zd_appmap.h"
#include "zd_autocorrect.h"
#include "zd_autocorrect_core.h"
#include "zd_extras.h"
#include "zd_game.h"
#include "zd_socd.h"
#include "zd_steer.h"
#include "zd_trace.h"

// 64 KB at 0x08024000: above the space the linker gives the code (144 KB, ld/zoom_dyna_AT32F405xC.ld), below the theme picture (sector 104).
#define AC_SECTOR 72
#define AC_LIST_SECTORS 28
#define AC_OWN_SECTORS 4
#define AC_SECTOR_BYTES 2048u
#ifndef AC_FLASH // the PC test has its own
#    define AC_FLASH(sector) ((const uint8_t *)(0x08000000u + (sector) * AC_SECTOR_BYTES))
#endif
#define AC_PIECE 256u
#define AC_STEP_MS 10   // between two steps of storing
#define AC_QUIET_MS 400 // no step this soon after a key: erasing a sector holds the processor for some ms

// Settings, in the spare part of the helpers' block (zd_smart.c uses the first 10 bytes): 'A', 1, flags, corrections (4), checksum.
#define AC_EEPROM (ZD_SMART_EEPROM_ADDR + 10)
#define AC_BYTES 8
#define AC_COUNT_SAVE_MS 600000UL // the counter is written this often at most

#define AC_ON 1
#define AC_ENTER 2

// Typing. Slower over the air: the radio module gets each report before the next one is made.
#define AC_GAP_USB_MS 2
#define AC_GAP_AIR_MS 8
#define AC_STUCK_MS 1000 // the radio takes nothing for this long: give up, the keys kept back must not wait any longer
#define AC_WAITING 64    // keys pressed meanwhile
#define AC_RELEASES 16   // the last places are for releases only, so no key can stay down

#define AC_PAUSE_MS 60000

_Static_assert(AC_SECTOR + AC_LIST_SECTORS + AC_OWN_SECTORS <= 104, "word lists overlap the theme picture");
_Static_assert(10 + AC_BYTES <= ZD_SMART_EEPROM_BYTES, "settings block too small");

static uint8_t    flags;
static uint32_t   count, count_saved_at;
static bool       count_dirty;
static uint8_t    paused; // by the PC app
static uint32_t   paused_at;
static zc_lists_t lists;
static zc_t       word;

// ---------------------------------------------------------------- lists in flash

static uint8_t  staged[AC_SECTOR_BYTES] __attribute__((aligned(4)));
static uint8_t  store;                  // 0 idle, 1 busy, 2 failed
static uint8_t  store_sector;           // in the flash
static uint16_t store_step;             // 0 = erase, then the pieces
static uint8_t  erase_first, erase_n;   // sectors still to be erased
static bool     fresh;                  // no settings found: new, or a factory reset. Own words are erased then, and settings written after that
static uint32_t step_at;

static uint8_t area_first(uint8_t area) { return area ? AC_SECTOR + AC_LIST_SECTORS : AC_SECTOR; }
static uint8_t area_sectors(uint8_t area) { return area ? AC_OWN_SECTORS : AC_LIST_SECTORS; }

static bool open_area(uint8_t area) {
    return zc_open(area ? &lists.own : &lists.words, AC_FLASH(area_first(area)), area_sectors(area) * AC_SECTOR_BYTES, area);
}

static void open_all(void) {
    if (!fresh) open_area(1);
    open_area(0);
    zc_agree(&lists);
}

static uint8_t sum(const uint8_t *b) {
    uint8_t s = 0xAC;
    for (uint8_t i = 0; i < AC_BYTES - 1; i++) s = (uint8_t)(s * 3 + b[i]);
    return s;
}

void zd_autocorrect_load(void) {
    uint8_t b[AC_BYTES];
    eeprom_read_block(b, (void *)(uintptr_t)AC_EEPROM, AC_BYTES);
    fresh = b[0] != 'A' || b[1] != 1 || b[AC_BYTES - 1] != sum(b);
    if (!fresh) {
        flags = b[2] & (AC_ON | AC_ENTER);
        count = zc_u32(&b[3]);
    } else if (!memcmp(AC_FLASH(area_first(1)), "OZAC", 4)) {
        erase_first = area_first(1); // a factory reset forgets own words
        erase_n     = AC_OWN_SECTORS;
        store       = 1;
    } else {
        fresh = false;
    }
    open_all();
}

void zd_autocorrect_save(void) {
    if (fresh) return; // the own words of before the reset are not gone yet; written when they are
    uint8_t b[AC_BYTES] = {'A', 1, flags, count, count >> 8, count >> 16, count >> 24};
    b[AC_BYTES - 1]     = sum(b);
    eeprom_update_block(b, (void *)(uintptr_t)AC_EEPROM, AC_BYTES);
    count_dirty = false;
}

static bool flash_erase(BaseFlash *fl, uint8_t sector) {
    return flashStartEraseSector(fl, sector) == FLASH_NO_ERROR && flashWaitErase(fl) == FLASH_NO_ERROR;
}

static void store_task(void) {
    if (store != 1 || timer_elapsed32(step_at) < AC_STEP_MS || last_matrix_activity_elapsed() < AC_QUIET_MS) return;
    uint32_t   t0 = zd_cyc();
    BaseFlash *fl = (BaseFlash *)&EFLD1;
    bool       ok = eflStart(&EFLD1, NULL) == HAL_RET_SUCCESS, done = false;
    if (ok && erase_n) {
        ok   = flash_erase(fl, erase_first + erase_n - 1u);
        done = ok && !--erase_n;
    } else if (ok && !store_step) {
        ok         = flash_erase(fl, store_sector);
        store_step = 1;
    } else if (ok) {
        uint32_t at = (store_step - 1u) * AC_PIECE;
        ok          = flashProgram(fl, store_sector * AC_SECTOR_BYTES + at, AC_PIECE, &staged[at]) == FLASH_NO_ERROR;
        store_step++;
        if (ok && at + AC_PIECE >= AC_SECTOR_BYTES) {
            ok   = !memcmp(AC_FLASH(store_sector), staged, AC_SECTOR_BYTES);
            done = true;
        }
    }
    eflStop(&EFLD1);
    if (!ok) erase_n = 0;
    if (!ok || done) {
        store = ok ? 0 : 2;
        memset(staged, 0, sizeof staged);
        if (fresh && ok) {
            fresh = false;
            zd_autocorrect_save();
        }
    }
    step_at = timer_read32();
    zd_stall_since(ZD_STALL_EEPROM, t0);
}

// ---------------------------------------------------------------- typing a correction

static bool        typing;      // Backspaces and new letters are on their way
static bool        replaying;   // a key kept back runs through the keyboard now
static bool        trigger;     // the first key kept back was looked at already
static uint8_t     t_back, t_at, t_mods, t_down; // Backspaces left, next stroke, modifiers of the owner, key held by us
static uint32_t    t_time, t_ok;
static uint8_t     t_host; // the host it is typed on
static keyrecord_t waiting[AC_WAITING];
static uint8_t     w_at, w_n;

static void hold_back(const keyrecord_t *r) {
    if (w_n >= (r->event.pressed ? AC_WAITING - AC_RELEASES : AC_WAITING)) return;
    waiting[(w_at + w_n++) % AC_WAITING] = *r;
}
static void hold_back_first(const keyrecord_t *r) {
    if (w_n >= AC_WAITING) return;
    w_at          = (w_at + AC_WAITING - 1) % AC_WAITING;
    waiting[w_at] = *r;
    w_n++;
}

static uint8_t host(void) {
    return zw_output_is_wireless() ? zw_radio_channel() : ZW_CH_USB;
}

static void start(void) {
    typing = true;
    t_host = host();
    t_back = word.back;
    t_at   = 0;
    t_down = 0;
    t_mods = get_mods();
    t_time = t_ok = timer_read32();
    clear_mods();
    clear_weak_mods();
    send_keyboard_report();
}

static void stop(void) {
    if (t_down) unregister_code(t_down);
    t_down = 0;
    clear_weak_mods();
    set_mods(t_mods);
    send_keyboard_report();
    memset(word.out, 0, sizeof word.out);
    typing = false;
}

// One keyboard report per call.
static void type_step(void) {
    if (t_down) {
        clear_weak_mods();
        unregister_code(t_down);
        t_down = 0;
        if (!t_back && t_at >= word.out_n) stop();
        return;
    }
    if (t_back) {
        t_back--;
        register_code(t_down = KC_BSPC);
        return;
    }
    if (t_at >= word.out_n) {
        stop();
        return;
    }
    uint8_t s = word.out[t_at++];
    set_weak_mods(((s & ZC_SHIFT) ? MOD_BIT(KC_LSFT) : 0) | ((s & ZC_ALTGR) ? MOD_BIT(KC_RALT) : 0)); // the PC takes modifiers before the key of the same report
    register_code(t_down = zc_key(s));
}

static void type_task(void) {
    if (!typing && !w_n) return;
    if (typing && t_host != host()) stop(); // the cable was pulled or another host chosen: the rest does not belong there
    bool air = zw_output_is_wireless();
    if (timer_elapsed32(t_time) < (air ? AC_GAP_AIR_MS : AC_GAP_USB_MS)) return;
    if (air && !radio_tx_idle()) {
        if (timer_elapsed32(t_ok) < AC_STUCK_MS) return;
        if (typing) stop();
    } else {
        t_ok = timer_read32();
    }
    t_time = timer_read32();
    if (typing) {
        type_step();
        return;
    }
    keyrecord_t r = waiting[w_at];
    w_at          = (w_at + 1) % AC_WAITING;
    w_n--;
    replaying = true;
    process_record(&r);
    replaying = false;
}

// ---------------------------------------------------------------- keys

// Why it rests now, bits as in get 0.
static uint8_t resting(void) {
    if (paused && timer_elapsed32(paused_at) >= AC_PAUSE_MS) paused = 0;
    return paused | (zd_game_on() ? 4 : 0) | (zd_steer_on() ? 8 : 0) | (zd_socd_active() ? 16 : 0);
}

bool zd_autocorrect_process(uint16_t keycode, keyrecord_t *record) {
    if (typing || (w_n && !replaying)) {
        hold_back(record);
        return false;
    }
    if (trigger) { // the key that ended the word, now after the correction
        trigger = false;
        return true;
    }
    static bool was_air;
    if (was_air != zw_output_is_wireless()) { // another host
        was_air = !was_air;
        zc_forget(&word);
    }
    if (!record->event.pressed) return true;
    if (!(flags & AC_ON) || !zc_base(&lists) || resting()) {
        zc_forget(&word);
        return true;
    }
    if (is_caps_word_on()) { // it adds Shift later, to what this code sees as small letters
        zc_cancel(&word);
        return true;
    }
    uint8_t mods = get_mods() | get_oneshot_mods();
    if (IS_QK_MOD_TAP(keycode)) {
        uint8_t m = QK_MOD_TAP_GET_MODS(keycode);
        keycode   = record->tap.count ? QK_MOD_TAP_GET_TAP_KEYCODE(keycode) : (m & 0x0F) == MOD_LSFT ? KC_LSFT : m == MOD_RALT ? KC_RALT : KC_LCTL;
    } else if (IS_QK_LAYER_TAP(keycode)) {
        if (!record->tap.count) return true;
        keycode = QK_LAYER_TAP_GET_TAP_KEYCODE(keycode);
    } else if (IS_QK_MODS(keycode)) {
        uint8_t m = QK_MODS_GET_MODS(keycode);
        mods |= m & 0x10 ? m << 4 : m;
        keycode = QK_MODS_GET_BASIC_KEYCODE(keycode);
    }
    // Keys that type nothing and move nothing: Shift, AltGr, Fn, media, lights, Repeat (it comes again as the key it repeats).
    if (keycode == KC_LSFT || keycode == KC_RSFT || keycode == KC_RALT || keycode == KC_NO || IS_QK_MOMENTARY(keycode) || IS_CONSUMER_KEYCODE(keycode) || IS_RGB_MATRIX_KEYCODE(keycode) || keycode == QK_REPEAT_KEY || keycode == QK_ALT_REPEAT_KEY) return true;
    uint32_t now = timer_read32();
    if (keycode > 0xFF || (mods & ~(MOD_MASK_SHIFT | MOD_BIT(KC_RALT))) || zd_appmap_replaces(record) || zd_extras_overrides(keycode, mods)) {
        zc_cancel(&word);
        return true;
    }
    bool    caps = host_keyboard_led_state().caps_lock;
    zc_do_t todo;
    if (keycode == KC_BSPC) {
        if (mods) {
            zc_cancel(&word);
            return true;
        }
        todo = zc_backspace(&word, &lists, now);
    } else if (keycode == KC_ENT || keycode == KC_KP_ENTER || keycode == KC_TAB) {
        todo = zc_line(&word, &lists, keycode != KC_TAB && (flags & AC_ENTER), caps, now);
    } else {
        todo = zc_typed(&word, &lists, zc_stroke(keycode, mods & MOD_MASK_SHIFT, mods & MOD_BIT(KC_RALT)), caps, now);
    }
    if (todo == ZC_PASS) return true;
    if (todo == ZC_FIX) {
        count++;
        hold_back_first(record);
        trigger = true;
    } else if (count) {
        count--;
    }
    count_dirty = true;
    start();
    return false;
}

void zd_autocorrect_key(void) {
    flags ^= AC_ON;
    zc_forget(&word);
    zd_autocorrect_save();
    zd_game_flash(1, flags & AC_ON); // A
}

void zd_autocorrect_task(void) {
    type_task();
    store_task();
    if (word.n && timer_elapsed32(word.at) > ZC_PAUSE_MS) zc_cancel(&word); // an unfinished word does not stay in memory
    if (word.undo_n && timer_elapsed32(word.undo_at) > ZC_UNDO_MS) {
        memset(word.undo, 0, sizeof word.undo);
        word.undo_n = 0;
    }
    if (count_dirty && timer_elapsed32(count_saved_at) >= AC_COUNT_SAVE_MS && last_matrix_activity_elapsed() > AC_QUIET_MS) {
        count_saved_at = timer_read32();
        zd_autocorrect_save();
    }
}

// ---------------------------------------------------------------- PC app

static void put(uint8_t *p, uint32_t v, uint8_t n) {
    while (n--) {
        *p++ = v;
        v >>= 8;
    }
}

bool zd_autocorrect_get(uint8_t sub, uint8_t *out) {
    if (sub != 0) return false;
    memset(out, 0, 24);
    out[0] = 1;
    out[1] = flags;
    out[2] = resting();
    out[3] = store;
    put(&out[4], lists.words.entries, 2);
    if (lists.words.b) memcpy(&out[6], lists.words.b + 12, 4);
    put(&out[10], lists.own.entries, 2);
    if (lists.own.b) memcpy(&out[12], lists.own.b + 12, 4);
    out[16] = AC_LIST_SECTORS;
    out[17] = AC_OWN_SECTORS;
    put(&out[18], count, 4);
    if (zc_base(&lists)) out[22] = zc_base(&lists)[6];
    return true;
}

bool zd_autocorrect_set(uint8_t sub, const uint8_t *in) {
    switch (sub) {
        case 0:
            if (in[0] & ~(AC_ON | AC_ENTER)) return false;
            flags = in[0];
            zc_forget(&word);
            return true;
        case 1:
            if (in[0] > 1 || store == 1) return false;
            store = 0;
            if (in[0]) memset(&lists.own, 0, sizeof lists.own);
            else memset(&lists.words, 0, sizeof lists.words);
            zc_cancel(&word);
            return true;
        case 2: {
            uint32_t at = in[1] * 26u;
            if (store == 1 || at >= AC_SECTOR_BYTES) return false;
            memcpy(&staged[at], &in[2], AC_SECTOR_BYTES - at < 26u ? AC_SECTOR_BYTES - at : 26u);
            return true;
        }
        case 3:
            if (in[0] > 1 || in[1] >= area_sectors(in[0]) || store == 1 || (in[0] ? lists.own.b : lists.words.b)) return false;
            if (zc_crc(0, staged, AC_SECTOR_BYTES) != zc_u32(&in[2])) return false;
            store_sector = area_first(in[0]) + in[1];
            store_step   = 0;
            store        = 1;
            return true;
        case 4:
            if (in[0] > 1 || store) return false;
            memset(&lists, 0, sizeof lists);
            open_all();
            zc_cancel(&word);
            if (!(in[0] ? lists.own.b : lists.words.b)) return false;
            zd_autocorrect_save(); // without settings the own words would be taken for those of before a factory reset
            return true;
        case 5:
            if (in[0] > 1 || store == 1) return false;
            if (in[0]) memset(&lists.own, 0, sizeof lists.own);
            else memset(&lists.words, 0, sizeof lists.words);
            zc_cancel(&word);
            erase_first = area_first(in[0]);
            erase_n     = area_sectors(in[0]);
            store       = 1;
            return true;
        case 6:
            if (in[0] > 3) return false;
            if (in[0] && !paused) zc_forget(&word);
            paused    = in[0];
            paused_at = timer_read32();
            return true;
        case 7:
            count = 0;
            zd_autocorrect_save();
            return true;
    }
    return false;
}
