// SPDX-License-Identifier: GPL-2.0-or-later
// The main board as a model: runs the real matrix.c on the PC. wiring.h is made from the KiCad netlist by run.py.
// Commands on stdin: "s" (scan, prints the rows and the time), "f KEY MILLITESLA", "c KEY 0|1" (contact), "w SECONDS" (scans once a second),
// "u CC1 CC2" (volts on the two CC lines), "h SECONDS" (housekeeping, prints charger 1, charger 2, lights),
// "e 0|1" (cell full), "v 7|8|9 VALUE SUB CHARGE" (command from the PC app, prints the answer), "p" (restart with the saved settings),
// "z 0|1" (computer sleeps), "r MILLISECONDS" (runs the board, prints scans per second and the sensors' average current, at most 5 mA each),
// "i" (power up again), "n MILLIVOLT" (noise).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "quantum.h"
#include "via.h"
#include "wiring.h" // SIM_KEYS: {group pin, enable pin, address, analog pin}; SIM_ADDRESS: three pins

static const struct { int group, enable, input, analog; } key[90] = SIM_KEYS;
static const int address_pin[3] = SIM_ADDRESS;
static double    cc[2], used;
static int       full, asleep, lights_off, sensors[96];
static uint8_t   flash[VIA_EEPROM_CUSTOM_CONFIG_SIZE];
static int       out[96], contact[90];
static double    now, on_since[96], moved_at, field[90], noise_mv = 0.7;
ADC_TypeDef        regs;
ADC_Common_TypeDef adc_common;

static void fail(const char *why) { printf("ERROR %s\n", why); exit(1); }
static void pass(double us) {
    now += us;
    for (int p = 0; p < 96; p++) if (out[p]) used += sensors[p] * 5 * us;
}
void wait_us(unsigned us) { pass(us); }
void wait_ms(unsigned ms) { pass(ms * 1000.0); }
int  gpio_read_pin(int p) { if (p != A0) fail("pin read"); return out[A8] || full; }
void rgb_matrix_set_suspend_state(bool on) { lights_off = on; }
void via_read_custom_config(void *to, uint32_t at, uint32_t n) { memcpy(to, flash + at, n); }
void via_update_custom_config(const void *from, uint32_t at, uint32_t n) { memcpy(flash + at, from, n); }
uint16_t timer_read(void) { return (uint16_t)(uint64_t)(now / 1000); }
uint16_t timer_elapsed(uint16_t t) { return timer_read() - t; }
void palSetLineMode(int p, int mode) { if ((p < C0 || p > C5) && p != A5 && p != A6) fail("pin mode"); }
void gpio_write_pin(int p, int v) {
    v = !!v;
    if (v != out[p]) on_since[p] = now;
    for (int i = 0; i < 3; i++) if (p == address_pin[i] && v != out[p]) moved_at = now;
    out[p] = v;
    if (!out[A8] && cc[0] < 0.66 && cc[1] < 0.66 && (out[A1] || (p == A8 && !lights_off))) fail("charging from a weak port with the lights on");
    if (p == A1 && v == lights_off) fail("light data and light supply disagree");
    if ((p == C9 || p == C11) && v) moved_at = now;
    if (out[C9] && out[C11]) fail("two multiplexers on one input");
    for (int i = 0; i < 3; i++) if (p == address_pin[i] && moved_at == now && (out[C9] || out[C11])) fail("address changed with a multiplexer on");
}
static uint32_t convert(void) {
    if (regs.OSQ3 == 5 || regs.OSQ3 == 6) return (uint32_t)(cc[regs.OSQ3 - 5] / 3.3 * 4095 + 0.5);
    int input = 0, analog = C0 + (int)regs.OSQ3 - 10, found = -1;
    for (int i = 0; i < 3; i++) input |= out[address_pin[i]] << i;
    for (int k = 0; k < 90; k++)
        if (key[k].analog == analog && out[key[k].enable] && key[k].input == input) { if (found >= 0) fail("two keys on one input"); found = k; }
    if (!out[C9] && !out[C11]) fail("reading with no multiplexer on");
    if (now - moved_at < 5) fail("read before the signal settled");
    if (found < 0) return 0; // unused input: ground
    if (contact[found]) return 0;
    if (!out[key[found].group]) fail("sensor is off");
    if (now - on_since[key[found].group] < 45) fail("sensor read too early");
    double n = 0;
    for (int i = 0; i < 12; i++) n += rand() / (double)RAND_MAX;
    double v = 1.65 + field[found] * 0.03 + (n - 6) * noise_mv / 1000;
    v = v < 0.15 ? 0.15 : v > 3.15 ? 3.15 : v;
    return (uint32_t)(v / 3.3 * 4095 + 0.5);
}
ADC_TypeDef *adc_access(void) { // the write of OSQ3 and STS = 0 come first, so the reading is made when the flag is looked at
    static int ready;
    regs.CTRL2 &= ~(ADC_CTRL2_ADCAL | ADC_CTRL2_ADCALINIT);
    if (!(regs.STS & ADC_STS_OCCE) && regs.OSQ3 >= 5 && ready++ == 1) {
        if (regs.OSQ1 || regs.SPT1 != 0x9249 || regs.SPT2 != 0x1F8000) fail("converter set-up");
        pass((7.5 + 12.5) / 27); // the fastest it can be: no time counted for the program itself
        regs.ODT = convert();
        regs.STS = ADC_STS_OCCE;
        ready = 0;
    }
    return &regs;
}

int main(void) {
    char line[100];
    matrix_row_t row[MATRIX_ROWS] = {0};
    setvbuf(stdout, NULL, _IONBF, 0);
    for (int k = 0; k < 90; k++) field[k] = k % 2 ? 2 : -2; // magnets fitted both ways round
    for (int k = 0; k < 90; k++) sensors[key[k].group]++;
    out[A8] = 1; // its pull-up
    keyboard_pre_init_kb();
    if (!out[A8] || out[F6]) fail("a charger is on at the start");
    matrix_init_custom();
    keyboard_post_init_kb();
    while (fgets(line, sizeof line, stdin)) {
        int k; double v;
        if (line[0] == 's') {
            double t = now;
            matrix_scan_custom(row);
            for (int r = 0; r < MATRIX_ROWS; r++) printf("%u ", row[r]);
            printf("%.0f\n", now - t);
        } else if (sscanf(line, "h %d", &k) == 1) {
            while (k--) { now += 1e6; asleep ? suspend_power_down_kb() : housekeeping_task_kb(); }
            printf("%d %d %d\n", !out[A8], out[F6], out[A1]);
        } else if (sscanf(line, "u %lf %lf", &cc[0], &cc[1]) == 2) continue;
        else if (sscanf(line, "e %d", &k) == 1) full = k;
        else if (sscanf(line, "z %d", &k) == 1) { if (asleep && !k) { rgb_matrix_set_suspend_state(false); suspend_wakeup_init_kb(); } asleep = k; }
        else if (line[0] == 'p') keyboard_post_init_kb();
        else if (line[0] == 'v') {
            int     c, id, sub, charge;
            uint8_t d[32] = {0};
            if (sscanf(line, "v %d %d %d %d", &c, &id, &sub, &charge) != 4) fail("command");
            d[0] = c, d[2] = id, d[3] = sub, d[4] = charge;
            via_custom_value_command_kb(d, sizeof d);
            printf("%d %d\n", d[0], d[4]);
        } else if (sscanf(line, "r %d", &k) == 1) {
            double end = now + k * 1000.0, t0 = now, u0 = used;
            int    n = 0;
            while (now < end) {
                double t = now;
                matrix_scan_custom(row);
                n += now > t;
                housekeeping_task_kb();
                pass(20); // the rest of the program
            }
            printf("%.0f %.0f\n", n / ((now - t0) / 1e6), (used - u0) / (now - t0));
        } else if (line[0] == 'i') matrix_init_custom();
        else if (sscanf(line, "w %d", &k) == 1) while (k--) { now += 1e6; matrix_scan_custom(row); }
        else if (sscanf(line, "n %lf", &v) == 1) noise_mv = v;
        else if (sscanf(line, "f %d %lf", &k, &v) == 2) field[k] = v;
        else if (sscanf(line, "c %d %lf", &k, &v) == 2) contact[k] = (int)v;
    }
}
