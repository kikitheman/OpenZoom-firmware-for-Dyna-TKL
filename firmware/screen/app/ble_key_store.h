// SPDX-License-Identifier: GPL-3.0-or-later
// Key store and boot counter for the authenticated wireless link (docs/screen-bluetooth.md section 8.12).
// PURE C, NO HARDWARE ACCESS: flash is reached only through the three function pointers of oks_flash_t. DESIGNED AND HOST-TESTED
// ONLY (test/oks_host.c, with a flash simulator that fails at every single write and erase step). NOT included by screen.c yet, never run on a module.
//
// Where: two 4 KB sectors of the module's flash, 0xFFB000 (A) and 0xFFC000 (B). Both were blank in the owner's 16 MB backup (docs); they lie
// outside our firmware area 0..0x26000 (so a firmware update and the update tool's backup never touch or contain them), outside the animation
// and theme area (flash_store refuses everything outside 0x200000..0xFF0000), and outside the stock dial record (0xFFA000) and the old bond
// records (0xFFD000..0xFFF000). Every flash call made here is checked against these two sectors (oks_rd/oks_er/oks_wr).
//
// Layout: the two sectors are used as one log, one active at a time (the one whose header has the higher sequence number).
// A sector is 64 slots of 64 bytes (the flash writes in multiples of 8 bytes, V screen.c flash_store):
//   slot 0   header   : 48 | ver | 0 0 | seq(4 LE) | "OZKS" | FF.. | crc32(60 bytes) (LE)
//   slot 1.. records  : type | ver | key_id(2 LE) | value(4 LE) | key(32, only type 4B) | FF.. | crc32(60 bytes) (LE)
//                       type 4B = KEY (value = key serial), type 42 = BOOT (value = boot counter; byte 8 = a choice of the user that
//                       has nothing to do with the radio, FF = none: which page menu. Older firmware neither reads nor keeps it)
// A slot is BLANK (all FF), VALID (crc32 right, version 1) or BAD (anything else: a torn write; skipped, never trusted).
// Boot counter: oks_boot() appends one BOOT record per boot, reads it back, and only then returns the new value (so a value that
// was returned is on the flash, complete). about 60 boots per sector; when the sector is full the live records are copied to the other
// sector (header written LAST, so a power failure leaves the old sector active), then the old sector is erased. The counter
// therefore never decreases and a sector is erased once per 62 boots. The newest valid BOOT record wins; the maximum is used.
// Key: ONE KEY record per sector. Provisioning or revoking is a compaction into the other sector with the new key (or none) and
// the old sector is erased at once, so a replaced or revoked key does not stay in the flash. Power failure at any point leaves
// either the old key or the new key (never none, unless it was a revoke) and a counter that is at least as high as before.
// The store and the counter live and die together: if both sectors are destroyed the key is gone as well (was_reset), so a
// counter that restarts at 0 is never combined with an old key. The PC app must therefore always provision a NEW key (never resend
// an old one): see section 8.12.
//
// The key is never read back by any command: oks_key() is for the firmware's own HMAC calls (oks_nonce, wireless_auth.h).
#ifndef BLE_KEY_STORE_H
#define BLE_KEY_STORE_H
#include <stdint.h>
#include "wireless_auth.h" // HMAC-SHA-256 (key id, nonce)

#define OKS_ADDR_A 0xFFB000UL
#define OKS_ADDR_B 0xFFC000UL
#define OKS_SECTOR 4096u
#define OKS_SLOT 64u
#define OKS_SLOTS (OKS_SECTOR / OKS_SLOT)
#define OKS_VER 1u
#define OKS_T_HDR 0x48u
#define OKS_T_KEY 0x4Bu
#define OKS_T_BOOT 0x42u
#define OKS_NOPREF 0xFFu

#define OKS_OK 0
#define OKS_E_FLASH (-1)
#define OKS_E_ARG (-2)
#define OKS_E_NOKEY (-3)
#define OKS_E_FAULT (-4)

// read: copy n bytes (any alignment). erase: one whole sector at addr (4 KB aligned). write: n a multiple of 8, addr 8-aligned, only
// clears bits (the real flash cannot set a bit without an erase). All return 0 on success. The implementation must run what it needs from RAM.
typedef struct {
    void *ctx;
    int (*read)(void *ctx, uint32_t addr, uint8_t *dst, uint32_t n);
    int (*erase)(void *ctx, uint32_t addr);
    int (*write)(void *ctx, uint32_t addr, const uint8_t *src, uint32_t n);
} oks_flash_t;

typedef struct {
    const oks_flash_t *fl;
    uint32_t seq;      // generation of the active sector
    uint32_t boot;     // highest valid boot counter on the flash
    uint32_t kgen;     // serial of the stored key
    uint32_t cur_boot; // the counter value of THIS boot (0 until oks_boot succeeded)
    uint32_t conn;     // connections started in this boot (RAM)
    uint16_t key_id;
    uint8_t  act;      // 0 = sector A, 1 = sector B
    uint8_t  next;     // next free slot in the active sector (OKS_SLOTS = full)
    uint8_t  has_key;
    uint8_t  fault;    // sticky: a flash operation failed; the caller keeps the radio off
    uint8_t  was_reset;
    uint8_t  pref;     // the user's choice, OKS_NOPREF = none
    uint8_t  key[32];  // RAM copy of the key, for the firmware's own use only
} oks_t;

static inline uint32_t oks_crc32(const uint8_t *p, uint32_t n) { // IEEE, reflected, as zlib
    uint32_t c = 0xFFFFFFFFu;
    while (n--) {
        c ^= *p++;
        for (uint32_t k = 0; k < 8u; k++) {
            c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
        }
    }
    return ~c;
}

static inline void oks_p32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)v, p[1] = (uint8_t)(v >> 8), p[2] = (uint8_t)(v >> 16), p[3] = (uint8_t)(v >> 24);
}

static inline uint32_t oks_g32(const uint8_t *p) {
    return (uint32_t)p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}

// ---- the only way to the flash: bounded to the two sectors
static inline uint32_t oks_base(unsigned idx) {
    return idx ? OKS_ADDR_B : OKS_ADDR_A;
}

static inline int oks_inside(uint32_t addr, uint32_t n) {
    return (addr >= OKS_ADDR_A && n <= 2u * OKS_SECTOR && addr + n <= OKS_ADDR_A + 2u * OKS_SECTOR && addr + n >= addr);
}

static inline int oks_rd(const oks_t *o, uint32_t addr, uint8_t *dst, uint32_t n) {
    return (oks_inside(addr, n) && o->fl->read(o->fl->ctx, addr, dst, n) == 0) ? 0 : OKS_E_FLASH;
}

static inline int oks_er(const oks_t *o, uint32_t addr) {
    return ((addr == OKS_ADDR_A || addr == OKS_ADDR_B) && o->fl->erase(o->fl->ctx, addr) == 0) ? 0 : OKS_E_FLASH;
}

static inline int oks_wr(const oks_t *o, uint32_t addr, const uint8_t *src, uint32_t n) {
    return (oks_inside(addr, n) && (addr & 7u) == 0 && (n & 7u) == 0 && o->fl->write(o->fl->ctx, addr, src, n) == 0) ? 0 : OKS_E_FLASH;
}

// ---- slots
static inline void oks_build(uint8_t s[OKS_SLOT], uint8_t type, uint16_t kid, uint32_t val, const uint8_t *key) {
    for (uint32_t i = 0; i < OKS_SLOT; i++) {
        s[i] = 0xFF;
    }
    s[0] = type;
    s[1] = (uint8_t)OKS_VER;
    s[2] = (uint8_t)kid, s[3] = (uint8_t)(kid >> 8);
    oks_p32(s + 4, val);
    if (type == OKS_T_HDR) {
        s[2] = s[3] = 0;
        s[8] = 'O', s[9] = 'Z', s[10] = 'K', s[11] = 'S';
    }
    if (key) {
        for (uint32_t i = 0; i < 32u; i++) {
            s[8 + i] = key[i];
        }
    }
    oks_p32(s + 60, oks_crc32(s, 60));
}

static inline void oks_build_boot(uint8_t s[OKS_SLOT], uint32_t boot, uint8_t pref) {
    oks_build(s, OKS_T_BOOT, 0, boot, 0);
    s[8] = pref;
    oks_p32(s + 60, oks_crc32(s, 60));
}

#define OKS_BLANK 0
#define OKS_VALID 1
#define OKS_BAD 2
static inline int oks_class(const uint8_t s[OKS_SLOT]) {
    uint8_t all = 0xFF;
    for (uint32_t i = 0; i < OKS_SLOT; i++) {
        all &= s[i];
    }
    if (all == 0xFF) {
        return OKS_BLANK;
    }
    return (s[1] == OKS_VER && oks_crc32(s, 60) == oks_g32(s + 60)) ? OKS_VALID : OKS_BAD;
}

struct oks_scan {
    uint32_t seq, boot, kgen;
    uint16_t key_id;
    uint8_t  pref, hdr, has_key, nonblank_after, last; // last = index of the last non-blank slot (0 = none after the header)
    uint8_t  key[32];
};

static inline int oks_scan_sector(const oks_t *o, unsigned idx, struct oks_scan *r) {
    uint8_t s[OKS_SLOT];
    uint8_t blank_sector = 1;
    uint8_t *z = (uint8_t *)r;
    for (uint32_t i = 0; i < sizeof *r; i++) {
        z[i] = 0;
    }
    r->pref = OKS_NOPREF;
    for (uint32_t i = 0; i < OKS_SLOTS; i++) {
        if (oks_rd(o, oks_base(idx) + i * OKS_SLOT, s, OKS_SLOT)) {
            return OKS_E_FLASH;
        }
        int c = oks_class(s);
        if (c != OKS_BLANK) {
            blank_sector = 0;
        }
        if (i == 0) {
            r->hdr = (c == OKS_VALID && s[0] == OKS_T_HDR && s[8] == 'O' && s[9] == 'Z' && s[10] == 'K' && s[11] == 'S');
            r->seq = oks_g32(s + 4);
            continue;
        }
        if (c != OKS_BLANK) {
            r->last = (uint8_t)i;
        }
        if (c == OKS_VALID && s[0] == OKS_T_BOOT && oks_g32(s + 4) >= r->boot && oks_g32(s + 4) != 0xFFFFFFFFu) {
            r->boot = oks_g32(s + 4); // the same number again: only the choice changed
            r->pref = s[8];
        } else if (c == OKS_VALID && s[0] == OKS_T_KEY && (!r->has_key || oks_g32(s + 4) > r->kgen)) {
            r->has_key = 1;
            r->kgen    = oks_g32(s + 4);
            r->key_id  = (uint16_t)(s[2] | s[3] << 8);
            for (uint32_t k = 0; k < 32u; k++) {
                r->key[k] = s[8 + k];
            }
        }
    }
    r->nonblank_after = !blank_sector;
    return 0;
}

// Erases a sector and checks that it reads back blank.
static inline int oks_erase_checked(const oks_t *o, unsigned idx) {
    uint8_t s[OKS_SLOT];
    if (oks_er(o, oks_base(idx))) {
        return OKS_E_FLASH;
    }
    for (uint32_t i = 0; i < OKS_SLOTS; i++) {
        if (oks_rd(o, oks_base(idx) + i * OKS_SLOT, s, OKS_SLOT) || oks_class(s) != OKS_BLANK) {
            return OKS_E_FLASH;
        }
    }
    return 0;
}

// Writes one 64-byte slot and reads it back; any difference is an error (the slot is then consumed by the caller).
static inline int oks_put(const oks_t *o, unsigned idx, uint32_t slot, const uint8_t s[OKS_SLOT]) {
    uint8_t back[OKS_SLOT];
    if (oks_wr(o, oks_base(idx) + slot * OKS_SLOT, s, OKS_SLOT) || oks_rd(o, oks_base(idx) + slot * OKS_SLOT, back, OKS_SLOT)) {
        return OKS_E_FLASH;
    }
    for (uint32_t i = 0; i < OKS_SLOT; i++) {
        if (back[i] != s[i]) {
            return OKS_E_FLASH;
        }
    }
    return 0;
}

static inline void oks_zero(void *p, uint32_t n) {
    volatile uint8_t *q = (volatile uint8_t *)p;
    while (n--) {
        *q++ = 0;
    }
}

static inline int oks_hdr_put(const oks_t *o, unsigned idx, uint32_t seq) {
    uint8_t s[OKS_SLOT];
    oks_build(s, OKS_T_HDR, 0, seq, 0);
    return oks_put(o, idx, 0, s);
}

static inline uint8_t oks_newer(uint32_t a, uint32_t b) { // a is newer than b, wrap-safe
    return (int32_t)(a - b) > 0;
}

// 16-bit id of a key: the first two bytes of HMAC(K, "OZW1 keyid") (same as ble_link.key_id on the PC; shown as "KEY xxxx").
static inline uint16_t oks_key_id_of(const uint8_t key[32]) {
    uint8_t    t[32];
    ozw_hmac_t m;
    ozw_hmac_begin(&m, key, 32);
    ozw_hmac_add(&m, (const uint8_t *)"OZW1 keyid", 10);
    ozw_hmac_end(&m, t);
    return (uint16_t)(t[0] << 8 | t[1]);
}


// Loads the state from the flash (also used to resynchronise after a failed write). Repairs what a power failure left: if two sectors
// have valid headers the older one is erased (it may hold a replaced or revoked key). Does NOT change the boot counter.
static inline int oks_open(oks_t *o, const oks_flash_t *fl) {
    struct oks_scan sa, sb, *w;
    int             e;
    o->fl        = fl;
    o->conn      = 0;
    o->cur_boot  = 0;
    o->fault     = 0;
    o->was_reset = 0;
    o->pref      = OKS_NOPREF;
    if ((e = oks_scan_sector(o, 0, &sa)) || (e = oks_scan_sector(o, 1, &sb))) {
        o->fault = 1;
        return e;
    }
    if (sa.hdr && sb.hdr) {
        o->act = oks_newer(sb.seq, sa.seq) ? 1 : 0;
        if (oks_erase_checked(o, o->act ? 0 : 1)) {
            o->fault = 1;
            return OKS_E_FLASH;
        }
    } else if (sa.hdr || sb.hdr) {
        o->act = sb.hdr ? 1 : 0;
    } else {
        // nothing valid: a new store (both blank) or a destroyed one (key and counter are gone together)
        o->was_reset = (uint8_t)(sa.nonblank_after || sb.nonblank_after);
        if (oks_erase_checked(o, 0) || oks_hdr_put(o, 0, 1)) {
            o->fault = 1;
            return OKS_E_FLASH;
        }
        o->act = 0;
        sa.seq = 1, sa.boot = 0, sa.has_key = 0, sa.last = 0, sa.hdr = 1;
        oks_zero(o->key, 32);
        o->seq = 1, o->boot = 0, o->kgen = 0, o->has_key = 0, o->key_id = 0, o->next = 1;
        return 0;
    }
    w         = o->act ? &sb : &sa;
    o->seq    = w->seq;
    o->boot   = w->boot;
    o->kgen   = w->kgen;
    o->has_key = w->has_key;
    o->key_id = w->key_id;
    o->pref   = w->pref;
    o->next   = (uint8_t)(w->last + 1u);
    oks_zero(o->key, 32);
    for (uint32_t i = 0; w->has_key && i < 32u; i++) {
        o->key[i] = w->key[i];
    }
    oks_zero(w->key, 32);
    if (w->has_key && oks_key_id_of(o->key) != o->key_id) { // the stored id must match the key (cheap consistency check)
        oks_zero(o->key, 32);
        o->has_key = 0;
        o->fault   = 1;
        return OKS_E_FLASH;
    }
    return 0;
}
// Moves the live records into the other sector: the key (or none), then the boot counter, then the header (the commit point), then
// erases the old sector. key = 0: no key in the new sector. On any failure the state is reloaded from the flash.
static inline int oks_compact(oks_t *o, const uint8_t *key, uint16_t kid, uint32_t kgen) {
    unsigned tgt = o->act ? 0u : 1u;
    uint32_t slot = 1;
    uint8_t  s[OKS_SLOT];
    int      e = 0;
    if (oks_erase_checked(o, tgt)) {
        e = OKS_E_FLASH;
    }
    if (!e && key) {
        oks_build(s, OKS_T_KEY, kid, kgen, key);
        e = oks_put(o, tgt, slot++, s);
    }
    if (!e && o->boot) {
        oks_build_boot(s, o->boot, o->pref);
        e = oks_put(o, tgt, slot++, s);
    }
    if (!e) {
        e = oks_hdr_put(o, tgt, o->seq + 1u);
    }
    if (e) {
        oks_zero(s, sizeof s);
        const oks_flash_t *fl = o->fl;
        uint32_t           cb = o->cur_boot, cc = o->conn;
        oks_open(o, fl);
        o->cur_boot = cb, o->conn = cc, o->fault = 1;
        return e;
    }
    oks_zero(s, sizeof s);
    uint32_t old = o->act;
    o->act = (uint8_t)tgt;
    o->seq++;
    o->next = (uint8_t)slot;
    if (key) {
        for (uint32_t i = 0; i < 32u; i++) {
            o->key[i] = key[i];
        }
        o->has_key = 1, o->key_id = kid, o->kgen = kgen;
    } else {
        oks_zero(o->key, 32);
        o->has_key = 0, o->key_id = 0;
    }
    if (oks_erase_checked(o, (unsigned)old)) { // not fatal: the next oks_open erases the older sector
        o->fault = 1;
    }
    return 0;
}

// Call once per boot, early. Returns the new boot counter (1, 2, ...) only after the record is on the flash and read back, or 0 if the
// flash failed (then the radio must stay off). Never returns a value that is not stored; never returns a smaller one than before.
static inline uint32_t oks_boot(oks_t *o) {
    uint8_t  s[OKS_SLOT];
    uint32_t c;
    if (o->fault || o->boot >= 0xFFFFFFF0u) {
        return 0;
    }
    c = o->boot + 1u;
    if (o->next >= OKS_SLOTS && oks_compact(o, o->has_key ? o->key : 0, o->key_id, o->kgen)) {
        return 0;
    }
    oks_build_boot(s, c, o->pref);
    uint32_t slot = o->next++;
    if (oks_put(o, o->act, slot, s)) {
        o->fault = 1; // the slot is used up (maybe half written); a later call may try the next one after oks_open
        return 0;
    }
    o->boot     = c;
    o->cur_boot = c;
    return c;
}

// Keeps the user's choice: the boot record once more, with it. Only after oks_boot; nothing is written when it is stored already. A failed
// write uses the slot up and changes nothing else.
static inline int oks_set_pref(oks_t *o, uint8_t v) {
    uint8_t s[OKS_SLOT], was = o->pref;
    if (o->fault || !o->boot) {
        return OKS_E_FAULT;
    }
    if (v == was) {
        return 0;
    }
    o->pref = v;
    if (o->next >= OKS_SLOTS) {
        return oks_compact(o, o->has_key ? o->key : 0, o->key_id, o->kgen); // it fails: read again from the flash
    }
    oks_build_boot(s, o->boot, v);
    if (oks_put(o, o->act, o->next++, s)) {
        o->pref = was;
        return OKS_E_FLASH;
    }
    return 0;
}

// Stores a new key (compaction into the other sector; the old sector, with the old key, is erased). 32 bytes; the id is computed here.
static inline int oks_set_key(oks_t *o, const uint8_t key[32]) {
    if (!key) {
        return OKS_E_ARG;
    }
    return oks_compact(o, key, oks_key_id_of(key), o->kgen + 1u);
}

// Removes the key (and with it the old sector's copy).
static inline int oks_revoke(oks_t *o) {
    return oks_compact(o, 0, 0, o->kgen);
}

static inline int oks_has_key(const oks_t *o) {
    return o->has_key;
}

static inline uint16_t oks_id(const oks_t *o) {
    return o->has_key ? o->key_id : 0;
}

// For the firmware's own HMAC calls (oza_*, ozw_*) only. No command, reply, log or debug line may carry it.
static const uint8_t *oks_key(const oks_t *o) {
    return o->has_key ? o->key : 0;
}

// Device nonce for a new connection: HMAC(K, "OZW1 nonce2" | boot counter | connection counter | cycles)[0..8]. (boot, conn) never
// repeats for one key while the store lives, so the nonce does not repeat (up to a 64-bit truncation collision, about 2^-64 per pair of
// sessions); the cycle counter only adds unpredictability. Refuses (returns 0) without a key, without a stored boot counter, or after a fault.
static inline int oks_nonce(oks_t *o, uint32_t cycles, uint8_t out[OZW_NONCE]) {
    uint8_t    t[32], b[4];
    ozw_hmac_t m;
    if (!o->has_key || !o->cur_boot || o->fault || o->conn >= 0xFFFFFFF0u) {
        return 0;
    }
    o->conn++;
    ozw_hmac_begin(&m, o->key, 32);
    ozw_hmac_add(&m, (const uint8_t *)"OZW1 nonce2", 11);
    oks_p32(b, o->cur_boot);
    ozw_hmac_add(&m, b, 4);
    oks_p32(b, o->conn);
    ozw_hmac_add(&m, b, 4);
    oks_p32(b, cycles);
    ozw_hmac_add(&m, b, 4);
    ozw_hmac_end(&m, t);
    for (uint32_t i = 0; i < OZW_NONCE; i++) {
        out[i] = t[i];
    }
    return 1;
}

#endif
