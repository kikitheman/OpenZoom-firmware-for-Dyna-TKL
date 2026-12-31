// SPDX-License-Identifier: GPL-3.0-or-later
// Settings of the helpers, see zd_smart.h. Block at ZD_SMART_EEPROM_ADDR: 'S', 1, settings, check number (2), checksum.
#include "quantum.h"
#include "dynamic_keymap.h"
#include "eeprom.h"
#include "zd_smart.h"
#include "zd_blocks.h"
#include "zd_cat.h"
#include "zd_health.h"
#include "zd_retro.h"
#include "zd_taphold.h"

#define BYTES (2 + ZD_SMART_FIELDS + 2 + 1)
_Static_assert(BYTES <= ZD_SMART_EEPROM_BYTES, "settings block too small");
_Static_assert(sizeof(zd_smart_t) == ZD_SMART_FIELDS, "one byte per setting");

zd_smart_t zd_smart = {ZD_HEALTH_COUNT | ZD_HEALTH_FILTER, 0, 15, 0, 1};
uint16_t   zd_smart_retro_sum;

static bool valid(const uint8_t *s) {
    return s[0] <= 3 && s[1] <= 30 && s[2] < DYNAMIC_KEYMAP_MACRO_COUNT && s[3] <= 3 && s[4] <= 1;
}

static uint8_t sum(const uint8_t *b) {
    uint8_t s = 0x5C;
    for (uint8_t i = 0; i < BYTES - 1; i++) s = (uint8_t)(s * 3 + b[i]);
    return s;
}

void zd_smart_load(void) {
    uint8_t b[BYTES];
    eeprom_read_block(b, (void *)(uintptr_t)ZD_SMART_EEPROM_ADDR, BYTES);
    if (b[0] != 'S' || b[1] != 1) return;
    if (b[BYTES - 1] != sum(b) || !valid(&b[2])) {
        zd_blocks_bad |= ZD_BAD_SMART;
        return;
    }
    memcpy(&zd_smart, &b[2], ZD_SMART_FIELDS);
    zd_smart_retro_sum = b[2 + ZD_SMART_FIELDS] | b[3 + ZD_SMART_FIELDS] << 8;
}

void zd_smart_save(void) {
    uint8_t b[BYTES] = {'S', 1};
    memcpy(&b[2], &zd_smart, ZD_SMART_FIELDS);
    b[2 + ZD_SMART_FIELDS] = zd_smart_retro_sum;
    b[3 + ZD_SMART_FIELDS] = zd_smart_retro_sum >> 8;
    b[BYTES - 1]           = sum(b);
    eeprom_update_block(b, (void *)(uintptr_t)ZD_SMART_EEPROM_ADDR, BYTES);
}

bool zd_smart_get(uint8_t sub, uint8_t *d) {
    switch (sub) {
        case 0:
            memcpy(d, &zd_smart, ZD_SMART_FIELDS);
            return true;
        case 1:
            return zd_health_get(d[0], &d[4]);
        case 3:
            d[0] = zd_cat_locked();
            d[1] = zd_retro_waiting();
            return true;
        case 4:
            return zd_taphold_get(d[0], &d[4]);
    }
    return false;
}

bool zd_smart_set(uint8_t sub, const uint8_t *in) {
    switch (sub) {
        case 0:
            if (!valid(in)) return false;
            memcpy(&zd_smart, in, ZD_SMART_FIELDS);
            if (!zd_smart.retro_s) zd_retro_forget();
            return true;
        case 2:
            zd_health_reset(in[0]);
            return true;
        case 3:
            zd_cat_lock(in[0] != 0);
            return true;
        case 5:
            if (in[0] != 0xFF) return false;
            zd_taphold_forget();
            return true;
    }
    return false;
}
