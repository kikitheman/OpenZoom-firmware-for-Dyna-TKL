// SPDX-License-Identifier: GPL-3.0-or-later
// Animation and theme upload (OpenZoom commands 0x60 to 0x64, docs/screen-animation-format.md and
// docs/screen-themes.md), shared by the screen
// firmware and the PC test (test/upload_host.c). Before including, define:
//   FL_BEGIN() / FL_DONE()    around every flash operation (the firmware: cache off, ROM hook cleared / cache on)
//   FL_ERASE(offset, size)    erase 4 KB sectors; FL_ERASE_BLOCK(offset) erase the 64 KB block at offset
//   FL_WRITE(offset, n, buf)  write; FL_STATUS(value) volatile status write
//   LINK_SPEED(index)         after the answer has left: switch the keyboard link to SPEEDS[index] baud
//   FL_PTR(offset)            const uint8_t * to read flash at offset
//   UP_SHOW()                 (may be left out) draw the upload page, or what changed on it, now: before the answer, because after it the PC sends the
//                             next frame but one, and the receive ring holds no more than the one that has come in already
//   UP_ROOM(), UP_WIDE(on)    (may be left out) bytes the receive ring holds while an upload runs (0x63 n = 15: how many frames the PC may send ahead), and
//                             make it that large (or as small as it was, once so little waits in it)
// and provide send_reply(cmd, status, value) (with OZ_FWUP also send_sums(cmd, status, value, data, n): the same with n more bytes), play_stats(), play_counts(), uint32_t ms_now and uint8_t page, page_change, oza_ok,
// theme_changed.
#include <stdint.h>

#define PAGE_UPLOAD 0xFFu // the page variable while an upload runs (0 status, 1 picture, 2 and up: the theme's pages)
#define PAGE_IS_THEME(p) ((p) != 1u && (p) != PAGE_UPLOAD)

#ifndef FL_SLOW // the flash set-up for repeats, and back (screen.c)
#define FL_SLOW() ((void)0)
#define FL_FAST() ((void)0)
#endif
#ifndef UP_SHOW
#define UP_SHOW() ((void)0)
#endif
#ifndef UP_FAR // for what runs once in a while (screen.c: behind the first 192 KB, which are full)
#define UP_FAR
#endif
#ifndef UP_ROOM
#define UP_ROOM() 512u
#define UP_WIDE(on) ((void)0)
#endif
#define SECTOR 0x1000UL
// The flash, 16 MB: the firmware to 0x200000, a new one on its way (fwup.h) to 0x400000, the animation, one theme with its fonts; from 0xFF0000 on the
// stock dial record (0xFFA000) and our key store (ble_key_store.h), never touched here. Of the stock firmware's pictures nothing is left: a full backup has them.
#define OZA_ADDR 0x400000UL
#define OZA_AREA 0x2B0000UL   // up to 0x6B0000
#define THEME_ADDR 0x6B0000UL
#define THEME_AREA 0x940000UL // up to 0xFF0000: 9.25 MB
#define OZA_OLD 0xB40000UL    // where both were before 2026-12-25: what is stored there is still shown until something new comes
#define THEME_OLD 0xDF0000UL
#define THEME_OLD_AREA 0x200000UL
#define BLOCK 0x10000UL
#define FWU_STAGE 0x200000UL // OZ_FWUP (fwup.h)
#define FWU_AREA 0x200000UL  // so a firmware may have 2 MB less a sector
#define FWU_MAGIC 0x3155574FUL // "OWU1"

// The flash keeps all blocks protected (status register 1 = 0x7C). A volatile status write lifts the protection
// until the next power-up or the matching write back (status 2 = 0x02 keeps quad mode), the same values the
// keyboard's boot-loader tests use (zd_screen_rom.c).
#define SR_UNPROTECT 0x0200u
#define SR_PROTECT 0x027Cu

static uint32_t get32(const uint8_t *p) {
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

__attribute__((noinline)) static void flash_protect(int on) {
    FL_BEGIN();
    FL_STATUS(on ? SR_PROTECT : SR_UNPROTECT);
    FL_DONE();
}

__attribute__((noinline)) static int same(const uint8_t *flash, const uint8_t *ram, uint32_t n) {
    while (n--) {
        if (*flash++ != *ram++) {
            return 0;
        }
    }
    return 1;
}

// Seen on the module (2026-12-18): about once in 2 to 3 MB a chunk did not read back as written. Which of the two went
// wrong is not known, so both are counted (command 0x63 n = 7) and repeated: read again, then write the same bytes again
// (NOR flash: writing the same data twice is harmless, bits only go from 1 to 0).
#define STORE_TRIES 4
static uint16_t store_again[2]; // since the start: read again, written again

// Erases sectors from *erased_to (a sector-aligned flash offset, advanced here) up to the end of the write, then
// writes and reads back. offset and buf are 8-byte aligned, n is a multiple of 8. Runs from RAM: the
// flash cannot be read while it erases or writes, so the cache is off meanwhile and invalidated afterwards.
__attribute__((noinline)) static int flash_store(uint32_t offset, const uint8_t *buf, uint32_t n, uint32_t *erased_to) {
#ifdef OZ_FWUP // a new firmware on its way (fwup.h)
    if (offset >= FWU_STAGE && offset < FWU_STAGE + FWU_AREA && n <= FWU_STAGE + FWU_AREA - offset &&
        (!erased_to || (*erased_to >= FWU_STAGE && *erased_to <= FWU_STAGE + FWU_AREA && !(*erased_to & (SECTOR - 1u))))) {
    } else
#endif
    if (offset < OZA_ADDR || n > THEME_ADDR + THEME_AREA - OZA_ADDR || offset + n > THEME_ADDR + THEME_AREA ||
        (erased_to && (*erased_to < OZA_ADDR || *erased_to > THEME_ADDR + THEME_AREA || (*erased_to & (SECTOR - 1u))))) {
        return 0; // only the animation and theme areas (and that one) are ever erased or written
    }
    int ok = 1;
    FL_BEGIN();
    while (erased_to && *erased_to < offset + n) {
        uint32_t area_end = *erased_to < THEME_ADDR ? OZA_ADDR + OZA_AREA : THEME_ADDR + THEME_AREA;
#ifdef OZ_FWUP
        area_end = *erased_to < OZA_ADDR ? FWU_STAGE + FWU_AREA : area_end;
#endif
        if ((*erased_to & (BLOCK - 1u)) == 0 && *erased_to + BLOCK <= area_end) {
            FL_ERASE_BLOCK(*erased_to); // about 5 times faster per byte than 4 KB sectors
            *erased_to += BLOCK;
        } else {
            FL_ERASE(*erased_to, SECTOR);
            *erased_to += SECTOR;
        }
    }
    if (n) {
        for (uint32_t i = 0;; i++) { // even rounds write, odd ones only read again
            if (!(i & 1u)) {
                FL_WRITE(offset, n, buf);
            }
            ok = same(FL_PTR(offset), buf, n);
            if (ok || i == 2u * STORE_TRIES - 1u) {
                break;
            }
            store_again[i & 1u]++;
            FL_SLOW();
        }
        FL_FAST();
    }
    FL_DONE();
    return ok;
}

// ---------------------------------------------------------------- animation upload (OpenZoom commands)

#define OZA_MAGIC 0x31415A4FUL   // "OZA1"
#define THEME_MAGIC_WORD 0x31545A4FUL // "OZT1"
#define CHUNK_MAX 448u

enum { UP_OK, UP_BAD_REQUEST, UP_WRONG_OFFSET, UP_FLASH_FAILED, UP_BAD_CHECKSUM, UP_NO_SESSION };

static struct {
    uint8_t  active, target; // target 0 = animation, 1 = theme
    uint8_t  theme_gone;     // the theme's header was erased since the last stop, by this upload or by one that was given up for it
    uint32_t base, area;     // where it goes
    uint32_t total, next, erased, crc, last_off, last_len, at;
} up;

static uint8_t  up_cmd;                  // command waiting for the main loop (0 = none)
static uint16_t up_len;                  // its payload length
static uint32_t up_buf[(CHUNK_MAX + 16u) / 4u] __attribute__((aligned(8))); // its payload
static uint8_t  up_progress_dirty;

static const uint32_t crc_nibble[16] = {
    0x00000000, 0x1DB71064, 0x3B6E20C8, 0x26D930AC, 0x76DC4190, 0x6B6B51F4, 0x4DB26158, 0x5005713C,
    0xEDB88320, 0xF00F9344, 0xD6D6A3E8, 0xCB61B38C, 0x9B64C2B0, 0x86D3D2D4, 0xA00AE278, 0xBDBDF21C,
};
#ifndef TH_CODE
#define TH_CODE // the PC test
#endif
TH_CODE __attribute__((noinline)) static uint32_t crc32_add(uint32_t crc, const uint8_t *p, uint32_t n) { // CRC-32 (zlib), running form
    while (n--) {
        crc ^= *p++;
        crc = (crc >> 4) ^ crc_nibble[crc & 15u];
        crc = (crc >> 4) ^ crc_nibble[crc & 15u];
    }
    return crc;
}


// Keyboard link speed (command 0x64): 0 = 115200, 1 = 460800, 2 = 921600 baud. The keyboard marks the frame
// (third payload byte A5) when it can follow; without the mark the screen stays where it is. Back to 115200 after
// 3 s without an upload command (link_task), on both ends.
static uint8_t  link_speed;
static uint32_t link_at;

static void link_task(void) {
    if (!up.active) {
        (void)UP_WIDE(0);
    }
    if (link_speed && ms_now - link_at > 3000u) {
        link_speed = 0;
        LINK_SPEED(0);
    }
}

static void upload_stop(uint8_t back_to_page) {
    flash_protect(1);
    if (up.theme_gone) {
        up.theme_gone = 0;
        theme_changed = 1; // gone or new: look again
    }
    up.active   = 0;
    page        = back_to_page;
    page_change = 1;
}

// begin: 00 total(4) [target]; an older PC app sends no target (animation).
__attribute__((noinline)) static uint8_t upload_begin(const uint8_t *p, uint16_t n, uint32_t *value) {
    uint32_t total  = get32(p + 1);
    uint8_t  target = n >= 6 ? p[5] : 0;
    uint32_t base = target == 1 ? THEME_ADDR : OZA_ADDR, area = target == 1 ? THEME_AREA : OZA_AREA;
#ifdef OZ_FWUP
    if (target == 2 && FWU_ALLOWED()) {
        base   = FWU_STAGE;
        area   = FWU_AREA;
    } else
#endif
    if (target > 1) {
        return UP_BAD_REQUEST;
    }
    if (total < 64u || total > area - 8u) {
        return UP_BAD_REQUEST;
    }
    flash_protect(0);
    if (target == 0) {
        oza_ok = 0;
    }
    up.theme_gone |= target == 1;
    FL_BEGIN();
    FL_ERASE(base, SECTOR); // the old header goes first: a broken upload is never used
    uint32_t first = get32(FL_PTR(base));
    if (target == 1 && get32(FL_PTR(THEME_OLD)) == THEME_MAGIC_WORD) {
        FL_ERASE(THEME_OLD, SECTOR); // the theme from before the areas moved: it would come back whenever an upload is stopped
    }
    FL_DONE();
    if (first != 0xFFFFFFFFu) {
        upload_stop(up.active ? 0 : page);
        return UP_FLASH_FAILED;
    }
    up.active   = 1;
    up.target   = target;
    up.base     = base;
    up.area     = area;
    up.total    = total;
    up.next     = 0;
    up.erased   = base + SECTOR;
    up.crc      = 0xFFFFFFFFu;
    up.last_len = 0;
    up.at       = ms_now;
    page        = PAGE_UPLOAD;
    page_change = 1;
    *value      = 0;
    return UP_OK;
}

#ifdef OZ_FWUP
#define UP_CODE TH_CODE // from the flash: the RAM is full, and this one only calls what works on the flash
#else
#define UP_CODE __attribute__((noinline))
#endif
UP_CODE static uint8_t upload_write(const uint8_t *p, uint32_t n, uint32_t *value) {
    *value = up.next;
    if (!up.active) {
        return UP_NO_SESSION;
    }
    uint32_t off = get32(p + 1), len = n - 5u;
    if (len == 0 || len > CHUNK_MAX || (off & 7u)) {
        return UP_BAD_REQUEST;
    }
    if (up.last_len && off == up.last_off && len == up.last_len) {
        return UP_OK; // the same chunk again: its answer was lost
    }
    if (off != up.next) {
        return UP_WRONG_OFFSET;
    }
    uint32_t padded = (len + 7u) & ~7u;
    if (off + len > up.total || off + padded > up.area) {
        return UP_BAD_REQUEST;
    }
    // Checksum first: the data is then moved to the start of the same buffer (p and b are both up_buf).
    uint32_t skip = off < 4u ? (4u - off < len ? 4u - off : len) : 0u; // the magic word is not in the checksum
    uint32_t crc  = crc32_add(up.crc, p + 5 + skip, len - skip);
    uint8_t *b    = (uint8_t *)up_buf;
    for (uint32_t i = 0; i < padded; i++) {
        b[i] = i < len ? p[5 + i] : 0xFF; // moves left: each byte is read before it is overwritten
    }
    for (uint32_t i = off; i < 4u && i < off + len; i++) {
        b[i - off] = 0xFF; // the magic word is written last, by the end command
    }
    if (!flash_store(up.base + off, b, padded, &up.erased)) {
        upload_stop(0);
        return UP_FLASH_FAILED;
    }
    up.crc      = crc;
    up.next     = off + len;
    up.last_off = off;
    up.last_len = len;
    up.at       = ms_now;
    up_progress_dirty = 1;
    *value      = up.next;
    return UP_OK;
}

__attribute__((noinline)) static uint8_t upload_end(const uint8_t *p, uint32_t *value) {
    *value = up.next;
    if (!up.active) {
        return UP_NO_SESSION;
    }
    if (get32(p + 1) != up.total || up.next != up.total) {
        return UP_WRONG_OFFSET;
    }
    if (~up.crc != get32(p + 5)) {
        upload_stop(0);
        return UP_BAD_CHECKSUM;
    }
    uint32_t *b     = up_buf;
    uint32_t  magic = up.target == 1 ? THEME_MAGIC_WORD : OZA_MAGIC;
#ifdef OZ_FWUP
    magic = up.target == 2 ? FWU_MAGIC : magic;
#endif
    b[0]            = magic;
    b[1]            = 0xFFFFFFFFu;
    FL_BEGIN();
    FL_WRITE(up.base, 8, (const uint8_t *)b);
    int ok = get32(FL_PTR(up.base)) == magic;
    FL_DONE();
#ifdef OZ_FWUP
    if (up.target == 2 && ok) { // the page stays: the PC says "install" next (or nothing: screen.c, up_left)
        flash_protect(1);
        up.active = 0;
        up.at     = ms_now;
        return UP_OK;
    }
#endif
    upload_stop(up.target == 1 ? 0 : 1); // a new theme shows on the status page, an animation on the picture page
    return ok ? UP_OK : UP_FLASH_FAILED;
}

#ifdef OZ_FWUP
#include "fwup.h"
static uint32_t fwu_size FWU_BSS; // a checked firmware waits for the main loop to copy it
#endif

// Deletes the animation or the theme: the first block goes, and that of one from before the areas moved, unless a new theme lies there by now.
UP_FAR static uint8_t area_delete(int theme) {
    uint32_t base = theme ? THEME_ADDR : OZA_ADDR, old = theme ? THEME_OLD : OZA_OLD, at = base;
    flash_protect(0);
    (void)flash_store(base + SECTOR, 0, 0, &at); // writes nothing, only erases up to there
    uint32_t end = get32(FL_PTR(THEME_ADDR)) == THEME_MAGIC_WORD ? THEME_ADDR + get32(FL_PTR(THEME_ADDR + 4u)) : 0u;
    if (end <= old && get32(FL_PTR(old)) == (theme ? THEME_MAGIC_WORD : OZA_MAGIC)) {
        at = old;
        (void)flash_store(old + SECTOR, 0, 0, &at);
    }
    flash_protect(1);
    return get32(FL_PTR(base)) == 0xFFFFFFFFu ? UP_OK : UP_FLASH_FAILED;
}

UP_CODE static void upload_command(void) { // main loop only: never while the display is being drawn
    const uint8_t *p     = (const uint8_t *)up_buf;
    uint8_t        cmd   = up_cmd;
    uint32_t       value = 0;
    uint8_t        status;
    up_cmd  = 0;
    link_at = ms_now;
    if (cmd == 0x64 && up_len >= 3) {
        uint8_t want = p[1];
        status       = (want <= 2 && p[2] == 0xA5) ? UP_OK : UP_BAD_REQUEST;
        send_reply(cmd, status, 0);
        if (status == UP_OK && want != link_speed) {
            link_speed = want;
            LINK_SPEED(want);
        }
        return;
    }
    if (cmd == 0x60 && up_len >= 5) {
        status = upload_begin(p, up_len, &value);
        if (status == UP_OK) {
            (void)UP_WIDE(1); // before the answer: the PC sends ahead from then on
        }
    } else if (cmd == 0x61 && up_len >= 6) {
        status = upload_write(p, up_len, &value);
    } else if (cmd == 0x62 && up_len >= 9) {
        status = upload_end(p, &value);
    } else if (cmd == 0x63 && up_len >= 2 && (p[1] == 0 || p[1] == 4)) { // query: area size (4: themes)
        status = UP_OK;
        value  = p[1] ? THEME_AREA : OZA_AREA;
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 5) { // playback timing: average | worst << 16 (0.1 ms)
        status = UP_OK;
        value  = play_stats();
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 6) { // frames measured | frames late << 16
        status = UP_OK;
        value  = play_counts();
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 7) { // chunks read again | chunks written again << 16, since the start
        status = UP_OK;
        value  = store_again[0] | (uint32_t)store_again[1] << 16;
#ifdef OZ_FWUP
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 8) {
        uint32_t size = up_len >= 10 ? get32(p + 6) : 0u; // p is the buffer that is used meanwhile
        status        = fwu_arm(p, up_len);
        fwu_size      = status == UP_OK ? size : 0u;
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 9) {
        status = fwu_which(p, up_len, &value);
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 13) {
        uint8_t  sums[4u * FWU_SUMS];
        uint32_t n = 0;
        status     = fwu_sums(p, up_len, sums, &n);
        if (status == UP_OK) {
            send_sums(cmd, status, p[2] | (uint32_t)p[3] << 8, sums, n);
            return;
        }
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 14) {
        status = fwu_take(p, up_len, &value);
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 10) { // are there radio words to keep?
        status = UP_OK;
        value  = get32(FL_PTR(FWU_WORDS)) != 0xFFFFFFFFu;
#endif
#ifdef TH_FILM
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 11) { // films as backgrounds: what it plays (1: OZF1; 2: live parts over it as well, OZP1; 3: live 3D objects, OZS1) | bit 31: this module can (its PSRAM works)
        status = UP_OK;
#ifdef TH_SCENE
        value  = 3u | (uint32_t)(FM_OK() != 0) << 31;
#else
        value  = 2u | (uint32_t)(FM_OK() != 0) << 31;
#endif
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 12) { // the last step with a new picture | without one << 16, in 0.01 ms
        status = UP_OK;
        value  = fm.work | (uint32_t)fm.dots << 16;
#endif
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 15) { // room for frames that come in while one is stored or a block is erased
        status = UP_OK;
        value  = UP_ROOM();
    } else if (cmd == 0x63 && up_len >= 2 && p[1] == 1) { // cancel the upload
        status = up.active ? UP_OK : UP_NO_SESSION;
        if (up.active) {
            upload_stop(0);
        }
    } else if (cmd == 0x63 && up_len >= 2 && (p[1] == 2 || p[1] == 3) && !up.active) { // delete (3: the theme)
        status = area_delete(p[1] == 3);
        if (p[1] == 3) {
            theme_changed = 1;
            page_change  |= PAGE_IS_THEME(page);
        } else {
            oza_ok      = 0;
            page_change |= page == 1;
        }
    } else {
        status = UP_BAD_REQUEST;
    }
    if (up.active && status == UP_OK && cmd <= 0x61) {
        UP_SHOW();
    }
    send_reply(cmd, status, value);
}
