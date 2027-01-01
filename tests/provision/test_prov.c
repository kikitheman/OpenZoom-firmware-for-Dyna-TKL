// SPDX-License-Identifier: GPL-3.0-or-later
// Host test for the keyboard's key-provisioning gate (zd_prov_core.h). Build and run (Git Bash, gcc on PATH):
//   gcc -O1 -Wall -Wextra -Werror -o test_prov test_prov.c && ./test_prov
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../../firmware/qmk/keyboards/meletrix/zoom_dyna/zd_prov_core.h"

static int checks;
#define CK(c) do { checks++; assert(c); } while (0)

static uint16_t frame(uint8_t *f, uint8_t cmd, const uint8_t *pl, uint16_t n) {
    f[0] = 0xA5, f[1] = cmd, f[2] = (uint8_t)(n >> 8), f[3] = (uint8_t)n;
    memcpy(f + 4, pl, n);
    uint8_t s = 0;
    for (int i = 1; i < 4 + n; i++) s += f[i];
    f[4 + n] = (uint8_t)~s;
    return (uint16_t)(5 + n);
}

int main(void) {
    zd_prov_t p;
    uint8_t   f[64], pl[40];
    memset(&p, 0, sizeof p);
    memset(pl, 0x11, sizeof pl);
    // frames from the PC
    pl[0] = 0, pl[1] = 1;
    uint8_t  of[64];
    uint16_t offer = frame(of, 0x68, pl, 40);
    CK(zd_prov_gate(&p, of, offer) == ZD_PROV_DROP);              // no window: the key never leaves the keyboard
    uint8_t  q[2] = {0, 2}, a[2] = {0, 3}, bad[2] = {0, 9};
    CK(zd_prov_gate(&p, f, frame(f, 0x68, q, 2)) == ZD_PROV_PASS);
    CK(zd_prov_gate(&p, f, frame(f, 0x68, a, 2)) == ZD_PROV_PASS);
    CK(zd_prov_gate(&p, f, frame(f, 0x68, bad, 2)) == ZD_PROV_DROP);
    uint8_t pr[3] = {0, 1, 1};
    CK(zd_prov_gate(&p, f, frame(f, 0x69, pr, 3)) == ZD_PROV_DROP); // a presence frame from the PC: always dropped
    pr[2] = 2;
    CK(zd_prov_gate(&p, f, frame(f, 0x69, pr, 3)) == ZD_PROV_DROP);
    uint8_t one[1] = {0};
    CK(zd_prov_gate(&p, f, frame(f, 0x68, one, 1)) == ZD_PROV_DROP);   // too short
    CK(zd_prov_gate(&p, f, frame(f, 0x68, NULL, 0)) == ZD_PROV_DROP);
    uint8_t nz[2] = {1, 2};
    CK(zd_prov_gate(&p, f, frame(f, 0x68, nz, 2)) == ZD_PROV_DROP);
    uint8_t other[4] = {0, 1, 2, 3};
    CK(zd_prov_gate(&p, f, frame(f, 0x38, other, 4)) == ZD_PROV_PASS); // every other command is untouched
    CK(zd_prov_gate(&p, f, frame(f, 0x61, other, 4)) == ZD_PROV_PASS);
    CK(zd_prov_gate(&p, f, 3) == ZD_PROV_PASS);                     // not a frame

    // one frame and nothing else: the screen reads bytes, so a second frame behind the first would reach it
    uint16_t first = frame(f, 0x70, other, 4);
    pr[2] = 1;
    uint16_t second = frame(f + first, 0x69, pr, 3);
    CK(zd_prov_gate(&p, f, (uint16_t)(first + second)) == ZD_PROV_DROP);
    CK(zd_prov_gate(&p, f, first) == ZD_PROV_PASS);
    CK(zd_prov_gate(&p, f, (uint16_t)(first - 1)) == ZD_PROV_DROP); // cut short: the screen would eat the start of the next one
    // a presence frame inside the payload of another command
    uint8_t  hid[16] = {0}, h[32];
    uint16_t in = frame(hid + 2, 0x69, pr, 3);
    CK(zd_prov_gate(&p, h, frame(h, 0x61, hid, (uint16_t)(in + 2))) == ZD_PROV_DROP);
    hid[2 + 5] = 2; // not what the screen takes for one
    CK(zd_prov_gate(&p, h, frame(h, 0x61, hid, (uint16_t)(in + 2))) == ZD_PROV_PASS);

    // chords: 3 s of exactly the right modifiers
    uint32_t t = 100000;
    zd_prov_step(&p, 0x33, t);
    zd_prov_step(&p, 0x33, t + 2999);
    CK(!p.pending && !p.window);
    zd_prov_step(&p, 0x33, t + 3000);
    CK(p.pending == 1 && p.window);
    p.pending = 0;
    zd_prov_step(&p, 0x33, t + 9000); // still held: does not fire again
    CK(!p.pending);
    // OFFER now passes, once; a failed send does not use the window
    CK(zd_prov_gate(&p, of, offer) == ZD_PROV_PASS && zd_prov_gate(&p, of, offer) == ZD_PROV_PASS);
    zd_prov_core_forwarded(&p, of, offer);
    CK(zd_prov_gate(&p, of, offer) == ZD_PROV_DROP);
    // window times out
    zd_prov_step(&p, 0, t + 10000);
    zd_prov_step(&p, 0x33, t + 20000);
    zd_prov_step(&p, 0x33, t + 23000);
    CK(p.window && p.pending == 1);
    zd_prov_step(&p, 0, t + 23000 + ZD_PROV_WINDOW_MS - 1);
    CK(p.window);
    zd_prov_step(&p, 0, t + 23000 + ZD_PROV_WINDOW_MS);
    CK(!p.window);
    CK(zd_prov_gate(&p, of, offer) == ZD_PROV_DROP);
    // an extra modifier, a shorter hold, or a different chord does not count
    memset(&p, 0, sizeof p);
    zd_prov_step(&p, 0x37, 0), zd_prov_step(&p, 0x37, 5000);
    CK(!p.pending);
    zd_prov_step(&p, 0x33, 6000), zd_prov_step(&p, 0x03, 8000), zd_prov_step(&p, 0x33, 8500), zd_prov_step(&p, 0x33, 10000);
    CK(!p.pending);
    zd_prov_step(&p, 0x33, 11600);
    CK(p.pending == 1);
    // revoke chord: reports kind 2 and closes the offer window
    p.pending = 0;
    zd_prov_step(&p, 0x55, 20000), zd_prov_step(&p, 0x55, 23000);
    CK(p.pending == 2 && !p.window);
    // wrap of the millisecond timer
    memset(&p, 0, sizeof p);
    zd_prov_step(&p, 0x33, 0xFFFFF000u), zd_prov_step(&p, 0x33, 0xFFFFF000u + 3000u);
    CK(p.pending == 1 && p.window);
    printf("PROV CORE %d checks passed\n", checks);
    return 0;
}
