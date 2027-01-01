// SPDX-License-Identifier: GPL-3.0-or-later
// Pure logic of the key-provisioning gate (zd_provision.c): which frames from the PC may pass to the screen, and the two physical
// chords. No QMK or register includes, so it is unit tested on a PC (tests/provision). Design: docs/screen-bluetooth.md section 8.12.
//
// The screen cannot tell a keyboard frame from a PC frame, so the KEYBOARD is the trust anchor:
//   - command 0x69 (presence: "the owner pressed the chord") is a keyboard-only frame: a 0x69 from the PC is always dropped;
//   - the screen reads a stream of bytes, not reports, so what the PC sends must be exactly one frame (bytes after it would be read
//     as the next one) and must not carry a presence frame inside it (read as one if bytes before it are ever lost);
//   - command 0x68 op 01 (OFFER, carries the key) passes ONLY while the keyboard's own window is open, once per window;
//   - 0x68 op 02 (QUERY) and op 03 (ABORT) pass always: they can neither store nor reveal a key.
// The keyboard never stores, logs or copies the key: the frame goes straight to the UART queue and the buffer is wiped after.
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define ZD_PROV_CMD 0x68
#define ZD_PROV_PRESENCE 0x69
#define ZD_PROV_WINDOW_MS 60000u // keyboard window after a confirm chord; the screen has its own, equal, window
#define ZD_PROV_HOLD_MS 3000u    // how long a chord must be held

// Modifier bits as in QMK's get_mods(): LCtrl 0x01, LShift 0x02, LAlt 0x04, LGui 0x08, RCtrl 0x10, RShift 0x20, RAlt 0x40, RGui 0x80.
#define ZD_PROV_CHORD_CONFIRM 0x33u // both Ctrl and both Shift
#define ZD_PROV_CHORD_REVOKE 0x55u  // both Ctrl and both Alt

typedef struct {
    uint32_t since;   // when the current chord was first seen
    uint8_t  chord;   // chord being held (0 none)
    uint8_t  fired;   // already reported for this hold: the keys must be released before it can fire again
    uint8_t  pending; // kind to send to the screen (1 confirm, 2 revoke), 0 none; stays until the screen link took it
    uint32_t window_until;
    uint8_t  window;  // OFFER allowed
} zd_prov_t;

// Feed the modifier state about every pass. A chord counts only if EXACTLY its modifiers are down (no extra ones), held for
// ZD_PROV_HOLD_MS. Sets pending when a hold completes. now_ms wraps are handled.
static inline void zd_prov_step(zd_prov_t *p, uint8_t mods, uint32_t now_ms) {
    uint8_t c = mods == ZD_PROV_CHORD_CONFIRM ? 1 : mods == ZD_PROV_CHORD_REVOKE ? 2 : 0;
    if (c != p->chord) {
        p->chord = c;
        p->since = now_ms;
        p->fired = 0;
    } else if (c && !p->fired && (uint32_t)(now_ms - p->since) >= ZD_PROV_HOLD_MS) {
        p->fired   = 1;
        p->pending = c;
        if (c == 1) {
            p->window       = 1;
            p->window_until = now_ms + ZD_PROV_WINDOW_MS;
        } else {
            p->window = 0;
        }
    }
    if (p->window && (int32_t)(now_ms - p->window_until) >= 0) {
        p->window = 0;
    }
}

enum { ZD_PROV_PASS = 0, ZD_PROV_DROP = 1 };

// A presence frame anywhere after the start: A5, 0x69, length 3, 00 01 (the screen takes nothing else for one).
static inline bool zd_prov_hidden_presence(const uint8_t *f, uint16_t len) {
    for (uint16_t i = 1; i + 6u <= len; i++) {
        if (f[i] == 0xA5 && f[i + 1] == ZD_PROV_PRESENCE && f[i + 2] == 0 && f[i + 3] == 3 && f[i + 4] == 0 && f[i + 5] == 1) {
            return true;
        }
    }
    return false;
}

// Decides about a complete frame from the PC (frame[0] = 0xA5, cmd, length(2), payload, checksum). Does not change the window: call
// zd_prov_core_forwarded() when the frame really went out (the PC repeats a frame the UART queue could not take; that must not use up the window).
static inline int zd_prov_gate(const zd_prov_t *p, const uint8_t *f, uint16_t len) {
    if (len < 5 || f[0] != 0xA5) {
        return ZD_PROV_PASS; // not a screen frame: not our business
    }
    if ((((uint32_t)f[2] << 8) | f[3]) + 5u != len || zd_prov_hidden_presence(f, len)) {
        return ZD_PROV_DROP;
    }
    if (f[1] == ZD_PROV_PRESENCE) {
        return ZD_PROV_DROP;
    }
    if (f[1] != ZD_PROV_CMD) {
        return ZD_PROV_PASS;
    }
    if (len < 7 || f[4] != 0x00) {
        return ZD_PROV_DROP;
    }
    if (f[5] == 2 || f[5] == 3) {
        return ZD_PROV_PASS;
    }
    if (f[5] == 1 && p->window) {
        return ZD_PROV_PASS;
    }
    return ZD_PROV_DROP;
}

// A frame that passed the gate was sent: an OFFER uses up the window (one offer per window).
static inline void zd_prov_core_forwarded(zd_prov_t *p, const uint8_t *f, uint16_t len) {
    if (len >= 7 && f[0] == 0xA5 && f[1] == ZD_PROV_CMD && f[4] == 0x00 && f[5] == 1) {
        p->window = 0;
    }
}
