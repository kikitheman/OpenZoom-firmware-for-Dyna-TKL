// SPDX-License-Identifier: GPL-3.0-or-later
// Host test of the screen's receive ring (rx_ring.h): bytes wait during pixel streams and while a frame is being
// handled, a 50 ms pause drops a half frame, a full ring counts lost bytes. Prints one line per check; exit 1 on failure.
#include <stdio.h>
#include <string.h>

static unsigned char hw[4096];
static unsigned      hw_n, hw_i;
static unsigned      now;
static unsigned char px_active;
static unsigned char got[4096];
static unsigned      got_n, drops, nested_seen;
static void          rxq_dispatch(void);

#define RXQ_SIZE 64u
#define RX_HW_READY() (hw_i < hw_n)
#define RX_HW_BYTE() hw[hw_i++]
#define RX_NOW now
#define RX_DROP_HALF() (drops++)
static void on_byte(unsigned char b);
#define RX_BYTE(b) on_byte(b)
#include "../rx_ring.h"

static void on_byte(unsigned char b) {
    got[got_n++] = b;
    if (b == 0xEE) { // a "frame" that draws: polls again while being handled
        unsigned before = got_n;
        rxq_dispatch();
        nested_seen += got_n != before;
    }
}

static void arrive(const char *s) {
    for (; *s; s++) hw[hw_n++] = (unsigned char)*s;
}

static int fails;
static void check(int ok, const char *what) {
    printf("%s %s\n", ok ? "ok  " : "FAIL", what);
    fails += !ok;
}

int main(void) {
    now = 1000;
    arrive("abc");
    rxq_fill();
    rxq_dispatch();
    check(got_n == 3 && memcmp(got, "abc", 3) == 0, "bytes are handed on in order");

    px_active = 1;
    arrive("de");
    rxq_fill();
    rxq_dispatch();
    check(got_n == 3, "inside a pixel stream nothing is handed on");
    px_active = 0;
    rxq_dispatch();
    check(got_n == 5 && memcmp(got + 3, "de", 2) == 0, "after the stream the waiting bytes follow");

    hw[hw_n++] = 0xEE;
    arrive("fg");
    rxq_fill();
    rxq_dispatch();
    check(got_n == 8 && nested_seen == 0 && got[6] == 'f', "a poll inside the handling of a byte does not re-enter");

    drops = 0;
    now += 10;
    arrive("h");
    rxq_fill();
    now += 60; // a pause, then a new frame; both arrive before the screen handles them
    arrive("i");
    rxq_fill();
    rxq_dispatch();
    check(drops == 1 && got[got_n - 1] == 'i', "a 50 ms pause on arrival drops the half frame before it, once");

    drops = 0;
    now += 1;
    arrive("j");
    rxq_fill();
    px_active = 1;
    now += 1;
    arrive("k"); // the rest of the frame arrives at once (interrupt), while the screen draws for 200 ms
    rxq_fill();
    now += 200;
    px_active = 0;
    rxq_dispatch();
    check(drops == 0 && got[got_n - 2] == 'j' && got[got_n - 1] == 'k',
          "a long draw before the bytes are handled is not a gap (only arrival times count)");

    rxq_lost = 0;
    px_active = 1;
    for (int i = 0; i < 100; i++) hw[hw_n++] = 'x';
    rxq_fill();
    px_active = 0;
    unsigned before = got_n;
    rxq_dispatch();
    check(got_n - before == RXQ_SIZE - 1 && rxq_lost == 100 - (RXQ_SIZE - 1), "a full ring keeps what fits and counts the rest");

    // A page key waiting in the ring (rxq_page_key): found at every place, also round the end of the ring, and only when it is whole and right.
    int found = 1, other = 0;
    for (unsigned turn = 0; turn < 200; turn++) {
        const unsigned char key[7] = {0xA5, 0x39, 0x00, 0x02, 0x00, (unsigned char)(1 + turn % 2), (unsigned char)~(0x3C + turn % 2)};
        px_active = 1;
        hw_n = hw_i = got_n = 0;
        for (unsigned i = 0; i < turn % 40; i++) hw[hw_n++] = (unsigned char)(i % 3 ? 0xA5 : 0x39);
        for (unsigned i = 0; i < 7; i++) {
            rxq_fill();
            other += rxq_page_key();
            hw[hw_n++] = key[i];
        }
        rxq_fill();
        found &= rxq_page_key();
        px_active = 0;
        rxq_dispatch();
        other += rxq_page_key();
        const unsigned char no[4][7] = {{0xA5, 0x39, 0, 2, 0, 1, 0xC2}, {0xA5, 0x39, 0, 2, 0, 3, 0xC1}, {0xA5, 0x35, 0, 2, 0, 1, 0xC7}, {0xA5, 0x39, 0, 2, 1, 1, 0xC2}};
        for (unsigned i = 0; i < 7; i++) hw[hw_n++] = no[turn % 4][i];
        rxq_fill();
        other += rxq_page_key();
        rxq_dispatch();
    }
    check(found, "a waiting page key is seen");
    check(!other, "half ones, other frames and wrong checksums are not");
    return fails ? 1 : 0;
}
