// PC test of oz_gatt.h (L2CAP fixed channels + ATT server + GATT database) with synthetic packets written from the Bluetooth Core
// Specification. Build: gcc -Wall -Wextra -Werror -o oz_gatt_host oz_gatt_host.c && ./oz_gatt_host
#include <stdio.h>
#include <string.h>
#include "../oz_gatt.h"

static struct {
    uint16_t cid;
    uint8_t  d[300];
    uint16_t n;
} out[16];
static int nout;
static int fails, checks;

static void tx(void *ctx, uint16_t cid, const uint8_t *p, uint16_t n) {
    (void)ctx;
    if (nout < 16) {
        out[nout].cid = cid;
        out[nout].n   = n;
        memcpy(out[nout].d, p, n);
        nout++;
    }
}
#define CHECK(c)                                                                                                       \
    do {                                                                                                               \
        checks++;                                                                                                      \
        if (!(c)) {                                                                                                    \
            fails++;                                                                                                   \
            printf("FAIL line %d: %s\n", __LINE__, #c);                                                                \
        }                                                                                                              \
    } while (0)

// send an ATT PDU as one complete ACL start fragment
static void att(struct oz_gatt *g, const uint8_t *p, uint16_t n) {
    uint8_t f[64];
    f[0] = (uint8_t)n;
    f[1] = (uint8_t)(n >> 8);
    f[2] = 4;
    f[3] = 0;
    memcpy(f + 4, p, n);
    nout = 0;
    oz_acl_rx(g, 2, f, (uint16_t)(n + 4));
}
static int is(int i, const uint8_t *e, uint16_t n) { return i < nout && out[i].n == n && memcmp(out[i].d, e, n) == 0; }
#define ATT(g, ...)                                                                                                    \
    do {                                                                                                               \
        static const uint8_t _p[] = {__VA_ARGS__};                                                                     \
        att(g, _p, sizeof(_p));                                                                                        \
    } while (0)
#define EXPECT(i, ...)                                                                                                 \
    do {                                                                                                               \
        static const uint8_t _e[] = {__VA_ARGS__};                                                                     \
        int ok_ = is(i, _e, sizeof(_e));                                                                               \
        CHECK(ok_);                                                                                                    \
        if (!ok_ && i < nout) {                                                                                        \
            printf("  got:");                                                                                          \
            for (int k = 0; k < out[i].n; k++) printf(" %02X", out[i].d[k]);                                           \
            printf("\n");                                                                                              \
        }                                                                                                              \
    } while (0)

int main(void) {
    struct oz_gatt g;
    oz_gatt_init(&g, tx, 0);

    // MTU exchange: client asks 247, we answer 23
    ATT(&g, 0x02, 0xF7, 0x00);
    EXPECT(0, 0x03, OZ_MTU & 0xFF, OZ_MTU >> 8);
#if OZ_MTU > 23
    g.mtu = 23u; // the following checks are written for the default MTU
#endif
    CHECK(g.mtu == 23);

    // Read By Group Type 0x2800 from 1: three services; first has 2-byte values, entries of equal length only: GAP and GATT, then the 128-bit one separately
    ATT(&g, 0x10, 0x01, 0x00, 0xFF, 0xFF, 0x00, 0x28);
    EXPECT(0, 0x11, 0x06, 0x01, 0x00, 0x05, 0x00, 0x00, 0x18, 0x06, 0x00, 0x09, 0x00, 0x01, 0x18);
    ATT(&g, 0x10, 0x0A, 0x00, 0xFF, 0xFF, 0x00, 0x28);
    EXPECT(0, 0x11, 0x14, 0x0A, 0x00, 0x0F, 0x00, 0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x01, 0x00, 0x5A, 0x4F);
    ATT(&g, 0x10, 0x10, 0x00, 0xFF, 0xFF, 0x00, 0x28); // past the end
    EXPECT(0, 0x01, 0x10, 0x10, 0x00, 0x0A);
    ATT(&g, 0x10, 0x01, 0x00, 0xFF, 0xFF, 0x03, 0x28); // group type that is not a service
    EXPECT(0, 0x01, 0x10, 0x01, 0x00, 0x10);

    // Find By Type Value: primary service 0x1800, and our 128-bit service is not findable by a 16-bit value
    ATT(&g, 0x06, 0x01, 0x00, 0xFF, 0xFF, 0x00, 0x28, 0x00, 0x18);
    EXPECT(0, 0x07, 0x01, 0x00, 0x05, 0x00);
    ATT(&g, 0x06, 0x01, 0x00, 0xFF, 0xFF, 0x00, 0x28, 0x34, 0x12);
    EXPECT(0, 0x01, 0x06, 0x01, 0x00, 0x0A);
    ATT(&g, 0x06, 0x01, 0x00, 0xFF, 0xFF, 0x00, 0x28, 0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x01, 0x00, 0x5A, 0x4F);
    EXPECT(0, 0x07, 0x0A, 0x00, 0x0F, 0x00);

    // Read By Type 0x2803 (characteristics) in the custom service: two 128-bit declarations, one per response (entries are 21 bytes)
    ATT(&g, 0x08, 0x0A, 0x00, 0x0F, 0x00, 0x03, 0x28);
    EXPECT(0, 0x09, 0x15, 0x0B, 0x00, 0x0C, 0x0C, 0x00, 0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x02, 0x00, 0x5A, 0x4F);
    ATT(&g, 0x08, 0x0C, 0x00, 0x0F, 0x00, 0x03, 0x28);
    EXPECT(0, 0x09, 0x15, 0x0D, 0x00, 0x10, 0x0E, 0x00, 0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x03, 0x00, 0x5A, 0x4F);
    // the GAP service: two declarations of equal length in one response
    ATT(&g, 0x08, 0x01, 0x00, 0x05, 0x00, 0x03, 0x28);
    EXPECT(0, 0x09, 0x07, 0x02, 0x00, 0x02, 0x03, 0x00, 0x00, 0x2A, 0x04, 0x00, 0x02, 0x05, 0x00, 0x01, 0x2A);
    // Read By Type: device name
    ATT(&g, 0x08, 0x01, 0x00, 0x05, 0x00, 0x00, 0x2A);
    EXPECT(0, 0x09, 0x0F, 0x03, 0x00, 'O', 'p', 'e', 'n', 'Z', 'o', 'o', 'm', '-', 't', 'e', 's', 't');
    // Read By Type with the 128-bit RX uuid: not readable
    ATT(&g, 0x08, 0x01, 0x00, 0xFF, 0xFF, 0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x02, 0x00, 0x5A, 0x4F);
    EXPECT(0, 0x01, 0x08, 0x0C, 0x00, 0x02);

    // Find Information 10..15: 128-bit first (one per response), then 16-bit ones
    ATT(&g, 0x04, 0x0A, 0x00, 0x0F, 0x00);
    EXPECT(0, 0x05, 0x01, 0x0A, 0x00, 0x00, 0x28, 0x0B, 0x00, 0x03, 0x28); // stops at the 128-bit type (one format per response)
    // handle 12 has a 128-bit type: asking from 12 gives format 2
    ATT(&g, 0x04, 0x0C, 0x00, 0x0C, 0x00);
    EXPECT(0, 0x05, 0x02, 0x0C, 0x00, 0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x02, 0x00, 0x5A, 0x4F);
    ATT(&g, 0x04, 0x0F, 0x00, 0x0F, 0x00);
    EXPECT(0, 0x05, 0x01, 0x0F, 0x00, 0x02, 0x29);
    ATT(&g, 0x04, 0x10, 0x00, 0x20, 0x00);
    EXPECT(0, 0x01, 0x04, 0x10, 0x00, 0x0A);
    ATT(&g, 0x04, 0x00, 0x00, 0x20, 0x00); // start handle 0
    EXPECT(0, 0x01, 0x04, 0x00, 0x00, 0x01);
    ATT(&g, 0x04, 0x05, 0x00, 0x01, 0x00); // start > end
    EXPECT(0, 0x01, 0x04, 0x05, 0x00, 0x01);

    // Read, Read Blob
    ATT(&g, 0x0A, 0x03, 0x00);
    EXPECT(0, 0x0B, 'O', 'p', 'e', 'n', 'Z', 'o', 'o', 'm', '-', 't', 'e', 's', 't');
    ATT(&g, 0x0C, 0x03, 0x00, 0x04, 0x00);
    EXPECT(0, 0x0D, 'Z', 'o', 'o', 'm', '-', 't', 'e', 's', 't');
    ATT(&g, 0x0C, 0x03, 0x00, 0x20, 0x00);
    EXPECT(0, 0x01, 0x0C, 0x03, 0x00, 0x07);
    ATT(&g, 0x0A, 0x08, 0x00); // service changed: not readable
    EXPECT(0, 0x01, 0x0A, 0x08, 0x00, 0x02);
    ATT(&g, 0x0A, 0x20, 0x00);
    EXPECT(0, 0x01, 0x0A, 0x20, 0x00, 0x01);
    ATT(&g, 0x0A, 0x0F, 0x00); // the CCC, notifications off
    EXPECT(0, 0x0B, 0x00, 0x00);

    // Write to the read-only name: not permitted; to the RX before the CCC is enabled: counted, no echo
    ATT(&g, 0x12, 0x03, 0x00, 0x41);
    EXPECT(0, 0x01, 0x12, 0x03, 0x00, 0x03);
    ATT(&g, 0x12, 0x0C, 0x00, 0x11, 0x22, 0x33);
    EXPECT(0, 0x13);
    CHECK(nout == 1);
    CHECK(g.writes == 1 && g.rx_bytes == 3 && g.last_len == 3 && g.echo_drop == 1 && g.notifs == 0);

    // CCC: wrong length, then enable notifications
    ATT(&g, 0x12, 0x0F, 0x00, 0x01);
    EXPECT(0, 0x01, 0x12, 0x0F, 0x00, 0x0D);
    ATT(&g, 0x12, 0x0F, 0x00, 0x01, 0x00);
    EXPECT(0, 0x13);
    CHECK(g.ccc_tx == 1);
    ATT(&g, 0x0A, 0x0F, 0x00);
    EXPECT(0, 0x0B, 0x01, 0x00);

    // Write Request to RX with notifications on: response, then the echo as a notification (handle 14)
    ATT(&g, 0x12, 0x0C, 0x00, 0xDE, 0xAD, 0xBE, 0xEF);
    EXPECT(0, 0x13);
    EXPECT(1, 0x1B, 0x0E, 0x00, 0xDE, 0xAD, 0xBE, 0xEF);
    CHECK(out[1].cid == 4 && g.notifs == 1 && g.tx_bytes == 4);
    // Write Command: no response, only the echo
    ATT(&g, 0x52, 0x0C, 0x00, 0x01, 0x02);
    CHECK(nout == 1);
    EXPECT(0, 0x1B, 0x0E, 0x00, 0x01, 0x02);
    // the longest write (20 bytes = MTU - 3) is echoed whole; a longer one is cut to 20 on the way back
    {
        uint8_t p[23];
        p[0] = 0x52;
        p[1] = 0x0C;
        p[2] = 0;
        for (int i = 0; i < 20; i++) p[3 + i] = (uint8_t)(0x40 + i);
        att(&g, p, 23);
        CHECK(nout == 1 && out[0].n == 23 && out[0].d[0] == 0x1B && out[0].d[22] == 0x53);
    }
    // a Write Command to something not writable is silently ignored
    ATT(&g, 0x52, 0x03, 0x00, 0x41);
    CHECK(nout == 0);

    // unknown request: Request Not Supported; unknown command (bit 6 set): nothing; Prepare Write: not supported
    ATT(&g, 0x0E, 0x01, 0x00);
    EXPECT(0, 0x01, 0x0E, 0x00, 0x00, 0x06);
    ATT(&g, 0x16, 0x03, 0x00, 0x00, 0x00, 0x41);
    EXPECT(0, 0x01, 0x16, 0x00, 0x00, 0x06);
    ATT(&g, 0xD2, 0x01, 0x02);
    CHECK(nout == 0);
    ATT(&g, 0x1E); // confirmation
    CHECK(nout == 0);
    // malformed lengths
    ATT(&g, 0x0A, 0x03);
    EXPECT(0, 0x01, 0x0A, 0x00, 0x00, 0x04);
    ATT(&g, 0x02, 0x17);
    EXPECT(0, 0x01, 0x02, 0x00, 0x00, 0x04);

    // L2CAP reassembly: an ATT Write Request split in a 6-byte start fragment and a continuation
    {
        uint8_t full[14] = {10, 0, 4, 0, 0x12, 0x0C, 0x00, 0xAA, 0xBB, 0xCC, 0xDD, 0xEE, 0, 0}; // l2cap: len 8
        full[0] = 8;
        nout = 0;
        oz_acl_rx(&g, 2, full, 8);
        CHECK(nout == 0);
        oz_acl_rx(&g, 1, full + 8, 4);
        EXPECT(0, 0x13);
        EXPECT(1, 0x1B, 0x0E, 0x00, 0xAA, 0xBB, 0xCC, 0xDD, 0xEE);
    }
    // a continuation without a start, and a start that claims more than fits: counted as bad, nothing sent
    {
        uint32_t bad = g.l2_bad;
        uint8_t  x[4] = {1, 2, 3, 4};
        nout = 0;
        oz_acl_rx(&g, 1, x, 4);
        uint8_t big[6] = {0xFF, 0x0F, 4, 0, 1, 2};
        oz_acl_rx(&g, 2, big, 6);
        CHECK(nout == 0 && g.l2_bad == bad + 2);
    }

    // SMP: pairing request -> pairing failed, "pairing not supported"; the Security Manager channel is 6
    {
        uint8_t f[11] = {7, 0, 6, 0, 0x01, 0x03, 0x00, 0x01, 0x10, 0x07, 0x07};
        nout = 0;
        oz_acl_rx(&g, 2, f, 11);
        EXPECT(0, 0x05, 0x05);
        CHECK(out[0].cid == 6);
    }
    // signalling: a connection parameter update request (not valid towards a peripheral) is rejected; an LE credit connection request is refused
    {
        uint8_t f[16] = {12, 0, 5, 0, 0x12, 0x07, 0x08, 0x00, 0x06, 0x00, 0x0C, 0x00, 0x00, 0x00, 0x64, 0x00};
        nout = 0;
        oz_acl_rx(&g, 2, f, 16);
        EXPECT(0, 0x01, 0x07, 0x02, 0x00, 0x00, 0x00);
        CHECK(out[0].cid == 5);
        uint8_t h[18] = {14, 0, 5, 0, 0x14, 0x09, 0x0A, 0x00, 0x80, 0x00, 0x41, 0x00, 0x17, 0x00, 0x17, 0x00, 0x05, 0x00};
        nout = 0;
        oz_acl_rx(&g, 2, h, 18);
        EXPECT(0, 0x15, 0x09, 0x0A, 0x00, 0, 0, 0, 0, 0, 0, 0, 0, 0x02, 0x00);
    }
    // another channel is counted, nothing sent
    {
        uint8_t f[6] = {2, 0, 0x40, 0, 1, 2};
        nout = 0;
        oz_acl_rx(&g, 2, f, 6);
        CHECK(nout == 0);
    }
    // a new connection: per-connection state back to defaults
    oz_gatt_reset(&g);
    CHECK(g.ccc_tx == 0 && g.mtu == 23);

    // L2CAP connection parameter update request (we are the peripheral) and the central's answer
    {
        nout = 0;
        oz_l2_conn_update(&g, 6, 12, 0, 400);
        CHECK(nout == 1 && out[0].cid == 5 && out[0].n == 12);
        const uint8_t want[12] = {0x12, 0x01, 8, 0, 6, 0, 12, 0, 0, 0, 0x90, 0x01};
        CHECK(memcmp(out[0].d, want, 12) == 0 && g.cpu_res == 0xFF && g.cpu_sent == 1);
        uint8_t f[10] = {6, 0, 5, 0, 0x13, 0x01, 2, 0, 0, 0}; // response, result 0 = accepted
        oz_acl_rx(&g, 2, f, 10);
        CHECK(g.cpu_res == 0);
    }
#if OZ_MTU > 23
    // the speed images: the MTU in use is the smaller of the client's and ours
    {
        oz_gatt_reset(&g);
        nout = 0;
        ATT(&g, 0x02, 0x05, 0x02); // client asks 517
        EXPECT(0, 0x03, OZ_MTU & 0xFF, OZ_MTU >> 8);
        CHECK(g.mtu == OZ_MTU && g.mtu_client == 517);
        oz_gatt_reset(&g);
        nout = 0;
        ATT(&g, 0x02, 0x64, 0x00); // client asks 100
        CHECK(g.mtu == 100);
        oz_gatt_reset(&g);
        ATT(&g, 0x02, 0x10, 0x00); // 16 is below the minimum
        CHECK(g.mtu == 23);
        g.mtu    = OZ_MTU;
        g.ccc_tx = 1;
        uint8_t big[OZ_MTU - 3u];
        nout = 0;
        CHECK(oz_notify(&g, big, sizeof big) == 1 && out[0].n == OZ_MTU);
        CHECK(oz_notify(&g, big, sizeof big + 1u) == 0);
    }
#endif
    printf("%d checks, %d failed\n", checks, fails);
    return fails != 0;
}
