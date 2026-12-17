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
#include "p3d_scenes.h"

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

// ---- the cost model: counts of events per frame times cycles per event, ALL VALUES ESTIMATES until a module runs the image.
// The cycle figures per event are read from the compiled ARM code (arm-none-eabi-objdump of psram_3d.elf, Cortex-M3 timing: ALU 1,
// load/store 2, taken branch 3, SDIV 2 to 12) for the inner loops, and from the measured PSRAM rates of docs/screen-psram.md section 6
// (burst write 21.4 MB/s = 72 cycles per 32 bytes, burst read 11.6 MB/s = 132 cycles per 32 bytes) for the bus. Flash instruction-fetch
// waits and the DMA's competition for the PSRAM are NOT in the model: psram_fb2's model left them out and was 50 percent too low.
#define CPU_HZ 48000000.0
#define MS(c) ((double)(c) / CPU_HZ * 1000.0)
#define C_COPY_ROW (20 * 72 + 40)      // one row burst-copied into the PSRAM
#define C_FILL_ROW (20 * 12 + 20)      // one 640-byte buffer filled in RAM
#define C_TEXT_ROW (15 * 28)           // 15 text items tested against one row (call and early exit), plus the glyph pixels below
#define C_TEXT_PX 14                   // one set text pixel
#define TEXT_PX 3200                   // set text pixels per frame (about)
#define C_POLL_ROW 60                  // fl_poll(): two reads over the peripheral bus
static void model_torus(double pix, double zpass, double trirows, double tris, double verts) {
    double zfail = pix - zpass;
    double clr = 172.0 * C_FILL_ROW + 172.0 * 0.8 * C_FILL_ROW + 172 * 12;
    double vtx = verts * 110.0, tri = 336.0 * 30.0 + tris * 70.0 + 172 * 8 + 40 * 150;
    double edg = trirows * 120.0, px = zpass * 19.0 + zfail * 14.0 + trirows * 8.0;
    double txt = 172.0 * C_TEXT_ROW + TEXT_PX * C_TEXT_PX, cpy = 172.0 * C_COPY_ROW, pol = 172.0 * C_POLL_ROW;
    double sum = clr + vtx + tri + edg + px + txt + cpy + pol;
    printf("  model (E, ms): CLR %.2f VTX %.2f TRI %.2f EDG %.2f PIX %.2f TXT %.2f CPY %.2f POL %.2f  DRAW %.2f\n", MS(clr), MS(vtx), MS(tri), MS(edg), MS(px),
           MS(txt), MS(cpy), MS(pol), MS(sum));
}
static void model_hole(double ent, double starimg) {
    double blocks = ent / 8.0 + 172 * 0.5; // entry blocks read (rows padded to 8)
    double clr = 172.0 * C_FILL_ROW + 172 * 12;
    double str = 56 * 420.0 + starimg * 60.0 + 172 * 10, a = blocks * 132.0, b = ent * 45.0;
    double txt = 172.0 * C_TEXT_ROW + TEXT_PX * C_TEXT_PX, cpy = 172.0 * C_COPY_ROW, pol = 172.0 * C_POLL_ROW;
    double sum = clr + str + a + b + txt + cpy + pol + 64 * 20;
    printf("  model (E, ms): CLR %.2f STR %.2f MAP %.2f PIX %.2f TXT %.2f CPY %.2f POL %.2f  DRAW %.2f\n", MS(clr), MS(str), MS(a), MS(b), MS(txt), MS(cpy),
           MS(pol), MS(sum));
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
    const char *pre   = argc > 1 && !count ? argv[1] : "p3d_";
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
                if (s == 1) {
                    model_torus(evc[EV_PIX], evc[EV_ZPASS], evc[EV_TRIROW], evc[EV_TRI], evc[EV_VTX]);
                } else if (s == 2) {
                    model_hole(hole_nent, evc[EV_STARIMG]);
                }
            } else {
                char name[256];
                snprintf(name, sizeof name, "%s%s%d.png", pre, sc[s].name, i);
                save_png(name, 2);
            }
        }
    }
    return 0;
}
