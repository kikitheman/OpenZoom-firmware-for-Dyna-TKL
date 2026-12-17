// SPDX-License-Identifier: GPL-3.0-or-later
// The radio-words block of the screen firmware image: parser only, no data. Pure C, no hardware access (also compiled into
// test/oz_radioblock_host.c, which checks it against pc-app/openzoom_app/radiowords.py).
//
// The 256 bytes at image offset 0x2FF00 (address 0x1002FF00 when the image runs in place) are EMPTY (all 0xFF) in every image this
// repository builds. The PC app puts the module's own radio words there when it writes the image (docs/screen-bluetooth.md 8.10).
// Layout, little endian: 'OZRW' | version u8 = 1 | count u8 = 15 | reserved u16 = 0 | 15 words | CRC-32 (IEEE: init 0xFFFFFFFF, reflected,
// final xor) over the 68 bytes before it | 0xFF to the end. The words belong to the radio block's register indices below, in this order.
#ifndef OZ_RADIOBLOCK_H
#define OZ_RADIOBLOCK_H
#include <stdint.h>

#define OZ_RB_ADDR 0x1002FF00UL // the last 256 bytes of the BLE image's 0x30000 area
#define OZ_RB_SIZE 0x100u
#define OZ_RB_COUNT 15u
#define OZ_RB_BODY (8u + 4u * OZ_RB_COUNT)

static const uint8_t oz_rb_idx[OZ_RB_COUNT] = {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 25, 26, 27, 28, 29};

static uint32_t oz_rb_crc(const uint8_t *p, uint32_t n) {
    uint32_t c = 0xFFFFFFFFu;
    while (n--) {
        c ^= *p++;
        for (uint32_t k = 0; k < 8u; k++) {
            c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
        }
    }
    return ~c;
}

static uint32_t oz_rb_le32(const uint8_t *p) { return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }

// 1 and the words in out[], or 0 (empty block, wrong magic, version, count or CRC: nothing is written to out).
static int oz_rb_parse(const uint8_t *b, uint32_t out[OZ_RB_COUNT]) {
    if (b[0] != 'O' || b[1] != 'Z' || b[2] != 'R' || b[3] != 'W' || b[4] != 1u || b[5] != OZ_RB_COUNT) {
        return 0;
    }
    if (oz_rb_le32(b + OZ_RB_BODY) != oz_rb_crc(b, OZ_RB_BODY)) {
        return 0;
    }
    for (uint32_t i = 0; i < OZ_RB_COUNT; i++) {
        out[i] = oz_rb_le32(b + 8u + 4u * i);
    }
    return 1;
}
#endif
