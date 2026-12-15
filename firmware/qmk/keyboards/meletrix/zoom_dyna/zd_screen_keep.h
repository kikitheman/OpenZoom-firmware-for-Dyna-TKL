// SPDX-License-Identifier: GPL-3.0-or-later
// Remembers the last weather (saved in EEPROM) and date/time (RAM, kept running) sent to the
// screen module and sends them again after the module comes back, because the module forgets
// them when it loses power (screen cable unplugged).
#pragma once
#include <stdbool.h>
#include <stdint.h>

// Call with every complete A5 frame the host sends to the screen (cmd 0x38 date/time, 0xFE weather).
void zd_keep_note(const uint8_t *frame, uint16_t len);
// Call from the main loop; resends when the screen is on and the host has been quiet.
void zd_keep_task(void);
// The processor was in deep sleep for this many milliseconds, during which timer_read32() did not run:
// move the stored date/time forward by that much. Does nothing until the host has sent a date/time.
void zd_keep_slept(uint32_t ms);
// The processor slept for a time nobody measured: the stored date/time is wrong by an unknown amount. It is no longer
// sent to the screen or saved until the host sends the real time again.
void zd_keep_slept_unknown(void);
// Screen backlight brightness (screen command 0x77, OpenZoom screen firmware only). Percent in steps; the level is kept in RAM
// and sent again after the screen comes back. The keyboard first asks the screen (info query 0xFB) whether it runs the OpenZoom
// firmware and sends nothing else to a stock screen.
// One 5 % step per press; held down it repeats until the key is released or the end is reached.
void zd_screen_bright_key(int8_t direction, bool pressed);
// Every complete frame from the screen (zd_screen_hid_reply): spots the answer to the info query.
void zd_screen_bright_frame(const uint8_t *frame, uint16_t len);
// Every key press goes here: counts keystrokes, runs the timer keys and the volume banners (OpenZoom screen firmware only).
void zd_screen_extra_key(uint16_t keycode, bool pressed);
// Current date/time as seconds since 2000-01-01 (zd_clock_core.h). False if unknown or stale.
bool zd_keep_now_secs(uint32_t *secs);
