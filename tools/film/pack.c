// SPDX-License-Identifier: GPL-3.0-or-later
// Packs a film for the keyboard's screen (format OZF1, docs/screen-films.md): raw 320 x 172 pictures, 3 bytes a pixel, in; a film out.
//   pack IN.rgb OUT.ozf FPS QUALITY [CHECK.rgb]     QUALITY: bigger = smaller film (the price of a byte in squared error), 60 is a good start
// The picture is cut into the panel's own lines: line 0 is x = 319, a line runs from y = 0 to 171. Four lines are a strip, 43 blocks of 4 x 4.
// gcc -O3 -march=native -fopenmp pack.c -o pack -lm
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
enum { W = 320, H = 172, BL = 43, ST = 80, NC = 256, NP = 256 };
// What a run of blocks is made of, with its first header byte and longest run (film.h has the same):
// kept as it is; the still; shifted from what the screen has; one colour; a new pair of colours or one of the last 256, with its own shape or one of the book's
// (wide: two blocks of one pair); two new pairs, one for two lines each, with their own shape; every pixel itself.
enum { SKIP, STILL, MOVE, PLAIN, NEWRAW, NEWCODE, OLDRAW, OLDCODE, OLDWIDE, HALVES, EXACT, KINDS };
static const char *NAME[KINDS] = {"kept", "still", "moved", "plain", "new+raw", "new+code", "old+raw", "old+code", "old+wide", "halves", "exact"};
static const uint8_t FIRST[KINDS] = {0x00, 0x30, 0x60, 0x80, 0x90, 0xB0, 0xC0, 0xE0, 0xE8, 0xF0, 0xF8}, LONG[KINDS] = {48, 48, 32, 16, 32, 16, 32, 8, 8, 8, 8};
typedef struct { uint16_t a, b; } pair;
static uint8_t (*src)[ST * 4][H][3];
static uint16_t still[ST * 4][H]; // what most of the film shows at each place, dithered
static uint16_t buf[ST * 4][H]; // the picture as the screen has it
static uint8_t  book[NC][16];
static int      frames;
static double   price; // of a byte
static const int WT[3] = {3, 5, 2};

static inline void rgb(uint16_t c, int *o) {
    int r = c >> 11, g = c >> 5 & 63, b = c & 31;
    o[0] = r << 3 | r >> 2, o[1] = g << 2 | g >> 4, o[2] = b << 3 | b >> 2;
}
static inline uint16_t q565(const float *c) {
    int r = (int)lrintf(c[0] * 31 / 255), g = (int)lrintf(c[1] * 63 / 255), b = (int)lrintf(c[2] * 31 / 255);
    r = r < 0 ? 0 : r > 31 ? 31 : r, g = g < 0 ? 0 : g > 63 ? 63 : g, b = b < 0 ? 0 : b > 31 ? 31 : b;
    return (uint16_t)(r << 11 | g << 5 | b);
}
// The four colours of a pair: a, (5a + 3b) / 8, (3a + 5b) / 8, b, each colour part cut off (as film.h does it)
static inline void four(pair p, uint16_t *o) {
    uint32_t a = (p.a | (uint32_t)p.a << 16) & 0x07E0F81Fu, b = (p.b | (uint32_t)p.b << 16) & 0x07E0F81Fu;
    uint32_t c = ((a * 5 + b * 3) >> 3) & 0x07E0F81Fu, d = ((a * 3 + b * 5) >> 3) & 0x07E0F81Fu;
    o[0] = p.a, o[1] = (uint16_t)(c | c >> 16), o[2] = (uint16_t)(d | d >> 16), o[3] = p.b;
}
static inline int dist(const uint8_t *s, const int *c) {
    int r = s[0] - c[0], g = s[1] - c[1], b = s[2] - c[2];
    return WT[0] * r * r + WT[1] * g * g + WT[2] * b * b;
}
typedef struct { int e[16][4]; } tab;
static void table(const uint8_t s[16][3], pair p, tab *t) {
    uint16_t c[4];
    four(p, c);
    for (int k = 0; k < 4; k++) {
        int v[3];
        rgb(c[k], v);
        for (int i = 0; i < 16; i++) t->e[i][k] = dist(s[i], v);
    }
}
static int raw_fit(const tab *t, uint8_t *ix) {
    int sum = 0;
    for (int i = 0; i < 16; i++) {
        int m = 0;
        for (int k = 1; k < 4; k++) if (t->e[i][k] < t->e[i][m]) m = k;
        if (ix) ix[i] = (uint8_t)m;
        sum += t->e[i][m];
    }
    return sum;
}
static int code_fit(const tab *t, int *best) {
    int m = 1 << 30;
    for (int c = 0; c < NC; c++) {
        int s = 0;
        for (int i = 0; i < 16; i++) s += t->e[i][book[c][i]];
        if (s < m) m = s, *best = c;
    }
    return m;
}
static pair fit_pair(const uint8_t s[16][3], int *out, uint8_t *ix) { // principal axis, then least squares, then small steps
    float m[3] = {0}, cv[3][3] = {{0}}, v[3] = {1, 1.2f, .9f};
    for (int i = 0; i < 16; i++) for (int c = 0; c < 3; c++) m[c] += s[i][c] / 16.f;
    for (int i = 0; i < 16; i++) for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) cv[a][b] += (s[i][a] - m[a]) * (s[i][b] - m[b]);
    for (int k = 0; k < 6; k++) {
        float n[3], l = 1e-6f;
        for (int a = 0; a < 3; a++) n[a] = cv[a][0] * v[0] + cv[a][1] * v[1] + cv[a][2] * v[2], l = fmaxf(l, fabsf(n[a]));
        for (int a = 0; a < 3; a++) v[a] = n[a] / l;
    }
    float l2 = v[0] * v[0] + v[1] * v[1] + v[2] * v[2] + 1e-9f, lo = 1e9f, hi = -1e9f;
    for (int i = 0; i < 16; i++) { float d = 0; for (int c = 0; c < 3; c++) d += (s[i][c] - m[c]) * v[c]; d /= l2; lo = fminf(lo, d), hi = fmaxf(hi, d); }
    float A[3], B[3];
    for (int c = 0; c < 3; c++) A[c] = m[c] + v[c] * lo, B[c] = m[c] + v[c] * hi;
    pair best = {q565(A), q565(B)};
    tab t; uint8_t id[16];
    table(s, best, &t);
    int e = raw_fit(&t, id);
    for (int round = 0; round < 3; round++) {
        static const float w[4] = {0, .375f, .625f, 1};
        float aa = 0, ab = 0, bb = 0, x[3] = {0}, y[3] = {0};
        for (int i = 0; i < 16; i++) { float q = w[id[i]], p = 1 - q; aa += p * p, ab += p * q, bb += q * q; for (int c = 0; c < 3; c++) x[c] += p * s[i][c], y[c] += q * s[i][c]; }
        float det = aa * bb - ab * ab;
        if (det < 1e-3f) break;
        for (int c = 0; c < 3; c++) A[c] = (x[c] * bb - y[c] * ab) / det + 1.2f, B[c] = (y[c] * aa - x[c] * ab) / det + 1.2f;
        pair n = {q565(A), q565(B)};
        table(s, n, &t);
        uint8_t j[16]; int f = raw_fit(&t, j);
        if (f >= e) break;
        e = f, best = n, memcpy(id, j, 16);
    }
    if (best.a > best.b) { pair n = {best.b, best.a}; table(s, n, &t); e = raw_fit(&t, id); best = n; }
    *out = e;
    if (ix) memcpy(ix, id, 16);
    return best;
}
static uint8_t *put; static size_t len, room;
static void byte(int b) { if (len == room) put = realloc(put, room = room * 2 + 1024); put[len++] = (uint8_t)b; }
static double count[KINDS]; static double bytes_of[KINDS];

static void block_of(uint8_t (*im)[H][3], int s, int k, uint8_t o[16][3]) { for (int l = 0; l < 4; l++) for (int i = 0; i < 4; i++) memcpy(o[l * 4 + i], im[s * 4 + l][k * 4 + i], 3); }
static int against(const uint8_t s[16][3], uint16_t (*in)[H], int line, int y) { int e = 0; for (int l = 0; l < 4; l++) for (int i = 0; i < 4; i++) { int v[3]; rgb(in[line + l][y + i], v); e += dist(s[l * 4 + i], v); } return e; }

static pair ring[NP]; static int ringn;
static uint8_t exact[ST][BL]; // blocks that must come out as they are, whatever it costs
static int frame_out(uint8_t (*im)[H][3], uint8_t (*was_im)[H][3], int intra) { // one picture against what the screen has; -> bytes
    size_t start = len;
    for (int i = 0; i < ST / 8; i++) byte(0);
    ringn = 0;
    // the best shift of every block, looked for in the picture before (the strips above are new by then: looked at again below)
    static int mv[ST][BL][8][2];
#pragma omp parallel for schedule(dynamic)
    for (int s = 0; s < ST; s++) for (int k = 0; !intra && k < BL; k++) {
        uint8_t o[16][3]; block_of(im, s, k, o); int be[8]; for (int q = 0; q < 8; q++) be[q] = 1 << 30, mv[s][k][q][0] = mv[s][k][q][1] = 0;
        for (int dl = -12; dl <= 12; dl++) for (int dy = -12; dy <= 12; dy++) {
            int L = s * 4 + dl, Y = k * 4 + dy; if (L < 0 || L > W - 4 || Y < 0 || Y > H - 4) continue;
            int e = 0; for (int l = 0; l < 4 && e < be[7]; l++) for (int i = 0; i < 4; i++) { int v[3]; rgb(buf[L + l][Y + i], v); e += dist(o[l * 4 + i], v); }
            if (e < be[7]) { int q = 7; while (q && be[q - 1] > e) { be[q] = be[q - 1]; mv[s][k][q][0] = mv[s][k][q - 1][0]; mv[s][k][q][1] = mv[s][k][q - 1][1]; q--; } be[q] = e; mv[s][k][q][0] = dl; mv[s][k][q][1] = dy; }
        }
    }
    for (int s = 0; s < ST; s++) {
        uint8_t o[BL][16][3]; uint16_t now[4][H]; struct { pair p, h[2]; int e, code, ecode, eh; uint8_t ix[16], hx[16]; } fresh[BL];
#pragma omp parallel for
        for (int k = 0; k < BL; k++) { block_of(im, s, k, o[k]); fresh[k].p = fit_pair(o[k], &fresh[k].e, fresh[k].ix); tab t; table(o[k], fresh[k].p, &t); fresh[k].ecode = code_fit(&t, &fresh[k].code);
            fresh[k].eh = 0; for (int n = 0; n < 2; n++) { uint8_t d[16][3], q[16]; int e; memcpy(d, o[k][n * 8], 24), memcpy(d + 8, o[k][n * 8], 24); fresh[k].h[n] = fit_pair(d, &e, q); fresh[k].eh += e / 2; memcpy(fresh[k].hx + n * 8, q, 8); } }
        size_t head = 0; int type = -1, run = 0, vl = 0, vy = 0, any = 0; size_t strip = len;
        for (int k = 0; k < BL;) {
            double J[KINDS]; for (int q = 0; q < KINDS; q++) J[q] = 1e18;
            const double lam = exact[s][k] ? 1e-4 : price;
#define HEAD(t) ((type == (t) && run < LONG[t]) ? 0. : 1.)
            if (!intra) J[SKIP] = against(o[k], buf, s * 4, k * 4) + lam * HEAD(SKIP);
            int same = !intra && was_im; for (int l = 0; same && l < 4; l++) same = !memcmp(im[s * 4 + l][k * 4], was_im[s * 4 + l][k * 4], 12);
            if (same) J[SKIP] = J[SKIP] * .5 - 6 * lam; // nothing changed here: drawing it again, only a little better, costs the screen time
            if (exact[s][k] && !intra && !against(o[k], buf, s * 4, k * 4)) J[SKIP] = -1e9; // right already: never draw it again, not even from the still
            J[STILL] = against(o[k], still, s * 4, k * 4) + lam * HEAD(STILL) - 1;
            int bl = 0, by = 0, stay = 0;
            if (!intra) {
                if (type == MOVE && run < LONG[MOVE]) { int L = s * 4 + vl, Y = k * 4 + vy; if (Y >= 0 && Y <= H - 4) { double j = against(o[k], buf, L, Y); if (j < J[MOVE]) J[MOVE] = j, bl = vl, by = vy, stay = 1; } }
                for (int q = 0; q < 8; q++) { int L = s * 4 + mv[s][k][q][0], Y = k * 4 + mv[s][k][q][1]; if (L < 0 || L > W - 4 || Y < 0 || Y > H - 4) continue; double j = against(o[k], buf, L, Y) + lam * 3; if (j < J[MOVE]) J[MOVE] = j, bl = mv[s][k][q][0], by = mv[s][k][q][1], stay = 0; }
            }
            float m[3] = {0}; for (int i = 0; i < 16; i++) for (int c = 0; c < 3; c++) m[c] += o[k][i][c] / 16.f;
            uint16_t plain = q565(m); int v[3], e = 0; rgb(plain, v); for (int i = 0; i < 16; i++) e += dist(o[k][i], v);
            J[PLAIN] = e + lam * (2 + HEAD(PLAIN));
            J[NEWRAW] = fresh[k].e + lam * (8 + HEAD(NEWRAW)); J[NEWCODE] = fresh[k].ecode + lam * (5 + HEAD(NEWCODE));
            uint16_t own[16]; int f0 = 0; for (int i = 0; i < 16; i++) { float c[3] = {o[k][i][0], o[k][i][1], o[k][i][2]}; own[i] = q565(c); rgb(own[i], v); f0 += dist(o[k][i], v); } J[EXACT] = f0 + lam * (32 + HEAD(EXACT));
            J[HALVES] = fresh[k].eh + lam * (12 + HEAD(HALVES));
            int have = ringn < NP ? ringn : NP, rb = 0, cb = 0, cc = 0, wb = 0, wc[2] = {0, 0}, top[12] = {0}, te[12] = {0}, tn = 0;
            for (int p = 0; p < have; p++) { tab t; table(o[k], ring[p], &t); int f = raw_fit(&t, 0); if (f + lam * (5 + HEAD(OLDRAW)) < J[OLDRAW]) J[OLDRAW] = f + lam * (5 + HEAD(OLDRAW)), rb = p;
                int q = tn < 12 ? tn++ : 12; if (q == 12) { if (f >= te[11]) continue; q = 11; } while (q && te[q - 1] > f) te[q] = te[q - 1], top[q] = top[q - 1], q--; te[q] = f; top[q] = p; }
            for (int q = 0; q < tn; q++) { tab t; int c = 0; table(o[k], ring[top[q]], &t); int f = code_fit(&t, &c); if (f + lam * (2 + HEAD(OLDCODE)) < J[OLDCODE]) J[OLDCODE] = f + lam * (2 + HEAD(OLDCODE)), cb = top[q], cc = c;
                if (k + 1 < BL && exact[s][k] == exact[s][k + 1]) { tab u; int d = 0; table(o[k + 1], ring[top[q]], &u); int g = code_fit(&u, &d); double j = (f + g + lam * (3 + HEAD(OLDWIDE))) / 2; if (j < J[OLDWIDE]) J[OLDWIDE] = j, wb = top[q], wc[0] = c, wc[1] = d; } }
            int b = 0; for (int q = 1; q < KINDS; q++) if (J[q] < J[b]) b = q;
            if (b != type || run >= LONG[b] || (b == MOVE && !stay)) { head = len; byte(FIRST[b]); type = b; run = 0; if (b == MOVE) { byte(bl & 255), byte(by & 255); vl = bl, vy = by; } bytes_of[b] += b == MOVE ? 3 : 1; }
            run++; put[head] = (uint8_t)(FIRST[b] + run - 1); count[b]++; if (b != SKIP) any = 1;
            size_t was = len; uint16_t c4[4]; uint8_t ix[2][16]; int wide = 1;
#define CODE(n, c) memcpy(ix[n], book[c], 16)
#define RAW() do { for (int l = 0; l < 4; l++) byte(ix[0][l * 4] | ix[0][l * 4 + 1] << 2 | ix[0][l * 4 + 2] << 4 | ix[0][l * 4 + 3] << 6); } while (0)
            pair p = {0, 0};
            if (b == SKIP) for (int l = 0; l < 4; l++) memcpy(&now[l][k * 4], &buf[s * 4 + l][k * 4], 8);
            else if (b == MOVE) for (int l = 0; l < 4; l++) memcpy(&now[l][k * 4], &buf[s * 4 + l + vl][k * 4 + vy], 8);
            else if (b == STILL) for (int l = 0; l < 4; l++) memcpy(&now[l][k * 4], &still[s * 4 + l][k * 4], 8);
            else if (b == EXACT) for (int i = 0; i < 16; i++) { now[i >> 2][k * 4 + (i & 3)] = own[i]; byte(own[i] & 255), byte(own[i] >> 8); }
            else if (b == HALVES) { memcpy(ix[0], fresh[k].hx, 16); for (int n = 0; n < 2; n++) { pair h = fresh[k].h[n]; uint16_t c[4]; four(h, c); byte(h.a & 255), byte(h.a >> 8), byte(h.b & 255), byte(h.b >> 8); for (int i = 0; i < 8; i++) now[n * 2 + (i >> 2)][k * 4 + (i & 3)] = c[ix[0][n * 8 + i]]; } RAW(); }
            else if (b == PLAIN) { byte(plain & 255), byte(plain >> 8); p.a = p.b = plain; memset(ix, 0, sizeof ix); }
            else {
                if (b == NEWRAW || b == NEWCODE) { p = fresh[k].p; byte(p.a & 255), byte(p.a >> 8), byte(p.b & 255), byte(p.b >> 8); ring[ringn++ % NP] = p; }
                if (b == NEWRAW) { memcpy(ix[0], fresh[k].ix, 16); RAW(); }
                if (b == NEWCODE) { byte(fresh[k].code); CODE(0, fresh[k].code); }
                if (b == OLDRAW) { tab t; p = ring[rb]; byte(rb); table(o[k], p, &t); raw_fit(&t, ix[0]); RAW(); }
                if (b == OLDCODE) { p = ring[cb]; byte(cb), byte(cc); CODE(0, cc); }
                if (b == OLDWIDE) { p = ring[wb]; byte(wb), byte(wc[0]), byte(wc[1]); CODE(0, wc[0]); CODE(1, wc[1]); wide = 2; }
            }
            if (b >= PLAIN && b < HALVES) { four(p, c4); for (int n = 0; n < wide; n++) for (int l = 0; l < 4; l++) for (int i = 0; i < 4; i++) now[l][(k + n) * 4 + i] = c4[ix[n][l * 4 + i]]; }
            bytes_of[b] += (double)(len - was); k += wide;
        }
        if (any) { put[start + s / 8] |= (uint8_t)(1 << (s & 7)); memcpy(buf[s * 4], now, sizeof now); } else len = strip;
    }
    return (int)(len - start);
}
static void make_still(void) {
    static const uint8_t B4[16] = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5};
#pragma omp parallel for
    for (int l = 0; l < W; l++) for (int y = 0; y < H; y++) {
        int best = 0, m = -1; // the picture whose colour here most others share
        for (int f = 0; f < frames; f += frames / 48 + 1) { int c = 0; for (int g = 0; g < frames; g += frames / 96 + 1) { int d = 0; for (int k = 0; k < 3; k++) d += abs(src[f][l][y][k] - src[g][l][y][k]); c += d < 8; } if (c > m) m = c, best = f; }
        float c[3], q = (B4[(y & 3) * 4 + ((W - 1 - l) & 3)] / 16.f - .47f) * .9f; for (int k = 0; k < 3; k++) c[k] = src[best][l][y][k] + q * (k == 1 ? 255.f / 63 : 255.f / 31);
        still[l][y] = q565(c);
    }
}
static void train(void) { // the 256 shapes blocks have most often, weighted by how much they show
    int n = 0, cap = 400000; uint8_t (*pt)[16] = malloc((size_t)cap * 16); float *wt = malloc((size_t)cap * 4); unsigned r = 1;
    for (int f = 0; f < frames; f += frames / 24 + 1) for (int s = 0; s < ST; s++) for (int k = 0; k < BL && n < cap; k++) {
        uint8_t o[16][3]; int e, a[3], b[3]; block_of(src[f], s, k, o); pair p = fit_pair(o, &e, pt[n]); rgb(p.a, a); rgb(p.b, b); float d = 0; for (int c = 0; c < 3; c++) d += WT[c] * (float)((a[c] - b[c]) * (a[c] - b[c]));
        if (d < 100) continue;
        wt[n++] = fminf(sqrtf(d), 200); }
    if (!n) { free(pt); free(wt); return; } // nothing but flat colour: no shape is ever needed
    float (*c)[16] = malloc(sizeof(float) * NC * 16); for (int i = 0; i < NC; i++) { r = r * 1103515245u + 12345u; int q = (int)((r >> 8) % (unsigned)n); for (int j = 0; j < 16; j++) c[i][j] = pt[q][j]; }
    int *own = malloc((size_t)n * 4);
    for (int round = 0; round < 24; round++) {
#pragma omp parallel for
        for (int i = 0; i < n; i++) { float m = 1e9f; for (int q = 0; q < NC; q++) { float d = 0; for (int j = 0; j < 16; j++) { float t = c[q][j] - pt[i][j]; d += t * t; } if (d < m) m = d, own[i] = q; } }
        static float sum[NC][16], w[NC]; memset(sum, 0, sizeof sum); memset(w, 0, sizeof w); for (int i = 0; i < n; i++) { w[own[i]] += wt[i]; for (int j = 0; j < 16; j++) sum[own[i]][j] += wt[i] * pt[i][j]; }
        for (int q = 0; q < NC; q++) if (w[q] > 0) for (int j = 0; j < 16; j++) c[q][j] = sum[q][j] / w[q]; else { r = r * 1103515245u + 12345u; int z = (int)((r >> 8) % (unsigned)n); for (int j = 0; j < 16; j++) c[q][j] = pt[z][j]; }
    }
    int most[NC], times[NC] = {0}; // the ones needed most come first: the screen has the first half in its fast memory
    for (int i = 0; i < n; i++) times[own[i]]++;
    for (int q = 0; q < NC; q++) { int i = q; for (; i && times[most[i - 1]] < times[q]; i--) most[i] = most[i - 1]; most[i] = q; }
    for (int q = 0; q < NC; q++) for (int j = 0; j < 16; j++) book[q][j] = (uint8_t)lrintf(c[most[q]][j]);
}
// The way back to the first picture. What comes after it was made for the first picture as the screen had it (begin), so exactly that one has to return.
// Repairing all small differences in the closing picture alone would change every strip at once, too much for the screen in one step. So the last pictures
// take some strips each: from its turn on, a block that stays as it is until the end already becomes the one of begin.
static uint16_t begin[ST * 4][H];
static uint16_t rest[ST][BL]; // from which picture on a block may become the one of begin
static int closing(void) { return frames / 3 < 16 ? frames / 3 : 16; }
static void plan_close(void) {
#pragma omp parallel for
    for (int s = 0; s < ST; s++) for (int k = 0; k < BL; k++) {
        uint8_t o[16][3]; block_of(src[0], s, k, o); int most = against(o, begin, s * 4, k * 4) * 3 / 2 + 16 * 30, i = frames, first = frames - closing();
        while (i > first) { block_of(src[i - 1], s, k, o); if (against(o, begin, s * 4, k * 4) > most) break; i--; }
        int turn = first + s * closing() / ST;
        rest[s][k] = (uint16_t)(i > turn ? i : turn);
    }
}
static void take_begin(int i) { // puts begin into picture i where it is due; i = frames: everywhere, into the first one
    for (int s = 0; s < ST; s++) for (int k = 0; k < BL; k++) {
        if (!(exact[s][k] = i >= rest[s][k])) continue;
        for (int l = 0; l < 4; l++) for (int y = 0; y < 4; y++) { int v[3]; rgb(begin[s * 4 + l][k * 4 + y], v); for (int c = 0; c < 3; c++) src[i % frames][s * 4 + l][k * 4 + y][c] = (uint8_t)v[c]; }
    }
}
static void w32(FILE *f, uint32_t v) { fwrite(&v, 4, 1, f); }
int main(int n, char **a) {
    if (n < 5) return fprintf(stderr, "pack IN.rgb OUT.ozf FPS QUALITY [CHECK.rgb]\n"), 1;
    FILE *f = fopen(a[1], "rb"); if (!f) return perror(a[1]), 1;
    fseek(f, 0, SEEK_END); long size = ftell(f); rewind(f); frames = (int)(size / (W * H * 3)); price = atof(a[4]);
    uint8_t *in = malloc(W * H * 3); src = malloc((size_t)frames * sizeof *src);
    for (int i = 0; i < frames && fread(in, W * H * 3, 1, f) == 1; i++) for (int l = 0; l < W; l++) for (int y = 0; y < H; y++) memcpy(src[i][l][y], in + (y * W + W - 1 - l) * 3, 3);
    fclose(f); make_still(); train();
    uint32_t *at = malloc(4 * (size_t)(frames + 2)); FILE *c = n > 5 ? fopen(a[5], "wb") : 0; double se = 0; int worst = 0; double low = 99;
    for (int i = 0; i <= frames; i++) { // the last one leads from the last picture back to the first
        at[i] = (uint32_t)len;
        if (i && i >= frames - closing()) take_begin(i);
        int b = frame_out(src[i % frames], i && i < frames ? src[i - 1] : 0, !i);
        if (!i) memcpy(begin, buf, sizeof buf), plan_close();
        if (i == frames && memcmp(begin, buf, sizeof buf)) return fprintf(stderr, "the film does not close\n"), 1;
        if (i && b > worst) worst = b; double e = 0;
        for (int l = 0; l < W; l++) for (int y = 0; y < H; y++) { int v[3]; rgb(buf[l][y], v); for (int k = 0; k < 3; k++) e += (v[k] - src[i % frames][l][y][k]) * (v[k] - src[i % frames][l][y][k]); }
        se += e; double p = 10 * log10(65025. / (e / (W * H * 3) + 1e-9)); if (p < low) low = p;
        if (c && i < frames) for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { int v[3]; rgb(buf[W - 1 - x][y], v); uint8_t o[3] = {(uint8_t)v[0], (uint8_t)v[1], (uint8_t)v[2]}; fwrite(o, 3, 1, c); }
    }
    at[frames + 1] = (uint32_t)len; if (c) fclose(c);
    while (len & 3) byte(0);
    f = fopen(a[2], "wb"); uint32_t top = 32 + W * H * 2 + NC * 4 + 4 * (uint32_t)(frames + 2);
    fwrite("OZF1", 4, 1, f); w32(f, top + (uint32_t)len); w32(f, W | H << 16); w32(f, (uint32_t)frames | (uint32_t)atoi(a[3]) << 16); w32(f, 32); w32(f, 32 + W * H * 2); w32(f, 32 + W * H * 2 + NC * 4); w32(f, (uint32_t)worst);
    fwrite(still, sizeof still, 1, f);
    for (int q = 0; q < NC; q++) for (int l = 0; l < 4; l++) fputc(book[q][l * 4] | book[q][l * 4 + 1] << 2 | book[q][l * 4 + 2] << 4 | book[q][l * 4 + 3] << 6, f);
    for (int i = 0; i < frames + 2; i++) w32(f, top + at[i]);
    fwrite(put, len, 1, f); fclose(f);
    printf("%s q=%g: %d pictures, %.2f MB, %.1f KB a picture (most %.1f), first %.1f KB, %.1f dB (worst %.1f)\n", a[2], price, frames, (top + len) / 1048576., (len - at[1]) / 1024. / frames, worst / 1024., at[1] / 1024., 10 * log10(65025. / (se / (frames + 1.) / (W * H * 3))), low);
    for (int q = 0; q < KINDS; q++) printf("  %-9s %5.1f %% of blocks, %6.2f KB a picture\n", NAME[q], 100. * count[q] / ((frames + 1.) * ST * BL), bytes_of[q] / 1024. / frames);
}
