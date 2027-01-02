// SPDX-License-Identifier: GPL-3.0-or-later
// Switch health, see zd_health.h and zd_health_core.h.
#include <hal.h>
#include "quantum.h"
#include "zd_health.h"
#include "zd_health_core.h"
#include "zd_smart.h"
#include "zd_taphold.h"
#include "zd_trace.h"

#define CELLS (MATRIX_ROWS * MATRIX_COLS)
// 4 KB at 0x0803B000: between the battery log (zd_batlog.c, sectors 114-117) and the settings (sector 120).
#define HL_FIRST 118
#define HL_OFFSET (HL_FIRST * ZH_SECTOR)
#define HL_FLASH ((const uint8_t *)(0x08000000u + HL_OFFSET))
#define HL_EVERY_MS (60UL * 60UL * 1000UL) // at most one copy an hour: the flash lasts for a lifetime of those
#define HL_WORTH 100                       // presses and releases that make a new copy worthwhile
#define HL_QUIET_MS 400                    // no flash work this soon after a key: erasing holds the processor for some ms
#define HL_CHUNK 64u
#define SHOW_MS 60000

_Static_assert(HL_FIRST + ZH_PLACES * ZH_PLACE / ZH_SECTOR <= WEAR_LEVELING_EFL_FIRST_SECTOR, "switch health overlaps the settings");
_Static_assert(CELLS * ZH_CELL + ZD_TH_BYTES <= ZH_DATA_MAX, "does not fit one place");

static zh_key_t key[CELLS];
static uint8_t  shown[CELLS * ZH_CELL];
static uint32_t shown_at, saved_at;
static uint32_t edges; // since the last copy
static bool     soon;  // write a copy at the next quiet moment

static uint8_t  copy[ZH_PLACE] __attribute__((aligned(4)));
static uint16_t at; // bytes of `copy` written, ZH_PLACE = nothing to do
static uint8_t  place;
static bool     erase, broken;

static void show(void) {
    for (uint8_t i = 0; i < CELLS; i++) zh_pack(&key[i], &shown[i * ZH_CELL]);
    shown_at = timer_read32();
}

void zd_health_load(void) {
    at         = ZH_PLACE;
    int8_t now = zh_newest(HL_FLASH);
    if (now >= 0) {
        const uint8_t *p = HL_FLASH + now * ZH_PLACE + ZH_DATA;
        for (uint8_t i = 0; i < CELLS; i++) zh_unpack(&key[i], p + i * ZH_CELL);
        zd_taphold_restore(p + sizeof shown);
    }
    show();
}

uint8_t zd_health_filter(uint8_t row, uint8_t col) {
    return zd_smart.health & ZD_HEALTH_FILTER ? key[row * MATRIX_COLS + col].filter : 0;
}

void zd_health_edge(uint8_t row, uint8_t col, bool pressed, bool bounces, uint8_t late) {
    if (!(zd_smart.health & ZD_HEALTH_COUNT)) return;
    zh_edge(&key[row * MATRIX_COLS + col], pressed, timer_read32() - late, bounces, zd_smart.health & ZD_HEALTH_FILTER);
    edges++;
}

void zd_health_late(uint8_t row, uint8_t col, uint32_t ms) {
    if (zd_smart.health & ZD_HEALTH_COUNT) zh_late(&key[row * MATRIX_COLS + col], ms);
}

static void begin(void) {
    int8_t   now    = zh_newest(HL_FLASH);
    uint32_t number = now < 0 ? 1 : zh_u32(HL_FLASH + now * ZH_PLACE + 4) + 1;
    memset(copy, 0, sizeof copy);
    for (uint8_t i = 0; i < CELLS; i++) zh_pack(&key[i], &copy[ZH_DATA + i * ZH_CELL]);
    zd_taphold_store(&copy[ZH_DATA + sizeof shown]);
    zh_seal(copy, number);
    place    = zh_next(HL_FLASH, now, &erase);
    at       = 0;
    edges    = 0;
    soon     = false;
    saved_at = timer_read32();
}

// One flash operation: false = failed.
static bool step(void) {
    BaseFlash *fl = (BaseFlash *)&EFLD1;
    bool       ok = eflStart(&EFLD1, NULL) == HAL_RET_SUCCESS;
    if (ok && erase) {
        ok    = flashStartEraseSector(fl, HL_FIRST + place * ZH_PLACE / ZH_SECTOR) == FLASH_NO_ERROR && flashWaitErase(fl) == FLASH_NO_ERROR;
        erase = false;
    } else if (ok) {
        ok = flashProgram(fl, HL_OFFSET + place * ZH_PLACE + at, HL_CHUNK, copy + at) == FLASH_NO_ERROR && memcmp(HL_FLASH + place * ZH_PLACE + at, copy + at, HL_CHUNK) == 0;
        at += HL_CHUNK;
    }
    eflStop(&EFLD1);
    return ok;
}

void zd_health_task(void) {
    if (timer_elapsed32(shown_at) >= SHOW_MS) show();
    if (broken) return;
    if (at >= ZH_PLACE && !soon && (edges < HL_WORTH || timer_elapsed32(saved_at) < HL_EVERY_MS)) return;
    if (last_input_activity_elapsed() < HL_QUIET_MS) return;
    if (at >= ZH_PLACE) begin();
    uint32_t t0 = zd_cyc();
    broken      = !step();
    zd_stall_since(ZD_STALL_EEPROM, t0);
}

void zd_health_flush(void) {
    if (broken || (at >= ZH_PLACE && !soon && edges < HL_WORTH)) return;
    begin(); // also when a copy was half written: that place is left behind
    while (at < ZH_PLACE && !broken) broken = !step();
}

// The copy in flash holds the Mod-Tap memory as well: it says when that changed. at_once: forgotten, write it at the next quiet moment.
void zd_health_changed(bool at_once) {
    edges++;
    if (at_once) soon = true;
}

bool zd_health_get(uint8_t index, uint8_t *out) {
    if (index >= CELLS) return false;
    for (uint8_t i = 0; i < 3; i++) {
        if (index + i < CELLS) memcpy(out + i * ZH_CELL, &shown[(index + i) * ZH_CELL], ZH_CELL);
        else memset(out + i * ZH_CELL, 0, ZH_CELL);
    }
    return true;
}

void zd_health_reset(uint8_t index) {
    if (index == 0xFF) {
        memset(key, 0, sizeof key);
        memset(shown, 0, sizeof shown);
    } else if (index < CELLS) {
        memset(&key[index], 0, sizeof key[index]);
        memset(&shown[index * ZH_CELL], 0, ZH_CELL);
    }
    soon = true;
}
