// SPDX-License-Identifier: GPL-3.0-or-later
// Battery log, see zd_batlog.h and zd_batlog_core.h. Nothing is logged while the keyboard does not know the time.
#include <hal.h>
#include "quantum.h"
#include "wireless.h"
#include "wireless_radio.h"
#include "zd_batlog.h"
#include "zd_batlog_core.h"
#include "zd_batcal_core.h"
#include "eeprom.h"
#include "zd_game.h"
#include "zd_screen_keep.h"
#include "zd_trace.h"

// 8 KB at 0x08039000: between the theme picture (zd_themelight.c, sectors 104-113) and the settings (sector 120).
#define BL_FIRST 114
#define BL_OFFSET (BL_FIRST * ZD_BL_SECTOR)
#define BL_FLASH ((const uint8_t *)(0x08000000u + BL_OFFSET))
#define BL_CHECK_MS 1000
#define BL_QUIET_MS 400 // no flash work this soon after a key: erasing holds the processor for some ms

_Static_assert(BL_FIRST + ZD_BL_SECTORS <= WEAR_LEVELING_EFL_FIRST_SECTOR, "battery log overlaps the settings");

static zd_bl_t     log_;
static zd_bl_rec_t last;
static bool        have_last, waiting, broken;
static zd_bl_rec_t next_rec;

// The curve adjusted to this battery and how far the log has been taken into it, kept in the settings: the log forgets old discharges.
#define BC_EEPROM (ZD_SMART_EEPROM_ADDR + 20)
#define BC_MARK (BC_EEPROM + ZD_BC_BYTES)
_Static_assert(20 + ZD_BC_BYTES + 4 <= ZD_SMART_EEPROM_BYTES, "settings block too small");

static zd_bc_learned_t learned;
static bool            have_curve, learn_due;
static zd_bc_state_t level;

static zd_bl_rec_t held(uint32_t i, const void *ctx) {
    (void)ctx;
    const uint8_t *p = BL_FLASH + zd_bl_at(&log_, log_.first + i);
    return (zd_bl_rec_t){.time = zd_bl_u32(p), .mv = (uint16_t)(p[4] | p[5] << 8), .percent = p[6], .flags = p[7]};
}

static void learn(void) {
    if (!log_.any) return;
    zd_bc_learned_t l = learned;
    if (!have_curve) l.curve = zd_bc_typical;
    if (!zd_bc_learn(held, NULL, log_.next - log_.first, &l)) return;
    uint8_t b[ZD_BC_BYTES], mark[4];
    zd_bc_pack(&l.curve, l.full, b);
    zd_bl_put32(mark, l.mark);
    uint32_t t0 = zd_cyc();
    eeprom_update_block(b, (void *)(uintptr_t)BC_EEPROM, ZD_BC_BYTES); // changed bytes only
    eeprom_update_block(mark, (void *)(uintptr_t)BC_MARK, sizeof mark);
    zd_stall_since(ZD_STALL_EEPROM, t0);
    learned.mark = l.mark;
    have_curve   = zd_bc_unpack(b, &learned.curve, &learned.full);
}

void zd_batlog_load(void) {
    log_ = zd_bl_scan(BL_FLASH);
    uint8_t b[ZD_BC_BYTES], mark[4];
    eeprom_read_block(b, (void *)(uintptr_t)BC_EEPROM, ZD_BC_BYTES);
    eeprom_read_block(mark, (void *)(uintptr_t)BC_MARK, sizeof mark);
    have_curve   = zd_bc_unpack(b, &learned.curve, &learned.full);
    learned.mark = have_curve ? zd_bl_u32(mark) : 0;
    if (!have_curve) learned.full = false;
    learn_due = true; // a keyboard that ran empty learns from it when it starts again
}

uint8_t zd_batlog_level(uint8_t module_percent, uint16_t mv, bool powered) {
    return zd_bc_step(&level, have_curve ? &learned.curve : &zd_bc_typical, module_percent, mv, powered);
}

static zd_bl_rec_t sample(uint32_t now) {
    zd_bl_rec_t r = {.time = now, .mv = radio_battery_mv(), .percent = radio_battery_percent()};
    if (zw_usb_power()) r.flags |= ZD_BL_CABLE;
    if (zw_is_charging()) r.flags |= ZD_BL_CHARGING;
    if (zw_output_is_wireless()) r.flags |= ZD_BL_WIRELESS | (zw_radio_channel() == ZW_CH_24G ? ZD_BL_24G : 0);
    if (rgb_matrix_is_enabled()) r.flags |= ZD_BL_LIGHTS;
    if (zd_game_on()) r.flags |= ZD_BL_GAME;
    if (radio_battery_module_percent() <= ZD_BC_EMPTY) r.flags |= ZD_BL_EMPTY;
    return r;
}

static bool program(uint32_t at, const uint8_t bytes[ZD_BL_REC]) {
    uint32_t word[2]; // aligned for the flash driver
    memcpy(word, bytes, sizeof word);
    return flashProgram((BaseFlash *)&EFLD1, BL_OFFSET + at, sizeof word, (const uint8_t *)word) == FLASH_NO_ERROR && memcmp(BL_FLASH + at, bytes, ZD_BL_REC) == 0;
}

// One flash operation per call: false = failed.
static bool store(void) {
    BaseFlash *fl = (BaseFlash *)&EFLD1;
    if (!log_.any || (log_.next && log_.next % ZD_BL_PER == 0 && !zd_bl_blank(BL_FLASH + log_.sector * ZD_BL_SECTOR + ZD_BL_REC * ZD_BL_PER, ZD_BL_REC))) {
        uint8_t  s      = log_.any ? (log_.sector + 1) % ZD_BL_SECTORS : 0;
        uint32_t number = log_.any ? log_.next / ZD_BL_PER : 0;
        if (!zd_bl_blank(BL_FLASH + s * ZD_BL_SECTOR, ZD_BL_SECTOR)) {
            return flashStartEraseSector(fl, BL_FIRST + s) == FLASH_NO_ERROR && flashWaitErase(fl) == FLASH_NO_ERROR && zd_bl_blank(BL_FLASH + s * ZD_BL_SECTOR, ZD_BL_SECTOR);
        }
        uint8_t h[ZD_BL_REC] = {'B', 'A', 'T', 1};
        zd_bl_put32(&h[4], number);
        if (!program(s * ZD_BL_SECTOR, h)) return false;
        log_ = zd_bl_scan(BL_FLASH);
        return true;
    }
    uint8_t b[ZD_BL_REC];
    zd_bl_pack(&next_rec, b);
    if (!program(log_.sector * ZD_BL_SECTOR + ZD_BL_REC * (1 + log_.next % ZD_BL_PER), b)) return false;
    log_.next++;
    waiting = false;
    return true;
}

void zd_batlog_task(void) {
    static uint32_t checked;
    static uint8_t  reads;
    if (broken) return;
    if (waiting) {
        if (last_input_activity_elapsed() < BL_QUIET_MS) return;
        uint32_t t0 = zd_cyc();
        broken      = eflStart(&EFLD1, NULL) != HAL_RET_SUCCESS || !store();
        eflStop(&EFLD1);
        zd_stall_since(ZD_STALL_EEPROM, t0);
        return;
    }
    if (learn_due && last_input_activity_elapsed() >= BL_QUIET_MS) {
        learn_due = false;
        learn();
        return;
    }
    if (timer_elapsed32(checked) < BL_CHECK_MS) return;
    checked = timer_read32();
    uint32_t now;
    if (radio_battery_percent() == ZW_BATTERY_UNKNOWN || !zd_keep_now_secs(&now)) return;
    zd_bl_rec_t r     = sample(now);
    bool        fresh = radio_battery_reads() != reads;
    reads             = radio_battery_reads();
    if (!zd_bl_due(&last, have_last, &r, fresh)) return;
    if (have_last && (r.flags & ~last.flags & ZD_BL_CABLE)) learn_due = true; // back on the cable: a discharge has ended
    last     = r;
    next_rec = r;
    if (!have_last) next_rec.flags |= ZD_BL_START;
    have_last = waiting = true;
}

bool zd_batlog_get(uint8_t sub, uint8_t *d) {
    if (sub == 0) {
        uint32_t now = 0;
        if (!zd_keep_now_secs(&now)) now = 0;
        zd_bl_rec_t r = sample(now);
        d[0]          = 1;
        zd_bl_put32(&d[1], log_.first);
        zd_bl_put32(&d[5], log_.next);
        zd_bl_put32(&d[9], now);
        d[13] = r.percent;
        d[14] = r.mv & 0xFF;
        d[15] = r.mv >> 8;
        d[16] = r.flags;
        d[17] = !have_curve ? 0 : learned.full ? 1 : 2; // 1 = a full discharge seen, 2 = adjusted by parts of one
        return true;
    }
    if (sub == 1) {
        uint32_t i = zd_bl_u32(d);
        for (uint8_t k = 0; k < 3; k++) {
            uint8_t *out = &d[4 + ZD_BL_REC * k];
            if (i + k >= log_.first && i + k < log_.next) memcpy(out, BL_FLASH + zd_bl_at(&log_, i + k), ZD_BL_REC);
            else memset(out, 0xFF, ZD_BL_REC);
        }
        return true;
    }
    return false;
}
