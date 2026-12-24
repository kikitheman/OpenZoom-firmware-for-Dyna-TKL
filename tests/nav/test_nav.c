// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of the screen keys (hold back = home, Fn + knob press and hold): gcc -Wall -Wextra -o test_nav test_nav.c && ./test_nav
#include <assert.h>
#include <stdio.h>
#include "../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_nav.h"

int main(void) {
    for (uint32_t t0 = 0xFFFFFF00u, k = 0; k < 2; k++, t0 = 5000) { // also while the clock runs over
        zd_nav_t n = {0};
        assert(!zd_nav_task(&n, t0));
        assert(zd_nav_back(&n, true, t0) == ZD_NAV_BACK); // a tap: back at once, never home
        assert(!zd_nav_task(&n, t0 + 200) && !zd_nav_back(&n, false, t0 + 200) && !zd_nav_task(&n, t0 + 5000));

        assert(zd_nav_back(&n, true, t0) == ZD_NAV_BACK); // held: home exactly once
        int homes = 0;
        for (uint32_t i = 0; i < 3000; i++) {
            uint8_t go = zd_nav_task(&n, t0 + i);
            assert(!go || (go == ZD_NAV_HOME && i == ZD_NAV_HOLD_MS));
            homes += go == ZD_NAV_HOME;
        }
        assert(homes == 1 && !zd_nav_back(&n, false, t0 + 3000));

        assert(zd_nav_back(&n, true, t0) == ZD_NAV_BACK); // both back keys: one back, home while either is down
        assert(!zd_nav_back(&n, true, t0 + 100) && !zd_nav_back(&n, false, t0 + 200));
        assert(zd_nav_task(&n, t0 + ZD_NAV_HOLD_MS) == ZD_NAV_HOME);
        zd_nav_back(&n, false, t0 + 900);
        assert(!zd_nav_back(&n, false, t0 + 900) && !n.held); // a release too many does no harm
    }
    for (uint32_t t = 0xFFFFFE00u, k = 0; k < 2; k++, t = 9000) { // the knob with Fn
        zd_nav_t n = {0};
        assert(!zd_nav_knob(&n, true, t) && !zd_nav_task(&n, t + ZD_NAV_KNOB_BACK_MS - 1)); // short: select, when it is let go, once
        assert(zd_nav_knob(&n, false, t + ZD_NAV_KNOB_BACK_MS - 1) == ZD_NAV_SELECT && !zd_nav_task(&n, t + 9000) && !zd_nav_knob(&n, false, t + 9000));

        for (uint32_t up = ZD_NAV_KNOB_BACK_MS; up <= 3000; up += 200) { // held: back, held on: home, and no select at the end
            int back = 0, home = 0;
            assert(!zd_nav_knob(&n, true, t));
            for (uint32_t i = 0; i <= up; i++) {
                uint8_t go = zd_nav_task(&n, t + i);
                assert(!go || (go == ZD_NAV_BACK && i == ZD_NAV_KNOB_BACK_MS) || (go == ZD_NAV_HOME && i == ZD_NAV_KNOB_HOME_MS));
                back += go == ZD_NAV_BACK;
                home += go == ZD_NAV_HOME;
            }
            assert(back == 1 && home == (up >= ZD_NAV_KNOB_HOME_MS) && !zd_nav_knob(&n, false, t + up) && !zd_nav_task(&n, t + 5000));
        }
        zd_nav_turned(&n); // turning without a press changes nothing
        assert(!zd_nav_knob(&n, true, t) && zd_nav_knob(&n, false, t + 50) == ZD_NAV_SELECT);
        assert(!zd_nav_knob(&n, true, t)); // turned while pressed: only the turning counts
        zd_nav_turned(&n);
        assert(!zd_nav_task(&n, t + 3000) && !zd_nav_knob(&n, false, t + 3000));
        assert(!zd_nav_knob(&n, true, t) && zd_nav_knob(&n, false, t + 50) == ZD_NAV_SELECT); // and the next press is a press again
        assert(!zd_nav_knob(&n, true, t) && zd_nav_back(&n, true, t + 10) == ZD_NAV_BACK); // a back key at the same time: each its own
        assert(zd_nav_task(&n, t + ZD_NAV_KNOB_BACK_MS + 10) == ZD_NAV_BACK && zd_nav_task(&n, t + 510) == ZD_NAV_HOME);
    }
    puts("nav tests passed");
}
