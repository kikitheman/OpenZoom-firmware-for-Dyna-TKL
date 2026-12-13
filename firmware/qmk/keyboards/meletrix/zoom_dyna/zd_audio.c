// SPDX-License-Identifier: GPL-3.0-or-later
// Audio level store for the audio-reactive RGB effects; protocol in zd_audio.h.
// Two bytes of state and no buffers: the PC app sends one level about 20 times a second.
#include "quantum.h"
#include "raw_hid.h"
#include "zd_audio.h"

static uint8_t  raw_level;  // last level reported by the PC app
static uint32_t raw_ms;     // timer value of that report
static bool     have_level;
static uint8_t  shown;      // smoothed level returned to the effects

uint8_t zd_audio_level(void) {
    uint8_t raw = (have_level && timer_elapsed32(raw_ms) < ZD_AUDIO_TIMEOUT_MS) ? raw_level : 0;
    if (raw >= shown) {
        shown = raw; // attack: at once
    } else {
        uint8_t drop = (uint8_t)((shown - raw) >> 2); // release: a quarter of the gap per frame, at least 1
        if (drop == 0) drop = 1;
        shown -= drop;
    }
    return shown;
}

bool zd_audio_hid(uint8_t *data, uint8_t length) {
    if (length != 32 || data[0] != ZD_AUDIO_HID_ID) return false;
    uint8_t r[32] = {ZD_AUDIO_HID_ID, data[1], 0};
    switch (data[1]) {
        case 0:
            r[3] = ZD_AUDIO_PROTOCOL;
            r[4] = ZD_AUDIO_TIMEOUT_MS / 100;
            break;
        case 1:
            raw_level  = data[2];
            raw_ms     = timer_read32();
            have_level = true;
            break;
        default:
            r[2] = 1;
            break;
    }
    raw_hid_send(r, 32);
    return true;
}
