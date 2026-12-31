// PC test of oz_auth.h (chunk layer, handshake, lockout, allowlist, commands) with synthetic packets and a PUBLIC test key (bytes 0..31).
// Build: gcc -Wall -Wextra -Werror -o oz_auth_host oz_auth_host.c && ./oz_auth_host        (self checks)
//        ./oz_auth_host --sim                                                              (line protocol on stdin/stdout for pc-app/tests/test_ble_link.py)
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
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
    uint8_t d[OZA_CH_MAX];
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

static uint32_t host_ch = OZA_CH; // chunk size the test host uses
static void feed_frame(struct oza *a, const uint8_t *f, uint32_t n) { // frame -> chunks -> device
    uint8_t  c[OZA_CH_MAX];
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
        oza_rx_chunk(a, c, (uint16_t)(k + take));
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

static void poll_all(struct oza *a, uint32_t now) {
    for (int i = 0; i < 40; i++) {
        oza_poll(a, now);
    }
}

static uint32_t start_session(struct oza *a, uint32_t now, uint32_t ent) { // connect, HELLO, OPEN: returns notifications index of the OPENED
    nnt = 0;
    CHECK(oza_connect(a, now) == 1);
    oza_hello(a, now, ent);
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
static uint32_t send_msg(struct oza *a, const uint8_t *m, uint32_t n, uint32_t now, uint8_t *res) {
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

static void self_test(void) {
    static struct oza a;
    uint8_t           res[64], m[300];
    uint32_t          now = 1000;
    oza_init(&a, key, notify, 0);

    // 1. nothing before the session is open reaches the handler: data frames, junk, a wrong OPEN
    nnt = 0;
    CHECK(oza_connect(&a, now) == 1);
    oza_hello(&a, now, 0x1234);
    poll_all(&a, now);
    uint8_t f[OZW_MAX_FRAME];
    uint32_t n = collect(0, f);
    CHECK(n == 10);
    memcpy(h_nd, f + 2, 8);
    ozw_label_mac(h_kmac, key, "OZW1 mac", 8, h_nd, h_nh);
    ozw_label_mac(h_kenc, key, "OZW1 enc", 8, h_nd, h_nh);
    h_ctr = 0;
    uint8_t body[3] = {OZA_C_PING, 1, 2};
    uint32_t fl     = host_seal(body, 3, OZW_F_FIRST | OZW_F_LAST, f);
    feed_frame(&a, f, fl);
    poll_all(&a, now);
    CHECK(a.handler_calls == 0 && a.pre_auth == 1 && !a.want_disc);
    uint8_t bad_open[17] = {OZW_T_OPEN};
    memcpy(bad_open + 1, h_nh, 8); // tag all zero
    feed_frame(&a, bad_open, 17);
    poll_all(&a, now);
    CHECK(a.auth_fail == 1 && a.handler_calls == 0 && !a.want_disc);
    feed_frame(&a, bad_open, 17);
    poll_all(&a, now);
    CHECK(a.auth_fail == 2 && a.want_disc && a.consec == 1);
    oza_disconnected(&a);

    // 2. a good session; PING, VERSION, TIME, TOAST; the refused commands
    start_session(&a, now, 0x9999);
    CHECK(a.auth_ok == 1);
    m[0] = OZA_C_PING;
    for (int i = 0; i < 200; i++) {
        m[1 + i] = (uint8_t)i;
    }
    uint32_t rl = send_msg(&a, m, 201, now, res);
    uint32_t sum = 0;
    for (int i = 0; i < 200; i++) {
        sum += (uint8_t)i;
    }
    CHECK(rl == 6 && res[0] == OZA_RES && res[1] == OZA_C_PING && res[2] == 0 && res[3] == 0 && res[4] == 200 && res[5] == (sum & 0xFF));
    m[0] = OZA_C_VERSION;
    rl   = send_msg(&a, m, 1, now, res);
    CHECK(rl == 14 && res[2] == 0 && res[3] == 1 && memcmp(res + 4, "AUTH1", 5) == 0 && res[9] == 1 && res[10] == 0 && res[11] == 20 && res[12] == (OZA_FIFO >> 8) && res[13] == (OZA_FIFO & 0xFF));
    uint8_t tm[11] = {OZA_C_TIME, 0x00, 0x01, 0x07, 0xEA, 12, 17, 21, 5, 33, 4};
    rl             = send_msg(&a, tm, 11, now, res);
    CHECK(rl == 3 && res[2] == 0 && a.time_set && a.t_year == 2026 && a.t_mo == 12 && a.t_d == 17 && a.t_h == 21 && a.t_mi == 5 && a.t_s == 33 && a.t_w == 4);
    tm[7] = 99; // hour out of range
    rl    = send_msg(&a, tm, 11, now, res);
    CHECK(rl == 3 && res[2] == OZA_S_ARGS && a.t_h == 21);
    uint8_t ts[] = {OZA_C_TOAST, 0x00, 0x05, 'H', 'e', 'l', 'l', 'o', 0x01, ' ', 'w', 'o', 'r', 'l', 'd', ' ', 'a', 'n', 'd', ' ', 'm', 'o', 'r', 'e'};
    rl           = send_msg(&a, ts, sizeof ts, now, res);
    CHECK(rl == 3 && res[2] == 0 && a.toast_secs == 5 && strlen(a.toast) == OZA_TOAST_MAX && a.toast[5] == '?' && memcmp(a.toast, "Hello", 5) == 0);
    uint32_t calls = a.handler_calls;
    const uint8_t refused[][4] = {{0x32, 0, 0, 0}, {0x35, 0, 0, 0}, {0x64, 0, 0, 0}, {0x78, 0, 0xF7, 0}, {0x60, 0, 0, 0}, {0x61, 0, 0, 0}, {0xFF, 0, 0, 0}, {0x00, 0, 0, 0}};
    for (unsigned i = 0; i < sizeof refused / sizeof refused[0]; i++) {
        rl = send_msg(&a, refused[i], 4, now, res);
        CHECK(rl == 3 && res[0] == OZA_RES && res[1] == refused[i][0] && res[2] == OZA_S_REFUSED);
    }
    CHECK(a.refused == sizeof refused / sizeof refused[0] && a.handler_calls == calls + a.refused);
    CHECK(a.time_set && a.t_h == 21); // refused commands changed nothing

    // 3. replay: the last good frame again is dropped, once
    {
        uint8_t  g[OZW_MAX_FRAME];
        uint8_t  mm[2]  = {OZA_C_PING, 7};
        uint32_t before = h_ctr;
        uint32_t gl     = host_seal(mm, 2, OZW_F_FIRST | OZW_F_LAST, g);
        feed_frame(&a, g, gl);
        poll_all(&a, now);
        h_rx_ctr++; // the device answered the first frame (not collected here)
        uint32_t hc = a.handler_calls;
        feed_frame(&a, g, gl); // the same bytes again
        poll_all(&a, now);
        CHECK(a.replays == 1 && a.handler_calls == hc && h_ctr == before + 1u);
        // a frame with a flipped bit: bad tag
        g[7] ^= 1;
        feed_frame(&a, g, gl);
        poll_all(&a, now);
        CHECK(a.frames_bad == 1 && a.handler_calls == hc);
    }

    // 4. a long message in two frames (250 bytes: PING)
    m[0] = OZA_C_PING;
    for (int i = 0; i < 249; i++) {
        m[1 + i] = (uint8_t)(i * 3);
    }
    rl = send_msg(&a, m, 250, now, res);
    CHECK(rl == 6 && res[3] == 0 && res[4] == 249);
    // a message above the image's limit is refused as a size error (counted bad), not stored
    {
        static uint8_t big[300];
        big[0]      = OZA_C_PING;
        uint32_t hc = a.handler_calls;
        rl          = send_msg(&a, big, 300, now, res);
        CHECK(rl == 0 && a.handler_calls == hc);
    }
    oza_disconnected(&a);

    // 5. chunk layer: every frame length from 1 to 244 crosses unchanged, sequence errors drop the frame
    {
        static struct oza b;
        oza_init(&b, key, notify, 0);
        oza_connect(&b, now);
        for (uint32_t L = 1; L <= OZW_MAX_FRAME; L++) {
            uint8_t fr[OZW_MAX_FRAME];
            for (uint32_t i = 0; i < L; i++) {
                fr[i] = (uint8_t)(i * 7 + L);
            }
            feed_frame(&b, fr, L);
            int done = 0;
            while (b.f_w != b.f_r) {
                uint8_t  c[OZA_CH_MAX];
                uint32_t cn = b.fifo[b.f_r++ % OZA_FIFO];
                for (uint32_t i = 0; i < cn; i++) {
                    c[i] = b.fifo[b.f_r++ % OZA_FIFO];
                }
                if (oza_chunk(&b, c, cn) == 1) {
                    done = 1;
                }
            }
            CHECK(done && b.fr_len == L && memcmp(b.fr, fr, L) == 0);
        }
        uint8_t c1[20] = {0x80, 40}, c3[20] = {3};
        CHECK(oza_chunk(&b, c1, 20) == 0);
        CHECK(oza_chunk(&b, c3, 20) == -1 && !b.fr_on); // sequence jump
        CHECK(oza_chunk(&b, c1, 20) == 0);
        uint8_t c1b[20] = {0x80, 10};
        CHECK(oza_chunk(&b, c1b, 20) == -1); // more data than announced
        uint8_t c0[3] = {0x80, 0, 0};
        CHECK(oza_chunk(&b, c0, 3) == -1);   // length 0
        uint8_t cl[3] = {0x80, 245, 0};
        CHECK(oza_chunk(&b, cl, 3) == -1);   // length above 244
        uint8_t cf[3] = {0x81, 5, 0};
        CHECK(oza_chunk(&b, cf, 3) == -1);   // first flag with a sequence number
        uint8_t cn[3] = {0x01, 5, 0};
        CHECK(oza_chunk(&b, cn, 3) == -1);   // continuation without a frame
    }

    // 6. lockout: three connections that each fail three times; then a connection is refused at once; later it works
    {
        static struct oza b;
        oza_init(&b, key, notify, 0);
        now = 100000;
        for (int round = 0; round < 3; round++) {
            nnt = 0;
            CHECK(oza_connect(&b, now) == 1);
            oza_hello(&b, now, (uint32_t)round);
            poll_all(&b, now);
            for (int i = 0; i < 3; i++) {
                feed_frame(&b, bad_open, 17);
                poll_all(&b, now);
            }
            CHECK(b.want_disc);
            oza_disconnected(&b);
        }
        CHECK(b.locks == 1 && oza_lock_left(&b, now) == 10);
        CHECK(oza_connect(&b, now + 1000) == 0 && b.want_disc && b.locked);
        oza_hello(&b, now + 1000, 5);
        CHECK(!b.hello_sent); // no HELLO to a locked-out peer
        oza_disconnected(&b);
        CHECK(oza_connect(&b, now + 10001) == 1 && !b.locked); // after the lockout: allowed again
        // a good session resets the level
        oza_disconnected(&b);
        start_session(&b, now + 20000, 77);
        CHECK(b.auth_ok == 1 && b.lock_lvl == 0 && b.consec == 0);
        // the second lockout is twice as long
        oza_disconnected(&b);
        b.lock_lvl = 1;
        for (int round = 0; round < 3; round++) {
            nnt = 0;
            oza_connect(&b, now + 30000);
            oza_hello(&b, now + 30000, 100u + (uint32_t)round);
            poll_all(&b, now + 30000);
            for (int i = 0; i < 3; i++) {
                feed_frame(&b, bad_open, 17);
                poll_all(&b, now + 30000);
            }
            oza_disconnected(&b);
        }
        CHECK(oza_lock_left(&b, now + 30000) == 20);
        oza_disconnected(&b);
        oza_poll(&b, now + 60000); // over and forgotten: half a turn of the clock later nobody is locked out again
        CHECK(oza_connect(&b, now + 0x80000000u + 60000u) == 1 && !b.locked);
        oza_disconnected(&b);
    }

    // 7. idle: no HELLO request in 30 s, or no OPEN within 5 s of the HELLO, ends the connection (no lockout)
    {
        static struct oza b;
        oza_init(&b, key, notify, 0);
        oza_connect(&b, 0);
        oza_poll(&b, 29000);
        CHECK(!b.want_disc);
        oza_poll(&b, 31000);
        CHECK(b.want_disc && b.idle_kills == 1 && b.consec == 0);
        oza_disconnected(&b);
        oza_connect(&b, 50000);
        oza_hello(&b, 50000, 3);
        oza_poll(&b, 54000);
        CHECK(!b.want_disc);
        oza_poll(&b, 55100);
        CHECK(b.want_disc);
    }

    // 8. a full transmit queue is retried, not lost
    {
        static struct oza b;
        oza_init(&b, key, notify, 0);
        accept_notify = 0;
        nnt           = 0;
        oza_connect(&b, now);
        oza_hello(&b, now, 1);
        oza_poll(&b, now);
        CHECK(b.tf_on && nnt == 0);
        accept_notify = 1;
        oza_poll(&b, now);
        CHECK(!b.tf_on && nnt == 1);
    }

    // 9. nonce: a new one for every connection and every entropy
    {
        static struct oza b;
        uint8_t           n1[8], n2[8], n3[8];
        oza_init(&b, key, notify, 0);
        nnt = 0;
        oza_connect(&b, 0);
        oza_hello(&b, 0, 1);
        poll_all(&b, 0);
        memcpy(n1, nt[0].d + 4, 8);
        oza_disconnected(&b);
        nnt = 0;
        oza_connect(&b, 0);
        oza_hello(&b, 0, 1); // same entropy: the connection counter and the last nonce still change it
        poll_all(&b, 0);
        memcpy(n2, nt[0].d + 4, 8);
        oza_disconnected(&b);
        nnt = 0;
        oza_connect(&b, 0);
        oza_hello(&b, 0, 2);
        poll_all(&b, 0);
        memcpy(n3, nt[0].d + 4, 8);
        CHECK(memcmp(n1, n2, 8) && memcmp(n2, n3, 8) && memcmp(n1, n3, 8));
    }
    // 10. big chunks (ATT MTU 247): frames of every length in one or two chunks; replies use the same chunk size
    {
        static struct oza b;
        oza_init(&b, key, notify, 0);
        b.ch    = 244;
        host_ch = 244;
        now     = 500000;
        start_session(&b, now, 4242);
        CHECK(nt[0].n >= 10 && nt[0].d[0] == 0x80); // the HELLO went out as one chunk
        uint8_t big[250];
        big[0] = OZA_C_PING;
        for (int i = 1; i < 250; i++) {
            big[i] = (uint8_t)i;
        }
        rl = send_msg(&b, big, 227, now, res); // 226 bytes of body: one frame of 240, one chunk of 242 bytes
        CHECK(rl == 6 && res[4] == 226);
        int before = nnt;
        rl         = send_msg(&b, big, 250, now, res);
        CHECK(rl == 6 && res[4] == 249);
        CHECK(nnt - before == 1); // the reply is one chunk
        // FIFO: more than it can hold is counted, nothing is corrupted
        uint8_t junk[244] = {0x80, 240};
        uint32_t drops = b.ring_drop;
        for (int i = 0; i < 12; i++) {
            oza_rx_chunk(&b, junk, 244); // no poll in between
        }
        CHECK(b.ring_drop > drops && b.f_peak <= OZA_FIFO);
        host_ch = OZA_CH;
    }

    // 11. link-speed commands: recorded, executed by the main loop of the image; stats come back
    {
        static struct oza b;
        oza_init(&b, key, notify, 0);
        b.cyc_per_us = 48;
        start_session(&b, now, 77);
        uint8_t cp[9] = {OZA_C_CONNPARAMS, 0, 6, 0, 12, 0, 0, 1, 144};
        rl            = send_msg(&b, cp, 9, now, res);
        CHECK(rl == 3 && res[2] == 0 && b.ctl_op == OZA_C_CONNPARAMS && b.ctl_arg[0] == 6 && b.ctl_arg[1] == 12 && b.ctl_arg[2] == 0 && b.ctl_arg[3] == 400);
        uint8_t dl[5] = {OZA_C_DATALEN, 0, 251, 8, 72};
        rl            = send_msg(&b, dl, 5, now, res);
        CHECK(rl == 3 && res[2] == 3); // busy: the first request is still pending
        b.ctl_op = 0;
        rl       = send_msg(&b, dl, 5, now, res);
        CHECK(rl == 3 && res[2] == 0 && b.ctl_op == OZA_C_DATALEN && b.ctl_arg[0] == 251 && b.ctl_arg[1] == 2120);
        b.ctl_op = 0;
        uint8_t bad[3] = {OZA_C_PHY, 2, 2};
        rl             = send_msg(&b, bad, 3, now, res);
        CHECK(rl == 3 && res[2] == OZA_S_ARGS && b.ctl_op == 0);
        b.info[0] = 24;
        b.info[3] = 247;
        uint8_t st[1] = {OZA_C_STATS};
        rl            = send_msg(&b, st, 1, now, res);
        CHECK(rl == 3 + 30 && res[2] == 0 && res[3] == 0 && res[4] == 24 && res[3 + 6] == 0 && res[3 + 7] == 247);
    }
    printf("%d checks, %d failed\n", checks, fails);
}

// ---- line protocol for the Python test: one command per line, answers as lines
static void sim(void) {
    static struct oza a;
    char              line[1024];
    oza_init(&a, key, notify, 0);
    setvbuf(stdout, 0, _IOLBF, 0);
    while (fgets(line, sizeof line, stdin)) {
        char     cmd[16];
        unsigned x = 0, y = 0;
        char     hex[600] = "";
        if (sscanf(line, "%15s %u %u", cmd, &x, &y) < 1) {
            continue;
        }
        if (!strcmp(cmd, "CONNECT")) {
            printf("R %d\n", oza_connect(&a, x));
        } else if (!strcmp(cmd, "NTFON")) {
            oza_hello(&a, x, y);
        } else if (!strcmp(cmd, "DISCONNECTED")) {
            oza_disconnected(&a);
        } else if (!strcmp(cmd, "RX")) {
            uint8_t b[OZA_CH_MAX + 4];
            sscanf(line, "%*s %599s", hex);
            size_t n = strlen(hex) / 2;
            for (size_t i = 0; i < n && i < sizeof b; i++) {
                unsigned v;
                sscanf(hex + 2 * i, "%2x", &v);
                b[i] = (uint8_t)v;
            }
            oza_rx_chunk(&a, b, (uint16_t)n);
        } else if (!strcmp(cmd, "POLL")) {
            for (int i = 0; i < 40; i++) {
                oza_poll(&a, x);
            }
            if (a.want_disc) {
                printf("DISC\n");
                a.want_disc = 0;
            }
        } else if (!strcmp(cmd, "CH")) {
            a.ch = (uint16_t)x;
        } else if (!strcmp(cmd, "CTLDONE")) {
            a.ctl_op = 0;
        } else if (!strcmp(cmd, "STAT")) {
            printf("S open=%d msgs=%u handler=%u auth_ok=%u auth_fail=%u pre=%u replays=%u bad=%u locks=%u time=%d year=%u ctl=%02x arg=%u,%u,%u,%u toast=%s\n", a.z.open,
                   (unsigned)a.msgs, (unsigned)a.handler_calls, (unsigned)a.auth_ok, (unsigned)a.auth_fail, (unsigned)a.pre_auth,
                   (unsigned)a.replays, (unsigned)a.frames_bad, (unsigned)a.locks, a.time_set, a.t_year, a.ctl_op, a.ctl_arg[0], a.ctl_arg[1], a.ctl_arg[2], a.ctl_arg[3], a.toast);
        }
        printf("OK\n");
        fflush(stdout);
    }
}

int main(int argc, char **argv) {
    for (int i = 0; i < 32; i++) {
        key[i] = (uint8_t)i;
    }
    if (argc > 1 && !strcmp(argv[1], "--sim")) {
        sim_mode = 1;
        sim();
        return 0;
    }
    self_test();
    return fails != 0;
}
