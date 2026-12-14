// SPDX-License-Identifier: GPL-3.0-or-later
// Read-only test of the screen module's ROM boot loader over the keyboard's screen UART.
// Protocol notes: docs/investigation-screen-firmware.md. Not tested on hardware.
//
// Only three boot-loader commands are ever sent, all fixed in this file: read enable (6),
// read flash (8) and leave the boot loader (0x10). There is no write, erase or run command here.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#define ZD_SCREEN_ROM_HID_ID 0x2C
#define ZD_SCREEN_ROM_MAX_READ 256

// Steps; the status report gives the step reached and the result.
enum {
    ZD_ROM_IDLE = 0,    // nothing armed
    ZD_ROM_ARMED,       // waiting for the module's greeting (reconnect the screen now)
    ZD_ROM_WAIT_OK,     // answered the greeting, waiting for "ok"
    ZD_ROM_WAIT_ENABLE, // sent read enable
    ZD_ROM_WAIT_DATA,   // sent the flash read
    ZD_ROM_OPEN,        // session kept open: the host may ask for more reads, or leave
    ZD_ROM_WAIT_LEAVE,  // sent "leave boot loader"
    ZD_ROM_DONE,        // data read and boot loader left
    ZD_ROM_FAILED,      // see the error code
};

enum {
    ZD_ROM_ERR_NONE = 0,
    ZD_ROM_ERR_NO_GREETING, // armed time ran out without a greeting
    ZD_ROM_ERR_NO_OK,       // no "ok" after our answer (answer too late?)
    ZD_ROM_ERR_ENABLE,      // read enable refused or no reply
    ZD_ROM_ERR_READ,        // read refused, wrong echo or no reply
    ZD_ROM_ERR_LEAVE,       // no reply to "leave"
    ZD_ROM_ERR_CANCELLED,
    ZD_ROM_ERR_SEND,        // could not queue bytes on the UART
};

// True while armed or talking to the boot loader: the normal screen driver must not send
// (stray bytes inside the boot window make the ROM skip the boot loader) and must hand
// received bytes to zd_screen_rom_feed() instead of its frame parser.
bool zd_screen_rom_busy(void);
void zd_screen_rom_feed(uint8_t b);
void zd_screen_rom_task(void);

// Raw HID report ZD_SCREEN_ROM_HID_ID (tools/winhid.py screen rom). Returns true if handled.
bool zd_screen_rom_hid(uint8_t *data, uint8_t length);

// Provided by zd_screen_clean.c.
bool zd_screen_put_raw(const uint8_t *data, uint16_t len); // queue bytes, all or nothing
void zd_screen_restart(void);                              // rerun the normal start-up sequence
void zd_screen_pins_override(uint8_t low_mask);          // bit 0 PA4, bit 1 PA11, bit 2 PC15 driven low; 0 = normal
