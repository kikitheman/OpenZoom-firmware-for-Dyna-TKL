// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of the steering arithmetic and of what the PC reads about the controller: gcc -Wall -Wextra -o test_steer test_steer.c && ./test_steer
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include "../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_steer_core.h"
#include "../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_xpad_core.h"

static uint8_t S[ZS_COUNT] = {1, 4, 7, 26, 22, 225, 224, 25, 15, 10, 10, 100, 50, 0, 0, 0};

static void run(zd_wheel_t *w, int8_t dir, bool precise, uint8_t limit, uint32_t ms, uint32_t dt) {
    for (uint32_t t = 0; t < ms; t += dt) zd_steer_wheel(w, S, dir, precise, limit, dt);
}
static double angle(const zd_wheel_t *w) { return zd_steer_axis(w, S) / 32767.0; }
#define NEAR(a, b, d) assert(fabs((a) - (b)) <= (d))

int main(void) {
    // Steady: half the time is half the way, then full lock, and it stays. Same at 1 ms and 5 ms steps.
    zd_wheel_t w = {0}, v = {0};
    run(&w, 1, false, 100, 125, 1);
    run(&v, 1, false, 100, 125, 5);
    NEAR(angle(&w), 0.5, 0.01);
    NEAR(angle(&v), 0.5, 0.01);
    run(&w, 1, false, 100, 2000, 1);
    assert(zd_steer_axis(&w, S) == 32767);
    run(&w, 0, false, 100, 152, 1);
    assert(zd_steer_axis(&w, S) == 0 && w.at == 0);
    run(&w, -1, false, 100, 2000, 1);
    assert(zd_steer_axis(&w, S) == -32767);

    // The curve: a short tap turns less, full lock takes the same time.
    v = (zd_wheel_t){0};
    double tap[3];
    for (int i = 0; i < 3; i++) {
        S[ZS_CURVE] = 50 * i;
        zd_wheel_t t = {0};
        run(&t, 1, false, 100, 50, 1);
        tap[i] = angle(&t);
        run(&t, 1, false, 100, 201, 1);
        NEAR(angle(&t), 1, 0.001);
        for (int a = 0; a <= 100; a += 5) NEAR(zd_steer_curve(zd_steer_uncurve(a / 100.0f, S[ZS_CURVE]), S[ZS_CURVE]), a / 100.0, 0.001);
    }
    NEAR(tap[0], 0.2, 0.005);
    NEAR(tap[1], 0.12, 0.005);
    NEAR(tap[2], 0.04, 0.005);
    S[ZS_CURVE] = 50;

    // Precision key: stops at its own angle and stays there, slower; pressed at full lock it eases down without a jump.
    w = (zd_wheel_t){0};
    run(&w, 1, true, 100, 50, 1);
    assert(angle(&w) < tap[1] * 0.6);
    run(&w, 1, true, 100, 3000, 1);
    NEAR(angle(&w), 0.5, 0.002);
    run(&w, 1, false, 100, 1000, 1);
    NEAR(angle(&w), 1, 0.001);
    double before = 1;
    for (int i = 0; i < 300; i++) {
        zd_steer_wheel(&w, S, 1, true, 100, 1);
        assert(angle(&w) <= before + 1e-6 && before - angle(&w) < 0.02);
        before = angle(&w);
    }
    NEAR(before, 0.5, 0.002);

    // Speed: the angle eases to the limit and comes back. The smallest of the limits counts.
    run(&w, 1, false, 30, 500, 1);
    NEAR(angle(&w), 0.3, 0.002);
    run(&w, 1, true, 30, 500, 1);
    NEAR(angle(&w), 0.3, 0.002);
    run(&w, 1, false, 100, 500, 1);
    NEAR(angle(&w), 1, 0.001);

    // Catching a slide: lock to lock at the catch speed, twice 100 ms, not 150 + 250. It ends when the key is let go.
    run(&w, -1, false, 100, 100, 1);
    NEAR(w.at, 0, 0.02);
    run(&w, -1, false, 100, 101, 1);
    NEAR(angle(&w), -1, 0.001);
    run(&w, 0, false, 100, 500, 1);
    run(&w, -1, false, 100, 50, 1);
    NEAR(angle(&w), -tap[1], 0.005);

    // Dead zone: 0 stays 0, everything else starts behind it, full lock stays full lock.
    S[ZS_SKIP_WHEEL] = 20;
    w = (zd_wheel_t){0};
    assert(zd_steer_axis(&w, S) == 0);
    run(&w, -1, false, 100, 1, 1);
    assert(angle(&w) < -0.2 && angle(&w) > -0.22);
    run(&w, -1, false, 100, 1000, 1);
    assert(zd_steer_axis(&w, S) == -32767);

    // Pedals.
    float g = 0;
    for (int i = 0; i < 50; i++) g = zd_steer_pedal(g, S, true, false, 1);
    NEAR((double)zd_steer_trigger(g, S), 128, 2);
    assert(zd_steer_trigger(zd_steer_pedal(0, S, true, true, 1), S) == 255 && zd_steer_pedal(0, S, false, true, 1) == 0);
    S[ZS_SKIP_PEDAL] = 10;
    assert(zd_steer_trigger(0, S) == 0 && zd_steer_trigger(0.01f, S) >= 25 && zd_steer_trigger(1, S) == 255);
    zd_steer_wheel(&w, S, 1, false, 100, 4000000000u); // a long pause

    // The checks on settings.
    assert(zd_steer_valid(S));
    const struct { uint8_t at, bad; } bad[] = {{ZS_PAD, 2}, {ZS_LEFT, 7}, {ZS_LEFT, 3}, {ZS_FULL, 232}, {ZS_TURN, 0}, {ZS_CATCH, 201}, {ZS_MAX, 9}, {ZS_PRECISE_MAX, 101}, {ZS_CURVE, 101}, {ZS_SKIP_WHEEL, 51}};
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++) {
        uint8_t keep = S[bad[i].at];
        S[bad[i].at] = bad[i].bad;
        assert(!zd_steer_valid(S));
        S[bad[i].at] = keep;
    }

    // The report: 20 bytes, buttons, left trigger = brake, right trigger = throttle, left stick X = wheel.
    uint8_t  r[ZD_XPAD_REPORT];
    zd_pad_t p = {.wheel = -2, .gas = 200, .brake = 9, .buttons = 0x1008};
    zd_xpad_report(r, &p);
    const uint8_t want[ZD_XPAD_REPORT] = {0, 20, 0x08, 0x10, 9, 200, 0xFE, 0xFF};
    assert(!memcmp(r, want, sizeof r));

    // The descriptors.
    uint8_t d[9 + 7 + ZD_XPAD_DESC] = {9, 2, 16, 0, 3, 1, 0, 0x80, 50, 7, 5, 0x81, 3, 8, 0, 1};
    assert(zd_xpad_add(d, 16, 6, 4) == sizeof d && d[2] == sizeof d && d[3] == 0 && d[4] == 4 && d[16 + 2] == 3);
    unsigned at = 0, eps = 0;
    for (; at < sizeof d; at += d[at]) {
        assert(d[at]);
        if (d[at + 1] == 5) eps++;
    }
    assert(at == sizeof d && eps == 3 && d[16 + 9 + 17 + 2] == 0x86 && d[16 + 9 + 17 + 7 + 2] == 0x06);
    uint8_t os[ZD_XPAD_OS_STRING], id[ZD_XPAD_OS_ID];
    zd_xpad_os_string(os);
    assert(os[0] == 18 && os[1] == 3 && os[2] == 'M' && os[14] == '0' && os[16] == ZD_XPAD_VENDOR);
    zd_xpad_os_id(id, 4);
    assert(id[0] == 40 && id[4] == 0 && id[5] == 1 && id[6] == 4 && id[8] == 1 && id[16] == 4 && id[17] == 1 && !memcmp(&id[18], "XUSB10\0\0", 8));
    puts("steer: all tests passed");
    return 0;
}
