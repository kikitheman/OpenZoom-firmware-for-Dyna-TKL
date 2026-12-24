// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include "he_core.h"

#define HE_KEYS 4
#define HE_SAMPLES 256
#define HE_EDGE 16 // in a curve, the sample at which the sensor or the signal switch is turned on

enum { SET_PRESS, SET_RELEASE, SET_ON_US, SET_SAMPLE, SET_LIGHTS, SET_TYPING, SET_CONTACT_US, SET_AVERAGE, SET_COUNT };
enum { LIGHTS_DARK, LIGHTS_STEADY, LIGHTS_DATA }; // LIGHTS_DATA: light data all the time, the worst case for the sensors

extern uint16_t he_set[SET_COUNT];
extern uint16_t he_level[HE_KEYS], he_half, he_scans;
extern uint8_t  he_contacts, he_pressed;
extern he_key_t he_key[HE_KEYS];
extern uint16_t he_samples[HE_SAMPLES];

bool he_change(uint8_t index, uint16_t value); // false: out of range
void he_measure_rest(void);
void he_noise(int8_t key, uint8_t bursts, he_stats_t *out); // key -1: the fixed half-supply level, no sensor
void he_curve_sensor_on(uint8_t key);
void he_curve_switch(uint8_t key);
