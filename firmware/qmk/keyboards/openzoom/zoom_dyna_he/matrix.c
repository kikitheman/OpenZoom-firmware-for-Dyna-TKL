// SPDX-License-Identifier: GPL-2.0-or-later
// Reads the 90 Hall Effect keys of the main board (hardware/he-pcb/kicad/main-board).
//
// 12 multiplexers sit in pairs on 6 analog inputs. The multiplexer address is also the number of the sensor group, so one step reads
// one group: address, first multiplexers on, 6 readings, second multiplexers on, 6 readings. The next three groups are switched on ahead,
// so a sensor has been on for at least three steps (60 us) before it is read. The other half is off to save power.
#include "quantum.h"
#include "he_keys.h"
#include "he_wiring.h"

#ifndef HE_PRESS
#    define HE_PRESS 124 // 0.1 V. Starting values: the test board has to show what suits the wanted switches.
#    define HE_RELEASE 100
#    define HE_RAPID 0
#endif
#define HE_AHEAD 3     // groups switched on ahead: the datasheet's power-on time is 45 us at most
#define HE_WAKE_US 50  // the same wait in slow mode, where only the group being read is on
#define HE_SETTLE_US 6 // 3.3 kOhm into the multiplexers: about 4 us (calculated)

static const pin_t    group_pin[8]  = {B0, B1, B2, B5, B9, B10, B12, B13};
static const pin_t    enable_pin[2] = {C9, C11};
static const he_set_t set           = {HE_PRESS, HE_RELEASE, HE_RAPID};
static he_key_t       key[8][12];
static uint16_t       level[8][12];
static bool           slow;

static void adc_start(void) {
    crmEnableADC1(true);
    ADC_COMMON->CCTRL = (8 - 2) << 16; // 216 MHz / 8 = 27 MHz, the limit is 28 MHz
    ADC1->CTRL1       = 0;
    ADC1->CTRL2       = ADC_CTRL2_ADCEN;
    wait_us(5); // power-up: 42 converter clocks
    ADC1->CTRL2 = ADC_CTRL2_ADCEN | ADC_CTRL2_ADCALINIT;
    while (ADC1->CTRL2 & ADC_CTRL2_ADCALINIT) {}
    ADC1->CTRL2 = ADC_CTRL2_ADCEN | ADC_CTRL2_ADCAL;
    while (ADC1->CTRL2 & ADC_CTRL2_ADCAL) {}
    ADC1->OSQ1 = 0;       // one reading at a time
    ADC1->SPT1 = 0x9249;                // 7.5 clocks on channels 10 to 15
    ADC1->SPT2 = 7 << 15 | 7 << 18;     // 239.5 clocks on channels 5 and 6: the CC lines come through 10 kOhm
}

uint16_t he_adc(uint8_t channel) {
    ADC1->OSQ3  = channel;
    ADC1->STS   = 0;
    ADC1->CTRL2 = ADC_CTRL2_ADCEN; // written while already on: starts one reading
    while (!(ADC1->STS & ADC_STS_OCCE)) {}
    return ADC1->ODT;
}

// Slow: one scan per millisecond with one group on for about 70 us at a time. The sensors then take 34 mA on average at most instead
// of 240 mA (calculated), and a key press is seen at most 1 ms later.
void he_set_slow(bool on) {
    slow = on;
    for (uint8_t g = 0; g < 8; g++) gpio_write_pin(group_pin[g], !on && g <= HE_AHEAD);
    if (!on) wait_us(HE_WAKE_US);
}

static void read_all(void) {
    for (uint8_t g = 0; g < 8; g++) {
        for (uint8_t i = 0; i <= (slow ? 0 : HE_AHEAD); i++) gpio_write_pin_high(group_pin[(g + i) % 8]);
        if (slow) wait_us(HE_WAKE_US);
        gpio_write_pin_low(enable_pin[0]);
        gpio_write_pin_low(enable_pin[1]);
        gpio_write_pin(C6, g & 1);
        gpio_write_pin(C7, g & 2);
        gpio_write_pin(C8, g & 4);
        for (uint8_t half = 0; half < 2; half++) {
            gpio_write_pin_low(enable_pin[!half]);
            gpio_write_pin_high(enable_pin[half]);
            wait_us(HE_SETTLE_US);
            for (uint8_t i = 0; i < 6; i++) level[g][2 * i + half] = he_adc(10 + i);
        }
        gpio_write_pin_low(group_pin[g]);
    }
}

void matrix_init_custom(void) {
    for (uint8_t i = 0; i < 8; i++) {
        gpio_write_pin_low(group_pin[i]);
        gpio_set_pin_output(group_pin[i]);
    }
    for (uint8_t i = 0; i < 2; i++) {
        gpio_write_pin_low(enable_pin[i]);
        gpio_set_pin_output(enable_pin[i]);
    }
    gpio_set_pin_output(C6);
    gpio_set_pin_output(C7);
    gpio_set_pin_output(C8);
    static const pin_t in[6] = {C0, C1, C2, C3, C4, C5};
    for (uint8_t i = 0; i < 6; i++) palSetLineMode(in[i], PAL_MODE_INPUT_ANALOG);
    adc_start();
    for (uint8_t i = 0; i <= HE_AHEAD; i++) gpio_write_pin_high(group_pin[i]);
    wait_ms(20);
    uint32_t sum[8][12] = {0};
    for (uint8_t n = 0; n < 16; n++) {
        read_all();
        for (uint8_t g = 0; g < 8; g++)
            for (uint8_t m = 0; m < 12; m++) sum[g][m] += level[g][m];
    }
    for (uint8_t g = 0; g < 8; g++)
        for (uint8_t m = 0; m < 12; m++) key[g][m].rest = sum[g][m] / 16;
}

bool matrix_scan_custom(matrix_row_t current_matrix[]) {
    static uint16_t second, tick;
    if (slow && timer_read() == tick) return false;
    tick = timer_read();
    matrix_row_t    now[MATRIX_ROWS] = {0};
    bool            changed = false, drift = timer_elapsed(second) >= 1000;
    if (drift) second = timer_read();
    read_all();
    for (uint8_t g = 0; g < 8; g++) {
        for (uint8_t m = 0; m < 12; m++) {
            uint8_t cell = he_cell[g][m];
            if (cell == HE_NONE) continue;
            if (he_key_update(&key[g][m], level[g][m], &set)) now[cell >> 4] |= (matrix_row_t)1 << (cell & 15);
            if (drift) he_key_drift(&key[g][m], level[g][m], &set);
        }
    }
    for (uint8_t r = 0; r < MATRIX_ROWS; r++) {
        changed |= now[r] != current_matrix[r];
        current_matrix[r] = now[r];
    }
    return changed;
}
