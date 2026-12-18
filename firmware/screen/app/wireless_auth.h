// SPDX-License-Identifier: GPL-3.0-or-later
// Authentication and replay protection for the planned wireless link to the screen (docs/screen-bluetooth.md).
// DESIGNED AND UNIT-TESTED ON THE PC ONLY (test/ozw_host.c, pc-app/tests/test_wireless_proto.py). Not included by
// screen.c, no radio code exists, nothing here talks to the radio. The Python twin is pc-app/openzoom_app/wireless_proto.py;
// the two must agree byte for byte (the test compares them).
//
// Own code: SHA-256 (FIPS 180-4) and HMAC (RFC 2104, RFC 4231 test vectors), no libc, no heap, no recursion.
//
// Frames (all numbers big endian), one per radio write or notification (at most 244 bytes):
//   HELLO  device -> host  01 version nd(8)              nd = device nonce, unique per connection
//   OPEN   host -> device  02 nh(8) tag(8)               tag = HMAC(K, "OZW1 open" | nd | nh)[0..8]
//   OPENED device -> host  03 tag(8)                     tag = HMAC(K, "OZW1 opened" | nd | nh)[0..8]
//   DATA   both ways       10 flags ctr(4) body tag(8)   body = keystream XOR plain, tag over type..body (encrypt, then MAC)
//          flags bit 0 = first fragment of a message, bit 1 = last; a message is cmd(1) + payload, the same bytes the
//          keyboard link carries between "A5" and the checksum (length and checksum are not needed here: the radio gives
//          the length and the tag is the checksum).
// Session keys: k_mac = HMAC(K, "OZW1 mac" | nd | nh), k_enc = HMAC(K, "OZW1 enc" | nd | nh).
// Direction byte in every tag and keystream block: 'H' (0x48) host -> device, 'D' (0x44) device -> host.
// Keystream block i (32 bytes) = HMAC(k_enc, dir | ctr(4) | i).
// Counters start at 1 in each direction of each session and must strictly grow; a frame is accepted only if its tag is
// right (constant-time compare) and its counter is above the last accepted one. Fragments of one message need
// consecutive counters.
//
// RAM: ozw_t is 92 bytes (the same on the Cortex-M3); the deepest stack use is about 0.5 KB (ozw_crypt or ozw_rx, then an HMAC with its second SHA context, then one block with a 64-byte schedule); check the headroom below the stack top 0x11005C00 before use.
#pragma once
#include <stdint.h>

#define OZW_VERSION 1u
#define OZW_TAG 8u
#define OZW_NONCE 8u
#define OZW_KEY 32u
#define OZW_T_HELLO 0x01u
#define OZW_T_OPEN 0x02u
#define OZW_T_OPENED 0x03u
#define OZW_T_DATA 0x10u
#define OZW_F_FIRST 1u
#define OZW_F_LAST 2u
#define OZW_DIR_HOST 0x48u
#define OZW_DIR_DEVICE 0x44u
#define OZW_DATA_HDR 6u // type, flags, counter(4)
#define OZW_MAX_FRAME 244u
#define OZW_MAX_BODY (OZW_MAX_FRAME - OZW_DATA_HDR - OZW_TAG)

#define OZW_OK 0
#define OZW_MORE 1 // fragment accepted, message not complete
#define OZW_DONE 2 // message complete
#define OZW_E_LEN (-1)
#define OZW_E_TYPE (-2)
#define OZW_E_STATE (-3)
#define OZW_E_TAG (-4)
#define OZW_E_REPLAY (-5)
#define OZW_E_FRAG (-6)
#define OZW_E_SIZE (-7)

// ---------------------------------------------------------------- SHA-256

typedef struct {
    uint32_t h[8];
    uint32_t bytes;
    uint8_t  buf[64];
} ozw_sha_t;

#ifndef OZW_HOT // the hash is most of the cost of each radio message: the screen firmware may place it in RAM
#define OZW_HOT
#endif

static const uint32_t ozw_k256[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
    0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
    0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
    0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u, 0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};

static uint32_t ozw_ror(uint32_t x, uint32_t n) {
    return x >> n | x << (32u - n);
}

OZW_HOT static void ozw_sha_block(ozw_sha_t *s, const uint8_t *p) {
    uint32_t w[16], a, b, c, d, e, f, g, h; // the message schedule as a ring of 16 words
    for (uint32_t i = 0; i < 16u; i++) {
        w[i] = (uint32_t)p[4 * i] << 24 | (uint32_t)p[4 * i + 1] << 16 | (uint32_t)p[4 * i + 2] << 8 | p[4 * i + 3];
    }
    a = s->h[0], b = s->h[1], c = s->h[2], d = s->h[3], e = s->h[4], f = s->h[5], g = s->h[6], h = s->h[7];
    for (uint32_t i = 0; i < 64u; i++) {
        if (i >= 16u) {
            uint32_t w15 = w[(i + 1u) & 15u], w2 = w[(i + 14u) & 15u];
            uint32_t s0  = ozw_ror(w15, 7) ^ ozw_ror(w15, 18) ^ (w15 >> 3);
            uint32_t s1  = ozw_ror(w2, 17) ^ ozw_ror(w2, 19) ^ (w2 >> 10);
            w[i & 15u] += s0 + w[(i + 9u) & 15u] + s1;
        }
        uint32_t t1 = h + (ozw_ror(e, 6) ^ ozw_ror(e, 11) ^ ozw_ror(e, 25)) + ((e & f) ^ (~e & g)) + ozw_k256[i] + w[i & 15u];
        uint32_t t2 = (ozw_ror(a, 2) ^ ozw_ror(a, 13) ^ ozw_ror(a, 22)) + ((a & b) ^ (a & c) ^ (b & c));
        h = g, g = f, f = e, e = d + t1, d = c, c = b, b = a, a = t1 + t2;
    }
    s->h[0] += a, s->h[1] += b, s->h[2] += c, s->h[3] += d, s->h[4] += e, s->h[5] += f, s->h[6] += g, s->h[7] += h;
}

static void ozw_sha_init(ozw_sha_t *s) {
    static const uint32_t iv[8] = {0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
                                   0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u};
    for (uint32_t i = 0; i < 8u; i++) {
        s->h[i] = iv[i];
    }
    s->bytes = 0;
}

static void ozw_sha_add(ozw_sha_t *s, const uint8_t *p, uint32_t n) {
    while (n--) {
        s->buf[s->bytes & 63u] = *p++;
        if ((++s->bytes & 63u) == 0) {
            ozw_sha_block(s, s->buf);
        }
    }
}

static void ozw_sha_end(ozw_sha_t *s, uint8_t out[32]) {
    uint32_t bits_hi = s->bytes >> 29, bits_lo = s->bytes << 3;
    uint8_t  one = 0x80, zero = 0, len[8];
    ozw_sha_add(s, &one, 1);
    while ((s->bytes & 63u) != 56u) {
        ozw_sha_add(s, &zero, 1);
    }
    for (uint32_t i = 0; i < 4u; i++) {
        len[i]     = (uint8_t)(bits_hi >> (24 - 8 * i));
        len[4 + i] = (uint8_t)(bits_lo >> (24 - 8 * i));
    }
    ozw_sha_add(s, len, 8);
    for (uint32_t i = 0; i < 32u; i++) {
        out[i] = (uint8_t)(s->h[i >> 2] >> (24 - 8 * (i & 3u)));
    }
}

// ---------------------------------------------------------------- HMAC-SHA-256 (any key length)

typedef struct {
    ozw_sha_t     in;
    const uint8_t *key;
    uint32_t      klen;
} ozw_hmac_t;

static void ozw_hmac_pad(uint8_t pad[64], const uint8_t *key, uint32_t klen, uint8_t x) {
    uint8_t kh[32];
    if (klen > 64u) {
        ozw_sha_t s;
        ozw_sha_init(&s);
        ozw_sha_add(&s, key, klen);
        ozw_sha_end(&s, kh);
        key  = kh;
        klen = 32;
    }
    for (uint32_t i = 0; i < 64u; i++) {
        pad[i] = (uint8_t)((i < klen ? key[i] : 0u) ^ x);
    }
}

static void ozw_hmac_begin(ozw_hmac_t *m, const uint8_t *key, uint32_t klen) {
    uint8_t pad[64];
    m->key  = key;
    m->klen = klen;
    ozw_hmac_pad(pad, key, klen, 0x36);
    ozw_sha_init(&m->in);
    ozw_sha_add(&m->in, pad, 64);
}

static void ozw_hmac_add(ozw_hmac_t *m, const uint8_t *p, uint32_t n) {
    ozw_sha_add(&m->in, p, n);
}

static void ozw_hmac_end(ozw_hmac_t *m, uint8_t out[32]) {
    uint8_t   pad[64], inner[32];
    ozw_sha_t o;
    ozw_sha_end(&m->in, inner);
    ozw_hmac_pad(pad, m->key, m->klen, 0x5C);
    ozw_sha_init(&o);
    ozw_sha_add(&o, pad, 64);
    ozw_sha_add(&o, inner, 32);
    ozw_sha_end(&o, out);
}

// ---------------------------------------------------------------- the link

typedef struct {
    uint8_t  k_mac[32], k_enc[32];
    uint32_t rx_ctr;   // last accepted counter of the host
    uint32_t tx_ctr;   // last counter used for the device's own frames
    uint32_t asm_ctr;  // counter of the last fragment of the message being assembled
    uint16_t asm_len;  // bytes of that message so far
    uint8_t  nd[OZW_NONCE];
    uint8_t  open;     // 1 after a good OPEN
    uint8_t  asm_on;   // a message is being assembled
    uint8_t  bad;      // failed frames in this connection: the caller disconnects at 3
    uint8_t  pad_[3];
} ozw_t;

static uint32_t ozw_get32(const uint8_t *p) {
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3];
}

static void ozw_put32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v >> 24), p[1] = (uint8_t)(v >> 16), p[2] = (uint8_t)(v >> 8), p[3] = (uint8_t)v;
}

static int ozw_same(const uint8_t *a, const uint8_t *b, uint32_t n) { // constant time
    uint8_t d = 0;
    while (n--) {
        d |= (uint8_t)(*a++ ^ *b++);
    }
    return d == 0;
}

// label | nd | nh under the long-term key: the open tag, the opened tag and the two session keys.
static void ozw_label_mac(uint8_t out[32], const uint8_t *key, const char *label, uint32_t llen, const uint8_t *nd,
                          const uint8_t *nh) {
    ozw_hmac_t m;
    ozw_hmac_begin(&m, key, OZW_KEY);
    ozw_hmac_add(&m, (const uint8_t *)label, llen);
    ozw_hmac_add(&m, nd, OZW_NONCE);
    ozw_hmac_add(&m, nh, OZW_NONCE);
    ozw_hmac_end(&m, out);
}

// Starts a connection: a new device nonce (it must never repeat for this key: a persistent boot counter plus a
// connection counter, or a hardware random number), session closed. Writes the HELLO frame (10 bytes).
static void ozw_hello(ozw_t *z, const uint8_t nd[OZW_NONCE], uint8_t out[10]) {
    uint8_t *p = (uint8_t *)z;
    for (uint32_t i = 0; i < sizeof *z; i++) {
        p[i] = 0;
    }
    out[0] = OZW_T_HELLO;
    out[1] = OZW_VERSION;
    for (uint32_t i = 0; i < OZW_NONCE; i++) {
        z->nd[i]  = nd[i];
        out[2 + i] = nd[i];
    }
}

// Checks an OPEN frame (17 bytes) against the long-term key (32 bytes); on success the session keys are set and the
// OPENED frame (9 bytes) is written. Only one OPEN per connection.
static int ozw_open(ozw_t *z, const uint8_t *key, const uint8_t *f, uint32_t n, uint8_t out[9]) {
    uint8_t t[32];
    if (n != 1u + OZW_NONCE + OZW_TAG) {
        z->bad++;
        return OZW_E_LEN;
    }
    if (f[0] != OZW_T_OPEN) {
        z->bad++;
        return OZW_E_TYPE;
    }
    if (z->open) {
        z->bad++;
        return OZW_E_STATE;
    }
    ozw_label_mac(t, key, "OZW1 open", 9, z->nd, f + 1);
    if (!ozw_same(t, f + 1 + OZW_NONCE, OZW_TAG)) {
        z->bad++;
        return OZW_E_TAG;
    }
    ozw_label_mac(z->k_mac, key, "OZW1 mac", 8, z->nd, f + 1);
    ozw_label_mac(z->k_enc, key, "OZW1 enc", 8, z->nd, f + 1);
    ozw_label_mac(t, key, "OZW1 opened", 11, z->nd, f + 1);
    out[0] = OZW_T_OPENED;
    for (uint32_t i = 0; i < OZW_TAG; i++) {
        out[1 + i] = t[i];
    }
    z->open = 1;
    z->bad  = 0;
    return OZW_OK;
}

static void ozw_tag(uint8_t out[32], const uint8_t *k_mac, uint8_t dir, const uint8_t *hdr, const uint8_t *body, uint32_t n) {
    ozw_hmac_t m;
    ozw_hmac_begin(&m, k_mac, 32);
    ozw_hmac_add(&m, &dir, 1);
    ozw_hmac_add(&m, hdr, OZW_DATA_HDR);
    ozw_hmac_add(&m, body, n);
    ozw_hmac_end(&m, out);
}

// XORs the keystream of (dir, ctr) over p[0..n).
static void ozw_crypt(const uint8_t *k_enc, uint8_t dir, uint32_t ctr, uint8_t *p, uint32_t n) {
    for (uint32_t blk = 0; blk * 32u < n; blk++) {
        uint8_t    ks[32], head[6];
        ozw_hmac_t m;
        head[0] = dir;
        ozw_put32(head + 1, ctr);
        head[5] = (uint8_t)blk;
        ozw_hmac_begin(&m, k_enc, 32);
        ozw_hmac_add(&m, head, 6);
        ozw_hmac_end(&m, ks);
        for (uint32_t i = 0; i < 32u && blk * 32u + i < n; i++) {
            p[blk * 32u + i] ^= ks[i];
        }
    }
}

// Builds one DATA frame (header, ciphertext, tag) for body[0..n), n <= OZW_MAX_BODY, with the counter *ctr + 1.
// Returns the frame length. Used for the device's replies; the test also uses it for the host's frames.
static uint32_t ozw_seal(const ozw_t *z, uint8_t dir, uint32_t *ctr, uint8_t flags, const uint8_t *body, uint32_t n, uint8_t *out) {
    uint8_t t[32];
    out[0] = OZW_T_DATA;
    out[1] = flags;
    ozw_put32(out + 2, ++*ctr);
    for (uint32_t i = 0; i < n; i++) {
        out[OZW_DATA_HDR + i] = body[i];
    }
    ozw_crypt(z->k_enc, dir, *ctr, out + OZW_DATA_HDR, n);
    ozw_tag(t, z->k_mac, dir, out, out + OZW_DATA_HDR, n);
    for (uint32_t i = 0; i < OZW_TAG; i++) {
        out[OZW_DATA_HDR + n + i] = t[i];
    }
    return OZW_DATA_HDR + n + OZW_TAG;
}

// Checks one DATA frame from the host and, if good, appends its decrypted body to msg (capacity msg_max). The caller
// must not touch the frame buffer afterwards (not modified here). Returns OZW_DONE when the message is complete
// (*msg_len = bytes, msg[0] = the command), OZW_MORE for a fragment, or a negative error. After any error the message
// in progress is dropped; z->bad counts the failures (the caller disconnects at 3).
static int ozw_rx(ozw_t *z, const uint8_t *f, uint32_t n, uint8_t *msg, uint32_t msg_max, uint32_t *msg_len) {
    uint8_t  t[32];
    uint32_t blen, ctr;
    int      err = 0;
    if (!z->open) {
        z->bad++;
        return OZW_E_STATE;
    }
    if (n < OZW_DATA_HDR + OZW_TAG + 1u || n > OZW_MAX_FRAME) {
        err = OZW_E_LEN;
    } else if (f[0] != OZW_T_DATA || (f[1] & ~(OZW_F_FIRST | OZW_F_LAST))) {
        err = OZW_E_TYPE;
    }
    if (err) {
        z->bad++;
        z->asm_on = 0;
        return err;
    }
    blen = n - OZW_DATA_HDR - OZW_TAG;
    ctr  = ozw_get32(f + 2);
    ozw_tag(t, z->k_mac, OZW_DIR_HOST, f, f + OZW_DATA_HDR, blen);
    if (!ozw_same(t, f + OZW_DATA_HDR + blen, OZW_TAG)) {
        z->bad++;
        z->asm_on = 0;
        return OZW_E_TAG;
    }
    if (ctr <= z->rx_ctr) { // a good tag with an old counter: a replay (not counted as an attack, but never accepted)
        z->asm_on = 0;
        return OZW_E_REPLAY;
    }
    z->rx_ctr = ctr;
    if (f[1] & OZW_F_FIRST) {
        z->asm_len = 0;
        z->asm_on  = 1;
    } else if (!z->asm_on || ctr != z->asm_ctr + 1u) {
        z->asm_on = 0;
        return OZW_E_FRAG;
    }
    if ((uint32_t)z->asm_len + blen > msg_max) {
        z->asm_on = 0;
        return OZW_E_SIZE;
    }
    for (uint32_t i = 0; i < blen; i++) {
        msg[z->asm_len + i] = f[OZW_DATA_HDR + i];
    }
    ozw_crypt(z->k_enc, OZW_DIR_HOST, ctr, msg + z->asm_len, blen);
    z->asm_len = (uint16_t)(z->asm_len + blen);
    z->asm_ctr = ctr;
    if (f[1] & OZW_F_LAST) {
        z->asm_on = 0;
        *msg_len  = z->asm_len;
        return OZW_DONE;
    }
    return OZW_MORE;
}

// Which commands may arrive over the radio (m = the message, n = its length; sub = m[2], the byte after the leading 00, only read for 0x78, which needs 3 bytes).
// Not allowed: the keyboard's own frames (0x32 power, 0x35 status): the radio never speaks for the keyboard.
// Allowed: time (0x38), UI navigation (0x39), upload and queries (0x60 to 0x63, not the link speed 0x64), values, strings,
// toasts, timer, page set-up, spectrum, album art, brightness, cover (0x70 to 0x77, 0x79), the two PC pages and notification
// reading (0x7A to 0x7C), keyboard settings relayed to the keyboard (0x7D), the info query (0xFB), and from 0x78 only the mode query/set (0 to 7, 0xFF), draw times (0xFE) and the cover commands (0xF8 to 0xFA).
// Never: the clock and RAM self-tests (0x78 00 F7, F6, FB, FC, FD), the link speed, and anything unknown.
static int ozw_cmd_allowed(const uint8_t *m, uint32_t n) {
    uint8_t cmd = n ? m[0] : 0, sub = n > 2u ? m[2] : 0;
    if (!n) {
        return 0;
    }
    if (cmd == 0x78) {
        if (n < 3u) {
            return 0;
        }
        return sub <= 0x07 || sub == 0xFE || sub == 0xFF || sub == 0xFA || sub == 0xF9 || sub == 0xF8;
    }
    return cmd == 0x38 || cmd == 0x39 || (cmd >= 0x60 && cmd <= 0x63) || (cmd >= 0x70 && cmd <= 0x77) || cmd == 0x79 ||
           (cmd >= 0x7A && cmd <= 0x7D) || cmd == 0xFB;
}
