// SPDX-License-Identifier: GPL-2.0-or-later
// Reads the 4 keys of the HE test board (hardware/he-pcb/kicad/test-board).
//
// Every scan has two parts:
//  1. Sensors off. A switched-off TMAG5253 lets go of its output, so the chip's own pull-up (65 to 130 kOhm) puts 3.3 V
//     on each switch contact. The socket's maker asks for at least 2 V and 10 uA; this gives about 3.3 V and 25 to 50 uA.
//  2. One sensor group on at a time, wait until it is ready, read its two keys.
#include "quantum.h"
#include "he.h"
#include "ws2812.h"

#define SENSE C0 // ADC1_IN10, behind both signal switches
#define SENSE_CHANNEL 10
#define SWITCH_GND 2  // input S3 of both switches
#define SWITCH_HALF 7 // input S8 of the first switch: fixed half-supply level
#define LIGHT_BITS (WS2812_LED_COUNT * 24 + 1000 * WS2812_TRST_US / WS2812_TIMING)

static const pin_t group_pin[2] = {B0, B1};
static const pin_t enable_pin[2] = {C9, C11};
static const struct { uint8_t group, chip, input; } wiring[HE_KEYS] = {{0, 0, 0}, {1, 0, 1}, {0, 1, 0}, {1, 1, 1}};

//                              press release on_us sample lights typing contact_us average
uint16_t he_set[SET_COUNT]   = {124,  100,    60,   3,     1,     1,     100,       8};
static const uint16_t low[]  = {2,    1,      1,    0,     0,     0,     1,         1};
static const uint16_t high[] = {4000, 4000,   2000, 7,     2,     1,     2000,      HE_SAMPLES};

uint16_t he_level[HE_KEYS], he_half, he_scans, he_samples[HE_SAMPLES];
uint8_t  he_contacts, he_pressed;
he_key_t he_key[HE_KEYS];

static void address(uint8_t input) {
    gpio_write_pin(C6, input & 1);
    gpio_write_pin(C7, input & 2);
    gpio_write_pin(C8, input & 4);
}

static void route(uint8_t chip, uint8_t input) { // never both switches on at once
    gpio_write_pin_low(enable_pin[!chip]);
    gpio_write_pin_low(enable_pin[chip]);
    address(input);
    gpio_write_pin_high(enable_pin[chip]);
}

static void groups_off(void) {
    gpio_write_pin_low(group_pin[0]);
    gpio_write_pin_low(group_pin[1]);
}

static void adc_start(void) {
    crmEnableADC1(true);
    ADC_COMMON->CCTRL = (8 - 2) << 16; // 216 MHz / 8 = 27 MHz, the limit is 28 MHz
    ADC1->CTRL1 = 0;
    ADC1->CTRL2 = ADC_CTRL2_ADCEN;
    wait_us(5); // power-up: 42 converter clocks
    ADC1->CTRL2 = ADC_CTRL2_ADCEN | ADC_CTRL2_ADCALINIT;
    while (ADC1->CTRL2 & ADC_CTRL2_ADCALINIT) {}
    ADC1->CTRL2 = ADC_CTRL2_ADCEN | ADC_CTRL2_ADCAL;
    while (ADC1->CTRL2 & ADC_CTRL2_ADCAL) {}
    ADC1->OSQ1 = 0; // one channel
    ADC1->OSQ3 = SENSE_CHANNEL;
}

// Back-to-back conversions, (sampling + 12.5) / 27 MHz apart. "edge" goes high right after conversion HE_EDGE - 1.
static void sample(uint16_t *out, uint16_t n, pin_t edge) {
    ADC1->SPT1 = (uint32_t)he_set[SET_SAMPLE] << (3 * (SENSE_CHANNEL - 10));
    chSysLock(); // at most 256 conversions: 2.4 ms with the longest sampling time, 0.2 ms with 7.5 clocks
    ADC1->STS   = 0;
    ADC1->CTRL2 = ADC_CTRL2_ADCEN | ADC_CTRL2_RPEN;
    ADC1->CTRL2 = ADC_CTRL2_ADCEN | ADC_CTRL2_RPEN; // the second write starts it
    for (uint16_t i = 0; i < n; i++) {
        while (!(ADC1->STS & ADC_STS_OCCE)) {}
        out[i] = ADC1->ODT;
        if (i == HE_EDGE - 1 && edge != NO_PIN) gpio_write_pin_high(edge);
    }
    ADC1->CTRL2 = 0; // stops the repetition
    ADC1->CTRL2 = ADC_CTRL2_ADCEN;
    chSysUnlock();
    wait_us(5);
}

static uint16_t read_level(void) {
    uint32_t sum = 0;
    uint16_t n = he_set[SET_AVERAGE];
    static uint16_t v[HE_SAMPLES];
    sample(v, n, NO_PIN);
    for (uint16_t i = 0; i < n; i++) sum += v[i];
    return (sum + n / 2) / n;
}

static uint8_t read_contacts(void) {
    uint8_t closed = 0;
    groups_off();
    palSetLineMode(SENSE, PAL_MODE_INPUT_PULLUP);
    for (uint8_t k = 0; k < HE_KEYS; k++) {
        route(wiring[k].chip, wiring[k].input);
        wait_us(he_set[SET_CONTACT_US]);
        if (!gpio_read_pin(SENSE)) closed |= 1 << k;
    }
    palSetLineMode(SENSE, PAL_MODE_INPUT_ANALOG);
    return closed;
}

static void read_sensors(void) {
    for (uint8_t g = 0; g < 2; g++) {
        gpio_write_pin_high(group_pin[g]);
        wait_us(he_set[SET_ON_US]); // the datasheet's power-on time is 45 us at most
        for (uint8_t k = 0; k < HE_KEYS; k++) {
            if (wiring[k].group != g) continue;
            route(wiring[k].chip, wiring[k].input);
            wait_us(10); // 3.3 kOhm into the two signal switches: about 4 us, 7 us on key 3 with its extra 220 pF (calculated)
            he_level[k] = read_level();
        }
        gpio_write_pin_low(group_pin[g]);
    }
    route(0, SWITCH_HALF);
    wait_us(20);
    he_half = read_level();
}

// Key lights. The driver sends the frame over and over; outside LIGHTS_DATA it is stopped in the quiet part of the frame.
static void lights_stop(void) {
    while (dmaStreamGetTransactionSize(WS2812_PWM_DMA_STREAM) > 50 || dmaStreamGetTransactionSize(WS2812_PWM_DMA_STREAM) < 5) {}
    dmaStreamDisable(WS2812_PWM_DMA_STREAM);
}

static void lights_run(void) {
    dmaStreamDisable(WS2812_PWM_DMA_STREAM);
    dmaStreamSetTransactionSize(WS2812_PWM_DMA_STREAM, LIGHT_BITS);
    dmaStreamEnable(WS2812_PWM_DMA_STREAM);
}

static void lights_show(void) {
    for (uint8_t k = 0; k < HE_KEYS; k++) {
        bool down = he_pressed >> k & 1, lit = he_set[SET_LIGHTS] != LIGHTS_DARK;
        ws2812_set_color(k, 0, lit && down ? 80 : 0, lit && !down ? 40 : 0); // blue: up, green: pressed
    }
    ws2812_flush();
    lights_run();
    if (he_set[SET_LIGHTS] != LIGHTS_DATA) {
        wait_us(50); // past the start of the frame
        lights_stop();
    }
}

bool he_change(uint8_t index, uint16_t value) {
    if (index >= SET_COUNT || value < low[index] || value > high[index]) return false;
    he_set[index] = value;
    if (he_set[SET_RELEASE] >= he_set[SET_PRESS]) he_set[SET_RELEASE] = he_set[SET_PRESS] - 1;
    if (index == SET_LIGHTS) lights_show();
    return true;
}

void he_measure_rest(void) { // keys must be up
    uint32_t sum[HE_KEYS] = {0};
    uint8_t  closed = read_contacts();
    for (uint8_t i = 0; i < 16; i++) {
        read_sensors();
        for (uint8_t k = 0; k < HE_KEYS; k++) sum[k] += he_level[k];
    }
    for (uint8_t k = 0; k < HE_KEYS; k++) he_key[k] = (he_key_t){closed >> k & 1 ? HE_NO_REST : (sum[k] + 8) / 16, false};
}

void he_noise(int8_t key, uint8_t bursts, he_stats_t *out) {
    *out = (he_stats_t){0};
    groups_off();
    if (key < 0) {
        route(0, SWITCH_HALF);
    } else {
        gpio_write_pin_high(group_pin[wiring[key].group]);
        route(wiring[key].chip, wiring[key].input);
    }
    wait_ms(1);
    while (bursts--) {
        sample(he_samples, HE_SAMPLES, NO_PIN);
        he_stats_add(out, he_samples, HE_SAMPLES);
    }
    groups_off();
}

void he_curve_sensor_on(uint8_t key) {
    groups_off();
    route(wiring[key].chip, SWITCH_GND); // start from 0 V
    address(wiring[key].input);
    wait_ms(2);
    sample(he_samples, HE_SAMPLES, group_pin[wiring[key].group]);
    groups_off();
}

void he_curve_switch(uint8_t key) { // the sensor is ready, the signal switch turns to it from 0 V
    groups_off();
    gpio_write_pin_high(group_pin[wiring[key].group]);
    route(wiring[key].chip, SWITCH_GND);
    wait_ms(1);
    gpio_write_pin_low(enable_pin[wiring[key].chip]); // the pin side keeps its 0 V until the switch closes again
    address(wiring[key].input);
    sample(he_samples, HE_SAMPLES, enable_pin[wiring[key].chip]);
    groups_off();
}

void matrix_init_custom(void) {
    for (uint8_t i = 0; i < 2; i++) {
        gpio_write_pin_low(group_pin[i]);
        gpio_set_pin_output(group_pin[i]);
        gpio_write_pin_low(enable_pin[i]);
        gpio_set_pin_output(enable_pin[i]);
    }
    gpio_set_pin_output(C6);
    gpio_set_pin_output(C7);
    gpio_set_pin_output(C8);
    palSetLineMode(SENSE, PAL_MODE_INPUT_ANALOG);
    adc_start();
    wait_ms(20);
    he_measure_rest();
    ws2812_init();
    lights_show();
}

bool matrix_scan_custom(matrix_row_t current_matrix[]) {
    uint8_t pressed = 0;
    he_contacts = read_contacts();
    read_sensors();
    for (uint8_t k = 0; k < HE_KEYS; k++) {
        if (he_key_update(&he_key[k], he_level[k], he_contacts >> k & 1, he_set[SET_PRESS], he_set[SET_RELEASE])) pressed |= 1 << k;
    }
    he_scans++;
    if (pressed != he_pressed) {
        he_pressed = pressed;
        lights_show();
    }
    matrix_row_t row = he_set[SET_TYPING] ? pressed : 0;
    bool changed = row != current_matrix[0];
    current_matrix[0] = row;
    return changed;
}
