// SPDX-License-Identifier: GPL-3.0-or-later
// Settings and PC app access of the helpers: switch health (zd_health.h), macros after the fact and with blanks (zd_retro.h),
// cat mode (zd_cat.h), self-tuning Mod-Tap (zd_taphold.h).
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "quantum.h"

enum { ZD_HEALTH_COUNT = 1, ZD_HEALTH_FILTER = 2 };

typedef struct {
    uint8_t health;     // ZD_HEALTH_*
    uint8_t retro_s;    // seconds without a key after which the last keys are forgotten, 0 = never remember any (the default: the owner switches it on in the app)
    uint8_t retro_slot; // the macro that "save what I just typed" writes
    uint8_t cat;        // 0 off, 1 careful, 2 normal, 3 sensitive
    uint8_t tap;        // 1 = Mod-Tap learns, 0 = fixed 200 ms as in plain QMK
} zd_smart_t;
#define ZD_SMART_FIELDS 5

extern zd_smart_t zd_smart;
extern uint16_t   zd_smart_retro_sum; // check number of the macro saved last, so that a macro made by hand is not written over

void zd_smart_load(void); // start-up, before the modules
void zd_smart_save(void);

// PC app access (VIA custom value id 13):
//   sub 0       : [the settings in the order above] (kept by Save)
//   sub 1 get   : in [cell (1), 0, 0, 0] -> [the same, three keys of 8 bytes] (zd_health.h)
//   sub 2 set   : [cell, 0xFF = all] forget the counts: a new switch
//   sub 3 get   : [locked by cat mode, a macro waits at a blank]; set: [0 unlock / 1 lock]
//   sub 4 get   : in [number (1), 0, 0, 0] -> [the same, one Mod-Tap key of 16 bytes] (zd_taphold_core.h)
//   sub 5 set   : [0xFF] forget what Mod-Tap learned
bool zd_smart_get(uint8_t sub, uint8_t *data);
bool zd_smart_set(uint8_t sub, const uint8_t *in);
