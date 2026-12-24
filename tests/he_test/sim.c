// SPDX-License-Identifier: GPL-2.0-or-later
// The HE test board as a model: runs the real matrix.c and he_usb.c on the PC. wiring.h is made from the KiCad netlist by run.py.
// Commands on stdin, one per line: "h" + 64 hex digits (a USB message), "s" (one scan), "m KEY MILLITESLA", "c KEY 0|1" (contact).
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "quantum.h"
#include "wiring.h" // SIM_KEYS: {group pin, enable pin, input, capacitor in pF}; SIM_ADDRESS, SIM_HALF_ENABLE, SIM_HALF_INPUT

static const struct { int group, enable, input; double extra; } key[4] = SIM_KEYS;
static const int address_pin[3] = SIM_ADDRESS;
int    pin_out[64];
int    sense_mode = PAL_MODE_INPUT_ANALOG;
double now, on_since[4], field[4], net[4], sense, half_v = 1.65, contact_min_v = 9;
int    contact[4], joined[4], light_dma = 1, light_left = 320;
ADC_TypeDef adc_regs;
ADC_Common_TypeDef adc_common;

static double noise(double mv) { double s = 0; for (int i = 0; i < 12; i++) s += rand() / (double)RAND_MAX; return (s - 6) * mv / 1000; }

static void step(double us) { // every node moves towards its source with its own time constant
    int input = 0, lines = 0;
    for (int i = 0; i < 3; i++) input |= pin_out[address_pin[i]] << i;
    now += us;
    light_left = ((light_left - 1 - (int)(us / 1.25)) % 320 + 320) % 320;
    double target = -1, tau = 0.017; // 100 ohm and the pin side
    if (sense_mode == PAL_MODE_INPUT_PULLUP) target = 3.3, tau = 130e3 * 170e-6;
    for (int k = 0; k < 4; k++) {
        int through = pin_out[key[k].enable] && input == key[k].input, ready = pin_out[key[k].group] && now - on_since[k] > 40;
        double c = 30e-6 + key[k].extra * 1e-6 + (through ? 170e-6 : 0);
        lines += through;
        if (through && !joined[k] && !contact[k]) sense = net[k] = (net[k] * (c - 170e-6) + sense * 170e-6) / c; // shares its charge with the switch
        joined[k] = through;
        if (contact[k]) {
            if (sense_mode == PAL_MODE_INPUT_PULLUP && through && net[k] > 0.5 && net[k] < contact_min_v) contact_min_v = net[k];
            net[k] = 0;
        } else if (pin_out[key[k].group]) {
            net[k] += ((ready ? 1.65 + field[k] * 0.03 : 0.2) - net[k]) * (1 - exp(-us / (3300 * c)));
        } else if (through && sense_mode == PAL_MODE_INPUT_PULLUP) {
            net[k] += (3.27 - net[k]) * (1 - exp(-us / (130e3 * c)));
        }
        if (through) target = net[k], tau = 0.017;
    }
    if (pin_out[SIM_HALF_ENABLE] && input == SIM_HALF_INPUT) target = half_v, lines++;
    else if (!lines && (pin_out[key[0].enable] || pin_out[key[2].enable])) target = 0;
    if (pin_out[key[0].enable] && pin_out[key[2].enable]) puts("ERROR both signal switches on"), exit(1);
    if (target >= 0) sense += (target - sense) * (1 - exp(-us / tau));
}

void wait_us(unsigned us) { for (unsigned i = 0; i < us; i++) step(1); }
void wait_ms(unsigned ms) { wait_us(ms * 1000); }
void gpio_write_pin(int p, int v) {
    v = !!v;
    for (int k = 0; k < 4; k++) if (key[k].group == p && v && !pin_out[p]) on_since[k] = now;
    pin_out[p] = v;
}
int  gpio_read_pin(int p) { return p == C0 && sense > 0.7 * 3.3; }
void palSetLineMode(int p, int mode) { if (p != C0) puts("ERROR pin mode"), exit(1); sense_mode = mode; }
ADC_TypeDef *adc_access(void) { // one conversion per result, with the sampling time that is set
    static const double clocks[8] = {1.5, 7.5, 13.5, 28.5, 41.5, 55.5, 71.5, 239.5};
    static int turn;
    if (adc_regs.CTRL2 & ADC_CTRL2_RPEN && (turn ^= 1)) {
        step((clocks[adc_regs.SPT1 & 7] + 12.5) / 27);
        double v = (sense + noise(0.7)) / 3.3 * 4095 + 0.5;
        adc_regs.ODT = v < 0 ? 0 : v > 4095 ? 4095 : (unsigned)v;
        adc_regs.STS = ADC_STS_OCCE;
        if (adc_regs.OSQ3 != 10 || adc_regs.OSQ1) puts("ERROR converter input"), exit(1);
    }
    adc_regs.CTRL2 &= ~(ADC_CTRL2_ADCAL | ADC_CTRL2_ADCALINIT);
    return &adc_regs;
}
unsigned light_count(void) { step(1.25); return light_dma ? light_left : 0; }
void light_enable(int on) { light_dma = on; }
void light_size(unsigned n) { if (n != 320) puts("ERROR light frame"), exit(1); light_left = 320; }
unsigned char colour[4][3];
void ws2812_init(void) {}
void ws2812_flush(void) {}
void ws2812_set_color(int i, unsigned char r, unsigned char g, unsigned char b) { colour[i][0] = r, colour[i][1] = g, colour[i][2] = b; }
void raw_hid_send(unsigned char *d, unsigned char n) { putchar('h'); for (int i = 0; i < n; i++) printf("%02x", d[i]); puts(""); }
void raw_hid_receive(unsigned char *d, unsigned char n);

int main(void) {
    char line[200];
    unsigned row[1] = {0};
    setvbuf(stdout, NULL, _IONBF, 0);
    for (int k = 0; k < 4; k++) field[k] = 2;
    matrix_init_custom();
    while (fgets(line, sizeof line, stdin)) {
        int k; double v;
        if (line[0] == 'h') {
            unsigned char d[32];
            for (int i = 0; i < 32; i++) { unsigned x; sscanf(line + 1 + 2 * i, "%2x", &x); d[i] = x; }
            raw_hid_receive(d, 32);
        } else if (line[0] == 's') {
            double t = now;
            matrix_scan_custom(row);
            printf("s row %u us %.0f data %d contact_v %.2f light %d,%d,%d\n", row[0], now - t, light_dma, contact_min_v, colour[0][0], colour[0][1], colour[0][2]);
        } else if (sscanf(line, "m %d %lf", &k, &v) == 2) field[k] = v;
        else if (sscanf(line, "c %d %lf", &k, &v) == 2) contact[k] = (int)v;
    }
}
