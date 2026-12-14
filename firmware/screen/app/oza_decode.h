// SPDX-License-Identifier: GPL-3.0-or-later
// OZA1 change-list decoder (docs/screen-animation-format.md), shared by the screen firmware and the PC test
// (test/oza_host.c). Before including, define W, H, a palette `static uint16_t pal[256]` and:
//   OZA_WINDOW(x, y, w, h)  start a display write into this window (filled left to right, top to bottom)
//   OZA_PUT(c)              send one RGB565 pixel
//   OZA_END()               end the display write
//   OZA_POLL()              called about once a row; nonzero stops the frame
#include <stdint.h>

// Decoder: a cursor walks the frame's pixels left to right, top to bottom. Pixels that change are sent in one
// display write as long as they follow each other; a skip ends the write and the next one starts at the new spot.
static struct {
    uint32_t pos, open_end, polled;
    uint8_t  open, stop;
} dec;

static void dec_close(void) {
    if (dec.open) {
        OZA_END();
        dec.open = 0;
    }
}

static void dec_pixels(const uint8_t *src, uint8_t colour, uint32_t n) { // src == 0: n times colour
    while (n && !dec.stop) {
        if (dec.pos >= (uint32_t)W * H) {
            dec.stop = 1;
            break;
        }
        if (!dec.open) {
            uint16_t x = (uint16_t)(dec.pos % W), y = (uint16_t)(dec.pos / W);
            if (x) {
                OZA_WINDOW(x, y, (uint16_t)(W - x), 1);
                dec.open_end = dec.pos + (W - x);
            } else {
                OZA_WINDOW(0, y, W, (uint16_t)(H - y));
                dec.open_end = (uint32_t)W * H;
            }
            dec.open = 1;
        }
        uint32_t k = dec.open_end - dec.pos;
        if (k > n) {
            k = n;
        }
        if (k > W) {
            k = W; // keep up with the keyboard at least once a row
        }
        for (uint32_t i = 0; i < k; i++) {
            OZA_PUT(pal[src ? src[i] : colour]);
        }
        if (src) {
            src += k;
        }
        dec.pos += k;
        n -= k;
        if (dec.pos == dec.open_end) {
            dec_close();
        }
        if (dec.pos - dec.polled >= W) {
            dec.polled = dec.pos;
            if (OZA_POLL()) {
                dec.stop = 1;
            }
        }
    }
}

// Codes: 00-3F skip 1-64, 40-7F repeat the next colour 1-64 times, 80-BF 1-64 colours follow, C0/C1/C2 n16 the
// same with a 16-bit little-endian count (1-65535), FF end of frame. Anything else ends the frame.
static int oza_decode(const uint8_t *base, const uint8_t *end, uint32_t offset) { // 0 if cut short
    if (offset >= (uint32_t)(end - base)) {
        return 0;
    }
    const uint8_t *p = base + offset;
    dec.pos = dec.polled = 0;
    dec.open = dec.stop = 0;
    while (p < end && !dec.stop) {
        uint8_t  c = *p++;
        uint32_t n;
        uint8_t  op;
        if (c == 0xFF) {
            break;
        }
        if (c < 0xC0) {
            op = c >> 6;
            n  = (c & 0x3Fu) + 1u;
        } else if (c <= 0xC2 && end - p >= 2) {
            op = c & 3u;
            n  = p[0] | (uint32_t)p[1] << 8;
            p += 2;
        } else {
            dec.stop = 1;
            break;
        }
        if (op == 0) {
            dec_close();
            dec.pos += n;
        } else if (op == 1) {
            if (p >= end) {
                dec.stop = 1;
                break;
            }
            dec_pixels(0, *p++, n);
        } else {
            if ((uint32_t)(end - p) < n) {
                dec.stop = 1;
                break;
            }
            dec_pixels(p, 0, n);
            p += n;
        }
    }
    dec_close();
    return !dec.stop;
}
