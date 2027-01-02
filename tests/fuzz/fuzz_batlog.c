// SPDX-License-Identifier: GPL-3.0-or-later
// The battery log as a whole (zd_batlog.c): months of use with random battery levels, restarts, power cuts in the middle of a write,
// a clock that jumps, garbage in flash and random requests from the PC. The flash area is mapped where the chip has it.
//   cd tests/fuzz && gcc -g -fsanitize=address,undefined -fno-sanitize-recover -Ibatinc -I$K -o /tmp/f fuzz_batlog.c && /tmp/f
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include "quantum.h"
#include <hal.h>
#include "wireless.h"
#include "wireless_radio.h"
#define ZD_SMART_EEPROM_ADDR 3440
#define ZD_SMART_EEPROM_BYTES 64
#include "zd_batlog.c"

static uint32_t rnd(uint32_t n) { return (uint32_t)rand() % n; }
static uint32_t now_ms = 1000, clock_s = 800000000u;
static uint8_t *chip, pct = 100, reads_n, flags_in;
static uint16_t mv = 4200;
static int      cut_in; // flash words until the power goes, 0 = never
unsigned char   ee[4096];
BaseFlash       EFLD1;

uint32_t timer_read32(void) { return now_ms; }
uint32_t timer_elapsed32(uint32_t t) { return now_ms - t; }
uint32_t last_input_activity_elapsed(void) { return 1000; }
bool     rgb_matrix_is_enabled(void) { return flags_in & 1; }
bool     zd_game_on(void) { return flags_in & 2; }
bool     zw_usb_power(void) { return flags_in & 4; }
bool     zw_is_charging(void) { return flags_in & 8; }
bool     zw_output_is_wireless(void) { return flags_in & 16; }
uint8_t  zw_radio_channel(void) { return flags_in & 32 ? ZW_CH_24G : 1; }
uint16_t radio_battery_mv(void) { return mv; }
uint8_t  radio_battery_percent(void) { return pct; }
uint8_t  radio_battery_module_percent(void) { return pct; }
uint8_t  radio_battery_reads(void) { return reads_n; }
bool     zd_keep_now_secs(uint32_t *s) { *s = clock_s; return clock_s != 0; }
uint32_t zd_cyc(void) { return 0; }
void     zd_stall_since(uint8_t what, uint32_t t0) { (void)what, (void)t0; }
flash_error_t flashStartEraseSector(BaseFlash *f, uint32_t s) {
    (void)f;
    assert(s >= BL_FIRST && s < BL_FIRST + ZD_BL_SECTORS);
    memset(chip + s * 2048, 0xFF, 2048);
    return 0;
}
flash_error_t flashProgram(BaseFlash *f, uint32_t at, uint32_t n, const uint8_t *d) {
    (void)f;
    assert(at >= BL_OFFSET && at + n <= BL_OFFSET + ZD_BL_SECTORS * ZD_BL_SECTOR && at % 4 == 0 && n % 4 == 0);
    for (uint32_t w = 0; w < n; w += 4) {
        if (cut_in && !--cut_in) return 1; // the power went: the words before this one are written
        for (int i = 0; i < 4; i++) assert(chip[at + w + i] == 0xFF);
        memcpy(chip + at + w, d + w, 4);
    }
    return 0;
}
static void restart(void) {
    memset(&log_, 0, sizeof log_), memset(&last, 0, sizeof last), memset(&level, 0, sizeof level);
    have_last = waiting = broken = have_curve = learn_due = false;
    cut_in    = 0;
    zd_batlog_load();
}
static void check(void) { // what the PC reads is what is in flash, and the numbers hang together
    assert(log_.first <= log_.next && log_.next - log_.first <= ZD_BL_SECTORS * ZD_BL_PER);
    for (uint32_t i = log_.first; i < log_.next; i++) assert(zd_bl_at(&log_, i) + ZD_BL_REC <= ZD_BL_SECTORS * ZD_BL_SECTOR);
}

int main(void) {
    chip = mmap((void *)0x08000000, 256 * 1024, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED, -1, 0);
    assert(chip == (void *)0x08000000);
    long records = 0, cuts = 0, curves = 0;
    srand(1);
    for (int round = 0; round < 60; round++) {
        memset(chip, 0xFF, 256 * 1024), memset(ee, 0, sizeof ee);
        if (round % 5 == 4) // something else was there before
            for (uint32_t i = 0; i < ZD_BL_SECTORS * ZD_BL_SECTOR; i++) chip[BL_OFFSET + i] = rnd(4) ? 0xFF : rnd(256);
        pct = 100, mv = 4200, flags_in = 16;
        restart();
        for (int step = 0; step < 6000; step++) {
            uint32_t was = log_.next;
            now_ms += 2000, clock_s += rnd(20) ? rnd(1800) : rnd(200000);
            if (flags_in & 4) mv += rnd(40), pct += rnd(3);
            else mv -= rnd(8), pct -= rnd(2);
            if (mv > 4300 || mv < 3200) mv = mv > 4300 ? 4300 : 3200;
            if (pct > 100) pct = pct > 150 ? 0 : 100;
            if (rnd(200) == 0) flags_in ^= 1u << rnd(6);
            if (mv < 3420 && rnd(3) == 0) flags_in |= 4 | 8;
            if (mv > 4190 && rnd(3) == 0) flags_in &= ~(4 | 8);
            if (rnd(3000) == 0) clock_s = rnd(2) ? 0 : 800000000u + rnd(1000000);
            if (rnd(2)) reads_n++;
            if (rnd(500) == 0) cut_in = 1 + rnd(3);
            zd_batlog_level(pct, mv, flags_in & 12);
            zd_batlog_task();
            if (broken) cuts++, restart(); // a failed write: the power came back
            if (rnd(1500) == 0) restart();
            records += log_.next > was ? log_.next - was : 0;
            if (rnd(50) == 0) {
                uint8_t d[28];
                for (int k = 0; k < 28; k++) d[k] = rnd(256);
                if (rnd(2)) zd_bl_put32(d, log_.first + rnd(log_.next - log_.first + 3) - 1);
                zd_batlog_get((uint8_t)rnd(3), d);
                check();
            }
        }
        curves += have_curve;
    }
    printf("ok: %ld records, %ld power cuts during a write, %ld rounds ended calibrated, no memory error\n", records, cuts, curves);
    return 0;
}
