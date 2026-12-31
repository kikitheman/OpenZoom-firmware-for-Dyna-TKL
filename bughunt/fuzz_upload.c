// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of a new firmware sent while the old one runs (fwup.h and oza_upload.h, the code the firmware runs) against a simulated flash:
// it arrives, gets the module's radio words, is copied into place; and the power is cut at every single erase and write of the copy.
// Usage: fwup_host      (test_fwup.py builds and runs it)
#include <setjmp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define SIZE 0x33000u
#define NEW_SIZE 0x35000u
static uint8_t  *flash_, old_[NEW_SIZE], new_[NEW_SIZE], want[NEW_SIZE], sector[0x1000] __attribute__((aligned(8)));
static uint32_t up_from, up_to;
static int      protected_ = 1, bad, cut = -1, weak_at = -1, weak_for, radio;
static jmp_buf  off;
static uint32_t ms_now;
static uint8_t  page, page_change, oza_ok, theme_changed, last_status;
static uint32_t last_value, ticks, tick_last;
static uint32_t play_stats(void) { return 0; }
static uint32_t play_counts(void) { return 0; }
static void send_reply(uint8_t cmd, uint8_t status, uint32_t value) {
    (void)cmd;
    last_status = status;
    last_value  = value;
}
static uint8_t  sums_[256];
static uint32_t sums_n;
static void send_sums(uint8_t cmd, uint8_t status, uint32_t value, const uint8_t *data, uint32_t n) {
    send_reply(cmd, status, value);
    memcpy(sums_, data, n);
    sums_n = n;
}
enum { RESET = 1, POWER_OFF = 2 };
static void op(uint32_t at, uint32_t n) {
    if (at < 0x200000u || at > 0xFF0000u || n > 0xFF0000u - at) { printf("FLASH OP outside upload areas %x %x\n", at, n); abort(); }
    if (at < up_from || at + n > up_to) {
        bad++;
    }
}
static void fl_erase(uint32_t at, uint32_t n) {
    op(at, n);
    if (protected_) {
        return;
    }
    int now = cut >= 0 && cut-- == 0;
    memset(flash_ + at, 0xFF, now ? n / 2u : n);
    if (now) {
        longjmp(off, POWER_OFF);
    }
}
static void fl_write(uint32_t at, uint32_t n, const uint8_t *b) {
    op(at, n);
    bad += (at | n) & 7u ? 1 : 0;
    if (protected_) {
        return;
    }
    int now = cut >= 0 && cut-- == 0;
    if (weak_for && (int)(at >> 12) == weak_at) { // a write that does not hold
        weak_for--;
        n /= 2u;
    }
    for (uint32_t i = 0; i < (now ? n / 2u : n); i++) {
        flash_[at + i] &= b[i];
    }
    if (now) {
        longjmp(off, POWER_OFF);
    }
}
#define FL_BEGIN() ((void)0)
#define FL_DONE() ((void)0)
#define FL_ERASE(offset, size) fl_erase((offset), (size))
#define FL_ERASE_BLOCK(offset) fl_erase((offset), 0x10000u)
#define LINK_SPEED(index) ((void)(index))
#define FL_WRITE(offset, n, buf) fl_write((offset), (n), (buf))
#define FL_STATUS(value) (protected_ = ((value)&0x7C) != 0)
#define FL_PTR(offset) ((const uint8_t *)flash_ + (offset))
#define FWU_BUF sector
#define FWU_BSS
#define FWU_COLD
#define FWU_ALLOWED() (!radio)
#define FWU_OPEN() ((void)0)
#define FWU_RESET() longjmp(off, RESET)
#define OZ_FWUP
#include "../firmware/screen/app/oza_upload.h"


static uint32_t rs = 1;
static uint32_t rnd(void) { rs ^= rs << 13; rs ^= rs >> 17; rs ^= rs << 5; return rs; }
static void put32(uint8_t *p, uint32_t v) { for (int i = 0; i < 4; i++) p[i] = (uint8_t)(v >> 8 * i); }
static uint32_t pick(void) {
    static const uint32_t v[] = {0, 1, 4, 7, 8, 63, 64, 448, 4096, 0x30000, 0x35000, 0x1ff000, 0x200000, 0x2affff, 0x2b0000, 0x93fff8, 0x940000, 0x7fffffff, 0x80000000, 0xfffffff8, 0xffffffff};
    switch (rnd() % 4) {
        case 0: return v[rnd() % (sizeof v / 4)];
        case 1: return up.next;
        case 2: return (rnd() % 0x10000) & ~7u;
        default: return rnd();
    }
}
static uint8_t command(uint8_t cmd, const uint8_t *p, uint32_t n) {
    memcpy(up_buf, p, n);
    up_cmd = cmd;
    up_len = (uint16_t)n;
    upload_command();
    return last_status;
}
int main(int argc, char **argv) {
    flash_ = malloc(0x1000000);
    memset(flash_, 0xFF, 0x1000000);
    up_from = 0; up_to = 0x1000000;
    rs = argc > 1 ? (uint32_t)atoi(argv[1]) * 2654435761u + 1 : 1;
    long it = argc > 2 ? atol(argv[2]) : 200000;
    static uint8_t p[CHUNK_MAX + 16];
    for (long i = 0; i < it; i++) {
        uint32_t n = rnd() % (CHUNK_MAX + 6);
        for (uint32_t k = 0; k < sizeof p; k++) p[k] = (uint8_t)rnd();
        uint8_t cmd = (uint8_t)(0x60 + rnd() % 5);
        p[0] = 0;
        if (cmd == 0x60) { put32(p + 1, pick()); p[5] = rnd() % 4; }
        else if (cmd == 0x61) { put32(p + 1, pick()); }
        else if (cmd == 0x62) { put32(p + 1, rnd() % 2 ? up.total : pick()); if (rnd() % 2) put32(p + 5, ~up.crc); n = 9; }
        else if (cmd == 0x63) { p[1] = rnd() % 16; put32(p + 2, p[1] == 8 ? 0x54534E49u : pick()); put32(p + 6, pick()); put32(p + 10, pick()); if (rnd() % 3) n = 14; }
        if (rnd() % 4 == 0 && cmd == 0x61) n = 5 + CHUNK_MAX;
        radio = rnd() % 8 == 0;
        ms_now += rnd() % 100;
        if (!setjmp(off)) (void)command(cmd, p, n);
        link_task();
    }
    printf("done %ld, bad=%d\n", it, bad);
    return 0;
}
