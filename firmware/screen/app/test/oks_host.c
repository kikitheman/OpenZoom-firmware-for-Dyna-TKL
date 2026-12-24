// SPDX-License-Identifier: GPL-3.0-or-later
// Host test for ble_key_store.h and ble_provision_rx.h (key store, boot counter, provisioning state machine).
// Build: gcc -O1 -Wall -Wextra -Werror -o oks_host oks_host.c
//   oks_host selftest      runs the built-in checks (power failure injected at every single flash write and erase, in three failure
//                          modes) and prints "OKS SELFTEST n checks, m failed"
//   oks_host               line interpreter on stdin for pc-app/tests/test_ble_provision.py (commands below, hex without spaces, "-" = empty)
//     reset                    blank flash, open, boot            -> boot counter
//     reboot                   open the same flash again, boot    -> boot counter (0 = failed)
//     frame CMD HEX NOW        oprx_frame                         -> reply hex or "-"
//     tick NOW | line | id | flags | dump | nonce CYC | stagedhas
// The flash simulator only clears bits on a write, counts operations, and can fail at operation k (a torn write or erase).
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#pragma GCC diagnostic ignored "-Wunused-function"
#include "../ble_provision_rx.h"

// ---------------------------------------------------------------- flash simulator
static uint8_t  fl[2 * OKS_SECTOR];
static unsigned ops, fail_at = 0xFFFFFFFFu, fail_mode;
static int      dead;           // power is gone: every further operation fails
static unsigned outside_calls;  // calls that reached the simulator outside the two sectors (must stay 0)
static unsigned reads_before_fail = 0xFFFFFFFFu; // read failure injection

static int in_range(uint32_t a, uint32_t n) {
    if (a < OKS_ADDR_A || a + n > OKS_ADDR_A + 2 * OKS_SECTOR) {
        outside_calls++;
        return 0;
    }
    return 1;
}

static int sim_read(void *c, uint32_t a, uint8_t *d, uint32_t n) {
    (void)c;
    if (!in_range(a, n) || dead) {
        return -1;
    }
    if (reads_before_fail != 0xFFFFFFFFu && reads_before_fail-- == 0) {
        return -1;
    }
    memcpy(d, fl + (a - OKS_ADDR_A), n);
    return 0;
}

static int sim_erase(void *c, uint32_t a) {
    (void)c;
    if (!in_range(a, OKS_SECTOR) || dead) {
        return -1;
    }
    if (ops++ == fail_at) {
        dead = 1;
        uint8_t *s = fl + (a - OKS_ADDR_A);
        if (fail_mode == 1) {
            memset(s, 0xFF, OKS_SECTOR / 2); // half erased, the rest as it was
        } else if (fail_mode == 2) {
            for (unsigned i = 0; i < OKS_SECTOR; i++) {
                s[i] = (uint8_t)(rand() & rand()); // garbage, bits only cleared
            }
        }
        return -1;
    }
    memset(fl + (a - OKS_ADDR_A), 0xFF, OKS_SECTOR);
    return 0;
}

static int sim_write(void *c, uint32_t a, const uint8_t *d, uint32_t n) {
    (void)c;
    if (!in_range(a, n) || dead) {
        return -1;
    }
    if (n % 8 || a % 8) {
        outside_calls += 1000; // an unaligned write would be refused by the real flash code
    }
    uint32_t m = n;
    if (ops++ == fail_at) {
        dead = 1;
        m    = fail_mode == 0 ? 0 : fail_mode == 1 ? n / 2 : n - 8; // nothing, half, all but the last 8 bytes
    }
    for (uint32_t i = 0; i < m; i++) {
        fl[a - OKS_ADDR_A + i] &= d[i];
    }
    return dead ? -1 : 0;
}

static const oks_flash_t SIM = {0, sim_read, sim_erase, sim_write};

// ---------------------------------------------------------------- checks
static unsigned checks, failed;
#define CHECK(c)                                                                \
    do {                                                                        \
        checks++;                                                               \
        if (!(c)) {                                                             \
            failed++;                                                           \
            if (failed < 30) printf("FAIL line %d: %s\n", __LINE__, #c);        \
        }                                                                       \
    } while (0)

static void key_of(uint8_t k[32], int seed) {
    for (int i = 0; i < 32; i++) {
        k[i] = (uint8_t)(seed * 37 + i * 11 + 5);
    }
}

static int flash_has(const uint8_t k[32]) {
    for (unsigned i = 0; i + 32 <= sizeof fl; i++) {
        if (!memcmp(fl + i, k, 32)) {
            return 1;
        }
    }
    return 0;
}

static void flash_blank(void) {
    memset(fl, 0xFF, sizeof fl);
    ops = 0, fail_at = 0xFFFFFFFFu, dead = 0, reads_before_fail = 0xFFFFFFFFu;
}

// ---------------------------------------------------------------- the power-failure scenario
// A script of operations. After each one that returned success the invariants are checked on the live object; when power fails
// (fail_at) the script stops, the flash is reopened as after a reset, and the invariants are checked against what may legally be there.
#define N_KEYS 4
static uint8_t keys[N_KEYS][32];

struct scn {
    uint32_t max_ret;    // highest boot counter ever returned
    int      key_now;    // index into keys of the key that must be present after a success, -1 = none
    int      key_before; // before the operation in progress (-1 none)
    int      key_after;  // after it
    int      in_op;
};

static void check_reopen(struct scn *s, int clean) {
    oks_t    o;
    int      e;
    unsigned sv_ops = ops, sv_fail = fail_at, sv_dead = dead;
    fail_at = 0xFFFFFFFFu, dead = 0;
    e = oks_open(&o, &SIM);
    CHECK(e == 0 && !o.fault);
    CHECK(o.boot >= s->max_ret); // never decreases
    int idx = -2;
    if (!o.has_key) {
        idx = -1;
    } else {
        for (int i = 0; i < N_KEYS; i++) {
            if (!memcmp(o.key, keys[i], 32)) {
                idx = i;
            }
        }
    }
    int cut = !clean && s->in_op;
    if (!cut) {
        CHECK(idx == s->key_now);
    } else {
        CHECK(idx == s->key_before || idx == s->key_after);
    }
    // a replaced or revoked key must be gone from the flash (the older sector is erased); the only other key that may be there is a new
    // one whose operation was cut before its commit
    for (int i = 0; i < N_KEYS; i++) {
        if (i != idx && flash_has(keys[i])) {
            CHECK(cut && i == s->key_after && idx == s->key_before);
        }
    }
    if (!clean) { // after a power failure: boot again and continue the numbering
        uint32_t b = oks_boot(&o);
        CHECK(b > s->max_ret && b == o.boot);
        s->max_ret = b;
        s->key_now = idx;
        s->in_op   = 0;
        CHECK(oks_open(&o, &SIM) == 0 && o.boot == b);
        CHECK(!o.has_key || idx >= 0);
    } else {
        ops = sv_ops, fail_at = sv_fail, dead = sv_dead;
    }
}

static unsigned run_script(unsigned fail, unsigned mode, int do_check) {
    struct scn s = {0, -1, -1, -1, 0};
    oks_t      o;
    flash_blank();
    fail_at = fail, fail_mode = mode;
    CHECK(oks_open(&o, &SIM) == 0 || dead);
    if (dead) {
        goto out;
    }
    for (int step = 1; step <= 170 && !dead; step++) {
        uint32_t b = oks_boot(&o);
        if (dead || !b) {
            break; // power failed or the flash refused
        }
        CHECK(b > s.max_ret);
        s.max_ret = b;
        if (step == 4 || step == 70 || step == 120 || step == 100) {
            int next = step == 4 ? 0 : step == 70 ? 1 : step == 120 ? 2 : -1;
            s.in_op = 1, s.key_before = s.key_now, s.key_after = next;
            int e = next < 0 ? oks_revoke(&o) : oks_set_key(&o, keys[next]);
            if (dead || e) {
                break;
            }
            s.in_op = 0, s.key_now = next;
            CHECK(next < 0 ? !o.has_key : (o.has_key && !memcmp(o.key, keys[next], 32)));
            if (do_check) {
                check_reopen(&s, 1); // a clean reopen after the operation, no writes
            }
        }
    }
out:
    if (do_check && dead) {
        check_reopen(&s, 0);
    }
    return ops;
}

static void selftest_power_fail(void) {
    for (int i = 0; i < N_KEYS; i++) {
        key_of(keys[i], i + 1);
    }
    unsigned total = run_script(0xFFFFFFFFu, 0, 1);
    CHECK(total > 150 && total < 400);
    for (unsigned mode = 0; mode < 3; mode++) {
        for (unsigned k = 0; k < total; k++) {
            run_script(k, mode, 1);
        }
    }
    CHECK(outside_calls == 0);
}

// A transient write error (power stays on): oks_boot reports 0, nothing is returned that is not stored, the store recovers after oks_open.
static void selftest_transient(void) {
    oks_t o;
    flash_blank();
    CHECK(oks_open(&o, &SIM) == 0);
    CHECK(oks_boot(&o) == 1);
    fail_at = ops + 0, fail_mode = 1;
    CHECK(oks_boot(&o) == 0 && o.fault);
    CHECK(oks_nonce(&o, 1, (uint8_t[8]){0}) == 0); // no key anyway; and a fault
    dead = 0, fail_at = 0xFFFFFFFFu;
    CHECK(oks_open(&o, &SIM) == 0 && !o.fault);
    CHECK(oks_boot(&o) == 2); // the torn slot was skipped, 2 was never returned before
    // read failures during open
    reads_before_fail = 5;
    CHECK(oks_open(&o, &SIM) != 0 && o.fault);
    reads_before_fail = 0xFFFFFFFFu;
    CHECK(oks_open(&o, &SIM) == 0 && !o.fault && o.boot == 2);
}

static void selftest_misc(void) {
    oks_t   o;
    uint8_t k[32], nd1[8], nd2[8], nd3[8], nd4[8];
    key_of(k, 9);
    // blank flash: new store, no key, counter starts at 1
    flash_blank();
    CHECK(oks_open(&o, &SIM) == 0 && !o.was_reset && !o.has_key && o.boot == 0 && oks_key(&o) == 0 && oks_id(&o) == 0);
    CHECK(oks_nonce(&o, 0, nd1) == 0); // no key, no boot counter: the radio stays off
    CHECK(oks_boot(&o) == 1 && oks_boot(&o) == 2);
    CHECK(oks_nonce(&o, 0, nd1) == 0); // still no key
    CHECK(oks_set_key(&o, k) == 0 && oks_has_key(&o) && oks_id(&o) == oks_key_id_of(k) && oks_key(&o) != 0);
    CHECK(flash_has(k));
    CHECK(oks_nonce(&o, 7, nd1) == 1 && oks_nonce(&o, 7, nd2) == 1);
    CHECK(memcmp(nd1, nd2, 8) != 0); // the connection counter differs
    // a new boot counter gives a different nonce even with the same connection number and cycle count
    CHECK(oks_open(&o, &SIM) == 0 && oks_nonce(&o, 7, nd3) == 0); // before oks_boot: refused
    CHECK(oks_boot(&o) == 3 && oks_nonce(&o, 7, nd3) == 1);
    CHECK(memcmp(nd1, nd3, 8) != 0);
    CHECK(oks_open(&o, &SIM) == 0 && oks_boot(&o) == 4 && oks_nonce(&o, 7, nd4) == 1 && memcmp(nd3, nd4, 8) != 0);
    // the counter survives a key replacement and a revoke
    uint8_t k2[32];
    key_of(k2, 10);
    CHECK(oks_set_key(&o, k2) == 0 && o.boot == 4 && !flash_has(k) && flash_has(k2));
    CHECK(oks_revoke(&o) == 0 && !o.has_key && !flash_has(k2) && o.boot == 4);
    CHECK(oks_open(&o, &SIM) == 0 && !o.has_key && o.boot == 4 && oks_boot(&o) == 5);
    // wrap-around of the sector log: 300 boots, the counter never skips back
    for (uint32_t i = 6; i < 306; i++) {
        CHECK(oks_boot(&o) == i);
    }
    CHECK(oks_open(&o, &SIM) == 0 && o.boot == 305);
    // a destroyed store (both sectors garbage): key and counter go away together and the reset is reported
    for (unsigned i = 0; i < sizeof fl; i++) {
        fl[i] = (uint8_t)(i * 7);
    }
    CHECK(oks_open(&o, &SIM) == 0 && o.was_reset && !o.has_key && o.boot == 0 && oks_boot(&o) == 1);
    // the radio can never carry the provisioning or presence commands
    for (int c = 0; c < 256; c++) {
        if (c == 0x68 || c == 0x69) {
            uint8_t m[8] = {(uint8_t)c, 0, 1, 1, 0, 0, 0, 0};
            CHECK(!ozw_cmd_allowed(m, 8) && !ozw_cmd_allowed(m, 3));
        }
    }
    // the flash functions refuse anything outside the two sectors
    uint8_t b[8];
    CHECK(oks_rd(&o, 0xFFA000, b, 8) != 0 && oks_rd(&o, 0xFFD000, b, 8) != 0 && oks_wr(&o, 0xFF0000, b, 8) != 0 && oks_er(&o, 0xFFD000) != 0 &&
          oks_er(&o, 0xFFB800) != 0 && oks_wr(&o, OKS_ADDR_A + 3, b, 8) != 0 && oks_wr(&o, OKS_ADDR_A, b, 7) != 0);
    CHECK(outside_calls == 0);
}

// ---------------------------------------------------------------- provisioning state machine
static void offer(uint8_t out[40], const uint8_t key[32], int bad_crc, int bad_id) {
    out[0] = 0, out[1] = 1;
    uint16_t id = oks_key_id_of(key) ^ (bad_id ? 1 : 0);
    out[2] = (uint8_t)(id >> 8), out[3] = (uint8_t)id;
    memcpy(out + 4, key, 32);
    uint32_t c = oks_crc32(out + 1, 35) ^ (bad_crc ? 1u : 0u);
    out[36] = (uint8_t)(c >> 24), out[37] = (uint8_t)(c >> 16), out[38] = (uint8_t)(c >> 8), out[39] = (uint8_t)c;
}

static uint8_t send(oprx_t *r, oks_t *o, uint32_t now, uint8_t cmd, const uint8_t *p, uint16_t n, uint8_t rep[OPRX_REPLY]) {
    memset(rep, 0xEE, OPRX_REPLY);
    return oprx_frame(r, o, now, cmd, p, n, rep) ? rep[2] : 0xFF;
}

static int has_bytes(const uint8_t *hay, unsigned n, const uint8_t *needle, unsigned m) {
    for (unsigned i = 0; i + m <= n; i++) {
        if (!memcmp(hay + i, needle, m)) {
            return 1;
        }
    }
    return 0;
}

static void selftest_prov(void) {
    oks_t   o;
    oprx_t  r;
    uint8_t k1[32], k2[32], f[40], rep[OPRX_REPLY], q[2] = {0, 2}, ab[2] = {0, 3};
    char    line[24];
    key_of(k1, 21);
    key_of(k2, 22);
    flash_blank();
    oks_open(&o, &SIM);
    oks_boot(&o);
    oprx_init(&r);
    // closed window: an OFFER is refused and changes nothing
    offer(f, k1, 0, 0);
    CHECK(send(&r, &o, 1000, 0x68, f, 40, rep) == OPRX_S_CLOSED && !o.has_key && !flash_has(k1));
    // a PC cannot open the window: a presence frame is a keyboard frame (the keyboard drops it); wrong shapes are ignored here as well
    const uint8_t pr1[3] = {0, 1, 1}, pr2[3] = {0, 1, 2}, bad1[3] = {0, 2, 1}, bad2[3] = {0, 1, 3}, bad3[2] = {0, 1};
    send(&r, &o, 1000, 0x69, bad1, 3, rep), send(&r, &o, 1000, 0x69, bad2, 3, rep), send(&r, &o, 1000, 0x69, bad3, 2, rep);
    CHECK(r.state == OPRX_IDLE);
    // normal flow
    oprx_line(&r, &o, line);
    CHECK(!strcmp(line, "NO KEY"));
    send(&r, &o, 2000, 0x69, pr1, 3, rep);
    CHECK(r.state == OPRX_OPEN);
    oprx_line(&r, &o, line);
    CHECK(!strncmp(line, "PAIR OPEN", 9));
    CHECK(send(&r, &o, 3000, 0x68, f, 39, rep) == OPRX_S_BAD);               // wrong length
    offer(f, k1, 1, 0);
    CHECK(send(&r, &o, 3000, 0x68, f, 40, rep) == OPRX_S_CRC && r.state == OPRX_OPEN);
    offer(f, k1, 0, 1);
    CHECK(send(&r, &o, 3000, 0x68, f, 40, rep) == OPRX_S_CRC && r.state == OPRX_OPEN);
    offer(f, k1, 0, 0);
    CHECK(send(&r, &o, 3000, 0x68, f, 40, rep) == OPRX_S_OK && r.state == OPRX_STAGED && (rep[3] & 4) && rep[6] == (uint8_t)(oks_key_id_of(k1) >> 8));
    CHECK(!has_bytes(rep, OPRX_REPLY, k1, 8));                                // no key bytes in a reply
    CHECK(!o.has_key && !flash_has(k1));                                      // nothing stored before the physical confirmation
    oprx_line(&r, &o, line);
    CHECK(!strncmp(line, "NEW KEY ", 8) && strlen(line) == 17);
    offer(f, k2, 0, 0);
    CHECK(send(&r, &o, 3100, 0x68, f, 40, rep) == OPRX_S_BUSY && !memcmp(r.staged, k1, 32)); // the first offer wins
    CHECK(send(&r, &o, 3200, 0x68, q, 2, rep) == OPRX_S_OK && !has_bytes(rep, OPRX_REPLY, k1, 4));
    send(&r, &o, 4000, 0x69, pr1, 3, rep); // the owner holds the chord: commit
    CHECK(r.state == OPRX_IDLE && o.has_key && !memcmp(oks_key(&o), k1, 32) && r.last == 1 && oprx_key_changed(&r) && !oprx_key_changed(&r));
    CHECK(flash_has(k1));
    CHECK(!has_bytes(r.staged, 32, k1, 8)); // the staged copy is wiped
    oprx_line(&r, &o, line);
    CHECK(!strncmp(line, "KEY ", 4) && strlen(line) == 8);
    // replay of the offer after the commit: the window is closed
    offer(f, k1, 0, 0);
    CHECK(send(&r, &o, 4100, 0x68, f, 40, rep) == OPRX_S_CLOSED);
    // replacing an existing key needs the same two physical steps
    send(&r, &o, 5000, 0x69, pr1, 3, rep);
    offer(f, k2, 0, 0);
    CHECK(send(&r, &o, 5100, 0x68, f, 40, rep) == OPRX_S_OK && !memcmp(oks_key(&o), k1, 32));
    CHECK(send(&r, &o, 5200, 0x68, ab, 2, rep) == OPRX_S_OK && r.state == OPRX_IDLE && !has_bytes(r.staged, 32, k2, 8)); // ABORT
    CHECK(send(&r, &o, 5300, 0x68, f, 40, rep) == OPRX_S_CLOSED);
    send(&r, &o, 6000, 0x69, pr1, 3, rep);
    CHECK(send(&r, &o, 6100, 0x68, f, 40, rep) == OPRX_S_OK);
    CHECK(send(&r, &o, 6000 + OPRX_OPEN_MS + 200, 0x68, q, 2, rep) == OPRX_S_OK && r.state == OPRX_IDLE && r.last == 3 && !memcmp(oks_key(&o), k1, 32)); // timeout
    CHECK(!has_bytes(r.staged, 32, k2, 8));
    send(&r, &o, 90000, 0x69, pr1, 3, rep);
    send(&r, &o, 90100, 0x68, f, 40, rep);
    send(&r, &o, 90200, 0x69, pr1, 3, rep); // commit the replacement
    CHECK(!memcmp(oks_key(&o), k2, 32) && !flash_has(k1) && flash_has(k2));
    // revoke: two holds
    send(&r, &o, 100000, 0x69, pr2, 3, rep);
    CHECK(r.state == OPRX_REVOKE && o.has_key);
    oprx_line(&r, &o, line);
    CHECK(!strncmp(line, "REVOKE ", 7));
    send(&r, &o, 100500, 0x69, pr1, 3, rep); // the other chord cancels
    CHECK(r.state == OPRX_IDLE && o.has_key);
    send(&r, &o, 101000, 0x69, pr2, 3, rep);
    send(&r, &o, 101000 + OPRX_REVOKE_MS + 1, 0x68, q, 2, rep);
    CHECK(r.state == OPRX_IDLE && o.has_key); // timed out
    send(&r, &o, 200000, 0x69, pr2, 3, rep);
    send(&r, &o, 200100, 0x69, pr2, 3, rep);
    CHECK(!o.has_key && !flash_has(k2) && r.last == 2 && oprx_key_changed(&r));
    send(&r, &o, 201000, 0x69, pr2, 3, rep); // revoke with no key: nothing to arm
    CHECK(r.state == OPRX_IDLE);
    // unknown ops and commands
    const uint8_t u1[2] = {0, 9}, u2[2] = {1, 2};
    CHECK(send(&r, &o, 300000, 0x68, u1, 2, rep) == OPRX_S_BAD && send(&r, &o, 300000, 0x68, u2, 2, rep) == OPRX_S_BAD &&
          send(&r, &o, 300000, 0x68, u1, 1, rep) == OPRX_S_BAD);
    // a flash fault during the commit reports "failed", keeps the old key and the radio is told to stay off
    send(&r, &o, 400000, 0x69, pr1, 3, rep);
    offer(f, k1, 0, 0);
    send(&r, &o, 400100, 0x68, f, 40, rep);
    ops = 0, fail_at = 0, fail_mode = 0;
    send(&r, &o, 400200, 0x69, pr1, 3, rep);
    CHECK(r.state == OPRX_IDLE && r.last == 4 && o.fault && !oprx_key_changed(&r));
    send(&r, &o, 400300, 0x68, q, 2, rep);
    CHECK((rep[3] & 16) && rep[8] == 4);
    oprx_line(&r, &o, line);
    CHECK(!strcmp(line, "KEY STORE FAULT"));
    dead = 0, fail_at = 0xFFFFFFFFu;
    CHECK(outside_calls == 0);
}

// The user's choice: kept over starts, new keys and full sectors; a power cut leaves the old or the new one, and never touches key or counter.
static void selftest_pref(void) {
    oks_t   o;
    uint8_t k[32], x[32];
    for (int i = 0; i < 32; i++) k[i] = (uint8_t)(i * 7 + 1), x[i] = (uint8_t)(i * 5 + 3);
    dead = 0, fail_at = 0xFFFFFFFFu;
    flash_blank();
    CHECK(oks_open(&o, &SIM) == 0 && o.pref == OKS_NOPREF && oks_set_pref(&o, 1) != 0); // before oks_boot: refused
    CHECK(oks_boot(&o) == 1 && oks_set_pref(&o, 1) == 0 && o.pref == 1 && o.boot == 1);
    uint8_t n = o.next;
    CHECK(oks_set_pref(&o, 1) == 0 && o.next == n); // the same again: nothing written
    CHECK(oks_open(&o, &SIM) == 0 && o.pref == 1 && o.boot == 1 && oks_boot(&o) == 2 && o.pref == 1);
    CHECK(oks_set_pref(&o, 0) == 0 && oks_set_key(&o, k) == 0 && o.pref == 0 && oks_open(&o, &SIM) == 0 && o.pref == 0 && o.boot == 2);
    for (uint32_t i = 0; i < 300; i++) { // over many full sectors
        if (i % 3 == 0) CHECK(oks_boot(&o) != 0);
        CHECK(oks_set_pref(&o, (uint8_t)(i & 1u)) == 0);
        uint32_t b = o.boot;
        CHECK(oks_open(&o, &SIM) == 0 && o.pref == (i & 1u) && o.boot == b && o.has_key && !memcmp(oks_key(&o), k, 32));
    }
    for (int mode = 0; mode < 3; mode++) {
        for (uint32_t cut = 0; cut < 400; cut++) {
            flash_blank();
            CHECK(oks_open(&o, &SIM) == 0 && oks_boot(&o) == 1 && oks_set_key(&o, k) == 0 && oks_set_pref(&o, 0) == 0);
            ops = 0, fail_at = cut, fail_mode = mode;
            uint8_t was = 0, now = 0;
            for (uint32_t i = 1; i < 130 && !dead; i++) {
                was = o.pref, now = (uint8_t)(i & 1u);
                (void)oks_set_pref(&o, now);
            }
            int cut_hit = dead;
            dead = 0, fail_at = 0xFFFFFFFFu;
            CHECK(oks_open(&o, &SIM) == 0 && o.boot == 1 && o.has_key && !memcmp(oks_key(&o), k, 32) && (o.pref == was || o.pref == now));
            CHECK(oks_boot(&o) == 2 && oks_set_key(&o, x) == 0);
            if (!cut_hit) break;
        }
    }
    CHECK(outside_calls == 0);
}

// ---------------------------------------------------------------- interpreter
static oks_t  io;
static oprx_t ip;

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

static int interpreter(void) {
    char line[2048];
    flash_blank();
    oks_open(&io, &SIM);
    oks_boot(&io);
    oprx_init(&ip);
    while (fgets(line, sizeof line, stdin)) {
        char    *w[8];
        int      nw = 0;
        uint8_t  b[1100];
        for (char *t = strtok(line, " \r\n"); t && nw < 8; t = strtok(0, " \r\n")) {
            w[nw++] = t;
        }
        if (!nw) {
            continue;
        }
        if (!strcmp(w[0], "reset")) {
            flash_blank();
            oks_open(&io, &SIM);
            oprx_init(&ip);
            printf("%u\n", oks_boot(&io));
        } else if (!strcmp(w[0], "reboot")) {
            oks_open(&io, &SIM);
            oprx_init(&ip);
            printf("%u\n", oks_boot(&io));
        } else if (!strcmp(w[0], "frame") && nw == 4) {
            uint8_t rep[OPRX_REPLY];
            int     n = hex2bin(w[2], b, sizeof b);
            uint16_t k = oprx_frame(&ip, &io, (uint32_t)strtoul(w[3], 0, 10), (uint8_t)strtoul(w[1], 0, 16), b, (uint16_t)n, rep);
            bin2hex(rep, k);
            printf("\n");
        } else if (!strcmp(w[0], "tick") && nw == 2) {
            oprx_tick(&ip, (uint32_t)strtoul(w[1], 0, 10));
            printf("%d\n", ip.state);
        } else if (!strcmp(w[0], "line")) {
            char t[24];
            oprx_line(&ip, &io, t);
            printf("%s\n", t);
        } else if (!strcmp(w[0], "id")) {
            printf("%04x\n", oks_id(&io));
        } else if (!strcmp(w[0], "flags")) {
            printf("%02x\n", oprx_flags(&ip, &io));
        } else if (!strcmp(w[0], "dump")) {
            bin2hex(fl, sizeof fl);
            printf("\n");
        } else if (!strcmp(w[0], "nonce") && nw == 2) {
            uint8_t nd[8];
            if (oks_nonce(&io, (uint32_t)strtoul(w[1], 0, 10), nd)) {
                bin2hex(nd, 8);
                printf(" boot=%u conn=%u\n", io.cur_boot, io.conn);
            } else {
                printf("refused\n");
            }
        } else if (!strcmp(w[0], "keyid") && nw == 2) {
            int n = hex2bin(w[1], b, 64);
            if (n == 32) {
                printf("%04x\n", oks_key_id_of(b));
            } else {
                printf("badlen\n");
            }
        } else if (!strcmp(w[0], "crc32") && nw == 2) {
            int n = hex2bin(w[1], b, sizeof b);
            printf("%08x\n", oks_crc32(b, (uint32_t)n));
        } else if (!strcmp(w[0], "samekey") && nw == 2) { // does the store hold exactly this key? (test helper, not a firmware feature)
            hex2bin(w[1], b, 64);
            printf("%d\n", oks_key(&io) && !memcmp(oks_key(&io), b, 32));
        } else {
            printf("?\n");
        }
        fflush(stdout);
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1], "selftest")) {
        selftest_misc();
        selftest_transient();
        selftest_prov();
        selftest_power_fail();
        selftest_pref();
        printf("OKS SELFTEST %u checks, %u failed\n", checks, failed);
        return failed ? 1 : 0;
    }
    return interpreter();
}
