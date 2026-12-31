// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "quantum.h"

// Screen menu keys (Fn + knob, Fn + Esc). Wireless uses QK_KB_8..13.
enum zd_screen_keycodes {
    ZD_CAT   = QK_KB_0,  // Fn + B: lock the keyboard, both Shift keys for a second unlock it (zd_cat.h)
    ZD_RETRO = QK_KB_1,  // Fn + M: the last keys become a macro (zd_retro.h)
    ZD_AC    = QK_KB_2,  // Fn + A: auto-correct on or off (zd_autocorrect.h)
    ZD_GAME  = QK_KB_14, // Fn + G: game mode (zd_game.h)
    ZD_STEER = QK_KB_15, // Fn + J: smooth steering (zd_steer.h)
    SCR_UP = QK_KB_16,
    SCR_DOWN,
    SCR_ENT,
    SCR_BACK,
    SCR_TOG,
    ZD_BATT, // Fn + Insert: show the battery level on the number row while held
    ZD_SLEEP, // Fn + Caps: sleep now (on battery; any other key cancels or wakes)
    ZD_WIN,    // Fn + Q held 5 s: Windows layout
    ZD_MAC,    // Fn + W held 5 s: Mac layout (Alt and GUI swapped)
    ZD_FRESET, // Fn + Left Shift + R held 5 s: factory reset
    ZD_SOCD,   // turns SOCD cleaning (PC app: Settings > Keyboard) on or off
    ZD_SCRB_DN, // Fn + F3: keyboard screen backlight dimmer (steps of 10 %), OpenZoom screen firmware only
    ZD_SCRB_UP, // Fn + F4: keyboard screen backlight brighter
    ZD_TMR,     // Fn + F5: screen stopwatch: start, then pause / resume (OpenZoom screen firmware only)
    ZD_POMO,    // Fn + F6: screen Pomodoro timer, 25 min focus / 5 min break
    ZD_TMRX,    // Fn + Home: reset the screen timer
};
