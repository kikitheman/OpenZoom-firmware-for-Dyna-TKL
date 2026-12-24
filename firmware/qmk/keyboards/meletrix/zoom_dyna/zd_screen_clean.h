// SPDX-License-Identifier: GPL-3.0-or-later
// Clean-room driver for the screen module link (UART5, 115200 8N1).
// Same public interface as zd_screen.h of the current driver, so it can replace it.
// Written from docs/protocol-specs.md Part B and docs/lcd.md only.
// Not tested on hardware.
#pragma once

#include <stdbool.h>
#include <stdint.h>

#define ZD_SCREEN_MAX_PAYLOAD 506
#define ZD_SCREEN_MAX_FRAME (ZD_SCREEN_MAX_PAYLOAD + 5) // A5 cmd len_hi len_lo payload sum
#define ZD_SCREEN_STATUS_LEN 22

void zd_screen_init(void);
void zd_screen_task(void);

// Build and send an A5 frame. Returns false if too long, no room in the send queue, or not initialised.
bool zd_screen_send(uint8_t cmd, const uint8_t *payload, uint16_t len);
// Send bytes that already form a frame (host passthrough). Same failure cases.
bool zd_screen_send_raw(const uint8_t *data, uint16_t len);
// One's complement of the 8-bit sum of data[0..len-1] (call it over cmd, len_hi, len_lo, payload).
uint8_t zd_screen_checksum(const uint8_t *data, uint16_t len);

void zd_screen_on(void);
void zd_screen_off(void);
void zd_screen_deep_off(void);
void zd_screen_wake(void);
void zd_screen_nav(uint8_t direction); // 1 up, 2 down, 3 select, 4 back, 5 home at once
void zd_screen_toggle(void);           // user on/off (Fn+Del)
void zd_screen_key_wake(void);         // a key press brings a blank screen back, unless the user switched it off
bool zd_screen_user_off(void);
bool zd_screen_is_on(void);

// Debug counters, read by zd_screen_hid.c. Fields that belonged to the old pin/baud search
// (swapped, baud_index, combo, good_*, edges*) stay zero in this driver.
typedef struct {
    uint8_t  pb4_high, pb6_high, swapped, baud_index, probes, state, combo, reset_flags, last_len, good_combos, good_swaps, edges4, edges6, edges_swapped4, edges_swapped6;
    uint16_t rx_bytes, frames;
    uint8_t  stuck_shift_fixes, late_wakes;
    uint8_t  last[24];
    uint8_t  tog_presses, last_kb_key, off_calls, blank_count, vbus_edges; // written by the keyboard code too
    uint8_t  keepalives;                                                   // always 0 here: no keep-alive pulses
    // First raw bytes heard after the UART opened or the pin set changed, before any frame filtering
    // (docs/investigation-screen-firmware.md: is the screen's ROM boot handshake "freqchip" visible here?).
    uint8_t  boot_raw_len, boot_pins;
    uint16_t boot_first_ms; // ms from the (re)start to the first byte, 0xFFFF if none yet
    uint8_t  boot_raw[24];
} zd_screen_diag_t;
extern zd_screen_diag_t zd_screen_diag;

// Adjust the 0x35 status block before it is compared and sent (weak default in the driver: no change).
void zd_screen_status_user(uint8_t status[ZD_SCREEN_STATUS_LEN]);

// Implemented in zd_screen_hid.c: a complete, checksum-valid frame from the screen.
void zd_screen_hid_reply(const uint8_t *frame, uint16_t len);
// A host frame about to go to the screen: upload commands keep the fast link open; 0x64 is marked (fast link).
void zd_screen_link_host_frame(uint8_t *frame, uint16_t len);
