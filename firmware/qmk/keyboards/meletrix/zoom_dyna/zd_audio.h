// SPDX-License-Identifier: GPL-3.0-or-later
// Audio level from the PC app, used by the audio-reactive RGB effects (rgb_matrix_kb.inc) and sent over raw HID 0x2B.
//
//   request  [0]=0x2B [1]=sub ...            reply  [0]=0x2B [1]=sub [2]=status (0 ok, 1 bad argument) ...
//   sub 0 info   req: -                      reply: [3]=protocol version (1), [4]=level timeout in 100 ms steps
//   sub 1 level  req: [2]=level 0..255       reply: status only
//
// The level is forgotten ZD_AUDIO_TIMEOUT_MS after the last report, so the lights go dark when the PC app stops.
#pragma once
#include <stdint.h>
#include <stdbool.h>

#define ZD_AUDIO_HID_ID 0x2B
#define ZD_AUDIO_PROTOCOL 1
#define ZD_AUDIO_TIMEOUT_MS 1000

// Smoothed level for the current frame (fast attack, slow release). Call once per RGB frame.
uint8_t zd_audio_level(void);
// Raw HID handler, called from via_command_kb. Returns true if the report was ours (reply sent).
bool zd_audio_hid(uint8_t *data, uint8_t length);
