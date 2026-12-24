// SPDX-License-Identifier: GPL-3.0-or-later
// The screen's receive ring (docs/screen-speed.md), shared by the firmware and its host test (test/rx_ring_host.c).
//
// Bytes from the keyboard go into a ring first, from the UART interrupt or from the poll. Frames are handled only
// outside pixel streams and never inside the handling of another frame, so a frame that draws (banner, album art)
// cannot cut into a picture being sent, and bytes are not lost while the screen draws. A pause of 50 ms between bytes
// (marked when the bytes arrive, not when they are handled) drops a half frame, as before.
//
// Before including, define:
//   RXQ_SIZE                a power of two
//   RX_HW_READY()           a received byte is waiting in the UART
//   RX_HW_BYTE()            read it
//   RX_NOW                  milliseconds, right also inside the interrupt while the main loop is busy (else a busy spell looks like a gap)
//   RX_DROP_HALF()          forget a partly received frame
//   RX_BYTE(b)              hand one byte to the frame parser
// and a uint8_t px_active (nonzero inside a pixel stream).
#pragma once
#include <stdint.h>

static uint8_t           rxq[RXQ_SIZE];
static volatile uint16_t rxq_head;
static uint16_t          rxq_tail;
static volatile uint16_t rxq_lost;
static uint8_t           rx_busy;
static uint32_t          rxq_at;            // RX_NOW when the last byte arrived
static volatile uint16_t rxq_gap = 0xFFFFu; // ring position after 50 ms without bytes

static void rxq_fill(void) {
    while (RX_HW_READY()) {
        uint8_t  b = (uint8_t)RX_HW_BYTE();
        uint16_t h = (uint16_t)((rxq_head + 1u) & (RXQ_SIZE - 1u));
        if (h == rxq_tail) {
            rxq_lost = (uint16_t)(rxq_lost + (rxq_lost != 0xFFFFu));
            continue;
        }
        uint32_t t = RX_NOW;
        if (t - rxq_at > 50u) {
            rxq_gap = rxq_head;
        }
        rxq_at        = t;
        rxq[rxq_head] = b;
        rxq_head      = h;
    }
}

static void rxq_dispatch(void) {
    if (px_active || rx_busy) {
        return;
    }
    rx_busy = 1;
    while (rxq_tail != rxq_head) {
        if (rxq_tail == rxq_gap) {
            RX_DROP_HALF(); // the keyboard paused for 50 ms: what came before was a half frame
            rxq_gap = 0xFFFFu;
        }
        uint8_t b = rxq[rxq_tail];
        rxq_tail  = (uint16_t)((rxq_tail + 1u) & (RXQ_SIZE - 1u));
        RX_BYTE(b);
    }
    rx_busy = 0;
}

// Whether a whole "other page" frame (0x39, payload 00 01 or 00 02) waits in the ring. Frames are not handled inside a pixel stream, but what is being
// drawn can end early for this one: the page is about to change.
#ifndef RXQ_COLD
#define RXQ_COLD
#endif
RXQ_COLD static int rxq_page_key(void) {
    for (uint32_t at = rxq_tail, left = (rxq_head - at) & (RXQ_SIZE - 1u); left >= 7u; at++, left--) {
#define RXQ_AT(i) rxq[(at + (i)) & (RXQ_SIZE - 1u)]
        uint8_t dir = RXQ_AT(5u);
        if (RXQ_AT(0u) == 0xA5u && RXQ_AT(1u) == 0x39u && !RXQ_AT(2u) && RXQ_AT(3u) == 2u && !RXQ_AT(4u) && (dir == 1u || dir == 2u) &&
            RXQ_AT(6u) == (uint8_t)~(0x3Bu + dir)) {
            return 1;
        }
#undef RXQ_AT
    }
    return 0;
}
