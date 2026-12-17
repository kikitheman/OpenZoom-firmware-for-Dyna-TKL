// OpenZoom minimal BLE host layer for the screen module test images: L2CAP fixed channels (ATT 4, signalling 5, SMP 6) and an ATT server
// with a small GATT database. Written from the public Bluetooth Core Specification only (Vol 3 Part A L2CAP, Part F ATT, Part G GATT,
// Part H SMP); no vendor code. Pure C with no hardware access, so the same file is compiled into the firmware and into the PC test
// (test/oz_gatt_host.c). Status: tested on the PC with synthetic packets; not run on hardware.
//
// Database (handles):
//   1 service 0x1800 (Generic Access)      2 decl, 3 Device Name (read), 4 decl, 5 Appearance (read)
//   6 service 0x1801 (Generic Attribute)   7 decl, 8 Service Changed (indicate, no read), 9 its CCC
//  10 service 4F5A0001-6F70-656E-7A6F-6F6D5F626C65 (our own, 128-bit)
//  11 decl, 12 RX  4F5A0002-... (write, write without response: from the phone)
//  13 decl, 14 TX  4F5A0003-... (notify: to the phone), 15 its CCC
#ifndef OZ_GATT_H
#define OZ_GATT_H
#include <stdint.h>

#ifndef OZ_MTU
#define OZ_MTU 23u // the ATT MTU we offer (the default; one L2CAP PDU then fits in one 27-byte link-layer packet). Up to 247 in the speed images
#endif
#define OZ_ASBUF ((OZ_MTU + 8u) > 72u ? (OZ_MTU + 8u) : 72u)
#define OZ_H_RX 12u
#define OZ_H_TX 14u
#define OZ_H_TXCCC 15u
#define OZ_H_SCCCC 9u
#define OZ_H_LAST 15u

struct oz_gatt {
    uint16_t mtu;
    uint8_t  ccc_tx, ccc_sc;
    uint8_t  rx_val[OZ_MTU];
    uint8_t  rx_len, echo_pend;
    uint8_t  as_buf[OZ_ASBUF]; // L2CAP reassembly
    uint16_t as_len, as_need;
    // counters (shown on the screen by the firmware)
    uint16_t mtu_client;                  // the MTU the client asked for in its last exchange request (0 = none)
    uint8_t  cpu_id, cpu_res, cpu_sent;   // L2CAP connection parameter update: last identifier, result of the answer (0xFF = none yet), requests sent
    uint32_t acl_rx, att_req, att_rsp, att_err, rx_bytes, tx_bytes, last_len, writes, notifs, echo_drop, l2_bad, sig_n, smp_n;
    void (*tx)(void *ctx, uint16_t cid, const uint8_t *p, uint16_t n); // queue one L2CAP payload for the channel
    void *ctx;
    void (*on_rx)(void *ctx, const uint8_t *p, uint16_t n); // optional: every write to RX goes here instead of the echo (the authenticated link)
};

static const uint8_t oz_uuid_svc[16] = {0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x01, 0x00, 0x5A, 0x4F};
static const uint8_t oz_uuid_rx[16]  = {0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x02, 0x00, 0x5A, 0x4F};
static const uint8_t oz_uuid_tx[16]  = {0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x03, 0x00, 0x5A, 0x4F};

static const uint8_t oz_v_gap[2]   = {0x00, 0x18};
static const uint8_t oz_v_gatt[2]  = {0x01, 0x18};
static const uint8_t oz_v_dname[5] = {0x02, 0x03, 0x00, 0x00, 0x2A};
static const uint8_t oz_v_dapp[5]  = {0x02, 0x05, 0x00, 0x01, 0x2A};
static const uint8_t oz_v_dsc[5]   = {0x20, 0x08, 0x00, 0x05, 0x2A};
static const uint8_t oz_v_name[13] = {'O', 'p', 'e', 'n', 'Z', 'o', 'o', 'm', '-', 't', 'e', 's', 't'};
static const uint8_t oz_v_app[2]   = {0x00, 0x00};
static const uint8_t oz_v_drx[19]  = {0x0C, 0x0C, 0x00, 0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x02, 0x00, 0x5A, 0x4F};
static const uint8_t oz_v_dtx[19]  = {0x10, 0x0E, 0x00, 0x65, 0x6C, 0x62, 0x5F, 0x6D, 0x6F, 0x6F, 0x7A, 0x6E, 0x65, 0x70, 0x6F, 0x03, 0x00, 0x5A, 0x4F};

#define P_R 1u  // readable
#define P_W 2u  // writable (request)
#define P_WC 4u // writable (command)
struct oz_att {
    uint16_t       h, t16, gend; // gend: for a primary service, the last handle of the group
    const uint8_t *t128;
    const uint8_t *v;
    uint8_t        vlen, perm;
};
// Values 0 with vlen 0 and perm with P_R are the dynamic ones (CCCs); see oz_value().
static const struct oz_att oz_db[OZ_H_LAST] = {
    {1, 0x2800, 5, 0, oz_v_gap, 2, P_R},
    {2, 0x2803, 0, 0, oz_v_dname, 5, P_R},
    {3, 0x2A00, 0, 0, oz_v_name, 13, P_R},
    {4, 0x2803, 0, 0, oz_v_dapp, 5, P_R},
    {5, 0x2A01, 0, 0, oz_v_app, 2, P_R},
    {6, 0x2800, 9, 0, oz_v_gatt, 2, P_R},
    {7, 0x2803, 0, 0, oz_v_dsc, 5, P_R},
    {8, 0x2A05, 0, 0, 0, 0, 0},
    {9, 0x2902, 0, 0, 0, 2, P_R | P_W},
    {10, 0x2800, 15, 0, oz_uuid_svc, 16, P_R},
    {11, 0x2803, 0, 0, oz_v_drx, 19, P_R},
    {12, 0, 0, oz_uuid_rx, 0, 0, P_W | P_WC},
    {13, 0x2803, 0, 0, oz_v_dtx, 19, P_R},
    {14, 0, 0, oz_uuid_tx, 0, 0, 0},
    {15, 0x2902, 0, 0, 0, 2, P_R | P_W},
};

static void oz_gatt_reset(struct oz_gatt *g) { // new connection (or disconnect): per-connection state back to defaults
    g->mtu     = 23u; // the ATT default until the client asks for more
    g->ccc_tx  = 0;
    g->ccc_sc  = 0;
    g->as_len  = 0;
    g->as_need = 0;
}

static void oz_gatt_init(struct oz_gatt *g, void (*tx)(void *, uint16_t, const uint8_t *, uint16_t), void *ctx) {
    uint8_t *p = (uint8_t *)g;
    for (uint32_t i = 0; i < sizeof(*g); i++) {
        p[i] = 0;
    }
    g->tx      = tx;
    g->ctx     = ctx;
    g->cpu_res = 0xFF;
    oz_gatt_reset(g);
}

static uint16_t oz_rd16(const uint8_t *p) { return (uint16_t)(p[0] | (p[1] << 8)); }
static void     oz_wr16(uint8_t *p, uint16_t v) {
    p[0] = (uint8_t)v;
    p[1] = (uint8_t)(v >> 8);
}

// value of an entry: the table's, or the two CCCs from the state
static const uint8_t *oz_value(const struct oz_gatt *g, const struct oz_att *e, uint8_t *tmp, uint16_t *len) {
    if (e->h == OZ_H_SCCCC || e->h == OZ_H_TXCCC) {
        tmp[0] = e->h == OZ_H_TXCCC ? g->ccc_tx : g->ccc_sc;
        tmp[1] = 0;
        *len   = 2;
        return tmp;
    }
    *len = e->vlen;
    return e->v;
}
static int oz_type_is(const struct oz_att *e, const uint8_t *u, uint32_t ulen) {
    if (ulen == 2u) {
        return e->t16 && e->t16 == oz_rd16(u);
    }
    if (ulen == 16u && e->t128) {
        for (uint32_t i = 0; i < 16u; i++) {
            if (e->t128[i] != u[i]) {
                return 0;
            }
        }
        return 1;
    }
    return 0;
}

static void oz_att_send(struct oz_gatt *g, const uint8_t *p, uint16_t n) {
    g->att_rsp++;
    g->tx(g->ctx, 4, p, n);
}
static void oz_att_err(struct oz_gatt *g, uint8_t op, uint16_t h, uint8_t code) {
    uint8_t r[5] = {0x01, op, (uint8_t)h, (uint8_t)(h >> 8), code};
    g->att_err++;
    g->tx(g->ctx, 4, r, 5);
}

// A write (request or command) to the attribute: returns 0 ok, else the ATT error code.
static uint8_t oz_att_write(struct oz_gatt *g, const struct oz_att *e, const uint8_t *v, uint16_t n, int is_cmd) {
    if (!(e->perm & (is_cmd ? P_WC : P_W))) {
        return is_cmd ? 0x00 : 0x03; // write command to something not writable: silently ignored
    }
    if (e->h == OZ_H_RX) {
        g->writes++;
        g->rx_bytes += n;
        g->last_len = n;
        g->rx_len   = (uint8_t)(n > OZ_MTU ? OZ_MTU : n);
        for (uint32_t i = 0; i < g->rx_len; i++) {
            g->rx_val[i] = v[i];
        }
        if (g->on_rx) {
            g->on_rx(g->ctx, v, n);
            return 0;
        }
        g->echo_pend = 1; // the echo goes out after the response (see oz_echo_flush)
        return 0;
    }
    if (e->h == OZ_H_TXCCC || e->h == OZ_H_SCCCC) {
        if (n != 2u) {
            return 0x0D; // invalid attribute value length
        }
        uint8_t val = v[0] & 3u;
        if (e->h == OZ_H_TXCCC) {
            g->ccc_tx = val;
        } else {
            g->ccc_sc = val;
        }
        return 0;
    }
    return 0x03;
}

static const struct oz_att *oz_find(uint16_t h) { return (h >= 1u && h <= OZ_H_LAST) ? &oz_db[h - 1u] : 0; }

// The echo: the bytes of the last write to RX go back as a notification on TX, if the phone enabled them (up to MTU - 3 = 20 bytes).
static void oz_echo_flush(struct oz_gatt *g) {
    if (!g->echo_pend) {
        return;
    }
    g->echo_pend = 0;
    if (!(g->ccc_tx & 1u)) {
        g->echo_drop++;
        return;
    }
    uint8_t  r[OZ_MTU];
    uint16_t m = (uint16_t)(g->mtu - 3u);
    if (g->rx_len < m) {
        m = g->rx_len;
    }
    r[0] = 0x1B;
    oz_wr16(r + 1, OZ_H_TX);
    for (uint32_t i = 0; i < m; i++) {
        r[3 + i] = g->rx_val[i];
    }
    g->notifs++;
    g->tx_bytes += m;
    g->tx(g->ctx, 4, r, (uint16_t)(3u + m));
}

// One notification of the TX characteristic with the n bytes at p (n <= MTU - 3 = 20). 0 if the phone has not enabled notifications or n is too big.
__attribute__((unused)) static int oz_notify(struct oz_gatt *g, const uint8_t *p, uint16_t n) {
    uint8_t r[OZ_MTU];
    if (!(g->ccc_tx & 1u) || n > (uint16_t)(g->mtu - 3u)) {
        return 0;
    }
    r[0] = 0x1B;
    oz_wr16(r + 1, OZ_H_TX);
    for (uint32_t i = 0; i < n; i++) {
        r[3 + i] = p[i];
    }
    g->notifs++;
    g->tx_bytes += n;
    g->tx(g->ctx, 4, r, (uint16_t)(3u + n));
    return 1;
}

// One ATT PDU (the payload of L2CAP channel 4).
static void oz_att_rx(struct oz_gatt *g, const uint8_t *p, uint16_t n) {
    uint8_t  r[OZ_MTU + 4];
    uint8_t  tmp[2];
    uint16_t len;
    if (n == 0) {
        return;
    }
    uint8_t op = p[0];
    g->att_req++;
    uint16_t mtu = g->mtu;
    switch (op) {
    case 0x02: { // Exchange MTU Request
        if (n != 3) {
            oz_att_err(g, op, 0, 0x04);
            return;
        }
        uint16_t cm = oz_rd16(p + 1);
        g->mtu_client = cm;
        g->mtu        = cm < 23u ? 23u : (cm > OZ_MTU ? OZ_MTU : cm); // the smaller of the two (at least 23)
        r[0]       = 0x03;
        oz_wr16(r + 1, OZ_MTU);
        oz_att_send(g, r, 3);
        return;
    }
    case 0x04: { // Find Information Request
        if (n != 5) {
            oz_att_err(g, op, 0, 0x04);
            return;
        }
        uint16_t s = oz_rd16(p + 1), e = oz_rd16(p + 3);
        if (s == 0 || s > e) {
            oz_att_err(g, op, s, 0x01);
            return;
        }
        uint16_t o = 2;
        uint8_t  fmt = 0;
        for (uint16_t h = s; h <= e && h <= OZ_H_LAST; h++) {
            const struct oz_att *a = oz_find(h);
            uint8_t f = a->t16 ? 1 : 2;
            uint16_t sz = (uint16_t)(2u + (f == 1 ? 2u : 16u));
            if (fmt && f != fmt) {
                break;
            }
            if (o + sz > mtu) {
                break;
            }
            fmt = f;
            oz_wr16(r + o, h);
            if (f == 1) {
                oz_wr16(r + o + 2, a->t16);
            } else {
                for (uint32_t i = 0; i < 16u; i++) {
                    r[o + 2 + i] = a->t128[i];
                }
            }
            o = (uint16_t)(o + sz);
        }
        if (!fmt) {
            oz_att_err(g, op, s, 0x0A);
            return;
        }
        r[0] = 0x05;
        r[1] = fmt;
        oz_att_send(g, r, o);
        return;
    }
    case 0x06: { // Find By Type Value Request (16-bit type)
        if (n < 7) {
            oz_att_err(g, op, 0, 0x04);
            return;
        }
        uint16_t s = oz_rd16(p + 1), e = oz_rd16(p + 3), t = oz_rd16(p + 5), vl = (uint16_t)(n - 7u);
        if (s == 0 || s > e) {
            oz_att_err(g, op, s, 0x01);
            return;
        }
        uint16_t o = 1;
        for (uint16_t h = s; h <= e && h <= OZ_H_LAST; h++) {
            const struct oz_att *a = oz_find(h);
            if (a->t16 != t) {
                continue;
            }
            const uint8_t *v = oz_value(g, a, tmp, &len);
            int same = (len == vl) && v;
            for (uint16_t i = 0; same && i < vl; i++) {
                same = v[i] == p[7 + i];
            }
            if (!same) {
                continue;
            }
            if (o + 4u > mtu) {
                break;
            }
            oz_wr16(r + o, h);
            oz_wr16(r + o + 2, t == 0x2800 ? a->gend : h);
            o = (uint16_t)(o + 4u);
        }
        if (o == 1) {
            oz_att_err(g, op, s, 0x0A);
            return;
        }
        r[0] = 0x07;
        oz_att_send(g, r, o);
        return;
    }
    case 0x08:   // Read By Type Request
    case 0x10: { // Read By Group Type Request
        if (n != 7 && n != 21) {
            oz_att_err(g, op, 0, 0x04);
            return;
        }
        uint16_t s = oz_rd16(p + 1), e = oz_rd16(p + 3);
        uint32_t ul = n - 5u;
        if (s == 0 || s > e) {
            oz_att_err(g, op, s, 0x01);
            return;
        }
        if (op == 0x10 && !(ul == 2u && oz_rd16(p + 5) == 0x2800)) {
            oz_att_err(g, op, s, 0x10); // unsupported group type
            return;
        }
        uint16_t o = 2, entry = 0;
        for (uint16_t h = s; h <= e && h <= OZ_H_LAST; h++) {
            const struct oz_att *a = oz_find(h);
            if (!oz_type_is(a, p + 5, ul)) {
                continue;
            }
            const uint8_t *v = oz_value(g, a, tmp, &len);
            if (op == 0x08 && !(a->perm & P_R)) {
                if (!entry) {
                    oz_att_err(g, op, h, 0x02);
                    return;
                }
                break;
            }
            uint16_t vl = len, sz;
            if (op == 0x08) {
                uint16_t maxv = (uint16_t)(mtu - 4u);
                if (vl > maxv) {
                    vl = maxv;
                }
                sz = (uint16_t)(2u + vl);
            } else {
                sz = (uint16_t)(4u + vl);
            }
            if (!entry) {
                entry = sz;
            } else if (sz != entry) {
                break;
            }
            if (o + sz > mtu) {
                break;
            }
            oz_wr16(r + o, h);
            uint16_t q = 2;
            if (op == 0x10) {
                oz_wr16(r + o + 2, a->gend);
                q = 4;
            }
            for (uint16_t i = 0; i < vl; i++) {
                r[o + q + i] = v[i];
            }
            o = (uint16_t)(o + sz);
        }
        if (!entry) {
            oz_att_err(g, op, s, 0x0A);
            return;
        }
        r[0] = op == 0x08 ? 0x09 : 0x11;
        r[1] = (uint8_t)entry;
        oz_att_send(g, r, o);
        return;
    }
    case 0x0A:   // Read Request
    case 0x0C: { // Read Blob Request
        if ((op == 0x0A && n != 3) || (op == 0x0C && n != 5)) {
            oz_att_err(g, op, 0, 0x04);
            return;
        }
        uint16_t h   = oz_rd16(p + 1);
        uint16_t off = op == 0x0C ? oz_rd16(p + 3) : 0;
        const struct oz_att *a = oz_find(h);
        if (!a) {
            oz_att_err(g, op, h, 0x01);
            return;
        }
        if (!(a->perm & P_R)) {
            oz_att_err(g, op, h, 0x02);
            return;
        }
        const uint8_t *v = oz_value(g, a, tmp, &len);
        if (off > len) {
            oz_att_err(g, op, h, 0x07);
            return;
        }
        uint16_t m = (uint16_t)(len - off);
        if (m > mtu - 1u) {
            m = (uint16_t)(mtu - 1u);
        }
        r[0] = op == 0x0A ? 0x0B : 0x0D;
        for (uint16_t i = 0; i < m; i++) {
            r[1 + i] = v[off + i];
        }
        oz_att_send(g, r, (uint16_t)(1u + m));
        return;
    }
    case 0x12:   // Write Request
    case 0x52: { // Write Command
        if (n < 3) {
            if (op == 0x12) {
                oz_att_err(g, op, 0, 0x04);
            }
            return;
        }
        uint16_t h = oz_rd16(p + 1);
        const struct oz_att *a = oz_find(h);
        if (!a) {
            if (op == 0x12) {
                oz_att_err(g, op, h, 0x01);
            }
            return;
        }
        uint8_t e = oz_att_write(g, a, p + 3, (uint16_t)(n - 3u), op == 0x52);
        if (op == 0x12) {
            if (e) {
                g->echo_pend = 0;
                oz_att_err(g, op, h, e);
            } else {
                r[0] = 0x13;
                oz_att_send(g, r, 1);
            }
        }
        oz_echo_flush(g);
        return;
    }
    case 0x1E: // Handle Value Confirmation (we send no indications)
        return;
    default:
        if (op & 0x40u) { // a command we do not know: no response allowed
            return;
        }
        oz_att_err(g, op, 0, 0x06); // request not supported
        return;
    }
}

// L2CAP signalling channel (5): we have no use for anything on it; answer so the peer does not wait.
static void oz_sig_rx(struct oz_gatt *g, const uint8_t *p, uint16_t n) {
    g->sig_n++;
    if (n < 4) {
        return;
    }
    uint8_t code = p[0], id = p[1];
    if (code == 0x13 && n >= 6u) { // answer to our Connection Parameter Update Request: result 0 accepted, 1 rejected
        g->cpu_res = (uint8_t)oz_rd16(p + 4);
        return;
    }
    if (code == 0x01 || code == 0x13 || code == 0x15 || code == 0x17) {
        return; // command reject / responses: nothing to answer
    }
    if (code == 0x14) { // LE Credit Based Connection Request: PSM not supported
        uint8_t r[14] = {0x15, id, 10, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0x02, 0x00};
        g->tx(g->ctx, 5, r, 14);
        return;
    }
    uint8_t r[6] = {0x01, id, 2, 0, 0, 0}; // command reject: command not understood
    g->tx(g->ctx, 5, r, 6);
}

// L2CAP Connection Parameter Update Request (signalling channel 5, sent by the peripheral; the central decides): interval min and max in
// units of 1.25 ms, latency, supervision timeout in units of 10 ms. Core Specification Vol 3 Part A 4.20.
__attribute__((unused)) static void oz_l2_conn_update(struct oz_gatt *g, uint16_t imin, uint16_t imax, uint16_t lat, uint16_t to) {
    uint8_t r[12] = {0x12, 0, 8, 0};
    if (++g->cpu_id == 0) {
        g->cpu_id = 1;
    }
    r[1] = g->cpu_id;
    oz_wr16(r + 4, imin);
    oz_wr16(r + 6, imax);
    oz_wr16(r + 8, lat);
    oz_wr16(r + 10, to);
    g->cpu_res = 0xFF;
    g->cpu_sent++;
    g->tx(g->ctx, 5, r, 12);
}

// Security Manager channel (6): pairing is not supported by this firmware; an authenticated application protocol comes later.
static void oz_smp_rx(struct oz_gatt *g, const uint8_t *p, uint16_t n) {
    g->smp_n++;
    if (n >= 1 && p[0] == 0x01) { // Pairing Request -> Pairing Failed, reason 0x05 "pairing not supported"
        uint8_t r[2] = {0x05, 0x05};
        g->tx(g->ctx, 6, r, 2);
    }
}

static void oz_l2cap_pdu(struct oz_gatt *g, uint16_t cid, const uint8_t *p, uint16_t n) {
    if (cid == 4) {
        oz_att_rx(g, p, n);
    } else if (cid == 5) {
        oz_sig_rx(g, p, n);
    } else if (cid == 6) {
        oz_smp_rx(g, p, n);
    } else {
        g->l2_bad++;
    }
}

// One ACL fragment from the controller (pb = packet boundary flags: 2 = start, 1 = continuation).
static void oz_acl_rx(struct oz_gatt *g, uint8_t pb, const uint8_t *d, uint16_t n) {
    g->acl_rx++;
    if (pb == 1u) { // continuation
        if (!g->as_need || g->as_len + n > sizeof(g->as_buf)) {
            g->as_need = 0;
            g->l2_bad++;
            return;
        }
        for (uint16_t i = 0; i < n; i++) {
            g->as_buf[g->as_len + i] = d[i];
        }
        g->as_len = (uint16_t)(g->as_len + n);
        if (g->as_len >= g->as_need + 4u) {
            g->as_need = 0;
            oz_l2cap_pdu(g, oz_rd16(g->as_buf + 2), g->as_buf + 4, (uint16_t)(g->as_len - 4u));
        }
        return;
    }
    if (n < 4) {
        g->l2_bad++;
        return;
    }
    uint16_t pl = oz_rd16(d), cid = oz_rd16(d + 2);
    g->as_need  = 0;
    if (n - 4u == pl) {
        oz_l2cap_pdu(g, cid, d + 4, pl);
    } else if (n - 4u < pl && n <= sizeof(g->as_buf) && pl + 4u <= sizeof(g->as_buf)) {
        for (uint16_t i = 0; i < n; i++) {
            g->as_buf[i] = d[i];
        }
        g->as_len  = n;
        g->as_need = pl;
    } else {
        g->l2_bad++;
    }
}
#endif
