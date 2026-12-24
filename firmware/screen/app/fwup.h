// SPDX-License-Identifier: GPL-3.0-or-later
// A new screen firmware while this one runs, so that the display shows how far it is (docs/screen-update.md). Shared with the PC test (test/fwup_host.c).
//
// 1. The PC sends it like a theme (0x60 with target 2) into a free part of the flash. Nothing that runs is touched.
// 2. 0x63 00 08 'INST' size(4): it is looked at, gets this module's own radio words, and a "go" mark.
// 3. fwu_copy, which runs from RAM, copies it over the firmware, 4 KB at a time from the end to the start, reads every piece back, and resets.
// The first 4 KB hold the header, the entry and fwu_copy itself, and come last. So when the power goes during the copy, the old first 4 KB still start:
// the entry sees the go mark and copies on. Only while those 4 KB themselves are written (about 0.1 s) a power cut leaves nothing to start; then the boot
// ROM waits for the keyboard, as it does in every update the older way.
// The go mark is the sum of the first 4 KB that did the marking: a mark left over from another firmware is never acted on.
//
// Included by oza_upload.h (OZ_FWUP), which has the addresses. Before it: FWU_BUF (4 KB of RAM), FWU_OPEN() (flash to be written from RAM code), FWU_RESET().
#pragma once
#include <stdint.h>

#define FWU_DATA (FWU_STAGE + 0x1000UL) // after a sector with: magic, size, go mark
#define FWU_WORDS 0x2FF00UL             // the module's radio words, 256 bytes (radiowords.py)
#define FWU_MIN 0x30000UL
#ifndef FWU_CODE
#define FWU_CODE __attribute__((noinline))
#endif
#ifndef FWU_BOOT
#define FWU_BOOT static
#endif

typedef void (*fwu_tick_fn)(uint32_t done, uint32_t all);

// Runs from RAM with the interrupts off, and calls nothing but the boot ROM and tick (which is in RAM too). Does not return.
FWU_CODE static void fwu_copy(uint32_t size, fwu_tick_fn tick) {
    uint32_t *buf = (uint32_t *)FWU_BUF;
    FWU_OPEN();
    FL_STATUS(0x0200u); // as flash_protect(0)
    for (uint32_t at = size; at;) {
        at -= 0x1000u;
        const volatile uint32_t *from = (const volatile uint32_t *)FL_PTR(FWU_DATA + at), *to = (const volatile uint32_t *)FL_PTR(at);
        for (uint32_t n = 0;; n++) {
            uint32_t differs = 0;
            for (uint32_t i = 0; i < 1024u; i++) {
                uint32_t w = from[i];
                buf[i]     = w;
                differs |= w ^ to[i];
            }
            if (!differs) {
                break;
            }
            if (n == 5u) {
                FWU_RESET(); // it does not hold: start again from the top, and the boot ROM can be reached at every start
                return;
            }
            FL_ERASE(at, 0x1000u);
            for (uint32_t o = 1024u; o;) { // from the end as well: the header, which makes the ROM start it, is the last 256 bytes of all
                o -= 64u;
                FL_WRITE(at + 4u * o, 256u, (const uint8_t *)(buf + o));
            }
        }
        if (tick) {
            tick(size - at, size);
        }
    }
    FL_ERASE(FWU_STAGE, 0x1000u); // done: no mark any more
    FL_STATUS(0x027Cu);
    FWU_RESET();
}

// The size of a firmware whose copy was begun by the first 4 KB that are running now, else 0. In the first 4 KB itself.
FWU_BOOT uint32_t fwu_begun(void) {
    const volatile uint32_t *h = (const volatile uint32_t *)FL_PTR(FWU_STAGE), *me = (const volatile uint32_t *)FL_PTR(0);
    if (h[0] != FWU_MAGIC || h[1] < FWU_MIN || h[1] > FWU_AREA - 0x1000u || (h[1] & 0xFFFu)) {
        return 0;
    }
    uint32_t sum = 0;
    for (uint32_t i = 0; i < 1024u; i++) {
        sum = (sum << 1 | sum >> 31) + me[i];
    }
    return h[2] == sum ? h[1] : 0u;
}

// 0x63 00 08 'INST' size: everything but the copy. -> an upload status.
FWU_COLD static uint8_t fwu_arm(const uint8_t *p, uint32_t n) {
    const uint8_t *h = FL_PTR(FWU_STAGE), *d = FL_PTR(FWU_DATA);
    if (n < 10u || get32(p + 2) != 0x54534E49UL || !FWU_ALLOWED()) { // "INST"
        return UP_BAD_REQUEST;
    }
    uint32_t size = get32(p + 6);
    if (up.active || get32(h) != FWU_MAGIC || get32(h + 4) != size) {
        return UP_NO_SESSION;
    }
    uint32_t entry = get32(d + 0x0C);
    if (size < FWU_MIN || size > FWU_AREA - 0x1000u || (size & 0xFFFu) || get32(d + 0x60) != 0x51525251UL || entry < 0x10000100UL || entry >= 0x10001000UL) {
        return UP_BAD_CHECKSUM; // not a screen firmware
    }
    uint32_t *b = up_buf, sum = 0, empty = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < 256u; i += 4u) {
        empty &= get32(d + FWU_WORDS + i);
    }
    uint8_t ok = 1;
    flash_protect(0);
    if (empty == 0xFFFFFFFFu) { // the PC never sees them: they go from here to there
        for (uint32_t i = 0; i < 64u; i++) {
            b[i] = get32(FL_PTR(FWU_WORDS) + 4u * i);
        }
        ok = (uint8_t)flash_store(FWU_DATA + FWU_WORDS, (const uint8_t *)b, 256u, 0);
    }
    for (uint32_t i = 0; i < 1024u; i++) {
        sum = (sum << 1 | sum >> 31) + get32(FL_PTR(4u * i));
    }
    b[0] = sum;
    b[1] = 0xFFFFFFFFu;
    ok   = ok && flash_store(FWU_STAGE + 8u, (const uint8_t *)b, 8u, 0);
    flash_protect(1);
    return ok ? UP_OK : UP_FLASH_FAILED;
}

// 0x63 00 09 size: the CRC-32 of the first bytes of the firmware that runs, its radio words counted as empty (FF): the PC compares, and learns nothing.
FWU_COLD static uint8_t fwu_which(const uint8_t *p, uint32_t n, uint32_t *value) {
    static const uint8_t none[16] = {255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255, 255};
    uint32_t             size = n >= 6u ? get32(p + 2) : 0u, crc = 0xFFFFFFFFu;
    if (size < FWU_MIN || size > FWU_STAGE) {
        return UP_BAD_REQUEST;
    }
    crc = crc32_add(crc, FL_PTR(0), FWU_WORDS);
    for (uint32_t i = 0; i < 16u; i++) {
        crc = crc32_add(crc, none, 16u);
    }
    *value = ~crc32_add(crc, FL_PTR(FWU_WORDS + 256u), size - FWU_WORDS - 256u);
    return UP_OK;
}
