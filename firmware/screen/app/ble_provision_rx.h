// SPDX-License-Identifier: GPL-3.0-or-later
// Screen side of key provisioning over the cable (docs/screen-bluetooth.md section 8.12). PURE C, no hardware access, host-tested
// (test/oks_host.c). NOT included by screen.c yet and never run on a module: the integrator calls it as described below.
//
// INTERFACE FOR THE INTEGRATOR (screen.c), all from the UART path ONLY (never from the radio: ozw_cmd_allowed already refuses 0x68/0x69):
//   static oks_t  ks;  static oprx_t pv;
//   boot:        oks_open(&ks, &flash_adapter); oks_boot(&ks); oprx_init(&pv);   // adapter bounded to 0xFFB000..0xFFD000 (see oks_flash_t)
//   handle_frame(cmd, p, n):  if (cmd == 0x68 || cmd == 0x69) { uint8_t r[OPRX_REPLY]; uint16_t k = oprx_frame(&pv, &ks, ms_now, cmd, p, n, r);
//                                 if (k) send_frame(0x68, r, k); return; }     // send_frame builds A5 cmd len payload sum like send_reply
//   main loop:   oprx_tick(&pv, ms_now);          // timeouts
//   drawing:     oprx_line(&pv, &ks, text);       // one line of at most 23 characters for the status page, e.g. "KEY 1a2b"
//   radio:       oks_nonce(&ks, cycles, nd) instead of the private nonce of the test image; oks_key(&ks) for the HMAC key; if oks_boot returned 0 or
//                oks_nonce returns 0, keep the radio off.  When oprx changes the key (oprx_key_changed(&pv) returns 1 once) drop the radio session.
//
// Frames (payload after the A5 header; numbers big endian; the keyboard's checksum rules apply as for every command):
//   0x68 from the PC (through the keyboard):   00 op body
//        op 01 OFFER  key_id(2) key(32) crc32(4)        crc32 (IEEE, as zlib) over op, key_id, key. Stages a key. Only while the window is open.
//        op 02 QUERY                                    read-only status
//        op 03 ABORT                                    drops a staged key or an open window (harmless, so the PC may always send it)
//   0x68 reply (screen -> PC): 00 op status flags key_id(2) staged_id(2) last      9 bytes. NEVER contains key bytes.
//        status 0 ok, 1 bad length/op, 2 window not open, 3 bad crc or key id, 4 a key is already staged
//        flags bit0 a key is stored, bit1 window open, bit2 key staged, bit3 revoke armed, bit4 key store fault (radio must stay off), bit5 store was re-initialised
//        key_id: id of the stored key (0 if none), staged_id: id of the staged key (0 if none); last: 0 none, 1 saved, 2 revoked, 3 timed out, 4 failed
//   0x69 from the KEYBOARD ONLY (the keyboard drops this command from the PC): 00 01 kind        kind 1 = confirm chord held, kind 2 = revoke chord held
//
// The screen cannot tell a keyboard frame from a PC frame on the UART: the whole physical-presence guarantee rests on the keyboard
// (zd_provision.c) never forwarding 0x69 from the PC and forwarding an OFFER only inside the window that its own chord opened.
// State machine (60 s windows, 30 s for revoke):
//   IDLE   --presence 1--> OPEN --OFFER--> STAGED --presence 1--> key saved (IDLE)      the screen shows "NEW KEY xxxx": the owner compares it with the PC's id
//   any    --presence 2--> REVOKE_ARMED --presence 2--> key revoked (IDLE)              presence 1 in REVOKE_ARMED cancels
//   OPEN/STAGED/REVOKE_ARMED --timeout or ABORT--> IDLE                                  a second OFFER while STAGED is refused (the first one wins)
#ifndef BLE_PROVISION_RX_H
#define BLE_PROVISION_RX_H
#include "ble_key_store.h"

#define OPRX_CMD 0x68u
#define OPRX_PRESENCE 0x69u
#define OPRX_REPLY 9u
#define OPRX_OPEN_MS 60000u
#define OPRX_REVOKE_MS 30000u

#define OPRX_IDLE 0
#define OPRX_OPEN 1
#define OPRX_STAGED 2
#define OPRX_REVOKE 3

#define OPRX_S_OK 0
#define OPRX_S_BAD 1
#define OPRX_S_CLOSED 2
#define OPRX_S_CRC 3
#define OPRX_S_BUSY 4

typedef struct {
    uint32_t until;
    uint16_t staged_id;
    uint8_t  state;
    uint8_t  last;      // result of the last window
    uint8_t  changed;   // the key was replaced or revoked since oprx_key_changed was last read
    uint8_t  staged[32];
} oprx_t;

static inline void oprx_init(oprx_t *r) {
    oks_zero(r, sizeof *r);
}

static inline uint8_t oprx_flags(const oprx_t *r, const oks_t *k) {
    return (uint8_t)((k->has_key ? 1u : 0u) | (r->state == OPRX_OPEN ? 2u : 0u) | (r->state == OPRX_STAGED ? 4u : 0u) |
                     (r->state == OPRX_REVOKE ? 8u : 0u) | (k->fault ? 16u : 0u) | (k->was_reset ? 32u : 0u));
}

static inline void oprx_close(oprx_t *r, uint8_t result) {
    oks_zero(r->staged, 32);
    r->staged_id = 0;
    r->state     = OPRX_IDLE;
    r->last      = result;
}

static inline void oprx_tick(oprx_t *r, uint32_t now_ms) {
    if (r->state != OPRX_IDLE && (int32_t)(now_ms - r->until) >= 0) {
        oprx_close(r, 3);
    }
}

static inline uint8_t oprx_key_changed(oprx_t *r) {
    uint8_t c = r->changed;
    r->changed = 0;
    return c;
}

static inline void oprx_presence(oprx_t *r, oks_t *k, uint32_t now_ms, uint8_t kind) {
    if (kind == 1) {
        if (r->state == OPRX_IDLE || r->state == OPRX_OPEN) {
            r->state = OPRX_OPEN;
            r->until = now_ms + OPRX_OPEN_MS;
        } else if (r->state == OPRX_STAGED) {
            int e = oks_set_key(k, r->staged);
            if (e == 0) {
                r->changed = 1;
            }
            oprx_close(r, e == 0 ? 1 : 4);
        } else {
            oprx_close(r, 0); // revoke cancelled
        }
    } else if (kind == 2) {
        if (r->state == OPRX_REVOKE) {
            int e = oks_revoke(k);
            if (e == 0) {
                r->changed = 1;
            }
            oprx_close(r, e == 0 ? 2 : 4);
        } else if (k->has_key) {
            oks_zero(r->staged, 32);
            r->staged_id = 0;
            r->state     = OPRX_REVOKE;
            r->until     = now_ms + OPRX_REVOKE_MS;
        }
    }
}

// Handles one frame of command 0x68 or 0x69 that came over the cable. Returns the length of the reply payload written to reply[] (0 = no reply).
static inline uint16_t oprx_frame(oprx_t *r, oks_t *k, uint32_t now_ms, uint8_t cmd, const uint8_t *p, uint16_t n, uint8_t reply[OPRX_REPLY]) {
    uint8_t st = OPRX_S_OK, op = n >= 2 ? p[1] : 0;
    oprx_tick(r, now_ms);
    if (cmd == OPRX_PRESENCE) {
        if (n == 3 && p[0] == 0 && p[1] == 1 && (p[2] == 1 || p[2] == 2)) {
            oprx_presence(r, k, now_ms, p[2]);
        }
        return 0;
    }
    if (cmd != OPRX_CMD || n < 2 || p[0] != 0) {
        st = OPRX_S_BAD;
    } else if (op == 1) {
        if (n != 40) {
            st = OPRX_S_BAD;
        } else if (r->state == OPRX_STAGED) {
            st = OPRX_S_BUSY;
        } else if (r->state != OPRX_OPEN) {
            st = OPRX_S_CLOSED;
        } else if (oks_crc32(p + 1, 35) != ((uint32_t)p[36] << 24 | (uint32_t)p[37] << 16 | (uint32_t)p[38] << 8 | p[39]) ||
                   oks_key_id_of(p + 4) != (uint16_t)(p[2] << 8 | p[3])) {
            st = OPRX_S_CRC;
        } else {
            for (uint32_t i = 0; i < 32u; i++) {
                r->staged[i] = p[4 + i];
            }
            r->staged_id = (uint16_t)(p[2] << 8 | p[3]);
            r->state     = OPRX_STAGED;
            r->until     = now_ms + OPRX_OPEN_MS;
        }
    } else if (op == 3) {
        if (r->state == OPRX_OPEN || r->state == OPRX_STAGED) {
            oprx_close(r, 0);
        }
    } else if (op != 2) {
        st = OPRX_S_BAD;
    }
    reply[0] = 0;
    reply[1] = op;
    reply[2] = st;
    reply[3] = oprx_flags(r, k);
    reply[4] = (uint8_t)(oks_id(k) >> 8);
    reply[5] = (uint8_t)oks_id(k);
    reply[6] = (uint8_t)(r->staged_id >> 8);
    reply[7] = (uint8_t)r->staged_id;
    reply[8] = r->last;
    return OPRX_REPLY;
}

// What the first line of the key status shows (at most 23 characters + NUL). The owner compares "KEY xxxx" and "NEW KEY xxxx" with the PC app.
static inline void oprx_put(char *o, const char *s) {
    while (*s) {
        *o++ = *s++;
    }
    *o = 0;
}

static inline char *oprx_hex4(char *o, uint16_t v) {
    for (int i = 3; i >= 0; i--) {
        *o++ = "0123456789abcdef"[(v >> (4 * i)) & 15u];
    }
    *o = 0;
    return o;
}

static inline void oprx_line(const oprx_t *r, const oks_t *k, char out[24]) {
    if (k->fault) {
        oprx_put(out, "KEY STORE FAULT");
    } else if (r->state == OPRX_OPEN) {
        oprx_put(out, "PAIR OPEN: SEND KEY");
    } else if (r->state == OPRX_STAGED) {
        oprx_put(out, "NEW KEY ");
        oprx_hex4(out + 8, r->staged_id);
        oprx_put(out + 12, " HOLD");
    } else if (r->state == OPRX_REVOKE) {
        oprx_put(out, "REVOKE ");
        oprx_hex4(out + 7, k->key_id);
        oprx_put(out + 11, "? HOLD");
    } else if (k->has_key) {
        oprx_put(out, "KEY ");
        oprx_hex4(out + 4, k->key_id);
    } else {
        oprx_put(out, "NO KEY");
    }
}

#endif
