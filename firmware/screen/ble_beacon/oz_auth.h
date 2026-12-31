// SPDX-License-Identifier: GPL-3.0-or-later
// OpenZoom authenticated link for the screen module's Bluetooth test images (docs/screen-bluetooth.md section 8.11).
// Pure C with no hardware access: compiled into the firmware image (ble_beacon.c, -DOZ_AUTH) and into the PC tests
// (test/oz_auth_host.c). Status: tested on the PC against synthetic packets and against the Python twin; NOT run on the radio.
//
// Layers, from the radio up:
//   ATT     a write to the RX characteristic (4f5a0002) and a notification of the TX characteristic (4f5a0003) carry one CHUNK (at most 20 bytes,
//           the payload of the default ATT MTU 23).
//   CHUNK   (this file, "OZT1") cuts one frame (at most 244 bytes) into chunks and puts it back together:
//             first chunk:  80 | frame length (1..244) | up to 18 bytes of the frame
//             next chunks:  seq (1..127, one more than the one before) | up to 19 bytes
//           A first chunk always starts a new frame (the one in progress is dropped); a wrong sequence number drops the frame in progress.
//   FRAME   wireless_auth.h (HELLO, OPEN, OPENED, DATA with HMAC-SHA-256 tags and counters), shared with the PC.
//   MESSAGE cmd(1) + payload, the bytes the keyboard link carries between "A5" and the checksum. Results go back as
//           A0 | cmd | status | data (status 0 ok, 1 bad arguments, 2 refused).
// Nothing reaches oza_handle() unless ozw_rx() returned a complete message of an OPEN session: a peer that has not opened the session can only
// make the device evaluate OPEN frames.
#ifndef OZ_AUTH_H
#define OZ_AUTH_H
#include <stdint.h>
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "../app/wireless_auth.h"
#pragma GCC diagnostic pop

#define OZA_CH 20u          // bytes per chunk at the default ATT MTU 23 (the starting value of oza.ch)
#define OZA_CH_MAX 244u     // the largest chunk: ATT MTU 247 - 3
#ifndef OZA_FIFO
#define OZA_FIFO 1024u      // bytes of received chunks waiting for the main loop, each stored with a length byte (a power of two: the indices wrap at 65536)
#endif
#define OZA_MSG 256u        // largest message of this image (the PC side allows 512)
#define OZA_BAD_MAX 3u      // bad frames or chunks per connection before the device hangs up
#define OZA_LOCK_AFTER 3u   // failed connections (in a row) before a lockout
#define OZA_LOCK_MS 10000u  // first lockout; doubles with each further one up to OZA_LOCK_MAX_MS
#define OZA_LOCK_MAX_MS 120000u
#define OZA_HELLO_MS 5000u  // time to open the session after the HELLO
#define OZA_SILENT_MS 30000u // time to enable notifications after connecting
#define OZA_TOAST_MAX 20u

#define OZA_RES 0xA0u
#define OZA_C_TIME 0x38u    // payload as the keyboard link: 00 01 year(2) month day hour minute second weekday
#define OZA_C_TOAST 0x72u   // payload as the keyboard link: 00 seconds text
#define OZA_C_PING 0xE0u    // test: any payload up to 250 bytes; result: length(2), sum of the bytes (1)
#define OZA_C_VERSION 0xE1u // result: protocol version, "AUTH1", largest message (2), chunk size, fifo size (2)
// Link-speed experiments of the test image (never part of the real command set): the handler only records the request; the main loop of the
// image executes it and the outcome is read with OZA_C_STATS.
#define OZA_C_CONNPARAMS 0xE3u // payload: min, max (units of 1.25 ms), latency, timeout (units of 10 ms), all u16 big endian: L2CAP update request
#define OZA_C_DATALEN 0xE4u    // payload: tx octets (u16), tx time in microseconds (u16): HCI LE Set Data Length
#define OZA_C_PHY 0xE5u        // payload: 1 byte mask (1 = 1M, 2 = 2M) used for both directions: HCI LE Set PHY
#define OZA_C_STATS 0xE6u      // result: OZA_NINFO u16 big endian words, see oza.info
#define OZA_NINFO 16u
#define OZA_S_OK 0u
#define OZA_S_ARGS 1u
#define OZA_S_REFUSED 2u

struct oza {
    ozw_t          z;
    const uint8_t *key;
    uint8_t        fr[OZW_MAX_FRAME]; // frame being put together
    uint16_t       fr_len, fr_got;
    uint8_t        fr_seq, fr_on;
    uint8_t        fifo[OZA_FIFO]; // received chunks: length byte, then the chunk
    uint16_t       f_w, f_r, f_peak;
    uint16_t       ch;             // chunk size in use (ATT MTU - 3), set by the host program when the MTU is known
    uint8_t        tf[OZW_MAX_FRAME]; // frame being sent
    uint16_t       tf_len, tf_pos;
    uint8_t        tf_seq, tf_on;
    uint8_t        msg[OZA_MSG];
    uint8_t        nd_prev[OZW_NONCE];
    uint8_t        connected, hello_sent, want_disc, locked, bad_conn, consec, lock_lvl;
    uint32_t       t_conn, t_hello, lock_until, conn_n;
    // counters shown on the screen
    uint32_t       auth_ok, auth_fail, frames_ok, frames_bad, replays, pre_auth, locks, idle_kills, msgs, rx_bytes, tx_bytes, chunk_bad,
        ring_drop, handler_calls, refused;
    uint8_t        last_cmd, last_res, have_cmd;
    // results of the commands
    char           toast[OZA_TOAST_MAX + 1u];
    uint8_t        toast_secs, time_set, t_mo, t_d, t_h, t_mi, t_s, t_w;
    uint16_t       t_year;
    // link-speed test image: costs of the cryptography per DATA frame (cycles), pending experiment, numbers for OZA_C_STATS
    uint32_t       cost_last, cost_max, cost_sum, cost_n, cyc_per_us;
    uint8_t        ctl_op;
    uint16_t       ctl_arg[4];
    uint16_t       info[OZA_NINFO]; // filled by the host program: 0 interval, 1 latency, 2 timeout, 3 ATT MTU, 4 data length tx, 5 rx (octets),
                                    // 6 phy tx<<8|rx, 7 l2cap update result<<8|sent, 8 stack bytes used, 9 data length time tx, 10 time rx
    uint32_t       (*clk)(void);    // cycle counter or 0
    // hooks of the host program
    int (*notify)(void *ctx, const uint8_t *p, uint16_t n); // 1 = the chunk was queued, 0 = no room now (try again later)
    void *ctx;
};

static void oza_zero(void *p, uint32_t n) {
    uint8_t *b = (uint8_t *)p;
    while (n--) {
        *b++ = 0;
    }
}

static void oza_init(struct oza *a, const uint8_t key[OZW_KEY], int (*notify)(void *, const uint8_t *, uint16_t), void *ctx) {
    oza_zero(a, sizeof *a);
    a->key    = key;
    a->notify = notify;
    a->ctx    = ctx;
    a->ch     = OZA_CH;
}

static int oza_before(uint32_t a, uint32_t b) { return (int32_t)(a - b) < 0; } // a is earlier than b (wrap safe)

// A failure of this connection (bad frame, bad chunk, failed OPEN). Three end the connection; three failed connections in a row start a lockout.
static void oza_fail(struct oza *a, uint32_t now) {
    if (++a->bad_conn >= OZA_BAD_MAX && !a->want_disc) {
        a->want_disc = 1;
        if (++a->consec >= OZA_LOCK_AFTER) {
            uint32_t ms = OZA_LOCK_MS << a->lock_lvl;
            ms          = ms > OZA_LOCK_MAX_MS ? OZA_LOCK_MAX_MS : ms;
            if (a->lock_lvl < 4u) {
                a->lock_lvl++;
            }
            a->consec     = 0;
            a->lock_until = now + ms;
            a->locks++;
        }
    }
}

// A connection came up. Returns 0 if the device must hang up at once (lockout).
static int oza_connect(struct oza *a, uint32_t now) {
    oza_zero(&a->z, sizeof a->z);
    a->fr_on = a->fr_got = a->fr_len = 0;
    a->f_w = a->f_r = 0;
    a->tf_on          = 0;
    a->connected      = 1;
    a->hello_sent     = 0;
    a->want_disc      = 0;
    a->bad_conn       = 0;
    a->t_conn         = now;
    a->conn_n++;
    a->locked = a->lock_until && oza_before(now, a->lock_until);
    if (a->locked) {
        a->want_disc = 1;
        return 0;
    }
    return 1;
}

static void oza_disconnected(struct oza *a) {
    a->connected = 0;
    a->want_disc = 0;
    a->locked    = 0;
    a->hello_sent = 0;
    a->tf_on     = 0;
    a->fr_on     = 0;
    a->f_w = a->f_r = 0;
    a->ch        = OZA_CH;
    oza_zero(&a->z, sizeof a->z);
}

static void oza_send_frame(struct oza *a, const uint8_t *f, uint32_t n) {
    for (uint32_t i = 0; i < n; i++) {
        a->tf[i] = f[i];
    }
    a->tf_len = (uint16_t)n;
    a->tf_pos = 0;
    a->tf_seq = 0;
    a->tf_on  = 1;
}

// Seconds of the lockout left (for the screen), 0 if none.
static uint32_t oza_lock_left(const struct oza *a, uint32_t now) {
    return (a->lock_until && oza_before(now, a->lock_until)) ? (a->lock_until - now + 999u) / 1000u : 0u;
}

// The phone enabled notifications: send the HELLO with a fresh device nonce. entropy: anything that differs from start to start (a cycle
// counter at this moment); the nonce is a keyed hash of it, the connection counter and the last nonce, so no structure shows.
// U: the nonce must never repeat for the same key; without a hardware random number or a stored counter that is only probable, not certain.
static void oza_hello(struct oza *a, uint32_t now, uint32_t entropy) {
    uint8_t    nd[32], c[4];
    ozw_hmac_t m;
    if (!a->connected || a->hello_sent || a->locked) {
        return;
    }
    ozw_hmac_begin(&m, a->key, OZW_KEY);
    ozw_hmac_add(&m, (const uint8_t *)"OZW1 nonce", 10);
    ozw_put32(c, entropy);
    ozw_hmac_add(&m, c, 4);
    ozw_put32(c, a->conn_n);
    ozw_hmac_add(&m, c, 4);
    ozw_hmac_add(&m, a->nd_prev, OZW_NONCE);
    ozw_hmac_end(&m, nd);
    for (uint32_t i = 0; i < OZW_NONCE; i++) {
        a->nd_prev[i] = nd[i];
    }
    uint8_t f[10];
    ozw_hello(&a->z, nd, f);
    oza_send_frame(a, f, 10);
    a->hello_sent = 1;
    a->t_hello    = now;
}

// A write to the RX characteristic (called from the GATT layer; only stores).
static void oza_rx_chunk(struct oza *a, const uint8_t *p, uint16_t n) {
    if (!a->connected || a->locked) {
        return;
    }
    if (n == 0 || n > OZA_CH_MAX) {
        a->chunk_bad++;
        return;
    }
    uint16_t used = (uint16_t)(a->f_w - a->f_r);
    if (used + n + 1u > OZA_FIFO) {
        a->ring_drop++;
        return;
    }
    a->fifo[a->f_w++ % OZA_FIFO] = (uint8_t)n;
    for (uint32_t i = 0; i < n; i++) {
        a->fifo[a->f_w++ % OZA_FIFO] = p[i];
    }
    used = (uint16_t)(a->f_w - a->f_r);
    if (used > a->f_peak) {
        a->f_peak = used;
    }
    a->rx_bytes += n;
}

// Chunk to frame. 1 = a frame is complete in a->fr[0..fr_len), 0 = not yet, -1 = bad chunk (the frame in progress is dropped).
static int oza_chunk(struct oza *a, const uint8_t *c, uint32_t n) {
    uint32_t off;
    if (c[0] & 0x80u) {
        if (c[0] != 0x80u || n < 2u || c[1] == 0 || c[1] > OZW_MAX_FRAME) {
            a->fr_on = 0;
            return -1;
        }
        a->fr_len = c[1];
        a->fr_got = 0;
        a->fr_seq = 0;
        a->fr_on  = 1;
        off       = 2;
    } else {
        if (!a->fr_on || c[0] != (uint8_t)(a->fr_seq + 1u)) {
            a->fr_on = 0;
            return -1;
        }
        a->fr_seq = c[0];
        off       = 1;
    }
    if ((uint32_t)a->fr_got + (n - off) > a->fr_len) {
        a->fr_on = 0;
        return -1;
    }
    for (uint32_t i = off; i < n; i++) {
        a->fr[a->fr_got++] = c[i];
    }
    if (a->fr_got == a->fr_len) {
        a->fr_on = 0;
        return 1;
    }
    return 0;
}

static void oza_result(struct oza *a, uint8_t cmd, uint8_t status, const uint8_t *data, uint32_t n) {
    uint8_t  body[48], f[OZW_MAX_FRAME];
    uint32_t k = 0;
    body[k++]  = OZA_RES;
    body[k++]  = cmd;
    body[k++]  = status;
    for (uint32_t i = 0; i < n && k < sizeof body; i++) {
        body[k++] = data[i];
    }
    uint32_t fl = ozw_seal(&a->z, OZW_DIR_DEVICE, &a->z.tx_ctr, OZW_F_FIRST | OZW_F_LAST, body, k, f);
    oza_send_frame(a, f, fl);
    a->last_cmd = cmd;
    a->last_res = status;
    a->have_cmd = 1;
}

// The commands. Only called for a complete message of an open session. The allowlist is closed: anything else is refused and the session goes on.
static void oza_handle(struct oza *a, const uint8_t *m, uint32_t n) {
    uint8_t cmd = m[0];
    const uint8_t *p = m + 1;
    uint32_t       pn = n - 1u;
    a->handler_calls++;
    a->msgs++;
    if (cmd == OZA_C_PING) {
        uint8_t sum = 0, d[3];
        for (uint32_t i = 0; i < pn; i++) {
            sum = (uint8_t)(sum + p[i]);
        }
        d[0] = (uint8_t)(pn >> 8);
        d[1] = (uint8_t)pn;
        d[2] = sum;
        oza_result(a, cmd, OZA_S_OK, d, 3);
    } else if (cmd == OZA_C_VERSION) {
        uint8_t v[11] = {OZW_VERSION, 'A', 'U', 'T', 'H', '1', OZA_MSG >> 8, OZA_MSG & 0xFFu, (uint8_t)a->ch, OZA_FIFO >> 8, OZA_FIFO & 0xFFu};
        oza_result(a, cmd, OZA_S_OK, v, 11);
    } else if (cmd == OZA_C_CONNPARAMS || cmd == OZA_C_DATALEN || cmd == OZA_C_PHY) {
        uint32_t need = cmd == OZA_C_CONNPARAMS ? 8u : cmd == OZA_C_DATALEN ? 4u : 1u;
        if (pn != need || a->ctl_op) {
            oza_result(a, cmd, a->ctl_op ? 3u : OZA_S_ARGS, 0, 0); // 3 = busy
        } else {
            for (uint32_t i = 0; i < 4u && 2u * i + 1u < pn; i++) {
                a->ctl_arg[i] = (uint16_t)(p[2 * i] << 8 | p[2 * i + 1]);
            }
            if (cmd == OZA_C_PHY) {
                a->ctl_arg[0] = p[0];
            }
            a->ctl_op = cmd;
            oza_result(a, cmd, OZA_S_OK, 0, 0);
        }
    } else if (cmd == OZA_C_STATS) {
        uint8_t d[2u * OZA_NINFO + 8u];
        uint32_t k = 0;
        uint32_t avg = a->cost_n && a->cyc_per_us ? a->cost_sum / a->cost_n / a->cyc_per_us : 0;
        uint32_t mx  = a->cyc_per_us ? a->cost_max / a->cyc_per_us : 0;
        for (uint32_t i = 0; i < 12u; i++) {
            uint32_t w = i < 11u ? a->info[i] : a->f_peak;
            d[k++]     = (uint8_t)(w >> 8);
            d[k++]     = (uint8_t)w;
        }
        d[k++] = (uint8_t)(avg >> 8);
        d[k++] = (uint8_t)avg;
        d[k++] = (uint8_t)(mx >> 8);
        d[k++] = (uint8_t)mx;
        d[k++] = (uint8_t)(a->ring_drop >> 8);
        d[k++] = (uint8_t)a->ring_drop;
        oza_result(a, cmd, OZA_S_OK, d, k);
    } else if (cmd == OZA_C_TIME && ozw_cmd_allowed(m, n)) {
        if (pn >= 10u && p[6] < 24u && p[7] < 60u && p[8] < 60u && p[9] < 7u && p[4] >= 1u && p[4] <= 12u && p[5] >= 1u && p[5] <= 31u) {
            a->t_year   = (uint16_t)(p[2] << 8 | p[3]);
            a->t_mo     = p[4];
            a->t_d      = p[5];
            a->t_h      = p[6];
            a->t_mi     = p[7];
            a->t_s      = p[8];
            a->t_w      = p[9];
            a->time_set = 1;
            oza_result(a, cmd, OZA_S_OK, 0, 0);
        } else {
            oza_result(a, cmd, OZA_S_ARGS, 0, 0);
        }
    } else if (cmd == OZA_C_TOAST && ozw_cmd_allowed(m, n)) {
        if (pn >= 3u) { // 00 seconds text
            uint32_t len = pn - 2u < OZA_TOAST_MAX ? pn - 2u : OZA_TOAST_MAX;
            for (uint32_t i = 0; i < len; i++) {
                uint8_t c   = p[2 + i];
                a->toast[i] = (char)((c >= 0x20u && c < 0x7Fu) ? c : '?');
            }
            a->toast[len] = 0;
            a->toast_secs = p[1] ? p[1] : 4u;
            oza_result(a, cmd, OZA_S_OK, 0, 0);
        } else {
            oza_result(a, cmd, OZA_S_ARGS, 0, 0);
        }
    } else {
        a->refused++;
        oza_result(a, cmd, OZA_S_REFUSED, 0, 0);
    }
}

// One whole frame from the chunk layer.
static void oza_frame(struct oza *a, uint32_t now) {
    const uint8_t *f = a->fr;
    uint32_t       n = a->fr_len;
    if (f[0] == OZW_T_OPEN) {
        uint8_t out[9];
        if (!a->hello_sent || a->locked) {
            a->pre_auth++;
            oza_fail(a, now);
        } else if (ozw_open(&a->z, a->key, f, n, out) == OZW_OK) {
            a->auth_ok++;
            a->consec   = 0;
            a->lock_lvl = 0;
            a->bad_conn = 0;
            oza_send_frame(a, out, 9);
        } else {
            a->auth_fail++;
            oza_fail(a, now);
        }
    } else if (f[0] == OZW_T_DATA) {
        uint32_t ml = 0;
        if (!a->z.open) { // nothing is evaluated before the session is open
            a->pre_auth++;
            oza_fail(a, now);
            return;
        }
        uint32_t c0 = a->clk ? a->clk() : 0;
        int      r  = ozw_rx(&a->z, f, n, a->msg, OZA_MSG, &ml);
        if (a->clk) {
            a->cost_last = a->clk() - c0;
            a->cost_sum += a->cost_last;
            a->cost_n++;
            if (a->cost_last > a->cost_max) {
                a->cost_max = a->cost_last;
            }
        }
        if (r == OZW_DONE) {
            a->frames_ok++;
            oza_handle(a, a->msg, ml);
        } else if (r == OZW_MORE) {
            a->frames_ok++;
        } else if (r == OZW_E_REPLAY) {
            a->replays++;
        } else {
            a->frames_bad++;
            oza_fail(a, now);
        }
    } else {
        a->frames_bad++;
        oza_fail(a, now);
    }
}

static void oza_tx_pump(struct oza *a) {
    while (a->tf_on) {
        uint8_t  c[OZA_CH_MAX];
        uint32_t k = 0, room;
        if (a->tf_pos == 0) {
            c[k++] = 0x80;
            c[k++] = (uint8_t)a->tf_len;
            room   = a->ch - 2u;
        } else {
            c[k++] = a->tf_seq;
            room   = a->ch - 1u;
        }
        uint32_t left = (uint32_t)(a->tf_len - a->tf_pos), take = left < room ? left : room;
        for (uint32_t i = 0; i < take; i++) {
            c[k++] = a->tf[a->tf_pos + i];
        }
        if (!a->notify(a->ctx, c, (uint16_t)k)) {
            return; // no room: try again at the next poll
        }
        a->tf_pos = (uint16_t)(a->tf_pos + take);
        a->tf_seq++;
        if (a->tf_pos >= a->tf_len) {
            a->tf_on = 0;
            a->tx_bytes += a->tf_len;
        }
    }
}

// The main loop calls this often. Sends what waits, then works on received chunks (one frame at most per call, and not while a reply is still
// being sent, so there is never more than one reply in flight).
static void oza_poll(struct oza *a, uint32_t now) {
    if (a->lock_until && !oza_before(now, a->lock_until)) {
        a->lock_until = 0; // over: 24 days later it would look like the future again and lock the radio for as long
    }
    if (!a->connected) {
        return;
    }
    if (!a->z.open && !a->want_disc) { // a connection that does not open the session is dropped (no lockout: it is not an attack by itself)
        if (a->hello_sent ? (now - a->t_hello > OZA_HELLO_MS) : (now - a->t_conn > OZA_SILENT_MS)) {
            a->idle_kills++;
            a->want_disc = 1;
        }
    }
    oza_tx_pump(a);
    while (!a->tf_on && a->f_w != a->f_r && !a->want_disc) {
        uint8_t  c[OZA_CH_MAX];
        uint32_t n = a->fifo[a->f_r++ % OZA_FIFO];
        for (uint32_t i = 0; i < n; i++) {
            c[i] = a->fifo[a->f_r++ % OZA_FIFO];
        }
        int r = oza_chunk(a, c, n);
        if (r < 0) {
            a->chunk_bad++;
            oza_fail(a, now);
        } else if (r == 1) {
            oza_frame(a, now);
            oza_tx_pump(a);
        }
    }
}
#endif
