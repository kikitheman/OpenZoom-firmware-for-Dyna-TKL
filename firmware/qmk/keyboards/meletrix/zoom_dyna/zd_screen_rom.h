// SPDX-License-Identifier: GPL-3.0-or-later
// Test of the screen module's ROM boot loader over the keyboard's screen UART (research only, built with
// ZD_SCREEN_ROM=yes). Protocol notes: docs/investigation-screen-firmware.md.
//
// Note on the ROM's framing: after the 7-byte header it reads as many data bytes as the length field says,
// for every command except read flash (8) and read RAM (10). So a command without data must carry length 0;
// the block erase therefore sends length 0, which the ROM treats as one 4 KB block.
//
// Boot-loader commands sent, all fixed in this file: read enable (6), read flash (8), leave (0x10), read
// flash ID (0x23), status register (0x1B) and MD5 of a flash range (0x1F, read only); for the write test only: block erase (12) and write flash (2),
// refused by this code outside ZD_SCREEN_ROM_TEST_START..END (a range that is blank on the stock module) or,
// in a restore build and restore session only, 0..ZD_SCREEN_ROM_FW_END (the firmware area, up to the GIF animations),
// and a status-register write (0x1D) in its volatile form only (lost at power-off), with exactly two
// values: protection off (SR1 0x00) or back on (SR1 0x7C as found), SR2 always 0x02 (quad mode kept on).
// There is no run command, no chip erase and no permanent status-register write here.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#define ZD_SCREEN_ROM_HID_ID 0x2C
#define ZD_SCREEN_ROM_MAX_READ 256
#define ZD_SCREEN_ROM_TEST_START 0x70000UL // erase/write test window, inclusive
#define ZD_SCREEN_ROM_TEST_END 0x80000UL   // exclusive
// Restore build only (ZD_SCREEN_ROM_RESTORE=yes) and only in a session armed for restore: the module's
// firmware area, which also covers everything the maker's firmware stored below the animations (docs/investigation-screen-firmware.md).
#define ZD_SCREEN_ROM_FW_END 0xB40000UL // the GIF animations start here; the app saves the whole flash before the maker's data is first overwritten
#ifndef ZD_SCREEN_ROM_RESTORE
#    define ZD_SCREEN_ROM_RESTORE 0
#endif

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
    ZD_ROM_WAIT_ERASE,  // sent a 4 KB block erase (test window only)
    ZD_ROM_WAIT_WRITE,  // sent a flash write (test window only)
    ZD_ROM_STUCK,       // the session ended without a confirmed leave: the module may still be in its boot
                        // loader and would read normal screen traffic as boot-loader data or commands, so the
                        // keyboard stays silent until the host clears this (sub 3) or re-arms, after the
                        // module was power-cycled (screen cable out and in).
    ZD_ROM_WAIT_INFO,   // sent a read-only query (flash status register 0x1B or flash ID 0x23)
    ZD_ROM_WAIT_SR,     // sent a volatile status-register write (protection off or back on)
    ZD_ROM_WAIT_HASH,   // sent an MD5 request (0x1F): the module hashes a flash range itself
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
    ZD_ROM_ERR_WRITE,       // erase or write refused, wrong echo or no reply
    ZD_ROM_ERR_IDLE,        // restore session idle: left in the boot loader on purpose (not left)
};

// True while armed or talking to the boot loader: the normal screen driver must not send
// (stray bytes inside the boot window make the ROM skip the boot loader) and must hand
// received bytes to zd_screen_rom_feed() instead of its frame parser.
// Built only with ZD_SCREEN_ROM=yes (rules.mk); otherwise these are empty stubs.
#ifndef ZD_SCREEN_ROM
#    define ZD_SCREEN_ROM 0
#endif
#if ZD_SCREEN_ROM
bool zd_screen_rom_busy(void);
void zd_screen_rom_feed(uint8_t b);
void zd_screen_rom_task(void);

// Raw HID report ZD_SCREEN_ROM_HID_ID (tools/winhid.py screen rom). Returns true if handled.
bool zd_screen_rom_hid(uint8_t *data, uint8_t length);
#else
static inline bool zd_screen_rom_busy(void) {
    return false;
}
static inline void zd_screen_rom_feed(uint8_t b) {
    (void)b;
}
static inline void zd_screen_rom_task(void) {}
static inline bool zd_screen_rom_hid(uint8_t *data, uint8_t length) {
    (void)data;
    (void)length;
    return false;
}
#endif

// Provided by zd_screen_clean.c.
bool zd_screen_put_raw(const uint8_t *data, uint16_t len); // queue bytes, all or nothing
void zd_screen_restart(void);                              // rerun the normal start-up sequence
void zd_screen_pins_override(uint8_t low_mask);          // bit 0 PA4, bit 1 PA11, bit 2 PC15 driven low; 0 = normal
