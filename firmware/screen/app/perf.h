// SPDX-License-Identifier: GPL-3.0-or-later
// Measuring build (PERF=1 BLE=1 sh build.sh, flag OZ_PERF, off by default): where the time of a frame goes, frames a second, idle time, the latency of a
// page change, start-up times, stack and heap marks. Without the flag every macro here is empty and the image is the same byte for byte.
//
// Read with command 0x78 00 F3 n (test/perf_read.py does it): n = FF starts a new measurement, FE stops it (the numbers then stay as they are), and
//   n = kind << 4 | field   kind: 0 step of a moving theme, 1 full page, 2 check of the widgets (every 100 ms), 3 frame of an animation
//                           field: 0 how many, then sums in us: 1 all, 2 sending to the display, 3 the part of 2 spent waiting for the display or the DMA,
//                           4 receive poll and radio between the parts, 5 the slowest one. Composing the picture = 1 - 2 - 4.
//   n = 40 ms asleep, 41 ms awake (their sum is the real time), 42 ms counted by the firmware's own clock (less than the real time = lost ticks),
//       43 stack used | size << 16, 44 heap used | size << 16 (bytes), 45 page change latency last | worst << 16 (0.1 ms), 46 clock in MHz,
//       50 to 55 start-up: ms from app() to display ready, backdrop, light up, widgets, self-test, main loop.
// Limits: interrupts are counted in whatever they interrupt. Pixels sent one by one (small icons, animation frames, the cover) count as composing. The
// polls inside a DMA fill count as waiting. Cost: about 15 cycles a window or piece of a row (calculated).
#pragma once
#ifndef OZ_PERF
#define PERF_T0()
#define PERF_FLUSHED()
#define PERF_WAITED()
#define PERF_BEGIN()
#define PERF_END(kind)
#define PERF_BUSY()
#define PERF_SLEEP()
#define PERF_WOKE()
#define PERF_START()
#define PERF_BOOT(i)
#define PERF_RX()
#define PERF_NAV()
#define PERF_NAV_DONE()
#else
#ifndef BLE
#error "OZ_PERF needs the BLE=1 build: the other one has no RAM left"
#endif
#define PERF_CYC REG(0xE0001004UL)

enum { PK_STEP, PK_PAGE, PK_WIDGETS, PK_ANIM, PK_N };
static struct { // the name puts it in the radio area (screen_ble.ld)
    uint32_t flush, wait, poll;            // cycles, running on
    uint32_t t, flush0, wait0, poll0;      // at the start of the frame
    uint32_t k[PK_N][6];                   // see above
} ble_perf;
static struct {
    uint32_t mark, idle_cy, busy_cy, idle_ms, busy_ms, tick0, ticks, cvr, rx_at, nav_at;
    uint16_t lat, lat_worst, boot[6];
    uint8_t  hold, nav;
} perf_sys;

#define PERF_T0() uint32_t perf_t = PERF_CYC
#define PERF_FLUSHED() (ble_perf.flush += PERF_CYC - perf_t)
#define PERF_WAITED() (ble_perf.wait += PERF_CYC - perf_t)
#define PERF_BEGIN() perf_begin()
#define PERF_END(kind) perf_end(kind)
#define PERF_BUSY() perf_busy()
#define PERF_SLEEP() (perf_busy(), perf_sys.cvr = REG(SYST_CVR))
#define PERF_WOKE() perf_woke()
#define PERF_START() perf_start()
#define PERF_BOOT(i) (tick_poll(), perf_sys.boot[i] = (uint16_t)ms_now)
#define PERF_RX() (perf_sys.rx_at = rxq_head == rxq_tail ? PERF_CYC : perf_sys.rx_at)
#define PERF_NAV() (perf_sys.nav_at = perf_sys.rx_at, perf_sys.nav = !ble_origin)
#define PERF_NAV_DONE() perf_nav_done()

TH_CODE static void perf_start(void) {
    perf_sys.mark = PERF_CYC;
}

TH_CODE static void perf_begin(void) {
    ble_perf.flush0 = ble_perf.flush;
    ble_perf.wait0  = ble_perf.wait;
    ble_perf.poll0  = ble_perf.poll;
    ble_perf.t      = PERF_CYC;
}

TH_CODE static void perf_end(uint32_t kind) {
    uint32_t us = (PERF_CYC - ble_perf.t) / clk_mhz, *k = ble_perf.k[kind];
    if (perf_sys.hold) {
        return;
    }
    k[0]++;
    k[1] += us;
    k[2] += (ble_perf.flush - ble_perf.flush0) / clk_mhz;
    k[3] += (ble_perf.wait - ble_perf.wait0) / clk_mhz;
    k[4] += (ble_perf.poll - ble_perf.poll0) / clk_mhz;
    k[5] = us > k[5] ? us : k[5];
}

TH_CODE static void perf_add(uint32_t *cy, uint32_t *ms, uint32_t more) {
    uint32_t one = clk_mhz * 1000u;
    more         = *cy + (perf_sys.hold ? 0 : more);
    *ms += more / one;
    *cy = more % one;
}

// Real time = cycles awake + SysTick counts asleep: the cycle counter may stop in sleep, and ms_now is what this checks.
TH_CODE static void perf_busy(void) {
    uint32_t c = PERF_CYC;
    perf_add(&perf_sys.busy_cy, &perf_sys.busy_ms, c - perf_sys.mark);
    perf_sys.mark = c;
}
TH_CODE static void perf_woke(void) { // at most one wrap: the tick ends the sleep
    uint32_t v = REG(SYST_CVR), was = perf_sys.cvr;
    perf_add(&perf_sys.idle_cy, &perf_sys.idle_ms, was >= v ? was - v : was + REG(SYST_RVR) + 1u - v);
    perf_sys.mark = PERF_CYC;
}

TH_CODE static void perf_nav_done(void) {
    if (perf_sys.nav && !perf_sys.hold) {
        uint32_t t         = (PERF_CYC - perf_sys.nav_at) / (clk_mhz * 100u);
        perf_sys.lat       = (uint16_t)(t > 0xFFFFu ? 0xFFFFu : t);
        perf_sys.lat_worst = perf_sys.lat > perf_sys.lat_worst ? perf_sys.lat : perf_sys.lat_worst;
    }
    perf_sys.nav = 0;
}

static uint32_t perf_marks(int heap); // screen.c: used | size << 16

TH_CODE static uint32_t perf_command(uint32_t n) {
    if (n == 0xFFu) {
        for (uint32_t i = 0; i < PK_N * 6u; i++) {
            ble_perf.k[i / 6u][i % 6u] = 0;
        }
        perf_sys.idle_cy = perf_sys.busy_cy = perf_sys.idle_ms = perf_sys.busy_ms = 0;
        perf_sys.lat = perf_sys.lat_worst = perf_sys.nav = perf_sys.hold = 0;
        perf_sys.tick0                                                   = ms_now;
        perf_sys.mark                                                    = PERF_CYC;
        return 0;
    }
    if (n == 0xFEu) {
        if (!perf_sys.hold) {
            perf_busy();
            perf_sys.ticks = ms_now - perf_sys.tick0;
            perf_sys.hold  = 1;
        }
        return 0;
    }
    if (n >> 4 < PK_N && (n & 15u) < 6u) {
        return ble_perf.k[n >> 4][n & 15u];
    }
    if (n >= 0x50u && n < 0x56u) {
        return perf_sys.boot[n - 0x50u];
    }
    switch (n) {
    case 0x40: return perf_sys.idle_ms;
    case 0x41: return perf_sys.busy_ms;
    case 0x42: return perf_sys.ticks;
    case 0x43: return perf_marks(0);
    case 0x44: return perf_marks(1);
    case 0x45: return perf_sys.lat | (uint32_t)perf_sys.lat_worst << 16;
    case 0x46: return clk_mhz;
    default: return 0xFFFFFFFFu;
    }
}
#endif
