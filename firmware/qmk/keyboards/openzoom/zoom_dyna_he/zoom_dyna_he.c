// SPDX-License-Identifier: GPL-2.0-or-later
#include "quantum.h"
#include "he_keys.h"
#ifdef VIA_ENABLE
#    include "via.h"
#endif

void keyboard_pre_init_kb(void) {
    // Both chargers off until the USB port is known to be strong enough, see below.
    gpio_write_pin_high(CHARGER_1_OFF_PIN);
    gpio_set_pin_output(CHARGER_1_OFF_PIN);
    gpio_write_pin_low(CHARGER_2_ON_PIN);
    gpio_set_pin_output(CHARGER_2_ON_PIN);
    gpio_write_pin_high(LED_POWER_PIN);
    gpio_set_pin_output(LED_POWER_PIN);
    palSetLineMode(A5, PAL_MODE_INPUT_ANALOG);
    palSetLineMode(A6, PAL_MODE_INPUT_ANALOG);
    gpio_set_pin_input_high(CHARGING_PIN);
    keyboard_pre_init_user();
}

// Charger 1 takes up to 400 mA (3.3 kOhm: 364 mA, 10 % tolerance). The board looks at the USB port's strength once a second and believes it
// after two equal readings. A port of 1.5 A or more charges at any time. On a 500 mA port the owner chooses (PC app, saved):
//   charge_weak = 1  the key lights go off and the sensors slow down (he_set_slow) first, the charger starts a second later; when the
//                    cell is full, or the port is gone, the lights come back
//   charge_weak = 0  no charging there
// All calculated, not measured. Charger 2 stays off until charging both has been tried on hardware.
enum { PORT_NONE, PORT_500, PORT_1500 };
static struct { uint8_t magic, charge_weak; } saved = {SAVED_MAGIC, 1};
static bool saving, asleep;

static void lights(void) {
#ifdef RGB_MATRIX_ENABLE
    rgb_matrix_set_suspend_state(saving || asleep);
#endif
    gpio_write_pin(LED_POWER_PIN, !saving && !asleep);
}

static void charge_task(void) {
    static uint16_t last;
    static uint8_t  before, idle;
    static bool     full, charging;
    if (timer_elapsed(last) < 1000) return;
    last = timer_read();

    uint16_t a = he_adc(5), b = he_adc(6), cc = a > b ? a : b;
    uint8_t  port = cc >= PORT_STRONG ? PORT_1500 : cc >= PORT_THERE ? PORT_500 : PORT_NONE;
    bool     sure = port == before;
    before        = port;
    if (port != PORT_500 || !saved.charge_weak) full = false;
    // The charger pulls CHARGING_PIN low while it works.
    idle = charging && port == PORT_500 && gpio_read_pin(CHARGING_PIN) ? idle + 1 : 0;
    if (idle >= 5) full = true;

    bool weak = sure && port == PORT_500 && saved.charge_weak && !full;
    charging  = (sure && port == PORT_1500) || (weak && saving);
    gpio_write_pin(CHARGER_1_OFF_PIN, !charging); // off before the lights and sensors come back
    if (weak != saving) {
        saving = weak;
        lights();
        he_set_slow(weak);
    }
}

void keyboard_post_init_kb(void) {
#ifdef VIA_ENABLE
    uint8_t s[2];
    via_read_custom_config(s, 0, sizeof(s));
    if (s[0] == SAVED_MAGIC && s[1] <= 1) saved.charge_weak = s[1];
#endif
    keyboard_post_init_user();
}

void housekeeping_task_kb(void) {
    charge_task();
    housekeeping_task_user();
}

#ifdef VIA_ENABLE
// Same place in the protocol as the settings of the stock board's firmware (zd_tune.c): [command, channel 0, value 4, sub, value].
// Only sub 12 exists here; every other setting answers "unhandled", so the app knows that this board does not have it.
void via_custom_value_command_kb(uint8_t *data, uint8_t length) {
    if (data[1] == id_custom_channel) {
        if (data[0] == id_custom_save) {
            via_update_custom_config(&saved, 0, sizeof(saved));
            return;
        }
        if (data[2] == 4 && data[3] == 12) {
            if (data[0] == id_custom_get_value) {
                data[4] = saved.charge_weak;
                return;
            }
            if (data[0] == id_custom_set_value && data[4] <= 1) {
                saved.charge_weak = data[4];
                return;
            }
        }
    }
    data[0] = id_unhandled;
}
#endif

// Runs again and again while the computer sleeps, and on a wall charger without data. Charging goes on by the same rules.
void suspend_power_down_kb(void) {
    if (!asleep) {
        asleep = true;
        lights();
    }
    charge_task();
    suspend_power_down_user();
}

void suspend_wakeup_init_kb(void) {
    asleep = false;
    lights();
    suspend_wakeup_init_user();
}
