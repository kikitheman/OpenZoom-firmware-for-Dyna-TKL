// SPDX-License-Identifier: GPL-3.0-or-later
// Into the boot ROM on request (host test: test/to_rom_host.c; on the module: test/to_rom_try.py, 6 of 6 on 2026-12-24).
//
// The boot ROM greets the keyboard for about 30 ms after every reset, and bytes on the line in that time make it start the firmware at once. So the
// screen answers the request, waits until the keyboard has been silent for a while (the PC arms the keyboard meanwhile, which stops its traffic) and
// then resets. Nobody armed: the screen just starts again. The request comes over the cable only: the radio's list of commands does not have it.
//
//   0x7E, payload 00 'T' 'O' 'R' 'O' 'M' '5' 'A'   answer: status 0 = will reset, 1 = not now (an upload runs), 2 = not the request
#pragma once
#include <stdint.h>

#define TR_CMD 0x7Eu
#define TR_QUIET_MS 400u // no byte from the keyboard for this long: reset
#define TR_GIVE_UP_MS 5000u

static uint8_t  tr_wait;
static uint32_t tr_at;

TR_COLD static uint8_t tr_request(const uint8_t *p, uint32_t n, int busy, uint32_t now) {
    static const uint8_t word[8] = {0x00, 'T', 'O', 'R', 'O', 'M', '5', 'A'};
    if (n != sizeof word) {
        return 2;
    }
    for (uint32_t i = 0; i < sizeof word; i++) {
        if (p[i] != word[i]) {
            return 2;
        }
    }
    if (busy) {
        return 1;
    }
    tr_wait = 1;
    tr_at   = now;
    return 0;
}

// 1 = reset now. last: when the last byte arrived.
TR_COLD static int tr_due(uint32_t now, uint32_t last, int busy) {
    if (!tr_wait) {
        return 0;
    }
    if (busy || now - tr_at > TR_GIVE_UP_MS) {
        tr_wait = 0; // the line never became quiet: nobody armed the keyboard
        return 0;
    }
    return now - tr_at >= TR_QUIET_MS && (int32_t)(now - last) >= (int32_t)TR_QUIET_MS; // signed: the interrupt's time can be a moment ahead of now
}
