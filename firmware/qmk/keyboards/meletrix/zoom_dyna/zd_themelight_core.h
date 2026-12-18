// SPDX-License-Identifier: GPL-3.0-or-later
// Theme picture effect: the stored block and the colour of one LED at one moment. No QMK includes, so it runs in a PC test.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define ZD_TL_LEDS 100
#define ZD_TL_FRAMES 64 // at most
#define ZD_TL_FRAME (ZD_TL_LEDS * 3u)
#define ZD_TL_HEAD 16u // 'O','Z','T','L', version 1, frames, step ms (2 bytes, low first), CRC-32 (4, low first), 4 spare
#define ZD_TL_BLOCK (ZD_TL_HEAD + ZD_TL_FRAMES * ZD_TL_FRAME)

static inline uint32_t zd_tl_crc(uint32_t c, const uint8_t *d, uint32_t n) { // zlib's CRC-32; start with 0
    c = ~c;
    while (n--) {
        c ^= *d++;
        for (uint8_t k = 0; k < 8; k++) c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
    }
    return ~c;
}

static inline uint8_t  zd_tl_count(const uint8_t *b) { return b[5]; }
static inline uint16_t zd_tl_step(const uint8_t *b) { return (uint16_t)(b[6] | b[7] << 8); }
static inline uint32_t zd_tl_id(const uint8_t *b) { return b[8] | (uint32_t)b[9] << 8 | (uint32_t)b[10] << 16 | (uint32_t)b[11] << 24; }

// The CRC covers count, step and the frames. False for erased flash and anything damaged.
static inline bool zd_tl_valid(const uint8_t *b) {
    if (b[0] != 'O' || b[1] != 'Z' || b[2] != 'T' || b[3] != 'L' || b[4] != 1 || !b[5] || b[5] > ZD_TL_FRAMES || !zd_tl_step(b)) return false;
    return zd_tl_crc(zd_tl_crc(0, &b[5], 3), &b[ZD_TL_HEAD], b[5] * ZD_TL_FRAME) == zd_tl_id(b);
}

// Which two frames are shown now and how far the fade between them is (0..255).
typedef struct {
    const uint8_t *a, *b;
    uint8_t        f;
} zd_tl_pos_t;

static inline zd_tl_pos_t zd_tl_at(const uint8_t *b, uint32_t ms) {
    uint32_t n = zd_tl_count(b), step = zd_tl_step(b), i = ms / step % n, j = i + 1 < n ? i + 1 : 0;
    return (zd_tl_pos_t){&b[ZD_TL_HEAD + i * ZD_TL_FRAME], &b[ZD_TL_HEAD + j * ZD_TL_FRAME], (uint8_t)(ms % step * 256u / step)};
}

// v: the brightness setting.
static inline void zd_tl_led(const zd_tl_pos_t *p, uint8_t led, uint8_t v, uint8_t *out) {
    for (uint8_t c = 0; c < 3; c++) {
        uint32_t m = p->a[led * 3u + c] * (256u - p->f) + p->b[led * 3u + c] * (uint32_t)p->f; // 0..255 * 256
        out[c]     = (uint8_t)((m * v + 32640u) / 65280u);
    }
}
