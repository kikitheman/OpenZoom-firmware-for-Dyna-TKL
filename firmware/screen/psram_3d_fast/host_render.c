// SPDX-License-Identifier: GPL-3.0-or-later
// Host check of p3d_scenes.h (PC only, not part of the firmware): pictures of every scene and counts of the work done.
//   gcc -O2 -Wall -Wextra -o host_new host_render.c && ./host_new out_prefix     PNG pictures of each scene, a few moments each
//   ./host_new count                                                              event counts per frame (the input of the cost model)
// The PC measures COUNTS of the work (pixels, triangle rows, map entries, ...), not time: a PC's time says nothing about a
// Cortex-M3 at 48 MHz. docs/screen-psram.md section 9 turns the counts into cycle estimates with per-event costs read from the
// compiled ARM code; those figures are model estimates until a module runs the image.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "../app/font5x7.h"
#define W 320
#define H 172
static uint8_t texmem[256 * 128];
#define TEX texmem
static uint8_t  tmem[129 * 129];
static uint32_t entmem[49152 + 8];
static uint16_t tabmem[600];
#define HOLE_T tmem
#define HOLE_ENT entmem
#define HOLE_TAB tabmem
static uint32_t evc[16];
#define EV(k, n) (evc[k] += (uint32_t)(n))
static void burst_copy(volatile uint32_t *dst, const volatile uint32_t *src, uint32_t blocks) {
    memcpy((void *)dst, (const void *)src, blocks * 32u);
}
static void burst_fill(volatile uint32_t *dst, const uint32_t *pat8, uint32_t blocks) {
    for (uint32_t b = 0; b < blocks; b++) {
        memcpy((void *)(dst + 8u * b), pat8, 32);
    }
}
#ifdef SIM_DMA
// DMA timing model for the two-buffer logic (PC only): a row copy or an entry fetch that the module would do by DMA is done at the LATEST
// moment the code allows (when the next one is started, or when the data is waited for). If a buffer were reused too early the picture
// would differ from the one made with plain copies. SIM_DMA=2 does them at the earliest moment (when started).
static uint32_t *sim_ps;
static volatile uint32_t *sim_pd;
static void sim_flush_row(void) {
    if (sim_ps) {
        memcpy((void *)sim_pd, sim_ps, 640);
        sim_ps = 0;
    }
}
#define ROW_OUT(y, dst) \
    do { \
        sim_flush_row(); \
        sim_ps = line_cur; \
        sim_pd = (dst) + (uint32_t)(y) * (W / 2); \
        if (SIM_DMA == 2) { \
            sim_flush_row(); \
        } \
        line_cur = line_cur == line_bufs[0] ? line_bufs[1] : line_bufs[0]; \
    } while (0)
#define ROW_END() \
    do { \
        sim_flush_row(); \
        line_cur = line_bufs[0]; \
    } while (0)
static const volatile uint32_t *sim_es;
static uint32_t sim_eb, sim_en, sim_ep;
static void sim_ent_do(void);
#define ENT_FETCH(b, src, n) \
    do { \
        sim_es = (src); \
        sim_eb = (b); \
        sim_en = (n); \
        sim_ep = 1; \
        if (SIM_DMA == 2) { \
            sim_ent_do(); \
        } \
    } while (0)
#define ENT_WAIT(b) sim_ent_do()
#endif
#include "p3d_scenes.h"
#ifdef SIM_DMA
static void sim_ent_do(void) {
    if (sim_ep) {
        memcpy((void *)ENT_BUF(sim_eb), (const void *)sim_es, sim_en * 4u);
        sim_ep = 0;
    }
}
#endif

static uint32_t fbmem32[W * H / 2];

// Minimal PNG writer (stored deflate blocks, no compression library needed).
static uint32_t crc_tab[256];
static uint32_t crc32_upd(uint32_t c, const uint8_t *p, size_t n) {
    for (size_t i = 0; i < n; i++) {
        c = crc_tab[(c ^ p[i]) & 255u] ^ (c >> 8);
    }
    return c;
}
static void put32(FILE *f, uint32_t v) {
    fputc((int)(v >> 24), f);
    fputc((int)(v >> 16) & 255, f);
    fputc((int)(v >> 8) & 255, f);
    fputc((int)v & 255, f);
}
static void chunk(FILE *f, const char *type, const uint8_t *d, uint32_t n) {
    put32(f, n);
    fwrite(type, 1, 4, f);
    if (n) {
        fwrite(d, 1, n, f);
    }
    uint32_t c = crc32_upd(0xFFFFFFFFu, (const uint8_t *)type, 4);
    c          = crc32_upd(c, d, n);
    put32(f, c ^ 0xFFFFFFFFu);
}
static void save_png(const char *name, int scale) {
    for (uint32_t i = 0; i < 256; i++) {
        uint32_t c = i;
        for (int k = 0; k < 8; k++) {
            c = c & 1 ? 0xEDB88320u ^ (c >> 1) : c >> 1;
        }
        crc_tab[i] = c;
    }
    int      ow = W * scale, oh = H * scale;
    size_t   rawn = (size_t)oh * (1 + (size_t)ow * 3);
    uint8_t *raw  = malloc(rawn);
    const uint16_t *fb = (const uint16_t *)fbmem32;
    size_t   k = 0;
    for (int y = 0; y < oh; y++) {
        raw[k++] = 0;
        for (int x = 0; x < ow; x++) {
            uint16_t c = fb[(y / scale) * W + x / scale];
            raw[k++]   = (uint8_t)((c >> 8) & 0xF8);
            raw[k++]   = (uint8_t)((c >> 3) & 0xFC);
            raw[k++]   = (uint8_t)((c << 3) & 0xF8);
        }
    }
    size_t   zn = 2 + (rawn / 65535 + 1) * 5 + rawn + 4;
    uint8_t *z  = malloc(zn);
    size_t   zp = 0;
    z[zp++] = 0x78;
    z[zp++] = 0x01;
    uint32_t a = 1, b = 0;
    for (size_t i = 0; i < rawn; i++) {
        a = (a + raw[i]) % 65521u;
        b = (b + a) % 65521u;
    }
    for (size_t off = 0; off < rawn; off += 65535) {
        size_t n = rawn - off > 65535 ? 65535 : rawn - off;
        z[zp++]  = off + n >= rawn;
        z[zp++]  = (uint8_t)n;
        z[zp++]  = (uint8_t)(n >> 8);
        z[zp++]  = (uint8_t)~n;
        z[zp++]  = (uint8_t)(~n >> 8);
        memcpy(z + zp, raw + off, n);
        zp += n;
    }
    uint32_t ad = (b << 16) | a;
    z[zp++] = (uint8_t)(ad >> 24);
    z[zp++] = (uint8_t)(ad >> 16);
    z[zp++] = (uint8_t)(ad >> 8);
    z[zp++] = (uint8_t)ad;
    FILE *f = fopen(name, "wb");
    static const uint8_t sig[8] = {137, 80, 78, 71, 13, 10, 26, 10};
    fwrite(sig, 1, 8, f);
    uint8_t ihdr[13];
    ihdr[0] = (uint8_t)(ow >> 24); ihdr[1] = (uint8_t)(ow >> 16); ihdr[2] = (uint8_t)(ow >> 8); ihdr[3] = (uint8_t)ow;
    ihdr[4] = (uint8_t)(oh >> 24); ihdr[5] = (uint8_t)(oh >> 16); ihdr[6] = (uint8_t)(oh >> 8); ihdr[7] = (uint8_t)oh;
    ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
    chunk(f, "IHDR", ihdr, 13);
    chunk(f, "IDAT", z, (uint32_t)zp);
    chunk(f, "IEND", NULL, 0);
    fclose(f);
    free(raw);
    free(z);
}

static void setup(void) {
    line_cur = line_bufs[0];
    make_palette();
    for (int row = 0; row < 128; row++) {
        make_map_row(row);
        memcpy(texmem + row * 256, rowbuf32, 256);
    }
    render_init();
}

static const struct txt hud[3] = {
    {2, 1, 2, 0x07E0, "DMA-PSRAM PASS 12/12"},
    {2, 18, 1, 0xFFFF, "FPS 31.4 FRM 33.0"},
    {2, 27, 1, 0x8410, "DRW 32.0 FL 18.1"},
};

// ---- the cost model (ESTIMATES; calibrated on the owner's measurement of psram_3d_ram.bin, 2026-12-17, 48 MHz, code in RAM).
// psram_3d's first model (per-event cycle counts read from the ARM code, no bus waits) came out 1.55 to 1.7 times too fast: torus draw
// 19.3-22.3 ms modelled against 34.0 / 32.7 measured, hole 25.4 against 39.4. The per-event constants below are therefore the MEASURED
// phase times divided by the event counts of the PC run (counts: ./host_new count), so the calibrated model reproduces the baseline by
// construction; what it PREDICTS (the fast options) rests on the stated assumptions. Two kinds of time are kept apart:
//   cycles (CPU work, from RAM: time = cycles / MHz, so it halves at 96 MHz), and
//   microseconds of PSRAM bus time (the CPU or DMA waiting for the PSRAM controller, which does not depend on the CPU clock).
// The split of the copy (CPY) and the map read (MAP) into the two is an ASSUMPTION (not measured): a row copy is 20 bursts, about 600
// CPU cycles of work with the rest waiting on the bus; a map block read is about 40 CPU cycles with the rest waiting.
#define CPU_HZ 48000000.0
#define MS48(ms) ((ms) * 48000.0) // milliseconds measured at 48 MHz -> cycles
struct var {
    const char *name;
    int         mhz, rowdma, inc, holeopt, hud; // hud 0 full, 1 lite, 2 off
};
static const struct var vars[] = {{"psram_3d_ram (measured)", 48, 0, 0, 0, 3}, {"fast_base", 48, 0, 0, 0, 0}, {"fast_only96", 96, 0, 0, 0, 0},
                                  {"fast_onlyrow", 48, 1, 0, 0, 0}, {"fast_onlyedge", 48, 0, 1, 0, 0}, {"fast_onlyhole", 48, 0, 0, 1, 0},
                                  {"fast_onlyhud (lite)", 48, 0, 0, 0, 1}, {"fast_hudoff", 48, 0, 0, 0, 2}, {"fast_s48 (all but clock)", 48, 1, 1, 1, 1},
                                  {"fast_all (96, lite)", 96, 1, 1, 1, 1}};
// text cycles per frame: 3 = psram_3d (measured 6.4 ms), 0 full with row index and fast glyph loop, 1 lite, 2 off (ASSUMED reductions)
static double txt_cycles(int hud) {
    static const double c[4] = {147e3, 69e3, 8e3, 307e3};
    return c[hud];
}
#define FLUSH_MS 17.8 // measured, 48 MHz (the flush is the display link: independent of the CPU clock)
#define BUS_FLOOR_NOTE 1
static void model_variants(int hole, double trirows, double pix, double zpass) {
    (void)pix;
    for (unsigned i = 0; i < sizeof vars / sizeof vars[0]; i++) {
        const struct var *v = &vars[i];
        double cpu = 0.0, bus_us = 0.0; // cycles, microseconds (per frame)
        double per[8] = {0};
        int    np = 0;
        double clr, other, work;
        if (!hole) {
            clr = MS48(2.19);
            double vtx = MS48(0.77), tri = MS48(0.81);
            double zfail = pix - zpass;
            double pxc = zpass * 19.0 + zfail * 14.0 + trirows * 8.0, edg = trirows * 221.0;
            if (v->inc) {
                edg = trirows * 85.0 + 159.0 * 350.0; // per row: adds and the span set-up; per triangle: 4 divisions, 64-bit set-up
            }
            work = clr + vtx + tri + edg + pxc;
            (void)other;
        } else {
            clr = MS48(1.22) + MS48(0.43);
            double pxc = 12201.0 * 58.0;
            if (v->holeopt) {
                pxc = 12201.0 * 53.0;
            }
            work = clr + pxc;
            if (!v->holeopt) { // map read: 1525 blocks, 40 CPU cycles each, the rest bus time (7.75 ms at 48 MHz)
                work += 1525.0 * 40.0;
                bus_us += 7750.0;
            } else {
                work += 172.0 * 60.0; // the wait polls and the start of the next row's read (the read itself overlaps the drawing)
            }
        }
        cpu += work;
        cpu += txt_cycles(v->hud == 3 ? 3 : v->hud);
        if (v->rowdma) {
            cpu += 172.0 * 60.0;
        } else {
            cpu += 172.0 * 600.0;
            bus_us += 172.0 * (hole ? 30.9 : 34.0);
        }
        cpu += 172.0 * 40.0; // fl_poll per row
        double draw  = cpu / v->mhz / 1000.0 + bus_us / 1000.0;
        double floor = hole ? 18.8 : 14.6; // PSRAM bus time per frame (model_bus_floor)
        double lim   = FLUSH_MS > floor ? FLUSH_MS : floor;
        double frame = (draw > lim ? draw : lim) + 0.8;
        static double base_draw;
        if (i == 0) {
            base_draw = draw;
        }
        double dc = base_draw - 0.5 * (base_draw - draw); // conservative: half of the predicted gain
        double fc = (dc > lim ? dc : lim) + 0.8;
        printf("    %-26s draw %5.1f ms  frame %5.1f ms  %4.1f fps   (half the gain: draw %5.1f, %4.1f fps)%s\n", v->name, draw, frame, 1000.0 / frame, dc,
               1000.0 / fc, draw > lim ? "" : "  limit: flush/bus");
        (void)per;
        (void)np;
    }
}
// bus-time floor per frame (hole): flush reads 110,080 B, entries 48,804 B, row writes 110,080 B at the measured burst rates 11.6 / 21.4 MB/s
static void model_bus_floor(void) {
    double rd = (110080.0 + 48804.0) / 11.6e6 * 1000.0, wr = 110080.0 / 21.4e6 * 1000.0;
    printf("    PSRAM bus time per frame, hole: reads %.1f ms + writes %.1f ms = %.1f ms (torus: %.1f ms), a floor for the frame time\n", rd, wr, rd + wr,
           110080.0 / 11.6e6 * 1000.0 + wr);
}

typedef void (*enter_fn)(void);
typedef void (*frame_fn)(uint32_t, volatile uint32_t *, const struct txt *, int);

int main(int argc, char **argv) {
    static const struct {
        const char *name;
        enter_fn    enter;
        frame_fn    frame;
    } sc[3] = {{"planet", planet_enter, planet_frame}, {"torus", torus_enter, torus_frame}, {"hole", hole_enter, hole_frame}};
    int         count = argc > 1 && !strcmp(argv[1], "count");
    int         raw   = argc > 2 && !strcmp(argv[1], "raw"); // ./host_new raw prefix: raw RGB565 dumps (to compare two builds)
    const char *pre   = argc > 1 && !count ? argv[raw ? 2 : 1] : "p3d_";
    setup();
    for (int s = 0; s < 3; s++) {
        sc[s].enter();
        if (s == 2) {
            printf("hole: map entries %u (lit pixels, both halves, direct and once-around), overflow %u\n", hole_nent, hole_nover);
        }
        static const uint32_t times[4] = {0, 1900, 4700, 9000};
        for (int i = 0; i < (count ? 4 : 4); i++) {
            memset(evc, 0, sizeof evc);
            t_overflow = 0;
            sc[s].frame(times[i], (volatile uint32_t *)fbmem32, hud, count ? 0 : 3);
            if (count) {
                printf("%-6s t=%5u: pix %6u zpass %6u trirows %5u tris %3u verts %3u ent %6u starimg %3u  overflow %u actmax %u\n", sc[s].name, times[i],
                       evc[EV_PIX], evc[EV_ZPASS], evc[EV_TRIROW], evc[EV_TRI], evc[EV_VTX], evc[EV_ENT], evc[EV_STARIMG], t_overflow, t_actmax);
                if (s == 1 && i == 0) {
                    static const double tr[4] = {2239, 1815, 2317, 1831}, px[4] = {13195, 9899, 13781, 11225}, zp[4] = {13191, 8633, 13762, 10701};
                    (void)tr;
                    (void)px;
                    (void)zp;
                    printf("  torus, average of the four sample times (2050 triangle rows, 12,025 pixels, 11,572 depth passes):\n");
                    model_variants(0, 2050.0, 12025.0, 11572.0);
                } else if (s == 2 && i == 0) {
                    printf("  hole (12,201 entries):\n");
                    model_variants(1, 0.0, 0.0, 0.0);
                    model_bus_floor();
                }
            } else if (raw) {
                char name[256];
                snprintf(name, sizeof name, "%s%s%d.raw", pre, sc[s].name, i);
                FILE *f = fopen(name, "wb");
                fwrite(fbmem32, 1, sizeof fbmem32, f);
                fclose(f);
            } else {
                char name[256];
                snprintf(name, sizeof name, "%s%s%d.png", pre, sc[s].name, i);
                save_png(name, 2);
            }
        }
    }
    return 0;
}
