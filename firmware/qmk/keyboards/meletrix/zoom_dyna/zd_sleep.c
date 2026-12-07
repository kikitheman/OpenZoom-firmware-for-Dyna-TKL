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
#include "zd_sleep.h"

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

static void deep_sleep(void) {
    for (uint8_t i = 0; i < ARRAY_SIZE(col_pins); i++) {
        gpio_set_pin_output(col_pins[i]);
        gpio_write_pin_low(col_pins[i]);
    }
    wait_us(100);

    __disable_irq();

    uint32_t lines = wake_on(VBUS_PIN, true, false);
    for (uint8_t i = 0; i < ARRAY_SIZE(row_pins); i++) {
        lines |= wake_on(row_pins[i], false, true);
    }
    for (uint8_t i = 0; i < ARRAY_SIZE(enc_a); i++) {
        lines |= wake_on(enc_a[i], true, true);
        lines |= wake_on(enc_b[i], true, true);
    }

    // Clear the event latch, then look at the pins: an edge after this point is
    // latched and makes the second WFE return at once.
    __SEV();
    __WFE();
    bool busy = gpio_read_pin(VBUS_PIN);
    for (uint8_t i = 0; i < ARRAY_SIZE(row_pins); i++) {
        if (!gpio_read_pin(row_pins[i])) busy = true;
    }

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
        __WFE();
        SCB->SCR &= ~SCB_SCR_SLEEPDEEP_Msk;
        if (zd_trace.mcu_wakes != 0xFF) zd_trace.mcu_wakes++;

#if ZD_SLEEP_ANALOG_PINS
        pins_restore();
#endif
        at32_clock_init(); // back to the normal clock tree
        usb_stale = true;
    }

    EXINT->EVTEN &= ~lines;
    EXINT->POLCFG1 &= ~lines;
    EXINT->POLCFG2 &= ~lines;
    EXINT->INTSTS = lines;
    __enable_irq();

    // The state QMK's ROW2COL scan leaves unselected columns in.
    for (uint8_t i = 0; i < ARRAY_SIZE(col_pins); i++) {
        gpio_set_pin_input_high(col_pins[i]);
    }
}

void zd_sleep_task(bool blanked) {
    static bool     was_blanked;
    static uint32_t since, woke;

    // The USB peripheral lost its clocks while asleep: start it afresh when a
    // cable or charger appears.
    if (usb_stale && zw_usb_power()) {
        usb_stale = false;
        restart_usb_driver(&USB_DRIVER);
    }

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
