// SPDX-License-Identifier: GPL-3.0-or-later
// Host test of to_rom.h: gcc -O2 -Wall -Wextra -o to_rom_host to_rom_host.c && ./to_rom_host
#include <stdio.h>
#include <string.h>
#define TR_COLD
#include "../to_rom.h"

static int bad;
static void ok(const char *what, int good) {
    printf("%-60s %s\n", what, good ? "ok" : "FAIL");
    bad |= !good;
}

// the time of the reset, 0 = none; the keyboard sends a byte every gap ms until quiet_from
static uint32_t run(uint32_t t0, uint32_t gap, uint32_t quiet_from) {
    uint32_t last = t0;
    for (uint32_t t = 0; t < 20000u; t++) {
        if (t < quiet_from && t % gap == 0) {
            last = t0 + t;
        }
        if (tr_due(t0 + t, last, 0)) {
            tr_wait = 0;
            return t;
        }
    }
    return 0;
}

int main(void) {
    static const uint8_t good[8] = {0, 'T', 'O', 'R', 'O', 'M', '5', 'A'};
    uint8_t p[9];
    int wrong = 0;
    ok("nothing happens unasked", !run(0, 100, 0));
    for (uint32_t i = 0; i < 64u; i++) { // every single wrong bit
        memcpy(p, good, 8);
        p[i / 8] ^= (uint8_t)(1u << i % 8);
        wrong |= tr_request(p, 8, 0, 0) != 2 || tr_wait;
    }
    memcpy(p, good, 8);
    p[8] = 0;
    for (uint32_t n = 0; n <= 9u; n++) {
        wrong |= n != 8u && (tr_request(p, n, 0, 0) != 2 || tr_wait);
    }
    ok("a wrong word or length is refused", !wrong);
    ok("refused while an upload runs", tr_request(good, 8, 1, 0) == 1 && !tr_wait);
    ok("the right word is taken", tr_request(good, 8, 0, 0) == 0 && tr_wait);
    ok("silent line: after 400 ms, not earlier", run(0, 100, 0) == TR_QUIET_MS);
    tr_request(good, 8, 0, 1000);
    uint32_t t = run(1000, 100, 2050); // the last byte comes at 2000
    ok("keyboard still talking: 400 ms after its last byte", t == 2000u + TR_QUIET_MS);
    tr_request(good, 8, 0, 0);
    ok("a line that never gets quiet: given up", !run(0, 100, 20000) && !tr_wait);
    tr_request(good, 8, 0, 0xFFFFFF00u);
    ok("the clock wraps while waiting", run(0xFFFFFF00u, 100, 0) == TR_QUIET_MS);
    tr_request(good, 8, 0, 0);
    ok("a byte stamped just ahead of the main loop is not silence", !tr_due(3000, 3001, 0) && tr_wait);
    ok("an upload that starts meanwhile cancels it", !tr_due(500, 0, 1) && !tr_wait && !tr_due(501, 0, 0));
    return bad;
}
