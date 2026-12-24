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
static uint8_t  flash_[0x1000000], old_[NEW_SIZE], new_[NEW_SIZE], want[NEW_SIZE], sector[0x1000] __attribute__((aligned(8)));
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
enum { RESET = 1, POWER_OFF = 2 };
static void op(uint32_t at, uint32_t n) {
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
#include "../oza_upload.h"

#define EXPECT(cond)                                      \
    do {                                                  \
        if (!(cond)) {                                    \
            printf("line %d: %s\n", __LINE__, #cond); \
            exit(1);                                      \
        }                                                 \
    } while (0)

static void put32(uint8_t *p, uint32_t v) {
    for (int i = 0; i < 4; i++) {
        p[i] = (uint8_t)(v >> 8 * i);
    }
}
static uint8_t command(uint8_t cmd, const uint8_t *p, uint32_t n) {
    memcpy(up_buf, p, n);
    up_cmd = cmd;
    up_len = (uint16_t)n;
    upload_command();
    return last_status;
}
static void tick(uint32_t done, uint32_t all) {
    EXPECT(done > tick_last && done <= all);
    tick_last = done;
    ticks++;
}
static void image(uint8_t *d, uint32_t size, uint32_t seed) { // a header the checks accept, and noise
    for (uint32_t i = 0; i < NEW_SIZE; i++) {
        seed = seed * 1103515245u + 12345u;
        d[i] = i < size ? (uint8_t)(seed >> 16) : 0xFF;
    }
    put32(d + 0x0C, 0x10000155u);
    put32(d + 0x60, 0x51525251u);
    memset(d + 0x64, 0xFF, 0x100 - 0x64); // nothing after the header, as the linker leaves it
    memset(d + 0x2FF00, 0xFF, 256);
}
static uint8_t send(uint32_t size, uint32_t spoil) { // as pc-app/openzoom_app/fwup.py: a sector with the size, then the image
    static uint8_t s[NEW_SIZE + 0x1000u];
    uint8_t        p[8 + CHUNK_MAX] = {0};
    uint32_t       total = size + 0x1000u;
    memset(s, 0xFF, 0x1000);
    put32(s + 4, size);
    memcpy(s + 0x1000, new_, size);
    uint32_t crc = ~crc32_add(0xFFFFFFFFu, s + 4, total - 4u);
    put32(p + 1, total);
    p[5] = 2;
    if (command(0x60, p, 6) != UP_OK) {
        return last_status;
    }
    for (uint32_t at = 0; at < total;) {
        uint32_t n = total - at < CHUNK_MAX ? total - at : CHUNK_MAX;
        put32(p + 1, at);
        memcpy(p + 5, s + at, n);
        EXPECT(command(0x61, p, 5u + n) == UP_OK);
        at += n;
    }
    put32(p + 1, total);
    put32(p + 5, crc ^ spoil);
    return command(0x62, p, 9);
}
static uint8_t install(uint32_t size) {
    uint8_t p[10] = {0, 8, 'I', 'N', 'S', 'T'};
    put32(p + 6, size);
    fwu_size = 0;
    return command(0x63, p, 10);
}
// The module starts: 1 = a firmware runs, 0 = nothing to start (the boot ROM waits for the keyboard).
static int boot(void) {
    for (int n = 0; n < 20; n++) {
        protected_ = 1;
        cut        = -1;
        if (get32(FL_PTR(0x60)) != 0x51525251u) {
            return 0;
        }
        uint32_t size = fwu_begun();
        if (!size) {
            return 1;
        }
        if (!setjmp(off)) {
            fwu_copy(size, 0);
        }
    }
    return 0;
}
static void fresh(void) {
    memset(flash_, 0x5A, sizeof flash_);
    memcpy(flash_, old_, NEW_SIZE);
    protected_ = 1;
    up_from    = FWU_STAGE;
    up_to      = FWU_STAGE + FWU_AREA;
    cut        = -1;
}

int main(void) {
    link_task();
    image(old_, SIZE, 1);
    image(new_, NEW_SIZE, 2);
    for (uint32_t i = 0; i < 72; i++) {
        old_[0x2FF00 + i] = (uint8_t)(i * 5u + 1u); // made-up words
    }
    memcpy(want, new_, NEW_SIZE);
    memcpy(want + 0x2FF00, old_ + 0x2FF00, 256);

    fresh();
    uint8_t q[6] = {0, 9};
    put32(q + 2, SIZE);
    memcpy(want + 0x2FF00, new_ + 0x2FF00, 256); // the sum of what runs counts the words as empty
    memcpy(sector, old_ + 0x2FF00, 256);
    memset(old_ + 0x2FF00, 0xFF, 256);
    uint32_t sum = ~crc32_add(0xFFFFFFFFu, old_, SIZE);
    memcpy(old_ + 0x2FF00, sector, 256);
    memcpy(want + 0x2FF00, old_ + 0x2FF00, 256);
    EXPECT(command(0x63, q, 6) == UP_OK && last_value == sum);
    EXPECT(install(NEW_SIZE) == UP_NO_SESSION); // nothing has come in
    EXPECT(send(NEW_SIZE, 1) == UP_BAD_CHECKSUM && install(NEW_SIZE) == UP_NO_SESSION && protected_);
    radio = 1; // not over Bluetooth
    EXPECT(send(NEW_SIZE, 0) == UP_BAD_REQUEST);
    radio = 0;
    new_[0x60] ^= 1; // not a firmware
    EXPECT(send(NEW_SIZE, 0) == UP_OK && install(NEW_SIZE) == UP_BAD_CHECKSUM);
    new_[0x60] ^= 1;
    EXPECT(send(NEW_SIZE, 0) == UP_OK && install(SIZE) == UP_NO_SESSION); // another size than what came
    EXPECT(!fwu_begun()); // sent but not installed: a restart leaves the old one
    radio = 1;
    EXPECT(install(NEW_SIZE) == UP_BAD_REQUEST);
    radio = 0;
    EXPECT(!memcmp(flash_, old_, NEW_SIZE) && !bad && page == PAGE_UPLOAD);
    EXPECT(install(NEW_SIZE) == UP_OK && fwu_size == NEW_SIZE && protected_ && fwu_begun() == NEW_SIZE);

    static uint8_t ready[sizeof flash_];
    memcpy(ready, flash_, sizeof flash_);
    int r, cuts = 0, dead = 0;
    up_from = 0;
    if (!(r = setjmp(off))) {
        fwu_copy(NEW_SIZE, tick);
    }
    EXPECT(r == RESET && ticks == NEW_SIZE / 0x1000u && tick_last == NEW_SIZE && protected_);
    EXPECT(!memcmp(flash_, want, NEW_SIZE) && !fwu_begun() && boot());
    for (uint32_t i = NEW_SIZE; i < sizeof flash_; i++) { // nothing else has changed
        EXPECT(flash_[i] == ready[i] || (i >= FWU_STAGE && i < FWU_STAGE + 0x1000u));
    }
    for (;; cuts++) { // the power goes at the n-th erase or write
        static volatile int n;
        n = cuts;
        memcpy(flash_, ready, NEW_SIZE);
        memcpy(flash_ + FWU_STAGE, ready + FWU_STAGE, 0x1000);
        cut = n;
        if (!(r = setjmp(off))) {
            fwu_copy(NEW_SIZE, 0);
        }
        if (r == RESET) {
            break;
        }
        if (!boot()) { // only while the first sector is written: 1 erase and 16 writes
            dead++;
            EXPECT(cuts >= (int)(NEW_SIZE / 0x1000u - 1u) * 17 && cuts < (int)(NEW_SIZE / 0x1000u) * 17);
            continue;
        }
        EXPECT(!memcmp(flash_, want, NEW_SIZE) && !fwu_begun());
    }
    EXPECT(cuts == (int)(NEW_SIZE / 0x1000u) * 17 + 1 && dead <= 17);
    // a sector that holds at the third try, and one that never does: the old first sector stays, so it starts and tries again
    memcpy(flash_, ready, sizeof flash_);
    weak_at  = 7;
    weak_for = 40;
    cut      = -1;
    if (!(r = setjmp(off))) {
        fwu_copy(NEW_SIZE, 0);
    }
    EXPECT(r == RESET && !memcmp(flash_, want, NEW_SIZE));
    memcpy(flash_, ready, sizeof flash_);
    weak_for = 1000000;
    if (!(r = setjmp(off))) {
        fwu_copy(NEW_SIZE, 0);
    }
    EXPECT(r == RESET && !memcmp(flash_, old_, 0x1000) && fwu_begun() == NEW_SIZE);
    // the mark of one firmware means nothing to another
    flash_[0x800] ^= 1;
    EXPECT(!fwu_begun());
    EXPECT(!bad);
    printf("ok: %d cuts, %d of them left for the boot ROM\n", cuts, dead);
    return 0;
}
