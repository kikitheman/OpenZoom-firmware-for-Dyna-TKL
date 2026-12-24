// SPDX-License-Identifier: GPL-3.0-or-later
// What the PC reads about the Xbox controller. No QMK includes, unit tested on a PC (tests/steer).
//
// The interface has the class numbers and the report layout every Xbox 360 compatible controller uses. Windows does not go by a
// product number here: it asks for a "Microsoft OS string", then for a compatible ID, and "XUSB10" picks its own Xbox driver
// (xusb22.inf). So the keyboard keeps its own USB numbers.
#pragma once
#include <stdint.h>
#include <string.h>

typedef struct {
    int16_t  wheel;
    uint8_t  gas, brake;
    uint16_t buttons;
} zd_pad_t;

#define ZD_XPAD_EPSIZE 32
#define ZD_XPAD_DESC 40    // bytes added to the configuration descriptor
#define ZD_XPAD_REPORT 20
#define ZD_XPAD_VENDOR 0x5A // the request number Windows uses to ask for the compatible ID, our choice
#define ZD_XPAD_OS_STRING 18
#define ZD_XPAD_OS_ID 40

// The configuration descriptor with the controller's interface behind the others. Returns the new size.
static inline uint16_t zd_xpad_add(uint8_t *d, uint16_t size, uint8_t ep, uint8_t interval) {
    const uint8_t add[ZD_XPAD_DESC] = {
        9, 4, d[4], 0, 2, 0xFF, 0x5D, 0x01, 0,                                                              // interface
        17, 0x21, 0x00, 0x01, 0x01, 0x25, 0x80 | ep, ZD_XPAD_REPORT, 0, 0, 0, 0, 0x13, ep, 8, 0, 0,          // controller data
        7, 5, 0x80 | ep, 3, ZD_XPAD_EPSIZE, 0, interval,                                                    // reports to the PC
        7, 5, ep, 3, ZD_XPAD_EPSIZE, 0, interval,                                                           // lights and rumble, not used
    };
    memcpy(d + size, add, sizeof add);
    size += sizeof add;
    d[2] = size & 0xFF;
    d[3] = size >> 8;
    d[4]++;
    return size;
}

static inline void zd_xpad_report(uint8_t r[ZD_XPAD_REPORT], const zd_pad_t *p) {
    memset(r, 0, ZD_XPAD_REPORT);
    r[1] = ZD_XPAD_REPORT;
    r[2] = p->buttons & 0xFF;
    r[3] = p->buttons >> 8;
    r[4] = p->brake; // left trigger
    r[5] = p->gas;   // right trigger
    r[6] = (uint16_t)p->wheel & 0xFF;
    r[7] = (uint16_t)p->wheel >> 8;
}

static inline void zd_xpad_os_string(uint8_t s[ZD_XPAD_OS_STRING]) {
    static const char sign[] = "MSFT100";
    memset(s, 0, ZD_XPAD_OS_STRING);
    s[0] = ZD_XPAD_OS_STRING;
    s[1] = 3;
    for (uint8_t i = 0; i < 7; i++) s[2 + 2 * i] = sign[i];
    s[16] = ZD_XPAD_VENDOR;
}

static inline void zd_xpad_os_id(uint8_t b[ZD_XPAD_OS_ID], uint8_t interface) {
    memset(b, 0, ZD_XPAD_OS_ID);
    b[0]  = ZD_XPAD_OS_ID;
    b[5]  = 1; // version 1.00
    b[6]  = 4; // compatible IDs
    b[8]  = 1; // for one interface
    b[16] = interface;
    b[17] = 1;
    memcpy(&b[18], "XUSB10", 6);
}
