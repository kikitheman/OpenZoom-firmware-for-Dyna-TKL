// SPDX-License-Identifier: GPL-2.0-or-later
// Keyboard settings over the screen's Bluetooth: PC -> screen radio -> UART -> here. The report goes through the same
// handler as a USB one; its answer is caught instead of going to USB (linker --wrap, rules.mk).
#include <string.h>
#include "quantum.h"
#include "raw_hid.h"
#include "zd_btvia.h"
#include "zd_btvia_core.h"

void __real_raw_hid_send(uint8_t *data, uint8_t length);

static uint8_t *catch_to;

void __wrap_raw_hid_send(uint8_t *data, uint8_t length) {
    if (catch_to) {
        memcpy(catch_to, data, length < 32 ? length : 32);
        return;
    }
    __real_raw_hid_send(data, length);
}

void zd_btvia_handle(const uint8_t *report, uint8_t *out) {
    uint8_t d[32];
    memcpy(d, report, sizeof d);
    memcpy(out, report, 32);
    if (!zd_btvia_allowed(d)) {
        out[0] = 0xFF; // VIA's "unhandled"
        return;
    }
    catch_to = out;
    raw_hid_receive(d, sizeof d);
    catch_to = NULL;
}
