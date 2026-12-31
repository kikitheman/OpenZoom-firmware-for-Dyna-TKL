// SPDX-License-Identifier: GPL-3.0-or-later
// Auto-correct: the word being typed, the lists and what to type instead. No QMK includes, unit tested on a PC (tests/autocorrect).
//
// A stroke is one key press in one byte: bits 0..5 the key (HID usages 0x04..0x38 as they are, 0x39 = the key next to the left
// Shift, 0x3A = the extra key of Brazilian and Japanese boards), bit 6 Shift, bit 7 AltGr. The PC app turns words into strokes for
// the layout chosen there, so nothing here knows letters or languages.
//
// A list ("blob") in flash, numbers low byte first:
//   0 "OZAC", 4 version 1, 5 kind (0 word lists, 1 own words), 6 layout number, 7 dead keys used (0..8), 8 length (4), 12 CRC-32 (4)
//   of bytes 4..11 and 16..end, 16 entries (2), 18 blocks (2), 20 one byte for each stroke (256), 276 eight dead keys: stroke, then
//   the keys it joins with (64 bits), 348 where each block starts (2 each, counted from the first entry), then the entries.
// The stroke table says what a stroke is: 0 not part of a word, 1 ends a word, 2 ends a word and the next one only counts after a
// space (. , : and such: "example.teh" stays), 3 an apostrophe, else a letter: the stroke of its small form.
// An entry: strokes shared with the typo before it, further strokes of the typo, strokes of the typo that stay, new strokes (one byte
// each), then the further strokes and the new strokes. Sorted; every 16th entry starts a block and shares nothing. An entry that
// changes nothing is a word to leave alone.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define ZC_WORD 24                    // strokes of a typed word at most
#define ZC_NEW 120                    // new strokes of an entry at most
#define ZC_OUT (ZC_WORD + ZC_NEW + 1) // with the key that ended the word
#define ZC_BLOCK 16
#define ZC_HEAD 348u
#define ZC_PAUSE_MS 3000 // a longer pause inside a word: it is left alone (the mouse may have moved the cursor)
#define ZC_UNDO_MS 5000

#define ZC_SHIFT 0x40
#define ZC_ALTGR 0x80
#define ZC_SPACE 0x2C

enum { ZC_NOT, ZC_END, ZC_STOP, ZC_APOS };

typedef struct {
    const uint8_t *b; // NULL = none
    uint32_t       len;
    uint16_t       entries, blocks;
} zc_list_t;

typedef struct {
    zc_list_t own, words; // own words win
} zc_lists_t;

typedef struct {
    uint8_t  word[ZC_WORD]; // as typed
    uint8_t  n;
    bool     skip; // leave everything alone until the next space
    uint32_t at;   // time of the last key

    uint8_t  undo[ZC_OUT];
    uint8_t  undo_n, undo_back; // undo_n 0 = nothing to undo
    uint32_t undo_at;

    uint8_t out[ZC_OUT]; // what to type: first `back` times Backspace, then out[0..out_n)
    uint8_t out_n, back;
} zc_t;

typedef enum { ZC_PASS, ZC_FIX, ZC_UNDO } zc_do_t;

static inline uint32_t zc_crc(uint32_t c, const uint8_t *d, uint32_t n) { // zlib's CRC-32; start with 0
    c = ~c;
    while (n--) {
        c ^= *d++;
        for (uint8_t k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
    }
    return ~c;
}
static inline uint16_t zc_u16(const uint8_t *p) { return (uint16_t)(p[0] | p[1] << 8); }
static inline uint32_t zc_u32(const uint8_t *p) { return zc_u16(p) | (uint32_t)zc_u16(p + 2) << 16; }

// The stroke of a key, 0 = not a key that types a character. shift, altgr: held.
static inline uint8_t zc_stroke(uint8_t key, bool shift, bool altgr) {
    if (key == 0x64) key = 0x39;
    else if (key == 0x87) key = 0x3A;
    else if (key < 0x04 || key > 0x38 || (key >= 0x28 && key <= 0x2B)) return 0;
    return key | (shift ? ZC_SHIFT : 0) | (altgr ? ZC_ALTGR : 0);
}
static inline uint8_t zc_key(uint8_t stroke) {
    uint8_t k = stroke & 0x3F;
    return k == 0x39 ? 0x64 : k == 0x3A ? 0x87 : k;
}

// Takes a blob of at most `room` bytes. false (and an empty list) for erased flash and anything damaged.
static inline bool zc_open(zc_list_t *l, const uint8_t *b, uint32_t room, uint8_t kind) {
    memset(l, 0, sizeof *l);
    if (room < ZC_HEAD || memcmp(b, "OZAC", 4) || b[4] != 1 || b[5] != kind || b[7] > 8) return false;
    uint32_t len = zc_u32(b + 8);
    uint16_t entries = zc_u16(b + 16), blocks = zc_u16(b + 18);
    if (len > room || len < ZC_HEAD + 2u * blocks || blocks != (entries + ZC_BLOCK - 1) / ZC_BLOCK) return false;
    if (zc_crc(zc_crc(0, b + 4, 8), b + 16, len - 16) != zc_u32(b + 12)) return false;
    *l = (zc_list_t){b, len, entries, blocks};
    return true;
}

static inline const uint8_t *zc_dead(const uint8_t *b, uint8_t stroke) { // its keys, or NULL
    for (uint8_t i = 0; i < b[7]; i++) {
        if (b[276 + 9 * i] == stroke) return b + 277 + 9 * i;
    }
    return NULL;
}
static inline uint8_t zc_chars(const uint8_t *b, const uint8_t *s, uint8_t n) { // characters on the screen: a dead key adds none
    uint8_t c = 0;
    while (n--) c += !zc_dead(b, *s++);
    return c;
}

typedef struct {
    uint8_t        keep, n; // strokes of the typo that stay, new strokes
    const uint8_t *add;
} zc_hit_t;

static inline bool zc_find(const zc_list_t *l, const uint8_t *word, uint8_t n, zc_hit_t *hit) {
    if (!l->b || !l->blocks) return false;
    const uint8_t *first = l->b + ZC_HEAD + 2u * l->blocks, *end = l->b + l->len;
    uint16_t       lo = 0, hi = l->blocks; // the last block whose first typo is not after the word
    uint8_t        typo[ZC_WORD];
    while (hi - lo > 1) {
        uint16_t       mid = (lo + hi) / 2;
        const uint8_t *p   = first + zc_u16(l->b + ZC_HEAD + 2u * mid);
        if (p + 4 > end || p[0] || p[1] > ZC_WORD || p + 4 + p[1] > end) return false;
        int c = memcmp(p + 4, word, p[1] < n ? p[1] : n);
        if (c < 0 || (c == 0 && p[1] <= n)) lo = mid;
        else hi = mid;
    }
    const uint8_t *p = first + zc_u16(l->b + ZC_HEAD + 2u * lo);
    uint8_t        have = 0;
    for (uint8_t i = 0; i < ZC_BLOCK && p + 4 <= end; i++) {
        uint8_t same = p[0], more = p[1], len = same + more;
        if (same > have || more > ZC_WORD || len > ZC_WORD || p[2] > len || p[3] > ZC_NEW || p + 4 + more + p[3] > end) return false;
        memcpy(typo + same, p + 4, more);
        have = len;
        if (len == n && !memcmp(typo, word, n)) {
            *hit = (zc_hit_t){p[2], p[3], p + 4 + more};
            return true;
        }
        p += 4 + more + p[3];
    }
    return false;
}

static inline uint8_t zc_big(const uint8_t *map, uint8_t s) { // the capital's stroke, 0 = this letter has none
    uint8_t b = s | ZC_SHIFT;
    return b != s && map[s] == s && map[b] == s ? b : 0;
}
static inline bool zc_plain(uint8_t s) { // a key whose letter Caps Lock surely turns into its capital
    return (s & 0x3F) <= 0x1D && !(s & ZC_ALTGR);
}

static inline void zc_forget(zc_t *z) { // nothing of what was typed stays
    memset(z, 0, sizeof *z);
}
// Something other than typing on: this word is left alone.
static inline void zc_cancel(zc_t *z) {
    zc_forget(z);
    z->skip = true;
}

// Fills out/back/undo when the word has a correction. end: the stroke that ended it, 0 = Enter (no undo).
static inline bool zc_fix(zc_t *z, const zc_lists_t *l, const uint8_t *b, uint8_t end, bool caps, uint32_t now) {
    const uint8_t *map = b + 20;
    uint8_t        low[ZC_WORD], big = 0, small = 0, full[ZC_WORD + ZC_NEW];
    bool           first_big = false, first = true;
    for (uint8_t i = 0; i < z->n; i++) {
        uint8_t s = z->word[i], c = map[s];
        if (c == ZC_APOS || zc_dead(b, s)) {
            low[i] = s;
            continue;
        }
        low[i] = c;
        if (caps && !zc_plain(s)) return false;
        bool up = (s & ZC_SHIFT) && !(c & ZC_SHIFT);
        if (up) big++;
        else if (zc_big(map, c)) small++;
        if (first) first_big = up;
        first = false;
    }
    bool all = big > 1 && !small;
    if (big && !all && !(first_big && big == 1)) return false; // mixed: somebody means it
    zc_hit_t hit;
    if (!zc_find(&l->own, low, z->n, &hit) && !zc_find(&l->words, low, z->n, &hit)) return false;
    uint16_t n = hit.keep + hit.n;
    if (!n || (hit.keep == z->n && !hit.n)) return false; // a word to leave alone
    memcpy(full, low, hit.keep);
    memcpy(full + hit.keep, hit.add, hit.n);
    first = true;
    for (uint16_t i = 0; i < n; i++) {
        uint8_t s = full[i], c = map[s];
        if (zc_dead(b, s) || c <= ZC_APOS) continue;
        if (caps) {
            if (!zc_plain(s)) return false;
            full[i] = c; // Caps Lock makes the capital
        }
        if (big && (all || first)) {
            uint8_t up = zc_big(map, c);
            if (up) full[i] = up;
            else if (!all) return false; // no key for this capital
        }
        first = false;
    }
    uint8_t keep = 0;
    while (keep < z->n && keep < n && full[keep] == z->word[keep]) keep++;
    if (keep == z->n && keep == n) return false;
    if (keep && zc_dead(b, z->word[keep - 1])) keep--; // never between an accent and its letter
    z->out_n = n - keep;
    memcpy(z->out, full + keep, z->out_n);
    z->back   = zc_chars(b, z->word + keep, z->n - keep);
    z->undo_n = 0;
    if (end) {
        z->undo_back = zc_chars(b, z->out, z->out_n) + 1;
        z->undo_n    = z->n - keep + 1;
        memcpy(z->undo, z->word + keep, z->n - keep);
        z->undo[z->undo_n - 1] = end;
        z->undo_at             = now;
    }
    return true;
}

// The table everything is read with: both lists are made for one layout; a list made for another one is not used (zc_agree).
static inline const uint8_t *zc_base(const zc_lists_t *l) { return l->own.b ? l->own.b : l->words.b; }
static inline void           zc_agree(zc_lists_t *l) {
    if (l->own.b && l->words.b && (l->own.b[7] != l->words.b[7] || memcmp(l->own.b + 20, l->words.b + 20, ZC_HEAD - 20))) memset(&l->words, 0, sizeof l->words);
}

static inline void zc_time(zc_t *z, uint32_t now) {
    if (z->n && now - z->at > ZC_PAUSE_MS) zc_cancel(z);
    z->at = now;
}

// A key that types a character went down. ZC_FIX: type z->back and z->out before it.
static inline zc_do_t zc_typed(zc_t *z, const zc_lists_t *l, uint8_t stroke, bool caps, uint32_t now) {
    const uint8_t *b = zc_base(l);
    zc_time(z, now);
    z->undo_n = 0;
    if (!b || !stroke) {
        zc_cancel(z);
        return ZC_PASS;
    }
    uint8_t        c = b[20 + stroke];
    const uint8_t *joins = z->n ? zc_dead(b, z->word[z->n - 1]) : NULL;
    if (joins && (c <= ZC_APOS || zc_dead(b, stroke) || !(joins[(stroke & 0x3F) >> 3] >> (stroke & 7) & 1))) {
        zc_cancel(z); // the accent did not join: what the screen shows now depends on the program
        return ZC_PASS;
    }
    if (c == ZC_APOS && !z->n) c = ZC_END; // a quote before a word
    if (c == ZC_END || c == ZC_STOP) {
        bool fix = !z->skip && z->n && zc_fix(z, l, b, stroke, caps, now);
        z->n     = 0;
        memset(z->word, 0, sizeof z->word);
        z->skip = c == ZC_STOP || (z->skip && (stroke & 0x3F) != ZC_SPACE);
        return fix ? ZC_FIX : ZC_PASS;
    }
    if (z->skip) return ZC_PASS;
    if (c == ZC_NOT || z->n >= ZC_WORD) {
        zc_cancel(z);
        return ZC_PASS;
    }
    z->word[z->n++] = stroke;
    return ZC_PASS;
}

// Enter or Tab: the next word starts afresh. fix: correct this one first.
static inline zc_do_t zc_line(zc_t *z, const zc_lists_t *l, bool fix, bool caps, uint32_t now) {
    const uint8_t *b = zc_base(l);
    zc_time(z, now);
    bool hit = fix && b && !z->skip && z->n && !zc_dead(b, z->word[z->n - 1]) && zc_fix(z, l, b, 0, caps, now);
    if (!hit) {
        zc_forget(z);
        return ZC_PASS;
    }
    z->n = 0;
    memset(z->word, 0, sizeof z->word);
    return ZC_FIX;
}

// Backspace. ZC_UNDO: type z->back and z->out instead of it.
static inline zc_do_t zc_backspace(zc_t *z, const zc_lists_t *l, uint32_t now) {
    const uint8_t *b = zc_base(l);
    if (z->undo_n && now - z->undo_at <= ZC_UNDO_MS) {
        memcpy(z->out, z->undo, z->undo_n);
        z->out_n = z->undo_n;
        z->back  = z->undo_back;
        memset(z->undo, 0, sizeof z->undo);
        z->undo_n = 0;
        return ZC_UNDO;
    }
    z->undo_n = 0;
    zc_time(z, now);
    if (!b || !z->n || zc_dead(b, z->word[z->n - 1])) {
        zc_cancel(z); // now inside an older word
        return ZC_PASS;
    }
    z->n--;
    while (z->n && zc_dead(b, z->word[z->n - 1])) z->n--;
    return ZC_PASS;
}
