// SPDX-License-Identifier: GPL-3.0-or-later
// Storage and transfer of the theme picture's LED frames, see zd_themelight.h.
#include <string.h>
#include <hal.h>
#include "zd_themelight.h"
#include "zd_trace.h"

// 20 KB at 0x08034000: above the space the linker gives the code (208 KB, ld/zoom_dyna_AT32F405xC.ld), below the settings (sector 120).
#define TL_SECTOR 104
#define TL_SECTORS 10
#define TL_SECTOR_BYTES 2048u
#define TL_OFFSET (TL_SECTOR * TL_SECTOR_BYTES)
#define TL_FLASH ((const uint8_t *)(0x08000000u + TL_OFFSET))
#define TL_CHUNK 256u
#define TL_STEP_MS 10  // between two steps of storing
#define TL_QUIET_MS 400 // no step this soon after a key: erasing a sector holds the processor for some ms

_Static_assert(ZD_TL_BLOCK <= TL_SECTORS * TL_SECTOR_BYTES, "theme frames do not fit their flash area");
_Static_assert(TL_SECTOR + TL_SECTORS <= WEAR_LEVELING_EFL_FIRST_SECTOR, "theme frames overlap the settings");
_Static_assert(ZD_TL_LEDS == RGB_MATRIX_LED_COUNT, "LED count");

static uint8_t buf[ZD_TL_BLOCK] __attribute__((aligned(4)));
static const uint8_t *cur;      // what plays
static bool     flash_ok;       // the flash holds a good loop
static bool     open;           // between begin and commit
static uint16_t step;           // storing: 0 = idle, 1..TL_SECTORS erase, then program
static uint32_t step_at;

void zd_themelight_load(void) {
    flash_ok = zd_tl_valid(TL_FLASH);
    cur      = flash_ok ? TL_FLASH : NULL;
}

const uint8_t *zd_themelight(void) {
    return cur;
}

static uint32_t used(void) {
    return (ZD_TL_HEAD + zd_tl_count(buf) * ZD_TL_FRAME + 3u) & ~3u;
}

static bool do_step(void) { // false = flash error
    BaseFlash *fl = (BaseFlash *)&EFLD1;
    bool       ok = eflStart(&EFLD1, NULL) == HAL_RET_SUCCESS;
    if (ok && step <= TL_SECTORS) {
        flash_error_t e = flashStartEraseSector(fl, TL_SECTOR + step - 1u);
        ok = e == FLASH_NO_ERROR && flashWaitErase(fl) == FLASH_NO_ERROR;
        step++;
    } else if (ok) {
        // The first chunk holds the header and is written last: a loop that was cut off by a power loss never looks valid.
        uint32_t chunks = (used() + TL_CHUNK - 1u) / TL_CHUNK;
        uint32_t k      = step - TL_SECTORS; // 1..chunks
        uint32_t at     = (k < chunks ? k : 0) * TL_CHUNK;
        uint32_t n      = used() - at < TL_CHUNK ? used() - at : TL_CHUNK;
        ok = flashProgram(fl, TL_OFFSET + at, n, &buf[at]) == FLASH_NO_ERROR;
        step++;
        if (ok && k >= chunks) {
            step     = 0;
            flash_ok = memcmp(TL_FLASH, buf, used()) == 0;
        }
    }
    eflStop(&EFLD1);
    return ok;
}

void zd_themelight_task(void) {
    if (!step || timer_elapsed32(step_at) < TL_STEP_MS || last_matrix_activity_elapsed() < TL_QUIET_MS) return;
    uint32_t t0 = zd_cyc();
    if (!do_step()) step = 0; // it keeps playing from RAM; the next theme tries again
    zd_stall_since(ZD_STALL_EEPROM, t0);
    step_at = timer_read32();
}

bool zd_themelight_get(uint8_t sub, uint8_t *out) {
    if (sub != 0) return false;
    memset(out, 0, 11);
    out[0] = 1;
    out[1] = ZD_TL_FRAMES;
    out[2] = ZD_TL_LEDS;
    if (cur) memcpy(&out[3], &cur[5], 7);
    out[10] = flash_ok && !step;
    return true;
}

bool zd_themelight_set(uint8_t sub, const uint8_t *in) {
    switch (sub) {
        case 1:
            if (!in[0] || in[0] > ZD_TL_FRAMES || !(in[1] | in[2])) return false;
            if (step > 0) flash_ok = false; // storing was under way: the flash is half written
            step = 0;
            cur  = flash_ok ? TL_FLASH : NULL; // never play the buffer while it fills
            memcpy(buf, (const uint8_t[]){'O', 'Z', 'T', 'L', 1}, 5);
            memcpy(&buf[5], in, 7);
            memset(&buf[12], 0, ZD_TL_HEAD - 12u);
            open = true;
            return true;
        case 2: {
            uint32_t at = in[0] | (uint32_t)in[1] << 8, end = zd_tl_count(buf) * ZD_TL_FRAME;
            if (!open || at >= end) return false;
            memcpy(&buf[ZD_TL_HEAD + at], &in[2], end - at < 26u ? end - at : 26u);
            return true;
        }
        case 3:
            if (!open || !zd_tl_valid(buf)) return false;
            open     = false;
            cur      = buf;
            flash_ok = false;
            step     = 1;
            step_at  = timer_read32();
            return true;
        default:
            return false;
    }
}
