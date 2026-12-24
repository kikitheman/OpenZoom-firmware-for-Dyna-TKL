// SPDX-License-Identifier: GPL-2.0-or-later
// Raw HID, 32 bytes each way, little-endian. The answer starts with the command byte, or 0xFF if it was refused.
// PC side: tools/he_test.py.
#include <string.h>
#include "quantum.h"
#include "raw_hid.h"
#include "he.h"

enum { CMD_INFO = 1, CMD_LIVE, CMD_NOISE, CMD_CURVE, CMD_READ, CMD_SET, CMD_REST };

static void put(uint8_t *to, const void *from, uint8_t n) {
    memcpy(to, from, n);
}

void raw_hid_receive(uint8_t *in, uint8_t length) {
    uint8_t out[32] = {in[0]};
    if (length < 32) return;
    switch (in[0]) {
        case CMD_SET: // index, value (2): answers like CMD_INFO
            if (!he_change(in[1], in[2] | in[3] << 8)) {
                out[0] = 0xFF;
                break;
            }
            // fall through
        case CMD_INFO: { // version, keys, converter clock in kHz (2), settings (8 x 2)
            uint16_t khz = 27000;
            out[1] = 1;
            out[2] = HE_KEYS;
            put(out + 3, &khz, 2);
            put(out + 5, he_set, sizeof he_set);
            break;
        }
        case CMD_REST:
            he_measure_rest();
            // fall through
        case CMD_LIVE: { // levels (4 x 2), rest levels (4 x 2), half supply (2), scan counter (2), contacts, pressed
            put(out + 1, he_level, 8);
            for (uint8_t k = 0; k < HE_KEYS; k++) put(out + 9 + 2 * k, &he_key[k].rest, 2);
            put(out + 17, &he_half, 2);
            put(out + 19, &he_scans, 2);
            out[21] = he_contacts;
            out[22] = he_pressed;
            break;
        }
        case CMD_NOISE: { // key (0xFF: half supply), bursts of 256: count (4), sum (8), sum of squares (8), min (2), max (2)
            he_stats_t s;
            if ((in[1] >= HE_KEYS && in[1] != 0xFF) || !in[2] || in[2] > 64) {
                out[0] = 0xFF;
                break;
            }
            he_noise((int8_t)in[1], in[2], &s);
            put(out + 1, &s.n, 4);
            put(out + 5, &s.sum, 8);
            put(out + 13, &s.squares, 8);
            put(out + 21, &s.min, 2);
            put(out + 23, &s.max, 2);
            break;
        }
        case CMD_CURVE: // kind (0: sensor on, 1: signal switch), key; then fetch it with CMD_READ
            if (in[1] > 1 || in[2] >= HE_KEYS) {
                out[0] = 0xFF;
                break;
            }
            in[1] ? he_curve_switch(in[2]) : he_curve_sensor_on(in[2]);
            break;
        case CMD_READ: // offset: offset, 14 samples (28)
            if (in[1] > HE_SAMPLES - 14) {
                out[0] = 0xFF;
                break;
            }
            out[1] = in[1];
            put(out + 2, he_samples + in[1], 28);
            break;
        default:
            out[0] = 0xFF;
    }
    raw_hid_send(out, sizeof out);
}
