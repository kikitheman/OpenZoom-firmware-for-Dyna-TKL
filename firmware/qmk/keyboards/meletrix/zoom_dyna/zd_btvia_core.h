// SPDX-License-Identifier: GPL-2.0-or-later
// What the keyboard accepts over the screen's Bluetooth: keymap, lighting and tool settings. Refused: macros and auto-correct words (they type
// text), EEPROM reset, bootloader entry (VIA's and OpenZoom's own), and everything not listed. Plain C for the PC test.
#pragma once
#include <stdbool.h>
#include <stdint.h>

static inline bool zd_btvia_allowed(const uint8_t *d) {
    switch (d[0]) {
        case 0x01: case 0x02:                                   // protocol version, keyboard values
        case 0x04: case 0x05: case 0x06:                        // keycode get / set, keymap reset
        case 0x11: case 0x12: case 0x13: case 0x14: case 0x15:  // layers, keymap buffer, encoders
            return true;
        case 0x03:                                              // set keyboard value: layout options only
            return d[1] == 0x02;
        case 0x07: case 0x08: case 0x09:                        // custom values: tool (0) and lighting (3) channels
            if (d[1] == 3) return true;
            if (d[1] == 0 && d[2] == 13 && d[0] != 0x09) return d[3] == 0;   // zd_smart: settings only, no key counts and no locking
            if (d[1] == 0 && d[2] == 15 && d[0] == 0x07) return d[3] == 0 || d[3] == 6; // auto-correct: on/off and pause only, its words are typed
            return d[1] == 0 && !(d[0] == 0x07 && d[2] == 4 && d[3] == 9); // tool sub 9 starts the bootloader
        case 0x2A:                                              // per-key colours
            return true;
        default:
            return false;
    }
}
