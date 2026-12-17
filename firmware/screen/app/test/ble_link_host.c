// PC test of the screen firmware copy of the authenticated link (firmware/screen/app/oz_auth.h, section 8.13): the handshake, the closed command path through
// the "real" callback of the screen firmware (here a stand-in), PING and VERSION. The infrastructure (host side of the handshake and the chunk layer) is taken from
// ble_beacon/test/oz_auth_host.c. Synthetic packets and a PUBLIC test key (bytes 0..31).
// Build: gcc -Wall -Wextra -Werror -o ble_link_host ble_link_host.c && ./ble_link_host
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#pragma GCC diagnostic ignored "-Wunused-function"
#define OZL_FIFO 512u
#include "../oz_auth.h"

static uint8_t key[32];
static int     fails, checks;
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        checks++;                                                                                                      \
        if (!(c)) {                                                                                                    \
            fails++;                                                                                                   \
            printf("FAIL line %d: %s\n", __LINE__, #c);                                                                \
        }                                                                                                              \
    } while (0)

static int sim_mode, accept_notify = 1;
static struct {
    uint8_t d[OZL_CH_MAX];
    int     n;
} nt[400];
static int nnt;

static int notify(void *ctx, const uint8_t *p, uint16_t n) {
    (void)ctx;
    if (!accept_notify) {
        return 0;
    }
    if (sim_mode) {
        printf("N ");
        for (int i = 0; i < n; i++) {
            printf("%02x", p[i]);
        }
        printf("\n");
    } else if (nnt < 400) {
        memcpy(nt[nnt].d, p, n);
        nt[nnt].n = n;
        nnt++;
    }
    return 1;
}

// ---- a small host implemented with the shared header's functions only (the Python twin is tested against the same bytes elsewhere)
static uint8_t  h_kmac[32], h_kenc[32], h_nd[8];
static uint32_t h_ctr, h_rx_ctr;
static uint8_t  h_nh[8] = {0xA1, 0xA2, 0xA3, 0xA4, 0xA5, 0xA6, 0xA7, 0xA8};

static uint32_t host_ch = OZL_CH; // chunk size the test host uses
static void feed_frame(struct ozl *a, const uint8_t *f, uint32_t n) { // frame -> chunks -> device
    uint8_t  c[OZL_CH_MAX];
    uint32_t pos = 0, seq = 0;
    while (pos < n) {
        uint32_t k = 0, room;
        if (pos == 0) {
            c[k++] = 0x80;
            c[k++] = (uint8_t)n;
            room   = host_ch - 2u;
        } else {
            c[k++] = (uint8_t)seq;
            room   = host_ch - 1u;
        }
        uint32_t take = n - pos < room ? n - pos : room;
        memcpy(c + k, f + pos, take);
        ozl_rx_chunk(a, c, (uint16_t)(k + take));
        pos += take;
        seq++;
    }
}

// collects the device's notifications since index `from` into one frame; returns its length (0 = none)
static uint32_t collect(int from, uint8_t *out) {
    uint32_t len = 0, got = 0;
    for (int i = from; i < nnt; i++) {
        if (nt[i].d[0] & 0x80u) {
            len = nt[i].d[1];
            memcpy(out, nt[i].d + 2, (size_t)nt[i].n - 2u);
            got = (uint32_t)nt[i].n - 2u;
        } else {
            memcpy(out + got, nt[i].d + 1, (size_t)nt[i].n - 1u);
            got += (uint32_t)nt[i].n - 1u;
        }
    }
    return got == len ? len : 0;
}

static void poll_all(struct ozl *a, uint32_t now) {
    for (int i = 0; i < 40; i++) {
        ozl_poll(a, now);
    }
}

static uint32_t start_session(struct ozl *a, uint32_t now, uint32_t ent) { // connect, HELLO, OPEN: returns notifications index of the OPENED
    nnt = 0;
    CHECK(ozl_connect(a, now) == 1);
    ozl_hello(a, now, ent);
    poll_all(a, now);
    uint8_t f[OZW_MAX_FRAME];
    uint32_t n = collect(0, f);
    CHECK(n == 10 && f[0] == OZW_T_HELLO && f[1] == OZW_VERSION);
    memcpy(h_nd, f + 2, 8);
    uint8_t t[32], open[17];
    open[0] = OZW_T_OPEN;
    memcpy(open + 1, h_nh, 8);
    ozw_label_mac(t, key, "OZW1 open", 9, h_nd, h_nh);
    memcpy(open + 9, t, 8);
    ozw_label_mac(h_kmac, key, "OZW1 mac", 8, h_nd, h_nh);
    ozw_label_mac(h_kenc, key, "OZW1 enc", 8, h_nd, h_nh);
    h_ctr = h_rx_ctr = 0;
    int from = nnt;
    feed_frame(a, open, 17);
    poll_all(a, now);
    n = collect(from, f);
    ozw_label_mac(t, key, "OZW1 opened", 11, h_nd, h_nh);
    CHECK(n == 9 && f[0] == OZW_T_OPENED && memcmp(f + 1, t, 8) == 0);
    return (uint32_t)nnt;
}

static ozw_t hz; // only for ozw_seal (needs k_enc, k_mac)
static uint32_t host_seal(const uint8_t *body, uint32_t n, uint8_t flags, uint8_t *out) {
    memcpy(hz.k_mac, h_kmac, 32);
    memcpy(hz.k_enc, h_kenc, 32);
    return ozw_seal(&hz, OZW_DIR_HOST, &h_ctr, flags, body, n, out);
}

// send a message, return the device's result message in res (length returned, 0 = no reply)
static uint32_t send_msg(struct ozl *a, const uint8_t *m, uint32_t n, uint32_t now, uint8_t *res) {
    uint8_t f[OZW_MAX_FRAME];
    int     from = nnt;
    for (uint32_t off = 0; off < n; off += OZW_MAX_BODY) {
        uint32_t part  = n - off < OZW_MAX_BODY ? n - off : OZW_MAX_BODY;
        uint8_t  flags = (off == 0 ? OZW_F_FIRST : 0) | (off + OZW_MAX_BODY >= n ? OZW_F_LAST : 0);
        uint32_t fl    = host_seal(m + off, part, flags, f);
        feed_frame(a, f, fl);
        poll_all(a, now);
    }
    uint32_t fl = collect(from, f);
    if (!fl) {
        return 0;
    }
    uint8_t  t[32];
    uint32_t bl = fl - OZW_DATA_HDR - OZW_TAG;
    ozw_tag(t, h_kmac, OZW_DIR_DEVICE, f, f + OZW_DATA_HDR, bl);
    CHECK(memcmp(t, f + OZW_DATA_HDR + bl, 8) == 0);
    CHECK(ozw_get32(f + 2) == ++h_rx_ctr);
    ozw_crypt(h_kenc, OZW_DIR_DEVICE, ozw_get32(f + 2), f + OZW_DATA_HDR, bl);
    memcpy(res, f + OZW_DATA_HDR, bl);
    return bl;
}


// stand-in for ble_real_cmd of ble_radio.h: the same shape (closed list; arguments checked; data back)
static int real_calls;
static int real_cmd(struct ozl *a, const uint8_t *m, uint32_t n, uint8_t *out, uint32_t *outn) {
    (void)a;
    real_calls++;
    if (m[0] == 0x38) {
        return n >= 11 ? OZL_S_OK : OZL_S_ARGS;
    }
    if (m[0] == 0xE2) {
        out[0] = 0x12;
        out[1] = 0x34;
        *outn  = 2;
        return OZL_S_OK;
    }
    return OZL_S_REFUSED;
}

static void self_test(void) {
    static struct ozl a;
    uint8_t           res[64], m[300];
    uint32_t          now = 1000;
    ozl_init(&a, key, notify, 0);
    a.real = real_cmd;
    // 1. nothing before the session is open reaches the handler
    nnt = 0;
    CHECK(ozl_connect(&a, now) == 1);
    ozl_hello(&a, now, 0x1234);
    poll_all(&a, now);
    uint8_t  f[OZW_MAX_FRAME];
    uint32_t n = collect(0, f);
    CHECK(n == 10);
    memcpy(h_nd, f + 2, 8);
    ozw_label_mac(h_kmac, key, "OZW1 mac", 8, h_nd, h_nh);
    ozw_label_mac(h_kenc, key, "OZW1 enc", 8, h_nd, h_nh);
    h_ctr           = 0;
    uint8_t body[3] = {0x38, 1, 2};
    uint32_t fl     = host_seal(body, 3, OZW_F_FIRST | OZW_F_LAST, f);
    feed_frame(&a, f, fl);
    poll_all(&a, now);
    CHECK(a.handler_calls == 0 && real_calls == 0 && a.pre_auth == 1);
    ozl_disconnected(&a);
    // 2. a good session: PING, VERSION, the callback for time (bad and good), the test command with data, a refused command
    start_session(&a, now, 0x9999);
    CHECK(a.auth_ok == 1);
    m[0] = OZL_C_PING;
    for (int i = 0; i < 100; i++) {
        m[1 + i] = (uint8_t)i;
    }
    uint32_t rl = send_msg(&a, m, 101, now, res);
    CHECK(rl == 6 && res[0] == OZL_RES && res[1] == OZL_C_PING && res[2] == 0 && res[3] == 0 && res[4] == 100 && real_calls == 0);
    m[0] = OZL_C_VERSION;
    rl   = send_msg(&a, m, 1, now, res);
    CHECK(rl == 14 && res[2] == 0 && res[3] == OZW_VERSION && res[4] == 'A' && res[8] == '1' && res[11] == 20 && res[12] == (OZL_FIFO >> 8));
    m[0] = 0x38;
    m[1] = 0;
    rl   = send_msg(&a, m, 3, now, res); // too short
    CHECK(rl == 3 && res[1] == 0x38 && res[2] == OZL_S_ARGS && real_calls == 1);
    for (int i = 0; i < 10; i++) {
        m[1 + i] = (uint8_t)i;
    }
    rl = send_msg(&a, m, 11, now, res);
    CHECK(rl == 3 && res[2] == OZL_S_OK && real_calls == 2);
    m[0] = 0xE2;
    rl   = send_msg(&a, m, 1, now, res);
    CHECK(rl == 5 && res[2] == OZL_S_OK && res[3] == 0x12 && res[4] == 0x34);
    m[0] = 0x60; // upload: not in the callback's list
    rl   = send_msg(&a, m, 4, now, res);
    CHECK(rl == 3 && res[2] == OZL_S_REFUSED && a.refused == 1);
    m[0] = 0x32; // power: never from the radio
    rl   = send_msg(&a, m, 2, now, res);
    CHECK(rl == 3 && res[2] == OZL_S_REFUSED && a.refused == 2);
    // 3. without a callback everything but PING and VERSION is refused
    ozl_disconnected(&a);
    a.real = 0;
    start_session(&a, now, 0xAAAA);
    m[0] = 0x38;
    for (int i = 0; i < 10; i++) {
        m[1 + i] = (uint8_t)i;
    }
    rl = send_msg(&a, m, 11, now, res);
    CHECK(rl == 3 && res[2] == OZL_S_REFUSED);
}

int main(void) {
    for (int i = 0; i < 32; i++) {
        key[i] = (uint8_t)i;
    }
    self_test();
    printf("%d checks, %d failed\n", checks, fails);
    return fails ? 1 : 0;
}
