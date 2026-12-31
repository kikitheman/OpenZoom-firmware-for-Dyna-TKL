// SPDX-License-Identifier: GPL-3.0-or-later
// Per-LED colour store + raw HID command 0x2A (32-byte reports, VIA does not use this id).
//
//   request  [0]=0x2A [1]=sub ...            reply  [0]=0x2A [1]=sub [2]=status (0 ok, 1 bad argument) ...
//   sub 0 info    req: -                     reply: [3]=protocol version (1) [4]=LED count [5]=effect (mode) id of ZD_PERKEY
//                                                   [6]=current RGB mode [7]=1 if RAM equals EEPROM [8]=first underglow LED
//   sub 1 set one req: [2]=led [3]=r [4]=g [5]=b                 reply: status only
//   sub 2 set n   req: [2]=first led [3]=count (1..9) [4..]=r,g,b per LED   reply: status only
//   sub 3 get n   req: [2]=first led [3]=count (1..9)            reply: [3]=first [4]=count [5..]=r,g,b per LED
//   sub 4 save    req: -    writes all colours to EEPROM         reply: status only
//   sub 5 mode    req: [2]=1 select the per-key effect (saved as the RGB mode), 0 back to SOLID_COLOR; reply: status only
//   sub 6 fill    req: [2]=r [3]=g [4]=b  all LEDs (RAM)         reply: status only
//
// EEPROM: 304 bytes at ZD_PERKEY_EEPROM_ADDR (config.h): magic 'P','K', version, checksum, then 100 x RGB.
#include <string.h>
#include "quantum.h"
#include "raw_hid.h"
#include "eeprom.h"
#include "zd_perkey.h"
#include "zd_trace.h"
#include "zd_blocks.h"

#define PK_VERSION 1
#define PK_HDR 4
#define PK_BYTES (ZD_PERKEY_LEDS * 3)
#define PK_MAGIC0 'P'
#define PK_MAGIC1 'K'
#define PK_FIRST_UNDERGLOW 92

#ifndef ZD_PERKEY_EEPROM_ADDR
#    error "ZD_PERKEY_EEPROM_ADDR missing (config.h)"
#endif

static uint8_t pk[PK_BYTES];
static bool    loaded;
static bool    in_sync; // RAM equals EEPROM

static uint8_t checksum(const uint8_t *d) {
    uint8_t x = 0x5A;
    for (uint16_t i = 0; i < PK_BYTES; i++) x ^= (uint8_t)(d[i] + i);
    return x;
}

static void load(void) {
    if (loaded) return;
    loaded = true;
    uint8_t hdr[PK_HDR];
    eeprom_read_block(hdr, (void *)(uintptr_t)ZD_PERKEY_EEPROM_ADDR, PK_HDR);
    eeprom_read_block(pk, (void *)(uintptr_t)(ZD_PERKEY_EEPROM_ADDR + PK_HDR), PK_BYTES);
    if (hdr[0] == PK_MAGIC0 && hdr[1] == PK_MAGIC1 && hdr[2] == PK_VERSION && hdr[3] == checksum(pk)) {
        in_sync = true;
    } else {
        if (hdr[0] == PK_MAGIC0 && hdr[1] == PK_MAGIC1 && hdr[2] == PK_VERSION) zd_blocks_bad |= ZD_BAD_PERKEY;
        memset(pk, 0xFF, sizeof(pk)); // nothing saved yet: all white, visible when the effect is first selected
        in_sync = false;
    }
}

static void save(void) {
    uint8_t hdr[PK_HDR] = {PK_MAGIC0, PK_MAGIC1, PK_VERSION, checksum(pk)};
    zd_blocks_bad &= (uint8_t)~ZD_BAD_PERKEY;
    uint32_t t0 = zd_cyc();
    eeprom_update_block(pk, (void *)(uintptr_t)(ZD_PERKEY_EEPROM_ADDR + PK_HDR), PK_BYTES); // writes changed bytes only
    eeprom_update_block(hdr, (void *)(uintptr_t)ZD_PERKEY_EEPROM_ADDR, PK_HDR);
    zd_stall_since(ZD_STALL_EEPROM, t0);
    in_sync = true;
}

void zd_perkey_get(uint8_t led, uint8_t *r, uint8_t *g, uint8_t *b) {
    load();
    if (led >= ZD_PERKEY_LEDS) {
        *r = *g = *b = 0;
        return;
    }
    *r = pk[led * 3];
    *g = pk[led * 3 + 1];
    *b = pk[led * 3 + 2];
}

bool zd_perkey_hid(uint8_t *data, uint8_t length) {
    if (length != 32 || data[0] != ZD_PERKEY_HID_ID) return false;
    load();
    uint8_t in[32];
    memcpy(in, data, 32);
    uint8_t sub   = in[1];
    uint8_t r[32] = {ZD_PERKEY_HID_ID, sub, 0};

    switch (sub) {
        case 0:
            r[3] = 1;
            r[4] = ZD_PERKEY_LEDS;
            r[5] = RGB_MATRIX_CUSTOM_ZD_PERKEY;
            r[6] = rgb_matrix_get_mode();
            r[7] = in_sync;
            r[8] = PK_FIRST_UNDERGLOW;
            break;
        case 1:
            if (in[2] >= ZD_PERKEY_LEDS) {
                r[2] = 1;
                break;
            }
            memcpy(&pk[in[2] * 3], &in[3], 3);
            in_sync = false;
            break;
        case 2:
            if (in[3] < 1 || in[3] > 9 || (uint16_t)in[2] + in[3] > ZD_PERKEY_LEDS) {
                r[2] = 1;
                break;
            }
            memcpy(&pk[in[2] * 3], &in[4], in[3] * 3);
            in_sync = false;
            break;
        case 3:
            if (in[3] < 1 || in[3] > 9 || (uint16_t)in[2] + in[3] > ZD_PERKEY_LEDS) {
                r[2] = 1;
                break;
            }
            r[3] = in[2];
            r[4] = in[3];
            memcpy(&r[5], &pk[in[2] * 3], in[3] * 3);
            break;
        case 4:
            save();
            break;
        case 5:
            if (in[2] > 1) {
                r[2] = 1;
                break;
            }
            rgb_matrix_mode(in[2] ? RGB_MATRIX_CUSTOM_ZD_PERKEY : RGB_MATRIX_SOLID_COLOR);
            break;
        case 6:
            for (uint8_t i = 0; i < ZD_PERKEY_LEDS; i++) memcpy(&pk[i * 3], &in[2], 3);
            in_sync = false;
            break;
        default:
            r[2] = 1;
            break;
    }
    raw_hid_send(r, 32);
    return true;
}
