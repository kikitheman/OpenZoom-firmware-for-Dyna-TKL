// SPDX-License-Identifier: GPL-3.0-or-later
// Processor deep sleep on battery, as stock does after a long idle.
// Wake sources are EXINT *events* (no interrupt handlers): any key (all columns
// driven low, falling edge on a row), either encoder pin, and USB power (PA9).
// Not verified on hardware.

#include <hal.h>
#include "quantum.h"
#include "usb_main.h"
#include "wireless.h"
#include "zd_trace.h"
#include "zd_screen_keep.h"
#include "zd_sleep.h"
#include "zd_clock_core.h"

#ifndef ZD_SLEEP_ANALOG_PINS
#    define ZD_SLEEP_ANALOG_PINS 0 // 1: every other pin goes analog while asleep, as stock (no effect on the screen reset when tried)
#endif
// Time the screen stays off, with the keep-alive pulses running, before the processor sleeps. The one
// sleep that worked (2026-12-06) had a 60 s gap; a sleep 0.5 s after the screen off was followed by a reset.
#ifndef ZD_SLEEP_SETTLE_MS
#    define ZD_SLEEP_SETTLE_MS 5000
#endif
#define BLANK_SETTLE_MS ZD_SLEEP_SETTLE_MS  // let the "screen off" command leave first
#define AWAKE_MIN_MS 2000    // stay up this long after a wake so the key gets scanned
#define VBUS_PIN A9

static const pin_t row_pins[] = MATRIX_ROW_PINS;
static const pin_t col_pins[] = MATRIX_COL_PINS;
static const pin_t enc_a[]    = ENCODER_A_PINS;
static const pin_t enc_b[]    = ENCODER_B_PINS;

void last_matrix_activity_trigger(void); // quantum/keyboard.c

static bool usb_stale; // slept since the USB peripheral was last started

// Route one pin to its EXINT line as an event. Returns the line's mask.
static uint32_t wake_on(pin_t pin, bool rising, bool falling) {
    uint32_t pad  = PAL_PAD(pin);
    uint32_t port = (((uint32_t)PAL_PORT(pin) - (uint32_t)GPIOA) >> 10) & 0xF;
    uint32_t mask = 1UL << pad;

    SCFG->EXINTC[pad >> 2] = (SCFG->EXINTC[pad >> 2] & ~(0xFUL << ((pad & 3) * 4))) | (port << ((pad & 3) * 4));
    if (rising) EXINT->POLCFG1 |= mask;
    if (falling) EXINT->POLCFG2 |= mask;
    EXINT->EVTEN |= mask;
    return mask;
}

static uint32_t wake_lines_on(void) {
    uint32_t lines = wake_on(VBUS_PIN, true, false);
    for (uint8_t i = 0; i < ARRAY_SIZE(row_pins); i++) lines |= wake_on(row_pins[i], false, true);
    for (uint8_t i = 0; i < ARRAY_SIZE(enc_a); i++) {
        lines |= wake_on(enc_a[i], true, true);
        lines |= wake_on(enc_b[i], true, true);
    }
    return lines;
}

static void wake_lines_off(uint32_t lines) {
    EXINT->EVTEN &= ~lines;
    EXINT->POLCFG1 &= ~lines;
    EXINT->POLCFG2 &= ~lines;
    EXINT->INTSTS = lines;
}

static bool any_row_low(void) {
    for (uint8_t i = 0; i < ARRAY_SIZE(row_pins); i++) {
        if (!gpio_read_pin(row_pins[i])) return true;
    }
    return false;
}

// Plain sleep (clocks keep running) between two scans, ended by the same pin events as the deep sleep below. The thread
// stays in WFE itself: any interrupt, the timeout timer included, also ends it.
void                zd_cols_all(bool low);     // zd_matrix.c
extern matrix_row_t raw_matrix[MATRIX_ROWS]; // last scan's raw state (quantum/matrix_common.c)

static void wait_over(virtual_timer_t *vt, void *arg) {
    (void)vt;
    (void)arg; // the interrupt itself ends the WFE
}

bool zd_key_wait(uint32_t us) {
    static virtual_timer_t timer;
    static bool            timer_ready;
    for (uint8_t r = 0; r < MATRIX_ROWS; r++) {
        if (raw_matrix[r] || matrix_get_row(r)) return false;
    }
    if (!timer_ready) {
        chVTObjectInit(&timer);
        timer_ready = true;
    }
    uint32_t lines = wake_lines_on();
    chVTSet(&timer, TIME_US2I(us), wait_over, NULL);

    zd_cols_all(true);
    // Empty the event latch, then look at the rows: an edge or interrupt after this point makes the WFE return at once.
    __SEV();
    __WFE();
    wait_us(1);
    if (!any_row_low() && chVTIsArmed(&timer)) {
        __DSB();
        __WFE();
    }
    zd_cols_all(false);

    chVTReset(&timer);
    wake_lines_off(lines);
    return true;
}

// As stock does before it stops the processor (all GPIO ports to analog): every pin except the wake
// pins and the driven columns is switched to analog, and put back after the wake. A pin left driven
// or pulled may keep the screen module's reset line active (docs/investigation-sleep-reset.md).
#if ZD_SLEEP_ANALOG_PINS
static at32_gpio_t *const sleep_ports[] = {GPIOA, GPIOB, GPIOC, GPIOD};
static uint32_t            saved_cfgr[ARRAY_SIZE(sleep_ports)];

static void keep_pin(uint16_t keep[], pin_t pin) {
    for (uint8_t p = 0; p < ARRAY_SIZE(sleep_ports); p++) {
        if (PAL_PORT(pin) == sleep_ports[p]) keep[p] |= 1U << PAL_PAD(pin);
    }
}

static void pins_to_analog(void) {
    uint16_t keep[ARRAY_SIZE(sleep_ports)] = {0};
    for (uint8_t i = 0; i < ARRAY_SIZE(row_pins); i++) keep_pin(keep, row_pins[i]);
    for (uint8_t i = 0; i < ARRAY_SIZE(col_pins); i++) keep_pin(keep, col_pins[i]);
    for (uint8_t i = 0; i < ARRAY_SIZE(enc_a); i++) keep_pin(keep, enc_a[i]);
    for (uint8_t i = 0; i < ARRAY_SIZE(enc_b); i++) keep_pin(keep, enc_b[i]);
    keep_pin(keep, VBUS_PIN);
    keep_pin(keep, A13); // debug port, so a flashing tool can still reach the chip
    keep_pin(keep, A14);
    for (uint8_t p = 0; p < ARRAY_SIZE(sleep_ports); p++) {
        saved_cfgr[p] = sleep_ports[p]->CFGR;
        uint32_t v    = saved_cfgr[p];
        for (uint8_t pad = 0; pad < 16; pad++) {
            if (!(keep[p] & (1U << pad))) v |= 3UL << (pad * 2);
        }
        sleep_ports[p]->CFGR = v;
    }
}

static void pins_restore(void) {
    for (uint8_t p = 0; p < ARRAY_SIZE(sleep_ports); p++) sleep_ports[p]->CFGR = saved_cfgr[p];
}

#endif // ZD_SLEEP_ANALOG_PINS

// ---- Clock that keeps running during processor deep sleep (ZD_SLEEP_TIME_FIX) ------------------------------------
// timer_read32() stops in deep sleep, so the screen clock (zd_screen_keep.c) needs the time spent asleep from a clock that
// keeps running there. The ERTC (battery powered domain) is assumed to keep counting in deep sleep (usual AT32/STM32 model:
// the ERTC can wake the chip from deep sleep, so its clock must run; NOT verified on this board). A 32.768 kHz crystal is
// not confirmed on this board, so the ERTC runs from LICK (internal, nominal 40 kHz, can be off by tens of percent) and is
// calibrated against timer_read32() while the processor is awake (see ertc_sample).
//
// Changes 2026-12-13 (screen clock stood still over a deep sleep, owner report):
// - ChibiOS reset the whole battery powered domain at every start (hal_lld_battery_powered_domain_init: our LICK choice
//   differed from the board's AT32_ERTCSEL = NOCLOCK), so any processor reset threw the ERTC count away and the clock fell
//   back to the flash copy, saved up to 3 minutes before the sleep. mcuconf.h now names LICK as the ERTC clock, so the
//   domain is kept, and an anchor (wall time at an ERTC count) is kept in the ERTC data registers BPR1..BPR5. After a reset
//   the clock is rebuilt from it.
// - The count is read from DATE and TIME (days and seconds), not only the seconds of the day: sleeps over 24 h are counted.
// - A sleep that cannot be measured (ERTC not started, or never seen counting) no longer leaves the old time on the screen as
//   if it were right: the time is marked stale and not sent to the screen until the host sends the real time.
// Register behaviour below comes from the device header and the usual ERTC model, not from a test on this board.
#ifndef ZD_SLEEP_TIME_FIX
#    define ZD_SLEEP_TIME_FIX 1
#endif

#if ZD_SLEEP_TIME_FIX
// ERTC "second" = LICK / ((DIVA+1) * (DIVB+1)) = 40000 / (128 * 312) = 1.0016 Hz nominal, 998.4 ms.
#    define ERTC_DIVA 127
#    define ERTC_DIVB 311
#    define ERTC_DIV_VALUE (((uint32_t)ERTC_DIVA << 16) | ERTC_DIVB)
#    define ERTC_CAL_MIN_MS 60000UL                    // calibrate only from this much awake time
#    define ANCHOR_EVERY_MS (10UL * 60UL * 1000UL)     // refresh the anchor while awake

static bool     ertc_up;        // the ERTC is counting with our divider (started now, or kept over a reset)
static bool     ertc_kept;      // ERTC and anchor were kept over the last reset (zd_ertc_boot_wall may be used once)
static uint32_t ertc_first;     // count when this run started using the ERTC
static uint32_t seg_ticks, seg_ms; // start of the current awake stretch
static uint32_t cal_ticks, cal_ms; // awake time measured in both clocks
static uint32_t prior_us;       // us per tick restored from the anchor (0 = nominal), used until this run calibrates
static uint32_t sleep_ticks;    // count at deep-sleep entry (ZD_CLOCK_INVALID = not taken)
static bool     ertc_running;   // the count has been seen to advance in this run

// Bounded wait: the ERTC bus access can be slow and nothing here may hang the start-up.
static bool wait_set(volatile uint32_t *reg, uint32_t mask, bool want) {
    uint32_t t0 = DWT->CYCCNT;
    while (((*reg & mask) != 0) != want) {
        if (DWT->CYCCNT - t0 > CPU_CLOCK / 50) return false; // 20 ms
    }
    return true;
}

static volatile uint32_t *bpr(uint8_t i) {
    return &ERTC->BPR1 + i; // BPR1..BPR20 are consecutive words (device header)
}

// Seconds since the ERTC start, from DATE and TIME (direct read, DREN). Re-read at 23:59:59 so a date that turned between
// the two reads is not paired with the old time.
static uint32_t ertc_count(void) {
    for (uint8_t tries = 0; tries < 3; tries++) {
        uint32_t t = ERTC->TIME, d = ERTC->DATE;
        uint32_t c = zd_ertc_count(t, d);
        if (c == ZD_CLOCK_INVALID) continue; // caught mid-update: read again
        if (c % 86400UL == 86399UL && ERTC->TIME != t) continue;
        return c;
    }
    return ZD_CLOCK_INVALID;
}

static uint32_t us_per_tick(bool *calibrated) {
    uint32_t us = zd_ertc_us_per_tick(cal_ms, cal_ticks, ERTC_CAL_MIN_MS);
    *calibrated = us != 0;
    return us ? us : prior_us;
}

static void anchor_write(uint32_t wall) {
    if (!ertc_up || wall == ZD_CLOCK_INVALID) return;
    uint32_t c = ertc_count();
    if (c == ZD_CLOCK_INVALID) return;
    bool     cal;
    uint32_t w[ZD_ANCHOR_WORDS];
    zd_anchor_make(w, wall, c, us_per_tick(&cal));
    ERTC->WP = 0xCA; // the data registers may not need it; harmless
    ERTC->WP = 0x53;
    for (uint8_t i = 0; i < ZD_ANCHOR_WORDS; i++) *bpr(i) = w[i];
    ERTC->WP = 0xFF;
}

static void anchor_clear(void) {
    ERTC->WP = 0xCA;
    ERTC->WP = 0x53;
    for (uint8_t i = 0; i < ZD_ANCHOR_WORDS; i++) *bpr(i) = 0;
    ERTC->WP = 0xFF;
}

void zd_ertc_init(void) {
    CRM->APB1EN |= CRM_APB1EN_PWCEN;
    PWC->CTRL |= PWC_CTRL_BPWEN; // ChibiOS already does this; harmless
    CRM->CTRLSTS |= CRM_CTRLSTS_LICKEN; // mcuconf.h also starts it early in at32_clock_init
    if (!wait_set(&CRM->CTRLSTS, CRM_CTRLSTS_LICKSTBL, true)) return;

    // Kept over a reset: ERTC on LICK, our divider and direct read, a valid anchor, and a count not behind it.
    bool running = (CRM->BPDC & CRM_BPDC_ERTCEN) && (CRM->BPDC & CRM_BPDC_ERTCSEL_Msk) == CRM_BPDC_ERTCSEL_LICK;
    if (running && ERTC->DIV == ERTC_DIV_VALUE && (ERTC->CTRL & ERTC_CTRL_DREN)) {
        uint32_t w[ZD_ANCHOR_WORDS];
        for (uint8_t i = 0; i < ZD_ANCHOR_WORDS; i++) w[i] = *bpr(i);
        if (zd_anchor_wall_now(w, ertc_count()) != ZD_CLOCK_INVALID) {
            ertc_up   = true;
            ertc_kept = true;
            prior_us  = (w[3] >= ZD_ERTC_MIN_US_PER_TICK && w[3] <= ZD_ERTC_MAX_US_PER_TICK) ? w[3] : 0;
        }
    }

    if (!ertc_up) {
        if (!(CRM->BPDC & CRM_BPDC_ERTCEN)) {
            CRM->BPDC = (CRM->BPDC & ~CRM_BPDC_ERTCSEL_Msk) | CRM_BPDC_ERTCSEL_LICK;
            CRM->BPDC |= CRM_BPDC_ERTCEN;
            for (volatile uint8_t i = 0; i < 64; i++) { // ChibiOS errata note: first ERTC access needs a short pause
            }
        }
        ERTC->WP  = 0xCA;
        ERTC->WP  = 0x53;
        ERTC->STS = ERTC_STS_IMEN; // enter initialisation mode (written whole: the other bits are flags)
        if (wait_set(&ERTC->STS, ERTC_STS_IMF, true)) {
            ERTC->DIV  = ERTC_DIV_VALUE;
            ERTC->TIME = 0;                  // 24 h format, 00:00:00
            ERTC->DATE = ZD_ERTC_DATE_START; // 2000-01-01, so the count runs for decades
            ERTC->CTRL = ERTC_CTRL_DREN;     // read the calendar directly, no shadow register that may be stale after sleep
            ERTC->STS  = 0;                  // leave initialisation mode: the counter starts
            ertc_up    = true;
        }
        ERTC->WP = 0xFF;
        if (ertc_up) anchor_clear(); // an anchor from before belongs to a count that was just restarted
    }

    ertc_first  = ertc_up ? ertc_count() : ZD_CLOCK_INVALID;
    seg_ticks   = ertc_first;
    seg_ms      = timer_read32();
    sleep_ticks = ZD_CLOCK_INVALID;
    if (ertc_first == ZD_CLOCK_INVALID) ertc_up = false;
    zd_trace.ertc_state = (ertc_up ? 1 : 0) | (ertc_kept ? 8 : 0);
}

// The wall time kept through a processor reset, once, for zd_screen_keep.c. False if there is none.
bool zd_ertc_boot_wall(uint32_t *wall) {
    if (!ertc_kept) return false;
    ertc_kept = false;
    uint32_t w[ZD_ANCHOR_WORDS];
    for (uint8_t i = 0; i < ZD_ANCHOR_WORDS; i++) w[i] = *bpr(i);
    *wall = zd_anchor_wall_now(w, ertc_count());
    return *wall != ZD_CLOCK_INVALID;
}

void zd_ertc_anchor(uint32_t wall) {
    anchor_write(wall);
}

// Add the awake stretch since the last call to the calibration pair. Old data is halved after 10 minutes so the
// ratio follows temperature and battery voltage (LICK drifts with both).
static void ertc_sample(void) {
    if (!ertc_up) return;
    uint32_t t = ertc_count(), ms = timer_read32();
    if (t == ZD_CLOCK_INVALID || t < seg_ticks) return;
    cal_ticks += t - seg_ticks;
    cal_ms += ms - seg_ms;
    seg_ticks = t;
    seg_ms    = ms;
    if (cal_ms > 600000UL) {
        cal_ms /= 2;
        cal_ticks /= 2;
    }
    if (t > ertc_first + 3) { // the counter has been seen to advance
        ertc_running = true;
        zd_trace.ertc_state |= 2;
    }
}

static uint32_t ticks_to_ms(uint32_t ticks) {
    bool     cal;
    uint32_t us              = us_per_tick(&cal);
    zd_trace.ms_per_tick_x10 = cal ? (uint16_t)(us / 100) : 0;
    if (cal) {
        zd_trace.ertc_state |= 4;
    } else {
        zd_trace.ertc_state &= ~4;
    }
    return zd_ertc_ticks_to_ms(ticks, us);
}

static void ertc_before_sleep(void) {
    sleep_ticks = ZD_CLOCK_INVALID;
    if (!ertc_up) return;
    ertc_sample();
    sleep_ticks = seg_ticks;
    uint32_t wall;
    if (zd_keep_now_secs(&wall)) anchor_write(wall); // fresh anchor, in case the sleep ends in a reset
}

static void ertc_after_sleep(void) {
    uint32_t t = ertc_up ? ertc_count() : ZD_CLOCK_INVALID;
    if (t != ZD_CLOCK_INVALID && sleep_ticks != ZD_CLOCK_INVALID && t > sleep_ticks) ertc_running = true;
    // Not measurable: no ERTC, no reading, or a counter that has never been seen to move (awake or across this sleep).
    if (t == ZD_CLOCK_INVALID || sleep_ticks == ZD_CLOCK_INVALID || t < sleep_ticks || !ertc_running) {
        zd_trace.ertc_state |= 16;
        zd_keep_slept_unknown();
        if (t != ZD_CLOCK_INVALID) {
            seg_ticks = t;
            seg_ms    = timer_read32();
        }
        return;
    }
    uint32_t slept            = t - sleep_ticks;
    uint32_t ms               = ticks_to_ms(slept);
    zd_trace.slept_ticks_last = slept;
    zd_trace.slept_ms_last    = ms;
    if (ms && zd_trace.time_fixes != 0xFF) zd_trace.time_fixes++;
    seg_ticks = t; // a new awake stretch starts here (timer_read32 did not run during the sleep)
    seg_ms    = timer_read32();
    zd_keep_slept(ms);
}
#else
void zd_ertc_init(void) {}
bool zd_ertc_boot_wall(uint32_t *wall) {
    (void)wall;
    return false;
}
void zd_ertc_anchor(uint32_t wall) {
    (void)wall;
}
static inline void ertc_before_sleep(void) {}
static inline void ertc_after_sleep(void) {
    zd_keep_slept_unknown(); // nothing measured the sleep
}
#endif // ZD_SLEEP_TIME_FIX

static void deep_sleep(void) {
    for (uint8_t i = 0; i < ARRAY_SIZE(col_pins); i++) {
        gpio_set_pin_output(col_pins[i]);
        gpio_write_pin_low(col_pins[i]);
    }
    wait_us(100);

    __disable_irq();

    uint32_t lines = wake_lines_on();

    // Clear the event latch, then look at the pins: an edge after this point is
    // latched and makes the second WFE return at once.
    __SEV();
    __WFE();
    bool busy = gpio_read_pin(VBUS_PIN) || any_row_low();

    if (!busy) {
        // As stock: run from the internal oscillator before stopping the clocks.
        CRM->CTRL |= CRM_CTRL_HICKEN;
        while (!(CRM->CTRL & CRM_CTRL_HICKSTBL)) {
        }
        CRM->CFG &= ~CRM_CFG_SCLKSEL;
        while ((CRM->CFG & CRM_CFG_SCLKSTS) != CRM_CFG_SCLKSTS_HICK) {
        }

#if ZD_SLEEP_ANALOG_PINS
        pins_to_analog();
#endif
        CRM->APB1EN |= CRM_APB1EN_PWCEN;
        PWC->CTRL &= ~PWC_CTRL_LPSEL; // deep sleep, not standby: RAM and pins are kept
        PWC->CTRL |= PWC_CTRL_CLSWEF;
        SCB->SCR |= SCB_SCR_SLEEPDEEP_Msk;
        __DSB();
        if (zd_trace.mcu_sleeps != 0xFF) zd_trace.mcu_sleeps++;
        ertc_before_sleep();
        __WFE();
        SCB->SCR &= ~SCB_SCR_SLEEPDEEP_Msk;
        if (zd_trace.mcu_wakes != 0xFF) zd_trace.mcu_wakes++;

#if ZD_SLEEP_ANALOG_PINS
        pins_restore();
#endif
        at32_clock_init(); // back to the normal clock tree
        ertc_after_sleep();
        usb_stale = true;
    }

    wake_lines_off(lines);
    __enable_irq();

    // The state QMK's ROW2COL scan leaves unselected columns in.
    for (uint8_t i = 0; i < ARRAY_SIZE(col_pins); i++) {
        gpio_set_pin_input_high(col_pins[i]);
    }
}

#if ZD_USB_OFF_MS
// No cable: stop the USB driver and bring the high-speed transceiver into its low-power state with ChibiOS' routine for
// boards that do not use USB (it waits a few ms for the bus to read as suspended). usb_stale makes zd_sleep_task start the
// peripheral again, reset included, when USB power is back.
static void usb_off_task(void) {
    static uint32_t since;
    static bool     counting;
    if (USB_DRIVER.state == USB_STOP || !zw_on_battery()) {
        counting = false;
        return;
    }
    if (!counting) {
        counting = true;
        since    = timer_read32();
    }
    if (timer_elapsed32(since) < ZD_USB_OFF_MS || last_input_activity_elapsed() < 500) return; // not between two key strokes
    for (uint8_t row = 0; row < MATRIX_ROWS; row++) {
        if (matrix_get_row(row)) return;
    }
    usbDisconnectBus(&USB_DRIVER);
    usbStop(&USB_DRIVER);
    at32_reduce_power_consumption();
    usb_stale = true;
}
#endif

void zd_sleep_task(bool blanked) {
    static bool     was_blanked;
    static uint32_t since, woke;

    // The USB peripheral lost its clocks while asleep: start it afresh when a
    // cable or charger appears.
    if (usb_stale && zw_usb_power()) {
        usb_stale = false;
        restart_usb_driver(&USB_DRIVER);
    }
#if ZD_USB_OFF_MS
    usb_off_task();
#endif

#if ZD_SLEEP_TIME_FIX
    static uint32_t sampled, anchored;
    if (timer_elapsed32(sampled) >= 10000) { // an ERTC read can hold the bus for a while: not every pass
        sampled = timer_read32();
        ertc_sample();
        uint32_t wall;
        if (timer_elapsed32(anchored) >= ANCHOR_EVERY_MS && zd_keep_now_secs(&wall)) {
            anchored = timer_read32();
            anchor_write(wall); // a reset while awake then loses only the LICK error since this point
        }
    }
#endif

    if (blanked != was_blanked) {
        was_blanked = blanked;
        since       = timer_read32();
    }
#if !ZD_MCU_SLEEP
    return; // processor deep sleep is off until the wake-up is proven (see config.h)
#endif
    if (!blanked || !zw_ready_for_mcu_sleep()) return;
    if (timer_elapsed32(since) < BLANK_SETTLE_MS || timer_elapsed32(woke) < AWAKE_MIN_MS) return;
    for (uint8_t row = 0; row < MATRIX_ROWS; row++) {
        if (matrix_get_row(row)) return;
    }

    deep_sleep();
    woke = timer_read32();
    // The key that woke us is often released before the scan sees it. Without
    // this the keyboard stays dark and goes straight back to sleep.
    if (!gpio_read_pin(VBUS_PIN)) {
        last_matrix_activity_trigger();
        zw_wake_hint(); // start the radio module's wake-up now, not at the first key frame
    }
}
