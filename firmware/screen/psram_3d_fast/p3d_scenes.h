// SPDX-License-Identifier: GPL-3.0-or-later
// Scene drawing of the 3D demo (docs/screen-psram.md section 9). No hardware access: psram_3d.c includes it for the module and
// host_render.c includes it on the PC to look at the pictures and to count the work. Own code, own maths, integers only
// (the screen module has no floating-point unit and no maths library).
//
// Three scenes, each draws ONE frame row by row into a line buffer in RAM and copies every finished row into the frame buffer in
// the PSRAM with 8-word bursts (as psram_fb2 does):
//   planet : the picture of psram_fb2 (reused unchanged from ../psram_fb2/psram_fb2_render.h), with a timer around every part.
//   torus  : a lit, spinning torus and a small icosphere flying through its hole, drawn from triangles. Scan-line renderer: the
//            triangles are sorted into per-row lists, every row is drawn from the triangles that cross it, with a Z-buffer that is
//            ONE row long (640 bytes of RAM). No Z-buffer and no triangle data in the PSRAM.
//   hole   : a black hole with a tilted accretion disk, built from a lens map. The map (what each pixel sees: which disk radius
//            and angle, for the direct and the once-around image) is computed ONCE at start-up by integrating light paths in
//            fixed point, stored in the PSRAM as a list of lit pixels and replayed every frame; stars are lensed per frame.
//
// The includer provides, before including this file: <stdint.h>, W, H, the font (as psram_fb2_render.h needs it), TEX,
//   burst_copy / burst_fill, ROW_HOOK(), CYC() (cycle counter or 0), FEED() (watchdog), HOLE_T, HOLE_ENT, HOLE_TAB (PSRAM areas).
#pragma once
#ifdef RAMCODE
#pragma GCC push_options // the RAM-code build is compiled for size (it has to fit in RAM); the drawing code stays at -O2
#pragma GCC optimize("O2")
#endif
#include "p3d_render.h"
#include "p3d_tables.h"

#ifndef CYC
#define CYC() 0u
#endif
#ifndef FEED
#define FEED() ((void)0)
#endif
#ifndef EV
#define EV(k, n) ((void)0) // event counter, only the PC model counts
#endif
enum { EV_PIX, EV_ZPASS, EV_TRIROW, EV_TRI, EV_VTX, EV_ENT, EV_ENTADD, EV_STARIMG, EV_PLANETPX, EV_NEV };

// ---- build options of psram_3d_fast (docs/screen-psram.md section 10). The host check uses the defaults below.
#ifndef INCEDGE
#define INCEDGE 1 // torus: edges stepped from row to row instead of recomputed (one division set per triangle, not per row)
#endif
#ifndef HOLEOPT
#define HOLEOPT 1 // hole: the entries of a row are fetched as ONE block (DMA if the platform has it) and decoded from RAM
#endif
#ifndef ROW_OUT
// Finished row y of the line buffer -> frame buffer at dst. The platform may copy by DMA (and swap line32); the default is the CPU.
#define ROW_OUT(y, dst) burst_copy((dst) + (uint32_t)(y) * (W / 2), line32, LINE_BLOCKS)
#endif
#ifndef ROW_END
#define ROW_END() ((void)0) // after the last row: the platform waits for the last row's transfer here
#endif
#ifndef ENT_FETCH
// Hole entries of one row: ENT_FETCH(b, src, n) starts reading n words into buffer b, ENT_WAIT(b) returns when they are there.
#define ENT_FETCH(b, src, n) burst_copy((volatile uint32_t *)ENT_BUF(b), (src), ((n) + 7u) / 8u)
#define ENT_WAIT(b) ((void)0)
#endif

// Time (cycle counter) per phase of the frame being drawn; the main loop adds these up per second.
enum { PH_CLR, PH_STR, PH_A, PH_B, PH_C, PH_D, PH_TXT, PH_CPY, PH_POL, NPH }; // the scene tables in psram_3d.c name A..D per scene
static uint32_t ph[NPH];
#define PH(k, t0) \
    do { \
        uint32_t _t = CYC(); \
        ph[k] += _t - (t0); \
        (t0) = _t; \
    } while (0)

// Scene-specific numbers shown on the screen (see the scene tables in psram_3d.c).
static uint32_t sinfo[4];

#if INCEDGE
#define ARENA_WORDS 1612 // 6,448 bytes: the torus keeps the state of its active triangles after its 3,888 bytes
#else
#define ARENA_WORDS 1056 // 4,224 bytes
#endif
static uint32_t arena32[ARENA_WORDS]; // shared by the scenes (only one runs at a time; every scene starts by laying it out)

static const uint32_t ones8[8] = {0xFFFFFFFFu, 0xFFFFFFFFu, 0xFFFFFFFFu, 0xFFFFFFFFu, 0xFFFFFFFFu, 0xFFFFFFFFu, 0xFFFFFFFFu, 0xFFFFFFFFu};

#define COS256(i) sin256[((i) + 64) & 255]
#define SIN256(i) sin256[(i) & 255]

RFN uint16_t add565(uint16_t a, uint16_t b) { // saturating add of two RGB565 colours
    uint32_t r = (a & 0xF800u) + (b & 0xF800u), g = (a & 0x07E0u) + (b & 0x07E0u), bl = (a & 0x001Fu) + (b & 0x001Fu);
    if (r > 0xF800u) {
        r = 0xF800u;
    }
    if (g > 0x07E0u) {
        g = 0x07E0u;
    }
    if (bl > 0x001Fu) {
        bl = 0x001Fu;
    }
    return (uint16_t)(r | g | bl);
}

// ---- HUD text: every text row is drawn from ONE item (looked up per row), and 5 x 7 text at scale 1 has a fast path.
// The items of the HUD never share a row (checked by the layout in psram_3d_fast.c).
static uint8_t hud_rowitem[H]; // item number + 1 that has pixels on this row, 0 = none

RFN void hud_index(const struct txt *items, int n) {
    for (int y = 0; y < H; y++) {
        hud_rowitem[y] = 0;
    }
    for (int k = 0; k < n; k++) {
        int h = 7 * items[k].sc;
        for (int ly = 0; ly < h; ly++) {
            int y = items[k].y + ly;
            if ((unsigned)y < (unsigned)H) {
                hud_rowitem[y] = (uint8_t)(k + 1);
            }
        }
    }
}

RFN void text_row_fast(int y, const struct txt *it) {
    if (it->sc != 1 || it->x < 0) {
        text_row(y, it);
        return;
    }
    int            ly  = y - it->y;
    uint16_t      *d   = rline + it->x, *end = rline + W - 5;
    const uint16_t col = it->col;
    for (const uint8_t *s = (const uint8_t *)it->s; *s && d < end; s++, d += 6) {
        uint32_t g = font_rows[gtab[*s & 127u]][ly];
        if (g) {
            if (g & 16u) {
                d[0] = col;
            }
            if (g & 8u) {
                d[1] = col;
            }
            if (g & 4u) {
                d[2] = col;
            }
            if (g & 2u) {
                d[3] = col;
            }
            if (g & 1u) {
                d[4] = col;
            }
        }
    }
}

#define HUD_ROW(y, items) \
    do { \
        uint32_t _k = hud_rowitem[y]; \
        if (_k) { \
            text_row_fast(y, &(items)[_k - 1]); \
        } \
    } while (0)

// ================================================================================================ planet (baseline, timed)
// The same drawing as render_frame() in psram_fb2_render.h, phase by phase. Phases: CLR line clear, STR stars, A moon, B planet,
// TXT text, CPY copy into the PSRAM, POL row hook (DMA polling).
RFN void planet_enter(void) {
    make_palette();
    sinfo[0] = sinfo[1] = sinfo[2] = sinfo[3] = 0;
}

RFN void planet_frame(uint32_t t_ms, volatile uint32_t *dst, const struct txt *items, int n_items) {
    uint32_t spin = (t_ms / 55u) & 255u;
    uint32_t phi  = (t_ms / 35u) & 255u;
    int      ms   = sin256[phi], mc = sin256[(phi + 64u) & 255u];
    int      mx   = PL_CX + ((ms * 118) >> 8), my = PL_CY - 6 + ((mc * 14) >> 8), mr = 11 + ((mc * 3) >> 8);
    uint32_t t    = CYC();
    (void)n_items;
    hud_index(items, n_items);
    stars_build(t_ms);
    PH(PH_STR, t);
    for (int y = 0; y < H; y++) {
        burst_fill((volatile uint32_t *)line32, zero8, LINE_BLOCKS);
        PH(PH_CLR, t);
        for (uint32_t s = st_head[y]; s != 0xFFu; s = st_next[s]) {
            rline[st_x[s]] = st_c[s];
        }
        PH(PH_STR, t);
        if (mc <= 0) {
            ball_row(y, mx, my, mr);
            PH(PH_A, t);
        }
        planet_row(y, spin);
        PH(PH_B, t);
        if (mc > 0) {
            ball_row(y, mx, my, mr);
            PH(PH_A, t);
        }
        HUD_ROW(y, items);
        PH(PH_TXT, t);
        ROW_OUT(y, dst);
        PH(PH_CPY, t);
        ROW_HOOK();
        PH(PH_POL, t);
    }
    ROW_END();
}

// ================================================================================================ torus + icosphere
//
// Pipeline per frame: (1) rotate and project the vertices (model -> camera -> screen, positions in 1/16 pixel), light them at the
// vertices (one diffuse and one specular term, Gouraud); (2) for every triangle: back-face test, sort its vertices by height, put
// it into the list of the row where it starts; (3) for every row, top to bottom: add the triangles that start here to the active
// list, drop those that ended, draw one horizontal span for each, with Z-test against a Z-line of 320 entries and colour
// interpolation, into the row's line buffer.
// Pixel centres are sampled and the spans are rounded the same way for both edges, so two triangles that share an edge neither
// leave a gap nor draw the pixel twice. Depth and intensity are interpolated linearly across the screen (not perspective-correct).
#define NU 16 // ring segments
#define NV 8  // tube segments
#define NTV (NU * NV)
#define NICO 42
#define NICOF 80
#define MAXV 176
#define MAXT 200
#define MAXACT 64
#define TNONE 0xFF
#define T_RING 56 // ring radius, model units (pixels at the camera distance ZCAM)
#define T_TUBE 24 // tube radius
#define BALL_R 15
#define SCX 212 // screen centre of the 3D scene (the text column is on the left)
#define SCY 96
#define FOC 330
#define ZCAM 360

struct vtx {
    int16_t x, y; // screen position in 1/16 pixel
    int16_t z;    // depth in 1/64 units
    uint8_t i, pad; // intensity 0..255
};
struct tri {
    uint8_t v[3]; // vertices, top to bottom
    uint8_t m;    // bit 0 material (colour ramp); bit 1 (INCEDGE): the long edge is the left one
    uint8_t y0, y1, next, ysw; // ysw (INCEDGE): first row below the middle vertex
};

static int16_t ico_p[NICO][3]; // icosphere: unit vectors, length 256
static uint8_t ico_f[NICOF][3];
static uint8_t ico_ready;

#define T_V ((struct vtx *)arena32)
#define T_T ((struct tri *)((uint8_t *)arena32 + MAXV * 8))
#define T_Z ((uint16_t *)((uint8_t *)arena32 + MAXV * 8 + MAXT * 8))
#define T_Z32 ((uint32_t *)((uint8_t *)arena32 + MAXV * 8 + MAXT * 8))
#define T_HEAD ((uint8_t *)arena32 + MAXV * 8 + MAXT * 8 + 640)
#define T_ACT ((uint8_t *)arena32 + MAXV * 8 + MAXT * 8 + 640 + 176)  // 64 bytes: the whole layout is 3,888 bytes

static uint32_t t_overflow, t_actmax;

RFN void ico_init(void) {
    static const int16_t base[12][3] = {{-135, 218, 0}, {135, 218, 0}, {-135, -218, 0}, {135, -218, 0}, {0, -135, 218}, {0, 135, 218},
                                        {0, -135, -218}, {0, 135, -218}, {218, 0, -135}, {218, 0, 135}, {-218, 0, -135}, {-218, 0, 135}};
    static const uint8_t faces[20][3] = {{0, 11, 5}, {0, 5, 1}, {0, 1, 7}, {0, 7, 10}, {0, 10, 11}, {1, 5, 9}, {5, 11, 4}, {11, 10, 2}, {10, 7, 6}, {7, 1, 8},
                                         {3, 9, 4}, {3, 4, 2}, {3, 2, 6}, {3, 6, 8}, {3, 8, 9}, {4, 9, 5}, {2, 4, 11}, {6, 2, 10}, {8, 6, 7}, {9, 8, 1}};
    int          nv = 12, nf = 0;
    uint8_t      mid[30][3]; // cache of the edge midpoints made so far: the two end vertices and the new vertex
    int          nm = 0;
    for (int i = 0; i < 12; i++) {
        for (int k = 0; k < 3; k++) {
            ico_p[i][k] = base[i][k];
        }
    }
    for (int f = 0; f < 20; f++) {
        uint8_t m3[3];
        for (int e = 0; e < 3; e++) {
            uint8_t a = faces[f][e], b = faces[f][(e + 1) % 3];
            int     found = -1;
            for (int k = 0; k < nm; k++) {
                if ((mid[k][0] == a && mid[k][1] == b) || (mid[k][0] == b && mid[k][1] == a)) {
                    found = mid[k][2];
                }
            }
            if (found < 0) {
                int s[3], l2 = 0;
                for (int k = 0; k < 3; k++) {
                    s[k] = ico_p[a][k] + ico_p[b][k];
                    l2 += s[k] * s[k];
                }
                int len = (int)isqrt_u((uint32_t)l2);
                for (int k = 0; k < 3; k++) {
                    ico_p[nv][k] = (int16_t)(s[k] * 256 / len);
                }
                mid[nm][0] = a;
                mid[nm][1] = b;
                mid[nm][2] = (uint8_t)nv;
                nm++;
                found = nv++;
            }
            m3[e] = (uint8_t)found;
        }
        const uint8_t *fa = faces[f];
        const uint8_t  nf4[4][3] = {{fa[0], m3[0], m3[2]}, {fa[1], m3[1], m3[0]}, {fa[2], m3[2], m3[1]}, {m3[0], m3[1], m3[2]}};
        for (int k = 0; k < 4; k++) {
            for (int c = 0; c < 3; c++) {
                ico_f[nf][c] = nf4[k][c];
            }
            nf++;
        }
    }
    ico_ready = 1;
}

// Colour ramps: ramp[i] for intensity 2 i. 0 = copper torus, 1 = blue-white ball. Stored in the planet's palette array.
RFN void ramp_make(uint16_t *r, uint32_t cr, uint32_t cg, uint32_t cb) {
    for (uint32_t i = 0; i < 128; i++) {
        uint32_t v = i * 2u;                  // 0..254
        uint32_t R = cr * v / 255u, G = cg * v / 255u, B = cb * v / 255u;
        if (v > 170u) { // highlight: towards white
            uint32_t w = (v - 170u) * 3u;
            R += (255u - R) * w / 255u;
            G += (255u - G) * w / 255u;
            B += (255u - B) * w / 255u;
        }
        r[i] = rgb565(R > 255u ? 255u : R, G > 255u ? 255u : G, B > 255u ? 255u : B);
    }
}

RFN void torus_enter(void) {
    if (!ico_ready) {
        ico_init();
    }
    ramp_make(pal, 255u, 128u, 52u);
    ramp_make(pal + 128, 90u, 150u, 255u);
    sinfo[0] = sinfo[1] = sinfo[2] = sinfo[3] = 0;
    t_overflow = t_actmax = 0;
}

// Rotation matrix (Q8) R = Rz(az) Ry(ay) Rx(ax), angles in 256ths of a turn.
RFN void rot_mat(int16_t *m, int ax, int ay, int az) {
    int sx = SIN256(ax), cx = COS256(ax), sy = SIN256(ay), cy = COS256(ay), sz = SIN256(az), cz = COS256(az);
    int sysx = (sy * sx) >> 8, sycx = (sy * cx) >> 8;
    m[0] = (int16_t)((cz * cy) >> 8);
    m[1] = (int16_t)(((cz * sysx) >> 8) - ((sz * cx) >> 8));
    m[2] = (int16_t)(((cz * sycx) >> 8) + ((sz * sx) >> 8));
    m[3] = (int16_t)((sz * cy) >> 8);
    m[4] = (int16_t)(((sz * sysx) >> 8) + ((cz * cx) >> 8));
    m[5] = (int16_t)(((sz * sycx) >> 8) - ((cz * sx) >> 8));
    m[6] = (int16_t)(-sy);
    m[7] = (int16_t)((cy * sx) >> 8);
    m[8] = (int16_t)((cy * cx) >> 8);
}

// Light (to the light, Q8, length 256) and half vector with the viewer: from the upper left, in front. z points away from the camera.
#define LIT_X (-115)
#define LIT_Y 141
#define LIT_Z (-179)
#define HAL_X (-62)
#define HAL_Y 77
#define HAL_Z (-236)

RFN void project(struct vtx *o, const int16_t *m, int px, int py, int pz, int nx, int ny, int nz) {
    int x  = (m[0] * px + m[1] * py + m[2] * pz) >> 8;
    int y  = (m[3] * px + m[4] * py + m[5] * pz) >> 8;
    int z  = (m[6] * px + m[7] * py + m[8] * pz) >> 8;
    int rx = (m[0] * nx + m[1] * ny + m[2] * nz) >> 8;
    int ry = (m[3] * nx + m[4] * ny + m[5] * nz) >> 8;
    int rz = (m[6] * nx + m[7] * ny + m[8] * nz) >> 8;
    int zc = z + ZCAM;
    o->x   = (int16_t)((SCX << 4) + (x * (FOC * 16)) / zc);
    o->y   = (int16_t)((SCY << 4) - (y * (FOC * 16)) / zc);
    o->z   = (int16_t)(zc * 64); // 1/64 units, up to about 480 * 64 = 30,720
    int dl = (rx * LIT_X + ry * LIT_Y + rz * LIT_Z) >> 8;
    int dh = (rx * HAL_X + ry * HAL_Y + rz * HAL_Z) >> 8;
    if (dl < 0) {
        dl = 0;
    }
    if (dh < 0) {
        dh = 0;
    }
    int s = dh;
    s     = (s * s) >> 8;
    s     = (s * s) >> 8;
    s     = (s * s) >> 8;
    s     = (s * s) >> 8; // (n.h)^16
    int v = 26 + ((dl * 165) >> 8) + ((s * 100) >> 8);
    o->i  = (uint8_t)(v > 255 ? 255 : v);
}

RFN void add_tri(int a, int b, int c, int m, int *ntri) {
    struct vtx *V = T_V;
    int         ax = V[a].x, ay = V[a].y;
    int         area = (V[b].x - ax) * (V[c].y - ay) - (V[c].x - ax) * (V[b].y - ay);
    if (area <= 0) { // back face (or edge-on)
        return;
    }
    int t = a, mi = b, bo = c, tmp;
    if (V[mi].y < V[t].y) {
        tmp = t;
        t   = mi;
        mi  = tmp;
    }
    if (V[bo].y < V[mi].y) {
        tmp = mi;
        mi  = bo;
        bo  = tmp;
    }
    if (V[mi].y < V[t].y) {
        tmp = t;
        t   = mi;
        mi  = tmp;
    }
    int y0 = (V[t].y + 7) >> 4, y1 = (V[bo].y + 7) >> 4;
    if (y0 < 0) {
        y0 = 0;
    }
    if (y1 > H) {
        y1 = H;
    }
    if (y1 <= y0) {
        return;
    }
    if (*ntri >= MAXT) {
        t_overflow++;
        return;
    }
    struct tri *p = T_T + *ntri;
    p->v[0]       = (uint8_t)t;
    p->v[1]       = (uint8_t)mi;
    p->v[2]       = (uint8_t)bo;
    p->m          = (uint8_t)m;
    p->y0         = (uint8_t)y0;
    p->y1         = (uint8_t)y1;
    p->ysw        = 0;
    p->next       = T_HEAD[y0];
    T_HEAD[y0]    = (uint8_t)*ntri;
    (*ntri)++;
}

// One horizontal span of one triangle on row y.
RFN void span_tri(const struct tri *tr, int y, uint16_t *cl, uint16_t *zl, uint32_t *tp) {
    const struct vtx *V  = T_V;
    const struct vtx *vt = V + tr->v[0], *vm = V + tr->v[1], *vb = V + tr->v[2];
    int               yc  = (y << 4) + 8;
    int               dyl = vb->y - vt->y;
    if (dyl <= 0) {
        return;
    }
    int fl = ((yc - vt->y) << 12) / dyl; // position along the long edge, Q12
    int xl = vt->x + (((vb->x - vt->x) * fl) >> 12);
    int zL = vt->z + (((vb->z - vt->z) * fl) >> 12);
    int iL = (vt->i << 8) + (((vb->i - vt->i) * 256 * fl) >> 12);
    const struct vtx *s0 = yc < vm->y ? vt : vm, *s1 = yc < vm->y ? vm : vb;
    int               dys = s1->y - s0->y;
    if (dys <= 0) {
        return;
    }
    int fs = ((yc - s0->y) << 12) / dys; // along the short edge
    int xr = s0->x + (((s1->x - s0->x) * fs) >> 12);
    int zR = s0->z + (((s1->z - s0->z) * fs) >> 12);
    int iR = (s0->i << 8) + (((s1->i - s0->i) * 256 * fs) >> 12);
    if (xl > xr) {
        int t;
        t  = xl;
        xl = xr;
        xr = t;
        t  = zL;
        zL = zR;
        zR = t;
        t  = iL;
        iL = iR;
        iR = t;
    }
    int p0 = (xl + 7) >> 4, p1 = (xr + 7) >> 4;
    if (p0 < 0) {
        p0 = 0;
    }
    if (p1 > W) {
        p1 = W;
    }
    if (p1 <= p0) {
        return;
    }
    int w  = xr - xl; // > 0 here: at least one pixel centre lies inside
    int q  = (p0 << 4) + 8 - xl; // distance from the left edge to the first pixel centre, 1/16 pixel
    int dz = ((zR - zL) * 16384) / w;   // per pixel, depth in 1/64 units with 10 fraction bits
    int di = ((iR - iL) * 4096) / w;    // per pixel, intensity (0..255) with 16 fraction bits (iL and iR are 8 fraction bits)
    int32_t z  = (int32_t)(((int64_t)zL << 10) + (((int64_t)dz * q) >> 4));
    int32_t ii = (int32_t)(((int64_t)iL << 8) + (((int64_t)di * q) >> 4));
    const uint16_t *ramp = pal + ((tr->m & 1u) ? 128 : 0);
    uint16_t       *cp = cl + p0, *zp = zl + p0;
    PH(PH_C, *tp);
    EV(EV_PIX, p1 - p0);
    for (int n = p1 - p0; n; n--) {
        uint32_t zz = (uint32_t)z >> 10;
        if (zz < *zp) {
            *zp = (uint16_t)zz;
            *cp = ramp[((uint32_t)ii >> 17) & 127u];
            EV(EV_ZPASS, 1);
        }
        zp++;
        cp++;
        z += dz;
        ii += di;
    }
    PH(PH_D, *tp); // the pixel loop is charged to PIX (psram_3d charged all but the last one of a row to EDG)
}

#if INCEDGE
// ---- incremental edges. Per triangle (once, when it becomes active): the slopes of its three edges and the plane gradients of depth
// and intensity. Per row: one add per edge value and the span. Positions: x in 1/16 pixel with 12 fraction bits, z in 1/64 units with 10,
// intensity 0..255 with 16. The long edge (top to bottom vertex) and the short edge (top to middle, then middle to bottom) are kept
// as "left" and "right" by which side the middle vertex is on. Only the left edge carries depth and intensity (the plane gradient gives
// the rest), so the right edge is x only. Differences to span_tri: depth and intensity come from the plane, not from the interpolation
// along the row, so the values differ by rounding (the picture is the same to the eye; docs/screen-psram.md section 10).
struct eact {
    int32_t xl, dxl, zl, dzl, il, dil, xr, dxr, dzp, dip; // 40 bytes
};
#define T_E ((struct eact *)((uint8_t *)arena32 + 3888)) // MAXACT x 40 = 2,560 bytes

// Slopes per row of the edge a -> b and its values at pixel-centre row height yc.
RFN void inc_edge(const struct vtx *a, const struct vtx *b, int yc, int need_zi, int32_t *x, int32_t *dx, int32_t *z, int32_t *dz, int32_t *i,
                  int32_t *di) {
    int dy = b->y - a->y;
    int d  = yc - a->y;
    if (dy <= 0) { // not used for a drawn row; keeps the values defined
        *x = a->x << 12;
        *dx = 0;
        if (need_zi) {
            *z = a->z << 10;
            *dz = 0;
            *i = a->i << 16;
            *di = 0;
        }
        return;
    }
    int32_t r  = (int32_t)(0x40000000 / dy); // 2^30 / dy: one division for all slopes of this edge
    int32_t sx = (int32_t)(((int64_t)(b->x - a->x) * r) >> 14); // (dx << 16) / dy
    *dx = sx;
    *x  = (a->x << 12) + (int32_t)(((int64_t)sx * d) >> 4);
    if (need_zi) {
        int32_t sz = (int32_t)(((int64_t)(b->z - a->z) * r) >> 16); // (dz << 14) / dy
        int32_t si = (int32_t)(((int64_t)((int)b->i - (int)a->i) * r) >> 10); // (di << 20) / dy
        *dz = sz;
        *di = si;
        *z  = (a->z << 10) + (int32_t)(((int64_t)sz * d) >> 4);
        *i  = (a->i << 16) + (int32_t)(((int64_t)si * d) >> 4);
    }
}

// The second part of the short edge, from the middle vertex down: values at row y.
RFN void inc_switch(const struct tri *tr, struct eact *e, int y) {
    const struct vtx *vm = T_V + tr->v[1], *vb = T_V + tr->v[2];
    int               yc = (y << 4) + 8;
    if (tr->m & 2u) { // long edge left: the short one is the right edge
        int32_t dz_, di_, z_, i_;
        inc_edge(vm, vb, yc, 0, &e->xr, &e->dxr, &z_, &dz_, &i_, &di_);
    } else {
        inc_edge(vm, vb, yc, 1, &e->xl, &e->dxl, &e->zl, &e->dzl, &e->il, &e->dil);
    }
}

RFN void inc_start(struct tri *tr, int y, struct eact *e) {
    const struct vtx *vt = T_V + tr->v[0], *vm = T_V + tr->v[1], *vb = T_V + tr->v[2];
    int               yc = (y << 4) + 8;
    int32_t           z_, dz_, i_, di_, xl, dxl, zl, dzl, il, dil;
    inc_edge(vt, vb, yc, 1, &xl, &dxl, &zl, &dzl, &il, &dil); // the long edge, at this row
    // the long edge at the height of the middle vertex: which side is it on, and the plane gradient
    int32_t dm  = vm->y - vt->y;
    int32_t xlm = (vt->x << 12) + (int32_t)(((int64_t)dxl * dm) >> 4);
    int32_t zlm = (vt->z << 10) + (int32_t)(((int64_t)dzl * dm) >> 4);
    int32_t ilm = (vt->i << 16) + (int32_t)(((int64_t)dil * dm) >> 4);
    int32_t w   = ((vm->x << 12) - xlm) >> 8; // from the long edge to the middle vertex, x in 1/256 pixel steps of 1/16 pixel (Q4)
    tr->m       = (uint8_t)((tr->m & 1u) | (xlm <= (vm->x << 12) ? 2u : 0u));
    e->dzp = e->dip = 0;
    if (w != 0) {
        int32_t r = 0x40000000 / w;
        int32_t g = (int32_t)(((int64_t)((vm->z << 10) - zlm) * r) >> 22);  // depth per pixel, Q10
        int32_t h = (int32_t)(((int64_t)((vm->i << 16) - ilm) * r) >> 22);  // intensity per pixel, Q16
        e->dzp    = g > (1 << 27) ? (1 << 27) : g < -(1 << 27) ? -(1 << 27) : g;
        e->dip    = h > (1 << 27) ? (1 << 27) : h < -(1 << 27) ? -(1 << 27) : h;
    }
    int sw = (vm->y + 7) >> 4;
    tr->ysw = (uint8_t)(sw > 255 ? 255 : sw < 0 ? 0 : sw);
    int second = y >= sw; // the middle vertex is above this row (flat top, or cut off by the screen's top)
    if (tr->m & 2u) {     // long edge left: left = long, right = short
        e->xl = xl;
        e->dxl = dxl;
        e->zl = zl;
        e->dzl = dzl;
        e->il = il;
        e->dil = dil;
        if (second) {
            inc_edge(vm, vb, yc, 0, &e->xr, &e->dxr, &z_, &dz_, &i_, &di_);
        } else {
            inc_edge(vt, vm, yc, 0, &e->xr, &e->dxr, &z_, &dz_, &i_, &di_);
        }
    } else {
        e->xr = xl;
        e->dxr = dxl;
        if (second) {
            inc_edge(vm, vb, yc, 1, &e->xl, &e->dxl, &e->zl, &e->dzl, &e->il, &e->dil);
        } else {
            inc_edge(vt, vm, yc, 1, &e->xl, &e->dxl, &e->zl, &e->dzl, &e->il, &e->dil);
        }
    }
}

// One span of an active triangle on row y; advances the edges to the next row.
RFN void span_inc(const struct tri *tr, struct eact *e, uint16_t *cl, uint16_t *zl, uint32_t *tp) {
    int32_t xl = e->xl >> 12, xr = e->xr >> 12, z0 = e->zl, i0 = e->il;
    e->xl += e->dxl;
    e->zl += e->dzl;
    e->il += e->dil;
    e->xr += e->dxr;
    int p0 = (xl + 7) >> 4, p1 = (xr + 7) >> 4;
    if (p0 < 0) {
        p0 = 0;
    }
    if (p1 > W) {
        p1 = W;
    }
    if (p1 <= p0) {
        return;
    }
    int     q  = (p0 << 4) + 8 - xl;
    int32_t dz = e->dzp, di = e->dip;
    int32_t z  = z0 + (int32_t)(((int64_t)dz * q) >> 4);
    int32_t ii = i0 + (int32_t)(((int64_t)di * q) >> 4);
    const uint16_t *ramp = pal + ((tr->m & 1u) ? 128 : 0);
    uint16_t       *cp = cl + p0, *zp = zl + p0;
    PH(PH_C, *tp);
    EV(EV_PIX, p1 - p0);
    for (int n = p1 - p0; n; n--) {
        uint32_t zz = (uint32_t)z >> 10;
        if (zz < *zp) {
            *zp = (uint16_t)zz;
            *cp = ramp[((uint32_t)ii >> 17) & 127u];
            EV(EV_ZPASS, 1);
        }
        zp++;
        cp++;
        z += dz;
        ii += di;
    }
    PH(PH_D, *tp);
}
#endif

// Phases: CLR line clear (colour line, Z-line, star dots), A vertices, B triangles (cull, sort, lists, star list), C edges (per row and
// triangle), D pixels, TXT text, CPY copy into the PSRAM, POL row hook.
RFN void torus_frame(uint32_t t_ms, volatile uint32_t *dst, const struct txt *items, int n_items) {
    int16_t  m[9];
    uint32_t t = CYC();
    hud_index(items, n_items);
    rot_mat(m, 26 + (SIN256(t_ms >> 5) >> 3), SIN256(t_ms >> 6) >> 4, (t_ms >> 6) & 255);
    struct vtx *V = T_V;
    for (int i = 0; i < NU; i++) {
        int ia = i * (256 / NU), ci = COS256(ia), si = SIN256(ia);
        for (int j = 0; j < NV; j++) {
            int ja = j * (256 / NV), cj = COS256(ja), sj = SIN256(ja);
            int a = (T_RING << 8) + T_TUBE * cj;
            project(V + i * NV + j, m, (a * ci) >> 16, (a * si) >> 16, (T_TUBE * sj) >> 8, (cj * ci) >> 8, (cj * si) >> 8, sj);
        }
    }
    int bz = (SIN256(t_ms >> 5) * 70) >> 8; // the ball flies up and down the axis of the torus, through the hole
    int bx = (SIN256(t_ms >> 7) * 8) >> 8;
    for (int k = 0; k < NICO; k++) {
        project(V + NTV + k, m, bx + ((ico_p[k][0] * BALL_R) >> 8), ((ico_p[k][1] * BALL_R) >> 8), bz + ((ico_p[k][2] * BALL_R) >> 8), ico_p[k][0],
                ico_p[k][1], ico_p[k][2]);
    }
    EV(EV_VTX, NTV + NICO);
    PH(PH_A, t);
    uint8_t *head = T_HEAD;
    for (int y = 0; y < H; y++) {
        head[y] = TNONE;
    }
    int ntri = 0;
    for (int i = 0; i < NU; i++) {
        int i1 = (i + 1) % NU;
        for (int j = 0; j < NV; j++) {
            int j1 = (j + 1) % NV;
            int a = i * NV + j, b = i1 * NV + j, c = i1 * NV + j1, d = i * NV + j1;
            add_tri(a, b, c, 0, &ntri);
            add_tri(a, c, d, 0, &ntri);
        }
    }
    for (int f = 0; f < NICOF; f++) {
        add_tri(NTV + ico_f[f][0], NTV + ico_f[f][1], NTV + ico_f[f][2], 1, &ntri);
    }
    EV(EV_TRI, ntri);
    sinfo[0] = (uint32_t)ntri;
    stars_build(t_ms);
    PH(PH_B, t);
    uint8_t *act = T_ACT;
    int      nact = 0;
    for (int y = 0; y < H; y++) {
        burst_fill((volatile uint32_t *)line32, zero8, LINE_BLOCKS);
        for (uint32_t s = st_head[y]; s != 0xFFu; s = st_next[s]) {
            rline[st_x[s]] = st_c[s];
        }
        for (uint32_t k = head[y]; k != TNONE; k = T_T[k].next) {
            if (nact < MAXACT) {
#if INCEDGE
                inc_start(T_T + k, y, T_E + nact);
#endif
                act[nact++] = (uint8_t)k;
            } else {
                t_overflow++;
            }
        }
        if ((uint32_t)nact > t_actmax) {
            t_actmax = (uint32_t)nact;
        }
        if (nact) {
            burst_fill((volatile uint32_t *)T_Z32, ones8, LINE_BLOCKS);
        }
        PH(PH_CLR, t);
        int i = 0;
        while (i < nact) {
            const struct tri *tr = T_T + act[i];
            if (y >= tr->y1) {
                act[i] = act[--nact];
#if INCEDGE
                T_E[i] = T_E[nact];
#endif
                continue;
            }
            EV(EV_TRIROW, 1);
#if INCEDGE
            if (y == tr->ysw && y != tr->y0) {
                inc_switch(tr, T_E + i, y);
            }
            span_inc(tr, T_E + i, rline, T_Z, &t);
#else
            span_tri(tr, y, rline, T_Z, &t);
#endif
            i++;
        }
        PH(PH_D, t);
        HUD_ROW(y, items);
        PH(PH_TXT, t);
        ROW_OUT(y, dst);
        PH(PH_CPY, t);
        ROW_HOOK();
        PH(PH_POL, t);
    }
    ROW_END();
    sinfo[1] = t_overflow;
    sinfo[2] = t_actmax;
}

// ================================================================================================ black hole
//
// Units: M = 1 (the mass; the horizon is at 2 M, the photon sphere at 3 M, the black disk of the shadow has radius 5.2 M),
// scale HOLE_PXM pixels per M. The camera looks from an angle HOLE_TH to the axis; the disk lies in the plane through the hole
// perpendicular to the axis, from HOLE_RIN to HOLE_ROUT.
// Light path of a pixel with impact parameter b: in the plane through the hole and the ray, with u = 1/r and the angle phi from the
// direction of the camera, u'' = -u + 3 M u^2 (Schwarzschild). Per b the equation is integrated once (leapfrog, 512 steps over one
// turn, fixed point), giving the table T[b][phi] = r (in 1/8 M, 0 = captured or escaped, 255 = far). The pixel's plane meets the
// disk at the angle phi_a (direct image) and at phi_a + half a turn (the image that went round the hole), where r is read from T.
// The disk position of the hit gives the azimuth, the radius and a brightness (radial fall-off, Doppler shift and beaming from the
// orbital speed, gravitational redshift); these do not change from frame to frame, so they are computed once into the entry.
// Every frame only the texture on the disk moves (rotating at the orbital rate, inner parts faster) and the stars are lensed.
#define HOLE_PXM 6   // pixels per M
#define HOLE_TH 54   // camera angle from the axis, 256ths of a turn (76 degrees)
#define HOLE_RIN 48  // inner edge, 1/8 M (6 M, the innermost stable orbit)
#define HOLE_ROUT 136 // outer edge, 1/8 M (17 M)
#define HOLE_CX 200  // centre of the hole on the screen; the map is mirrored left-right around it
#define HOLE_CY 88
#define HT_NB 129    // table columns: b = 0 .. 32 M in steps of 1/4 M
#define HT_NP 129    // table rows: phi = 0 .. one turn in 129 samples
#define HOLE_MAXENT 49152
#define HOLE_RSH 34  // shadow radius in pixels (stars inside it are hidden)
#define HOLE_RE 56   // radius of the lensing ring of the stars, pixels
#define NHS 56       // stars
#define HS_MAXIMG 112

#define HE_MAX 216 // HOLEOPT: entries per row the frame loop can hold (two buffers, in the area of H_TMP, which only the map build uses)
#define ENT_BUF(b) ((uint32_t *)arena32 + (b) * HE_MAX)
#define H_TMP ((uint32_t *)arena32)                                         // 512 entries (2,048 bytes), build only
#define H_ROWOFF ((uint16_t *)((uint8_t *)arena32 + 2048))                   // 172 x 2
#define H_ROWCNT ((uint16_t *)((uint8_t *)arena32 + 2392))
#define H_A ((uint8_t *)arena32 + 2736)                                      // two noise rings, 256 each
#define H_B ((uint8_t *)arena32 + 2992)
#define H_SA ((uint8_t *)arena32 + 3248)                                     // texture shift per radius, 64 each
#define H_SB ((uint8_t *)arena32 + 3312)
#define H_SX ((int16_t *)((uint8_t *)arena32 + 3376))                        // star images: x (224), y (112), colour (224), next (112)
#define H_SY ((uint8_t *)arena32 + 3600)
#define H_SC ((uint16_t *)((uint8_t *)arena32 + 3712))
#define H_SN ((uint8_t *)arena32 + 3936)
#define H_SH ((uint8_t *)arena32 + 4048)                                     // first image of each row (176)

static uint8_t  hole_built;
static uint32_t hole_nent, hole_nover;
static uint8_t  hole_prof[64]; // radial brightness, Q8 (stored as 0..255)
static uint8_t  hole_om[64];   // angular speed of the texture, per radius index

RFN int32_t atan_tab(uint32_t a) { // a = x * 4096, 0..4096; atan in turns * 65536
    uint32_t k = a >> 6, f = a & 63u;
    if (k >= 64u) {
        return atan_t[64];
    }
    return (int32_t)(atan_t[k] + (((uint32_t)(atan_t[k + 1] - atan_t[k]) * f) >> 6));
}

RFN int32_t atan_q12(int32_t q) { // atan of q / 4096, any q; turns * 65536, -16384 .. 16384
    uint32_t a = q < 0 ? (uint32_t)-q : (uint32_t)q;
    int32_t  r = a <= 4096u ? atan_tab(a) : 16384 - atan_tab((4096u * 4096u) / a);
    return q < 0 ? -r : r;
}

RFN uint32_t atan2_256(int32_t y, int32_t x) { // angle of (x, y) in 256ths of a turn
    uint32_t ax = (uint32_t)(x < 0 ? -x : x), ay = (uint32_t)(y < 0 ? -y : y);
    int32_t  a;
    if (ax == 0 && ay == 0) {
        return 0;
    }
    if (ay <= ax) {
        a = atan_tab((ay << 12) / ax);
    } else {
        a = 16384 - atan_tab((ax << 12) / ay);
    }
    if (x < 0) {
        a = 32768 - a;
    }
    if (y < 0) {
        a = 65536 - a;
    }
    return ((uint32_t)a >> 8) & 255u;
}

// T table: leapfrog integration of u'' = -u + 3 u^2 (u = 1/r in units of 1/M, Q24), h = 2 pi / 512 (Q16 = 804).
RFN void hole_build_T(void) {
    volatile uint8_t *T = HOLE_T;
    for (int kb = 0; kb < HT_NB; kb++) {
        uint32_t bq4 = kb ? (uint32_t)kb * 4u : 1u;
        int64_t  vh  = (int64_t)((1u << 28) / bq4); // du/dphi at the camera = 1 / b, Q24
        int64_t  u   = 0;
        int      dead = 0;
        uint8_t  col[HT_NP];
        for (int s = 0; s < 512; s++) {
            if (!(s & 3)) {
                int r = 0;
                if (!dead) {
                    if (u <= 0) {
                        r = 255; // at the camera: far
                    } else {
                        uint32_t rq = (1u << 27) / (uint32_t)u; // r in 1/8 M
                        r           = rq > 255u ? 255 : (int)rq;
                    }
                }
                col[s >> 2] = (uint8_t)r;
            }
            if (dead) {
                continue;
            }
            u += (vh * 804) >> 16;
            if (s > 0 && u <= 0) { // escaped to infinity again
                dead = 1;
                continue;
            }
            if (u >= (1 << 23)) { // inside 2 M: captured
                dead = 1;
                continue;
            }
            int64_t a = -u + (3 * u * u >> 24);
            vh += (a * 804) >> 16;
        }
        col[HT_NP - 1] = 0; // one full turn: not reached by a ray that went round once and some more
        for (int k = 0; k < HT_NP; k++) {
            T[kb * HT_NP + k] = col[k];
        }
        FEED();
    }
}

RFN int hole_lookup(uint32_t bq4, uint32_t phi) { // r in 1/8 M, 0 = none, 255 = far; phi in turns * 65536
    uint32_t kb = bq4 >> 2, fb = bq4 & 3u, kp = phi >> 9, fp = phi & 511u;
    if (kb >= HT_NB - 1) {
        return 255;
    }
    volatile uint8_t *T = HOLE_T;
    uint32_t a00 = T[kb * HT_NP + kp], a10 = T[(kb + 1) * HT_NP + kp], a01 = T[kb * HT_NP + kp + 1], a11 = T[(kb + 1) * HT_NP + kp + 1];
    if (!a00 || !a10 || !a01 || !a11) {
        return 0;
    }
    return (int)((((a00 * (4u - fb) + a10 * fb) * (512u - fp)) + ((a01 * (4u - fb) + a11 * fb) * fp)) >> 11);
}

RFN void hole_profile(void) { // brightness against radius, and the angular speed of the texture
    for (int ri = 0; ri < 64; ri++) {
        uint32_t rq  = HOLE_RIN + (uint32_t)ri * (HOLE_ROUT - HOLE_RIN) / 63u; // 1/8 M
        uint32_t rat = HOLE_RIN * 256u / rq;                                    // Rin / r, Q8
        uint32_t r15 = rat * isqrt_u(rat * 256u) >> 8;                          // (Rin / r)^1.5, Q8
        uint32_t p   = r15;
        uint32_t soft = 256u;
        if (ri < 5) {
            soft = (uint32_t)(ri + 1) * 256u / 6u; // inner edge fades in
        }
        if (ri > 50) {
            soft = (uint32_t)(63 - ri) * 256u / 13u; // outer edge fades out
        }
        hole_prof[ri] = (uint8_t)(p * soft >> 8 > 255u ? 255u : p * soft >> 8);
        hole_om[ri]  = (uint8_t)(r15 > 255u ? 255u : r15);
    }
}

RFN uint32_t hole_gain(int rq, int32_t bl) { // brightness of a disk point at radius rq (1/8 M); bl: orbital speed towards the camera, Q8
    int32_t beta = (int32_t)isqrt_u(524288u / (uint32_t)rq); // orbital speed, Q8
    int32_t dop  = ((256 - ((beta * beta) >> 9)) << 8) / (256 - bl);
    int32_t grv  = (int32_t)isqrt_u(65536u * (uint32_t)(rq - 16) / (uint32_t)rq); // sqrt(1 - 2 / r), Q8
    int32_t gt   = (dop * grv) >> 8;
    int32_t g3   = (gt * gt) >> 8; // intensity ~ (Doppler x redshift)^2, a mild beaming
    int     ri   = ((rq - HOLE_RIN) * 63) / (HOLE_ROUT - HOLE_RIN);
    int32_t gain = (hole_prof[ri] * g3) >> 8;
    return (uint32_t)(gain < 0 ? 0 : gain > 127 ? 127 : gain);
}

// One right-hand pixel (X2, Y2 are twice the offset from the centre in pixels, so they are odd; +X right, +Y up) and its mirror.
RFN void hole_pixel(int x, int xm, int32_t X2, int32_t Y2, uint32_t *n) {
    const int32_t s0 = SIN256(HOLE_TH), c0 = COS256(HOLE_TH);
    uint32_t      S  = (uint32_t)(X2 * X2 + Y2 * Y2);
    uint32_t      d  = isqrt_u(S);
    uint32_t      bq4 = isqrt_u(64u * S / (HOLE_PXM * HOLE_PXM));
    if (bq4 >= 4u * (HT_NB - 1) || d == 0) {
        return;
    }
    int32_t  ry = (Y2 * 4096) / (int32_t)d, rx = (X2 * 4096) / (int32_t)d;
    int32_t  q   = (s0 * ry) / c0;
    uint32_t phia = (uint32_t)(16384 + atan_q12(q));
    for (int k = 0; k < 2; k++) {
        uint32_t phi = phia + (k ? 32768u : 0u);
        int      rq  = hole_lookup(bq4, phi);
        if (rq < HOLE_RIN || rq > HOLE_ROUT) {
            continue;
        }
        int32_t sp = SIN256(phi >> 8), cp = COS256(phi >> 8);
        int32_t xd = cp * s0 - (((sp * ry) >> 12) * c0); // position on the disk plane, direction (Q16)
        int32_t yd = (sp * rx) >> 4;
        uint32_t psi = atan2_256(yd, xd);
        int32_t  beta = (int32_t)isqrt_u(524288u / (uint32_t)rq);
        int32_t  bl   = (-((beta * SIN256(psi)) >> 8) * s0) >> 8; // towards the camera, Q8; the mirrored pixel has the opposite sign
        uint32_t gR   = hole_gain(rq, bl), gL = hole_gain(rq, -bl);
        int      ri   = ((rq - HOLE_RIN) * 63) / (HOLE_ROUT - HOLE_RIN);
        uint32_t base = (uint32_t)ri << 24 | (k ? 1u << 30 : 0u);
        if (gR >= 3u && *n + 1 <= 512u) {
            H_TMP[(*n)++] = base | gR << 9 | psi << 16 | (uint32_t)x;
            EV(EV_ENT, 1);
        } else if (gR >= 3u) {
            hole_nover++;
        }
        if (gL >= 3u && *n + 1 <= 512u) {
            H_TMP[(*n)++] = base | gL << 9 | ((256u - psi) & 255u) << 16 | (uint32_t)xm;
            EV(EV_ENT, 1);
        } else if (gL >= 3u) {
            hole_nover++;
        }
    }
}

RFN void hole_build_map(void) {
    hole_build_T();
    hole_profile();
    volatile uint32_t *ent = HOLE_ENT;
    uint32_t           pos = 0;
    hole_nent = hole_nover = 0;
    for (int y = 0; y < H; y++) {
        uint32_t n = 0;
        int32_t  Y2 = 2 * (HOLE_CY - y) - 1;
        for (int x = HOLE_CX; x < W; x++) {
            hole_pixel(x, 2 * HOLE_CX - 1 - x, 2 * x + 1 - 2 * HOLE_CX, Y2, &n);
        }
        uint32_t pad = (n + 7u) & ~7u;
        for (uint32_t i = n; i < pad; i++) {
            H_TMP[i] = 0;
        }
#if HOLEOPT
        if (n > HE_MAX) { // the row buffers of the frame loop hold HE_MAX entries (the strongest row of this map has 206)
            hole_nover += n - HE_MAX;
            n   = HE_MAX;
            pad = (n + 7u) & ~7u;
        }
#endif
        if (pos + pad > HOLE_MAXENT) {
            hole_nover++;
            pad = n = 0;
        }
        if (pad) {
            burst_copy(ent + pos, H_TMP, pad / 8u);
        }
        H_ROWOFF[y] = (uint16_t)pos;
        H_ROWCNT[y] = (uint16_t)n;
        pos += pad;
        hole_nent += n;
        if (!(y & 3)) {
            FEED();
        }
    }
    volatile uint16_t *tab = HOLE_TAB; // keep the row table in the PSRAM: arena is shared with the other scenes
    for (int y = 0; y < H; y++) {
        tab[y]      = H_ROWOFF[y];
        tab[256 + y] = H_ROWCNT[y];
    }
    tab[512] = (uint16_t)(hole_nent & 0xFFFFu);
    tab[513] = (uint16_t)(hole_nent >> 16);
    hole_built = 1;
}

// Smooth periodic noise, 0..255, in 256 steps: sum of three octaves.
RFN void hole_noise(uint8_t *out, uint32_t seed) {
    int32_t v[3][32];
    for (int o = 0; o < 3; o++) {
        for (int k = 0; k < 32; k++) {
            v[o][k] = (int32_t)hash3((uint32_t)k, seed, (uint32_t)o + 1u);
        }
    }
    for (int x = 0; x < 256; x++) {
        int32_t acc = 0;
        for (int o = 0; o < 3; o++) {
            int cells = 4 << o; // 4, 8, 16 cells around the ring (index into the 32 values: stride)
            int pos   = x * cells;       // 0 .. 256 * cells
            int ix = pos >> 8, f = pos & 255;
            int a = v[o][ix % cells], b = v[o][(ix + 1) % cells];
            int s = smooth8(f);
            acc += (a + (((b - a) * s) >> 8)) >> (o + 1);
        }
        out[x] = (uint8_t)(acc > 255 ? 255 : acc);
    }
}

RFN void hole_enter(void) {
    hole_nover = 0;
    if (!hole_built) {
        hole_build_map();
    } else {
        volatile uint16_t *tab = HOLE_TAB;
        for (int y = 0; y < H; y++) {
            H_ROWOFF[y] = tab[y];
            H_ROWCNT[y] = tab[256 + y];
        }
        hole_nent = (uint32_t)tab[512] | ((uint32_t)tab[513] << 16);
        hole_profile();
    }
    hole_noise(H_A, 7u);
    hole_noise(H_B, 21u);
    for (int i = 0; i < 256; i++) { // temperature colours: black, red, orange, yellow, white
        int v = i;
        int r = v * 3 > 255 ? 255 : v * 3;
        int g = (v - 50) * 3;
        int b = (v - 120) * 3;
        pal[i] = rgb565((uint32_t)r, (uint32_t)(g < 0 ? 0 : g > 255 ? 255 : g), (uint32_t)(b < 0 ? 0 : b > 255 ? 255 : b));
    }
    sinfo[0] = hole_nent;
    sinfo[1] = hole_nover;
    sinfo[2] = sinfo[3] = 0;
}

// Phases: CLR line clear, STR stars (lensing and drawing), A map read (PSRAM -> RAM bursts), B disk pixels, TXT, CPY, POL.
RFN void hole_frame(uint32_t t_ms, volatile uint32_t *dst, const struct txt *items, int n_items) {
    uint32_t t = CYC();
    hud_index(items, n_items);
    // rotating texture: shift per radius
    for (int ri = 0; ri < 64; ri++) {
        H_SA[ri] = (uint8_t)(((uint32_t)hole_om[ri] * t_ms >> 12) + (uint32_t)ri * 3u);
        H_SB[ri] = (uint8_t)(((uint32_t)hole_om[ri] * t_ms * 3u >> 14) + (uint32_t)ri * 5u + 90u);
    }
    // lensed stars: each moves slowly sideways, the point-lens equation gives two images, one outside and one inside the ring
    int16_t  *sx = H_SX;
    uint8_t  *sy = H_SY;
    uint16_t *sc = H_SC;
    uint8_t  *sn = H_SN, *sh = H_SH;
    int       nimg = 0;
    for (int y = 0; y < H; y++) {
        sh[y] = 0xFF;
    }
    uint32_t seed = 0x2F6E2B1u;
    for (int k = 0; k < NHS; k++) {
        seed = seed * 1664525u + 1013904223u;
        int32_t  px  = (int32_t)((seed >> 8) % 640u);
        int32_t  py  = (int32_t)((seed >> 4) % 150u) - 75;
        uint32_t bri = 70u + ((seed >> 20) & 127u);
        uint32_t spd = 1u + ((seed >> 28) & 3u);
        int32_t  x0  = (int32_t)(((uint32_t)px + t_ms * spd / 64u) % 640u) - 320;
        // x0, py: source position in pixels from the hole centre
        uint32_t S = (uint32_t)(x0 * x0 + py * py);
        if (S < 16u) {
            continue;
        }
        uint32_t sq = isqrt_u((((S + 4u * HOLE_RE * HOLE_RE) << 12)) / S); // sqrt(1 + 4 RE^2 / S), Q6
        for (int im = 0; im < 2; im++) {
            int32_t kk = im ? (int32_t)(64 - (int32_t)sq) : (int32_t)(64 + sq); // 128 * image distance / source distance
            int32_t ix = (x0 * kk) >> 7, iy = (py * kk) >> 7;
            uint32_t th2 = (uint32_t)(ix * ix + iy * iy);
            if (th2 < (uint32_t)(HOLE_RSH * HOLE_RSH) || th2 < 4u) {
                continue;
            }
            uint32_t w   = (uint32_t)(HOLE_RE * HOLE_RE) * 256u / th2; // (RE / theta)^2, Q8
            uint32_t w2  = (w * w) >> 8;
            uint32_t den = w2 > 256u ? w2 - 256u : 256u - w2;
            uint32_t mu  = den < 32u ? 2048u : 65536u / den; // magnification, Q8
            uint32_t c   = bri * mu >> 8;
            if (c > 255u) {
                c = 255u;
            }
            int sxp = HOLE_CX + ix, syp = HOLE_CY - iy;
            if ((unsigned)sxp >= (unsigned)W || (unsigned)syp >= (unsigned)H || nimg >= HS_MAXIMG) {
                continue;
            }
            sx[nimg] = (int16_t)sxp;
            sc[nimg] = rgb565(c, c, c < 200u ? c + 40u : 255u);
            sn[nimg] = sh[syp];
            sh[syp]  = (uint8_t)nimg;
            sy[nimg] = (uint8_t)syp;
            nimg++;
            EV(EV_STARIMG, 1);
        }
    }
    sinfo[2] = (uint32_t)nimg;
    PH(PH_STR, t);
    const uint8_t *A = H_A, *B = H_B, *sa = H_SA, *sb = H_SB;
#if HOLEOPT
    // The entries of a row come in ONE block (DMA on the module, if its self-test passed; else the CPU's bursts), the next row's
    // block is read while this row is drawn. PH_A is then only the wait for the block and the start of the next read.
    ENT_FETCH(0, HOLE_ENT + H_ROWOFF[0], H_ROWCNT[0]);
    for (int y = 0; y < H; y++) {
        uint32_t n = H_ROWCNT[y];
        ENT_WAIT(y & 1);
        if (y + 1 < H) {
            ENT_FETCH((y + 1) & 1, HOLE_ENT + H_ROWOFF[y + 1], H_ROWCNT[y + 1]);
        }
        PH(PH_A, t);
        burst_fill((volatile uint32_t *)line32, zero8, LINE_BLOCKS);
        PH(PH_CLR, t);
        for (uint32_t s = sh[y]; s != 0xFFu; s = sn[s]) {
            rline[sx[s]] = sc[s];
        }
        PH(PH_STR, t);
        const uint32_t *eb = ENT_BUF(y & 1);
        uint16_t       *rl = rline;
        const uint16_t *pl = pal;
        for (uint32_t j = 0; j < n; j++) {
            uint32_t e  = eb[j];
            uint32_t ri = (e >> 24) & 63u, psi = (e >> 16) & 255u, g = (e >> 9) & 127u, x = e & 511u;
            uint32_t nz = (uint32_t)A[(psi + sa[ri]) & 255u] + (uint32_t)B[(psi + sb[ri]) & 255u];
            uint16_t c  = pl[(g * (nz + 128u)) >> 9];
            rl[x]       = (e >> 30) & 1u ? add565(rl[x], c) : c;
        }
        PH(PH_B, t);
        HUD_ROW(y, items);
        PH(PH_TXT, t);
        ROW_OUT(y, dst);
        PH(PH_CPY, t);
        ROW_HOOK();
        PH(PH_POL, t);
    }
    ROW_END();
    return;
#endif
    uint32_t eblk[8];
    for (int y = 0; y < H; y++) {
        burst_fill((volatile uint32_t *)line32, zero8, LINE_BLOCKS);
        PH(PH_CLR, t);
        for (uint32_t s = sh[y]; s != 0xFFu; s = sn[s]) {
            rline[sx[s]] = sc[s];
        }
        PH(PH_STR, t);
        uint32_t n = H_ROWCNT[y];
        const volatile uint32_t *p = HOLE_ENT + H_ROWOFF[y];
        for (uint32_t blk = 0; blk < n; blk += 8, p += 8) {
            burst_copy((volatile uint32_t *)eblk, p, 1);
            uint32_t m = n - blk < 8u ? n - blk : 8u;
            PH(PH_A, t);
            for (uint32_t j = 0; j < m; j++) {
                uint32_t e  = eblk[j];
                uint32_t ri = (e >> 24) & 63u, psi = (e >> 16) & 255u, g = (e >> 9) & 127u, x = e & 511u;
                uint32_t nz = (uint32_t)A[(psi + sa[ri]) & 255u] + (uint32_t)B[(psi + sb[ri]) & 255u];
                uint16_t c  = pal[(g * (nz + 128u)) >> 9];
                rline[x]    = (e >> 30) & 1u ? add565(rline[x], c) : c;
            }
            PH(PH_B, t);
        }
        HUD_ROW(y, items);
        PH(PH_TXT, t);
        ROW_OUT(y, dst);
        PH(PH_CPY, t);
        ROW_HOOK();
        PH(PH_POL, t);
    }
    ROW_END();
}

#ifdef RAMCODE
#pragma GCC pop_options
#endif
