// SPDX-License-Identifier: GPL-3.0-or-later
// Key provisioning gate: physical-presence chords and the filter for frames from the PC (logic in zd_prov_core.h).
#pragma once
#include <stdbool.h>
#include <stdint.h>

void zd_prov_task(void);                                       // every pass: watch the chords, send the presence frame to the screen
bool zd_prov_host_frame(uint8_t *frame, uint16_t len);         // false = drop (do not forward); wipes nothing
void zd_prov_forwarded(const uint8_t *frame, uint16_t len);     // the frame went out: an OFFER uses up the window
void zd_prov_wipe(uint8_t *frame, uint16_t len);               // after forwarding a provisioning frame: clear the key bytes from the buffer
