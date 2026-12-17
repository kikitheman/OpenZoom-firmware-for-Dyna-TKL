// SPDX-License-Identifier: GPL-3.0-or-later
// Host test for wireless_auth.h (the planned wireless link): the RFC 4231 HMAC-SHA-256 test vectors, then a small
// line interpreter so pc-app/tests/test_wireless_proto.py can feed the C code the same frames the Python code makes and
// compare the answers byte for byte. Build: gcc -O1 -Wall -Wextra -Werror -o ozw_host ozw_host.c
// Commands on stdin (hex without spaces, "-" = empty), one answer line each:
//   hmac KEY DATA        -> digest
//   hello ND             -> HELLO frame
//   open KEY FRAME       -> rc OPENED-frame
//   rx FRAME             -> rc message (rc 2 = done, 1 = more, negative = refused)
//   seal DIR CTR FLAGS BODY -> frame (CTR = last counter used; the answer starts with the new one)
//   allowed MESSAGE      -> 0 or 1
//   bad                  -> failed frames in this connection
//   size                 -> sizeof(ozw_t)
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../wireless_auth.h"

static int hex2bin(const char *s, uint8_t *out, int max) {
    if (!strcmp(s, "-")) {
        return 0;
    }
    int n = (int)strlen(s) / 2;
    if (n > max) {
        return -1;
    }
    for (int i = 0; i < n; i++) {
        unsigned v;
        sscanf(s + 2 * i, "%2x", &v);
        out[i] = (uint8_t)v;
    }
    return n;
}

static void bin2hex(const uint8_t *p, int n) {
    if (!n) {
        printf("-");
    }
    for (int i = 0; i < n; i++) {
        printf("%02x", p[i]);
    }
}

static void hmac_once(uint8_t out[32], const uint8_t *key, uint32_t klen, const uint8_t *msg, uint32_t n) {
    ozw_hmac_t m;
    ozw_hmac_begin(&m, key, klen);
    ozw_hmac_add(&m, msg, n);
    ozw_hmac_end(&m, out);
}

static int rfc4231(void) {
    struct {
        int         klen;
        uint8_t     kfill, kseq;
        const char *data;
        int         dlen;
        uint8_t     dfill;
        const char *want;
    } t[] = {
        {20, 0x0b, 0, "Hi There", 8, 0, "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7"},
        {4, 0, 0, "what do ya want for nothing?", 28, 0, "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"},
        {20, 0xaa, 0, NULL, 50, 0xdd, "773ea91e36800e46854db8ebd09181a72959098b3ef8c122d9635514ced565fe"},
        {25, 0, 1, NULL, 50, 0xcd, "82558a389a443c0ea4cc819899f2083a85f0faa3e578f8077a2e3ff46729665b"},
        {131, 0xaa, 0, "Test Using Larger Than Block-Size Key - Hash Key First", 54, 0,
         "60e431591ee0b67f0d8a26aacbf5b77f8e0bc6213728c5140546040f0ee37f54"},
        {131, 0xaa, 0,
         "This is a test using a larger than block-size key and a larger than block-size data. The key needs to be "
         "hashed before being used by the HMAC algorithm.",
         152, 0, "9b09ffa71b942fcb27635fbcd5b0e944bfdc63644f0713938a7f51535c3a35e2"},
    };
    int bad = 0;
    for (unsigned i = 0; i < sizeof t / sizeof t[0]; i++) {
        uint8_t key[131], msg[160], d[32];
        char    hex[65];
        for (int k = 0; k < t[i].klen; k++) {
            key[k] = t[i].kseq ? (uint8_t)(k + 1) : (i == 1 ? (uint8_t) "Jefe"[k] : t[i].kfill);
        }
        if (t[i].data) {
            memcpy(msg, t[i].data, (size_t)t[i].dlen);
        } else {
            memset(msg, t[i].dfill, (size_t)t[i].dlen);
        }
        hmac_once(d, key, (uint32_t)t[i].klen, msg, (uint32_t)t[i].dlen);
        for (int k = 0; k < 32; k++) {
            sprintf(hex + 2 * k, "%02x", d[k]);
        }
        if (strcmp(hex, t[i].want)) {
            printf("RFC 4231 case %u FAILED: %s\n", i, hex);
            bad = 1;
        }
    }
    return bad;
}

int main(void) {
    static ozw_t z;
    char         op[16], a[1200], b[1200], c[1200], d[1200];
    uint8_t      x[600], y[600], msg[600];
    if (rfc4231()) {
        return 1;
    }
    printf("RFC4231 OK\n");
    fflush(stdout);
    while (scanf("%15s", op) == 1) {
        if (!strcmp(op, "hmac") && scanf("%1199s %1199s", a, b) == 2) {
            uint8_t o[32];
            int     kl = hex2bin(a, x, 600), dl = hex2bin(b, y, 600);
            hmac_once(o, x, (uint32_t)kl, y, (uint32_t)dl);
            bin2hex(o, 32);
        } else if (!strcmp(op, "hello") && scanf("%1199s", a) == 1) {
            uint8_t o[10];
            hex2bin(a, x, 8);
            ozw_hello(&z, x, o);
            bin2hex(o, 10);
        } else if (!strcmp(op, "open") && scanf("%1199s %1199s", a, b) == 2) {
            uint8_t o[9] = {0};
            int     kl = hex2bin(a, x, 32), fl = hex2bin(b, y, 600);
            int     rc = kl == 32 ? ozw_open(&z, x, y, (uint32_t)fl, o) : -99;
            printf("%d ", rc);
            bin2hex(o, rc == 0 ? 9 : 0);
        } else if (!strcmp(op, "rx") && scanf("%1199s", a) == 1) {
            uint32_t ml = 0;
            int      fl = hex2bin(a, y, 600);
            int      rc = ozw_rx(&z, y, (uint32_t)fl, msg, 512, &ml);
            printf("%d ", rc);
            bin2hex(msg, rc == OZW_DONE ? (int)ml : 0);
        } else if (!strcmp(op, "seal") && scanf("%1199s %1199s %1199s %1199s", a, b, c, d) == 4) {
            uint32_t ctr = (uint32_t)strtoul(b, NULL, 10);
            int      bl  = hex2bin(d, y, 600);
            uint32_t n   = ozw_seal(&z, (uint8_t)strtoul(a, NULL, 16), &ctr, (uint8_t)strtoul(c, NULL, 16), y, (uint32_t)bl, x);
            printf("%u ", ctr);
            bin2hex(x, (int)n);
        } else if (!strcmp(op, "allowed") && scanf("%1199s", a) == 1) {
            int n = hex2bin(a, x, 600);
            printf("%d", ozw_cmd_allowed(x, (uint32_t)n));
        } else if (!strcmp(op, "bad")) {
            printf("%d", z.bad);
        } else if (!strcmp(op, "size")) {
            printf("%u", (unsigned)sizeof(ozw_t));
        } else {
            printf("unknown command %s", op);
        }
        printf("\n");
        fflush(stdout);
    }
    return 0;
}
