// SPDX-License-Identifier: GPL-3.0-or-later
// PC test for the screen firmware's upload commands (oza_upload.h, the same code the firmware runs), against a
// simulated 16 MB NOR flash: erase sets 4 KB to FF, write can only clear bits, both do nothing while the
// volatile status protects the chip (as on the module, status 1 = 0x7C). Any erase or write outside the
// animation area fails the test.
// Usage: upload_host image.oza crc32hex      (pc-app/tests/test_oza.py builds and runs it)
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define OZA_FROM 0x400000u // written here as numbers on purpose: they must be those of oza_upload.h
#define THEME_FROM 0x6B0000u
#define OLD_OZA 0xB40000u
#define OLD_THEME 0xDF0000u

static uint8_t *flash;
static int      protected_ = 1, outside, ops;
static uint32_t ms_now;
static uint8_t  page, page_change, oza_ok, theme_changed;
static uint32_t play_stats(void) { return 0x01F40190u; }
static uint32_t play_counts(void) { return 0x00030064u; }
static uint8_t  last_cmd, last_status, link_now;
static int      link_switches;
static uint32_t last_value;

static void send_reply(uint8_t cmd, uint8_t status, uint32_t value) {
    last_cmd    = cmd;
    last_status = status;
    last_value  = value;
}
static void check_area(uint32_t off, uint32_t n) {
    if (off < OZA_FROM || off + n > 0xFF0000u) { // animation and theme areas; never the dial record
        outside++;
    }
}
static void fl_erase(uint32_t off, uint32_t size) {
    off &= ~0xFFFu;
    check_area(off, size);
    if (!protected_) {
        memset(flash + off, 0xFF, size);
    }
    ops++;
}
static int      weak_every, weak_n; // every so many writes one does not hold completely
static void fl_write(uint32_t off, uint32_t n, const uint8_t *buf) {
    int weak = weak_every && ++weak_n % weak_every == 0;
    check_area(off, n);
    if (((uintptr_t)buf | off | n) & 7u) {
        outside++; // the ROM routine copies 8 bytes at a time: keep everything 8-aligned
    }
    if (!protected_) {
        for (uint32_t i = 0; i < n; i++) {
            flash[off + i] &= weak && i >= n / 2u ? 0xFF : buf[i];
        }
    }
    ops++;
}

#define FL_BEGIN() ((void)0)
#define FL_DONE() ((void)0)
#define FL_ERASE(offset, size) fl_erase((offset), (size))
#define FL_ERASE_BLOCK(offset) (((offset)&0xFFFFu) ? (void)(outside++) : fl_erase((offset), 0x10000u))
#define LINK_SPEED(index) (link_switches++, link_now = (index))
#define FL_WRITE(offset, n, buf) fl_write((offset), (n), (buf))
#define FL_STATUS(value) (protected_ = ((value)&0x7C) != 0)
#define FL_PTR(offset) ((const uint8_t *)flash + (offset))
#include "../oza_upload.h"

static uint8_t command(uint8_t cmd, const uint8_t *payload, uint16_t n) { // as handle_frame + the main loop
    memcpy(up_buf, payload, n);
    up_cmd = cmd;
    up_len = n;
    upload_command();
    if (last_cmd != cmd) {
        printf("no answer to %02x\n", cmd);
        exit(10);
    }
    return last_status;
}
static void put32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
    p[2] = (uint8_t)(v >> 16);
    p[3] = (uint8_t)(v >> 24);
}
#define EXPECT(cond)                                     \
    do {                                                 \
        if (!(cond)) {                                   \
            printf("line %d: %s\n", __LINE__, #cond); \
            return 1;                                    \
        }                                                \
    } while (0)

static int run(const uint8_t *img, uint32_t total, uint32_t crc, int bad_crc) {
    uint8_t p[8 + CHUNK_MAX];
    memset(flash + OZA_FROM, 0x00, 0x2000); // an old animation is there
    p[0] = 0;
    put32(p + 1, total);
    EXPECT(command(0x60, p, 5) == UP_OK && page == PAGE_UPLOAD && !protected_);
    EXPECT(flash[OZA_FROM] == 0xFF); // the old header is gone at once
    uint32_t off = 0;
    int      n_chunks = 0;
    while (off < total) {
        uint32_t len = total - off < CHUNK_MAX ? total - off : CHUNK_MAX;
        put32(p + 1, off);
        memcpy(p + 5, img + off, len);
        if (off < 4) {
            memset(p + 5, 0xFF, 4 - off); // the PC sends FF in place of the magic
        }
        EXPECT(command(0x61, p, (uint16_t)(5 + len)) == UP_OK && last_value == off + len);
        if (n_chunks == 3) { // answer lost: the PC sends the same chunk again
            EXPECT(command(0x61, p, (uint16_t)(5 + len)) == UP_OK && last_value == off + len);
            put32(p + 1, off + 8); // and a wrong offset is refused with the expected one
            EXPECT(command(0x61, p, (uint16_t)(5 + len)) == UP_WRONG_OFFSET && last_value == off + len);
        }
        off += len;
        n_chunks++;
    }
    put32(p + 1, total);
    put32(p + 5, bad_crc ? crc ^ 1u : crc);
    uint8_t st = command(0x62, p, 9);
    EXPECT(protected_);
    if (bad_crc) {
        EXPECT(st == UP_BAD_CHECKSUM && flash[OZA_FROM] == 0xFF && page == 0);
        return 0;
    }
    EXPECT(st == UP_OK && page == 1 && page_change);
    EXPECT(memcmp(flash + OZA_FROM, img, total) == 0);
    p[1] = 0;
    EXPECT(command(0x63, p, 2) == UP_OK && last_value == OZA_AREA);
    return 0;
}

// A theme (target 1) goes to its own area only: the animation and the stock dial record at 0xFFA000 stay.
static int theme_test(const uint8_t *anim, uint32_t anim_total) {
    static uint8_t th[THEME_AREA - 8u]; // the largest one
    uint8_t        p[8 + CHUNK_MAX];
    uint32_t       total = sizeof th, crc = 0xFFFFFFFFu;
    for (uint32_t i = 0; i < total; i++) {
        th[i] = (uint8_t)(i * 7u + (i >> 9));
    }
    put32(th, 0x31545A4Fu);
    crc     = ~crc32_add(crc, th + 4, total - 4);
    p[0]    = 0;
    put32(p + 1, total);
    p[5] = 1;
    EXPECT(command(0x60, p, 6) == UP_OK && page == PAGE_UPLOAD);
    for (uint32_t off = 0; off < total;) {
        uint32_t len = total - off < CHUNK_MAX ? total - off : CHUNK_MAX;
        put32(p + 1, off);
        memcpy(p + 5, th + off, len);
        if (off < 4) {
            memset(p + 5, 0xFF, 4 - off);
        }
        EXPECT(command(0x61, p, (uint16_t)(5 + len)) == UP_OK);
        off += len;
    }
    theme_changed = 0;
    put32(p + 1, total);
    put32(p + 5, crc);
    EXPECT(command(0x62, p, 9) == UP_OK && page == 0 && theme_changed && protected_);
    EXPECT(memcmp(flash + THEME_FROM, th, total) == 0);
    EXPECT(memcmp(flash + OZA_FROM, anim, anim_total) == 0);
    for (uint32_t i = 0xFF0000u; i < 0x1000000u; i++) {
        EXPECT(flash[i] == 0x3C);
    }
    p[1] = 4;
    EXPECT(command(0x63, p, 2) == UP_OK && last_value == THEME_AREA);
    p[1] = 5; // playback timing queries
    EXPECT(command(0x63, p, 2) == UP_OK && last_value == 0x01F40190u);
    p[1] = 6;
    EXPECT(command(0x63, p, 2) == UP_OK && last_value == 0x00030064u);
    p[1] = 3; // delete the theme: its header goes, the animation stays
    theme_changed = 0;
    EXPECT(command(0x63, p, 2) == UP_OK && flash[THEME_FROM] == 0xFF && theme_changed);
    EXPECT(memcmp(flash + OZA_FROM, anim, anim_total) == 0);
    put32(p + 1, THEME_AREA); // too large for the theme area
    p[5] = 1;
    EXPECT(command(0x60, p, 6) == UP_BAD_REQUEST);
    p[5] = 2; // no such target
    put32(p + 1, 1000);
    EXPECT(command(0x60, p, 6) == UP_BAD_REQUEST);
    p[5] = 1; // a theme upload is given up without a word (the app was closed) and a picture is sent: the erased theme is still noticed
    EXPECT(command(0x60, p, 6) == UP_OK);
    p[5]          = 0;
    theme_changed = 0;
    EXPECT(command(0x60, p, 6) == UP_OK);
    p[1] = 1;
    EXPECT(command(0x63, p, 2) == UP_OK && theme_changed);
    theme_changed = 0; // and only once
    put32(p + 1, 1000);
    EXPECT(command(0x60, p, 6) == UP_OK);
    p[1] = 1;
    EXPECT(command(0x63, p, 2) == UP_OK && !theme_changed);
    memcpy(flash + OZA_FROM, anim, anim_total);
    return 0;
}

// What was stored before the areas moved: deleting takes it away as well, but never a piece out of a new theme that lies there by now.
static int old_areas_test(void) {
    uint8_t p[2] = {0, 3};
    protected_   = 0;
    memset(flash + OLD_THEME, 0xFF, 0x1000);
    memset(flash + OLD_OZA, 0xFF, 0x1000);
    put32(flash + OLD_THEME, 0x31545A4Fu);
    put32(flash + OLD_OZA, 0x31415A4Fu);
    protected_ = 1;
    EXPECT(command(0x63, p, 2) == UP_OK && get32(flash + OLD_THEME) == 0xFFFFFFFFu && get32(flash + OLD_OZA) == 0x31415A4Fu && protected_);
    p[1] = 2;
    EXPECT(command(0x63, p, 2) == UP_OK && get32(flash + OLD_OZA) == 0xFFFFFFFFu && protected_);
    put32(flash + THEME_FROM, 0x31545A4Fu); // a theme of 6 MB: its bytes look like the start of an animation
    put32(flash + THEME_FROM + 4, 0x600000u);
    put32(flash + OLD_OZA, 0x31415A4Fu);
    EXPECT(command(0x63, p, 2) == UP_OK && get32(flash + OLD_OZA) == 0x31415A4Fu && get32(flash + THEME_FROM) == 0x31545A4Fu);
    put32(flash + THEME_FROM + 4, 0x100000u); // a small one: what is left there belongs to nobody
    EXPECT(command(0x63, p, 2) == UP_OK && get32(flash + OLD_OZA) == 0xFFFFFFFFu && get32(flash + THEME_FROM) == 0x31545A4Fu);
    return 0;
}

int main(int argc, char **argv) {
    if (argc != 3) {
        return 2;
    }
    static uint8_t img[0x4B0000];
    FILE          *f = fopen(argv[1], "rb");
    if (!f) {
        return 2;
    }
    uint32_t total = (uint32_t)fread(img, 1, sizeof(img), f);
    fclose(f);
    uint32_t crc = (uint32_t)strtoul(argv[2], 0, 16);
    flash        = malloc(0x1000000);
    memset(flash, 0xFF, 0x1000000);
    memset(flash, 0x5A, OZA_FROM); // everything below the area must stay as it is
    memset(flash + THEME_FROM, 0x3C, 0x950000); // and everything after it (themes, stock dial record)
    if (run(img, total, crc, 1) || run(img, total, crc, 0)) {
        return 1;
    }
    for (uint32_t i = 0; i < OZA_FROM; i++) {
        if (flash[i] != 0x5A) {
            printf("changed outside the area at %x\n", i);
            return 1;
        }
    }
    for (uint32_t i = THEME_FROM; i < 0x1000000u; i++) {
        if (flash[i] != 0x3C) {
            printf("changed after the area at %x\n", i);
            return 1;
        }
    }
    uint8_t sp[3] = {0, 2, 0}; // speed without the keyboard's mark: refused, no switch
    if (command(0x64, sp, 3) != UP_BAD_REQUEST || link_switches) {
        return 1;
    }
    sp[2] = 0xA5; // with the mark: switched once
    if (command(0x64, sp, 3) != UP_OK || link_now != 2 || link_switches != 1) {
        return 1;
    }
    ms_now += 3001;
    link_task(); // 3 s without upload commands: back to 115200
    if (link_now != 0 || link_switches != 2) {
        return 1;
    }
    if (theme_test(img, total)) {
        return 1;
    }
    uint8_t q[2] = {0, 7};
    if (command(0x63, q, 2) != UP_OK || last_value != 0) { // nothing had to be repeated so far
        return 1;
    }
    weak_every = 7; // writes that do not hold: repeated, and the data is still exact
    if (run(img, total, crc, 0) || command(0x63, q, 2) != UP_OK || !(last_value >> 16)) {
        return 1;
    }
    weak_every = 1; // a flash that never holds: refused
    uint8_t w[13] = {0};
    put32(w + 1, 1000);
    if (command(0x60, w, 5) != UP_OK) {
        return 1;
    }
    put32(w + 1, 0);
    if (command(0x61, w, 13) != UP_FLASH_FAILED || !protected_) {
        return 1;
    }
    weak_every = 0;
    uint8_t p[2] = {0, 2}; // delete
    if (command(0x63, p, 2) != UP_OK || flash[OZA_FROM] != 0xFF || !protected_) {
        return 1;
    }
    if (old_areas_test()) {
        return 1;
    }
    if (outside) {
        printf("%d operations outside the area or unaligned\n", outside);
        return 1;
    }
    printf("ok, %d flash operations\n", ops);
    return 0;
}
