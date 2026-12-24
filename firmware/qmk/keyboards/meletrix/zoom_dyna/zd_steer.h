// SPDX-License-Identifier: GPL-3.0-or-later
// Smooth steering (docs/smooth-steering.md): while it is on, the driving keys work an Xbox controller that the keyboard shows
// the PC (zd_xpad.c), and move its wheel and pedals gradually. USB cable only.
#pragma once
#include <stdbool.h>
#include <stdint.h>

void zd_steer_load(void); // before USB starts: decides whether the controller is part of the USB connection
void zd_steer_save(void);
void zd_steer_task(void); // housekeeping, every pass
bool zd_steer_process(uint16_t keycode, bool pressed); // false = the key works the controller instead of typing
void zd_steer_key(void);                               // the ZD_STEER key
void zd_steer_app(bool on);                            // the PC app: a game with steering is in front
bool zd_steer_on(void);
bool zd_steer_wanted(void);  // setting: show the controller on USB
bool zd_steer_present(void); // the PC sees it

// PC app access (VIA custom value id 11). The keyboard's own settings, kept by Save: sub 0 = the ZS_COUNT bytes, sub 2 = the
// ZD_PAD_BUTTONS keys. For the game in front, RAM only: sub 5 set = its button keys, then sub 4 set = its settings (the
// controller byte is ignored; from here on they count), sub 6 set = back to the own ones. Sub 3 set = [largest angle percent
// at the car's present speed], forgotten after a second. Sub 1 get = [wheel (2 bytes, low first), throttle, brake, buttons
// (2 bytes), steering on, controller present].
bool zd_steer_get(uint8_t sub, uint8_t *out);
bool zd_steer_set(uint8_t sub, const uint8_t *in);
