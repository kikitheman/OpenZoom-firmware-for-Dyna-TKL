// Run: gcc -I../../firmware/qmk/keyboards/meletrix/zoom_dyna test_socd.c -o t && ./t
#include <assert.h>
#include <stdio.h>
#include "zd_socd_core.h"

// Walk a key sequence the way zd_socd.c does and return the host view after each event.
typedef struct { bool pa, pb; uint8_t last; } st_t;

static void ev(st_t *s, uint8_t mode, char key, bool down, bool *da, bool *db) {
    if (key == 'a') { s->pa = down; if (down) s->last = 1; }
    else            { s->pb = down; if (down) s->last = 2; }
    zd_socd_resolve(mode, s->pa, s->pb, s->last, da, db);
}

int main(void) {
    bool da, db;
    st_t s;

    // Off: both pass through.
    s = (st_t){0};
    ev(&s, ZD_SOCD_OFF, 'a', 1, &da, &db); ev(&s, ZD_SOCD_OFF, 'b', 1, &da, &db);
    assert(da && db);

    // Last input wins: a, then b -> only b; release b -> a again; release a -> none.
    s = (st_t){0};
    ev(&s, ZD_SOCD_LAST, 'a', 1, &da, &db); assert(da && !db);
    ev(&s, ZD_SOCD_LAST, 'b', 1, &da, &db); assert(!da && db);
    ev(&s, ZD_SOCD_LAST, 'b', 0, &da, &db); assert(da && !db);
    ev(&s, ZD_SOCD_LAST, 'a', 0, &da, &db); assert(!da && !db);
    // ... and b first, then a -> only a.
    ev(&s, ZD_SOCD_LAST, 'b', 1, &da, &db); assert(!da && db);
    ev(&s, ZD_SOCD_LAST, 'a', 1, &da, &db); assert(da && !db);
    ev(&s, ZD_SOCD_LAST, 'a', 0, &da, &db); assert(!da && db);

    // First input wins: a, then b -> still a; release a -> b takes over.
    s = (st_t){0};
    ev(&s, ZD_SOCD_FIRST, 'a', 1, &da, &db); assert(da && !db);
    ev(&s, ZD_SOCD_FIRST, 'b', 1, &da, &db); assert(da && !db);
    ev(&s, ZD_SOCD_FIRST, 'a', 0, &da, &db); assert(!da && db);
    ev(&s, ZD_SOCD_FIRST, 'b', 0, &da, &db); assert(!da && !db);

    // Neutral: both held = nothing; release one -> the other is sent.
    s = (st_t){0};
    ev(&s, ZD_SOCD_NEUTRAL, 'a', 1, &da, &db); assert(da && !db);
    ev(&s, ZD_SOCD_NEUTRAL, 'b', 1, &da, &db); assert(!da && !db);
    ev(&s, ZD_SOCD_NEUTRAL, 'a', 0, &da, &db); assert(!da && db);
    ev(&s, ZD_SOCD_NEUTRAL, 'b', 0, &da, &db); assert(!da && !db);

    // Stored block: version 2 keeps all four pairs; a version 1 block had its checksum in pair 4's second key.
    uint8_t blk[ZD_SOCD_BLOCK] = {'S', 2, 1, 1, 4, 7, 26, 22, 80, 79, 82, 81}, keys[8], mode;
    bool    on;
    blk[12] = zd_socd_sum(blk, 12);
    assert(zd_socd_unpack(blk, &mode, &on, keys) && on && keys[6] == 82 && keys[7] == 81);
    blk[1]  = 1;
    blk[11] = zd_socd_sum(blk, 11);
    assert(zd_socd_unpack(blk, &mode, &on, keys) && keys[4] == 80 && keys[5] == 79 && !keys[6] && !keys[7]);
    blk[5] ^= 1;
    assert(!zd_socd_unpack(blk, &mode, &on, keys));

    puts("socd: all tests passed");
    return 0;
}
