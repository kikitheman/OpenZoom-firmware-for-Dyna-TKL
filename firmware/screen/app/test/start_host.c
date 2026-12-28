// SPDX-License-Identifier: GPL-3.0-or-later
// The screen's start on the PC: start_host CRASHES MODE DELAYS [broken]
// Runs the start-up lines of app(), the end of self_test(), fl_test() and the PSRAM's start as they stand in screen.c and ble_radio.h (test_start.py takes
// them out into start_src.h) against a module whose flash reads right in MODE with the capture delays in DELAYS (one bit each) and whose PSRAM may be broken.
// Prints: us from the supply's switch to the first PSRAM command, power set-up done before it, ble_psram_ok, tries, fl_report, fl_mode.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include "../crash.h"

#define TH_CODE
#define TH_FAR_CODE
#define HI_CODE
#define BLE
#define PERF_BOOT(n)
#define PERF_PATH_LOAD()
#define SYS_BASE 0x50000000UL
#define COVER_RAM 0x22000000UL
#define BR_PSRAM 0x500F0000UL
#define ROM_QSPI_CTRL 0x11000208UL
#define CLOCK_SELECT_96MHZ 0
#define CLOCK_SELECT_48MHZ 0
#define CLOCK_SELECT_16MHZ 0
#define REG(a) (*reg(a))

static struct crash crash;
static uint32_t     ms_now, clk_mhz = 48, now_us, supply_us, first_us, power_set, power_first, tries, broken, works[5];
static uint8_t      ble_psram_ok, fl_mode, fl_cap;
uint32_t            lcd_at;   // only written here
uint8_t             clk_auto;

static uint32_t *reg(uint32_t a) {
    static uint32_t psram[256], other[256], wrong;
    if (a >= COVER_RAM && a < COVER_RAM + sizeof psram) {
        wrong = 0xFFFFFFFFUL;
        return broken ? &wrong : &psram[(a - COVER_RAM) / 4u];
    }
    return &other[a / 4u % 256u];
}
static void br_pm(uint8_t r, uint8_t clr, uint8_t set) {
    (void)clr;
    if (r == 0x08 && set & 0x08 && !supply_us) {
        supply_us = now_us;
    }
}
static void ble_pmu_setup(void) {
    power_set = 1;
}
static void br_delay_us(uint32_t us) {
    now_us += us;
}
static int br_wait_for(uint32_t a, uint32_t mask, uint32_t want, uint32_t ms) {
    (void)a, (void)mask, (void)want, (void)ms;
    return 1;
}
static int br_q_cmd(uint32_t word) {
    if (!first_us) {
        first_us    = now_us;
        power_first = power_set;
    }
    tries += word == 0x66u << 24;
    return 1;
}
static void lcd_init(void) { // no time passes: the worst case
}
static void bl_apply(void) {
}
static void clk_set(uint32_t select, uint32_t mhz) {
    (void)select;
    clk_mhz = mhz;
}
static void clk_normal(void) {
    clk_mhz = 48;
}
static void clk_test(void) {
    clk_mhz = 96;
}
static uint32_t clk_flash_sum(void) {
    return !fl_mode || works[fl_mode] >> fl_cap & 1u ? 0x1234u : 0u;
}
static void fl_switch(uint32_t mode, uint32_t cap) {
    fl_mode = (uint8_t)mode;
    fl_cap  = (uint8_t)cap;
}

#include "start_src.h"

int main(int argc, char **argv) {
    if (argc < 4) {
        return 2;
    }
    crash.n                = (uint32_t)atoi(argv[1]);
    works[atoi(argv[2]) & 3] = (uint32_t)strtoul(argv[3], 0, 0);
    broken                 = argc > 4;
    now_us                 = 1;
    start();
    printf("%u %u %u %u %x %u\n", first_us - supply_us, power_first, ble_psram_ok, tries, fl_report, fl_mode);
    return 0;
}
