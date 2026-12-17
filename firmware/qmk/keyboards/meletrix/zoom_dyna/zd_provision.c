// SPDX-License-Identifier: GPL-3.0-or-later
// Key provisioning gate for the screen module's Bluetooth key (docs/screen-bluetooth.md section 8.12). BUILT ONLY, NOT TESTED ON HARDWARE.
// The keyboard only FORWARDS the key (the PC's frame goes through zd_screen_send_raw) and never stores, logs or counts it.
#include "quantum.h"
#include "zd_provision.h"
#include "zd_prov_core.h"
#include "zd_screen.h"

static zd_prov_t prov;

void zd_prov_task(void) {
    zd_prov_step(&prov, get_mods(), timer_read32());
    if (prov.pending) {
        const uint8_t p[3] = {0x00, 0x01, prov.pending}; // presence: kind 1 confirm, kind 2 revoke (screen decides what it means)
        if (zd_screen_send(ZD_PROV_PRESENCE, p, 3)) {
            prov.pending = 0;
        }
    }
}

bool zd_prov_host_frame(uint8_t *frame, uint16_t len) {
    return zd_prov_gate(&prov, frame, len) == ZD_PROV_PASS;
}

void zd_prov_forwarded(const uint8_t *frame, uint16_t len) {
    zd_prov_core_forwarded(&prov, frame, len);
}

void zd_prov_wipe(uint8_t *frame, uint16_t len) {
    if (len >= 7 && frame[0] == 0xA5 && frame[1] == ZD_PROV_CMD && frame[5] == 1) {
        for (uint16_t i = 0; i < len; i++) {
            ((volatile uint8_t *)frame)[i] = 0;
        }
    }
}
