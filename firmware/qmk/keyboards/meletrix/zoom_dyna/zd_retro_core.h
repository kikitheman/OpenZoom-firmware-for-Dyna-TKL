// SPDX-License-Identifier: GPL-3.0-or-later
// The last few keystrokes and how they become a macro. No QMK includes, unit tested on a PC (tests/smart).
//
// A stroke is one key with the modifiers held at that moment, 2 bytes, no times. A modifier pressed and released alone is a
// stroke too (the Windows key).
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define ZR_STROKES 64
#define ZR_MACRO_MAX (ZR_STROKES * 27 + 24) // every modifier changing before every key

typedef struct {
    uint8_t key[ZR_STROKES], mods[ZR_STROKES]; // mods: bit 0 = left Ctrl (0xE0) ... bit 7 = right GUI (0xE7)
    uint8_t n, next;                           // used, and where the next one goes
    uint8_t alone;                             // the modifier pressed last, with nothing after it
} zr_log_t;

static inline void zr_forget(zr_log_t *l) {
    memset(l, 0, sizeof *l);
}
static inline void zr_add(zr_log_t *l, uint8_t key, uint8_t mods) {
    l->key[l->next]  = key;
    l->mods[l->next] = mods;
    l->next          = (l->next + 1) % ZR_STROKES;
    if (l->n < ZR_STROKES) l->n++;
}
// mods: held now, for a modifier's own event without it.
static inline void zr_event(zr_log_t *l, uint8_t key, bool pressed, uint8_t mods) {
    if (key >= 0xE0 && key <= 0xE7) {
        if (pressed) l->alone = key;
        else {
            if (l->alone == key) zr_add(l, key, mods);
            l->alone = 0;
        }
    } else if (pressed && key >= 4) {
        l->alone = 0;
        zr_add(l, key, mods);
    }
}

// The character QMK's macro player types for this key (US table, the same keys come out on every layout), 0 = none.
static inline char zr_char(uint8_t key, bool shift) {
    if (key >= 0x04 && key <= 0x1D) return (shift ? 'A' : 'a') + key - 0x04;
    if (key >= 0x1E && key <= 0x27) return (shift ? "!@#$%^&*()" : "1234567890")[key - 0x1E];
    if (key == 0x2C) return shift ? 0 : ' ';
    if (key >= 0x2D && key <= 0x31) return (shift ? "_+{}|" : "-=[]\\")[key - 0x2D];
    if (key >= 0x33 && key <= 0x38) return (shift ? ":\"~<>?" : ";'`,./")[key - 0x33];
    return 0;
}

// The strokes as one macro in QMK's format (no zero at the end). -> its length
static inline uint16_t zr_macro(const zr_log_t *l, uint8_t out[ZR_MACRO_MAX]) {
    uint16_t n    = 0;
    uint8_t  held = 0;
    for (uint8_t i = 0; i <= l->n; i++) {
        uint8_t at  = (l->next + ZR_STROKES - l->n + i) % ZR_STROKES;
        uint8_t key = i < l->n ? l->key[at] : 0, want = i < l->n ? l->mods[at] : 0;
        char    c   = want & ~0x22 ? 0 : zr_char(key, want & 0x22);
        if (c) want = 0; // the player adds Shift itself
        for (uint8_t m = 0; m < 8; m++) {
            uint8_t bit = 1 << m;
            if ((held ^ want) & bit) {
                out[n++] = 1;
                out[n++] = want & bit ? 2 : 3;
                out[n++] = 0xE0 + m;
            }
        }
        held = want;
        if (c) out[n++] = c;
        else if (key) {
            out[n++] = 1;
            out[n++] = 1;
            out[n++] = key;
        }
    }
    return n;
}

static inline uint16_t zr_sum(const uint8_t *b, uint16_t n) {
    uint16_t s = 0x4F5A;
    while (n--) s = s * 31 + *b++;
    return s ? s : 1; // 0 = nothing saved yet
}

// Puts `macro` in place of number `slot` in the image of all macros (zero after each). false = no room or a damaged image.
static inline bool zr_replace(uint8_t *image, uint16_t size, uint8_t slot, const uint8_t *macro, uint16_t len) {
    if (size == 0 || image[size - 1]) return false;
    uint16_t at = 0;
    for (; slot; slot--) {
        while (at < size && image[at]) at++;
        if (++at >= size) return false;
    }
    uint16_t old = 0, end = size;
    while (image[at + old]) old++;
    while (end > at + old && !image[end - 1]) end--; // the last byte in use
    if (end < at + old) end = at + old;
    if ((uint32_t)end - old + len + 1 > size) return false;
    memmove(image + at + len, image + at + old, end - at - old);
    memcpy(image + at, macro, len);
    uint16_t now = end - old + len;
    memset(image + now, 0, size - now);
    return true;
}
