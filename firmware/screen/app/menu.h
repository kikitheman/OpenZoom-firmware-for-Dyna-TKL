// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, only in the test build (OZ_MENU, MENU=1 BLE=1 sh build.sh): the page menu, one screen that lists every page of the display.
// Shared with the simulator on the PC (test/menu_host.c). Design, budget and test steps: docs/ux-screen-menus.md.
//
//   Select (Fn+Enter, Fn + knob press) opens it and shows the chosen page; Back (Fn+Esc, Fn + knob held) returns to the page it came from; the knob with
//   Fn moves the choice, clockwise = down. Every movement can be turned round or pushed on at any moment, from where it is and with the speed it has.
//
// Two layouts, chosen in the PC app, mn_layout: 0 the list (a glass bar with the pages rolling through it), 1 the knob (the signs on a glass ring round the real knob).
//
// How: there is no picture of the menu anywhere. The panel is refreshed along OUR x axis, from our right edge, so a frame is made column by column in that
// order: the DMA sends one column of 172 pixels while the CPU makes the next. A column is, from the bottom up: the page behind, out of focus (a grid of 21 x 12
// colours, the page's own picture averaged) and mixed with the sharp page while the menu opens; the glass (part of the same sum, so it has no steps in it);
// and the letters and signs (menu_art.h). All of it with 11 bits a colour and a fixed 4 x 4 pattern, before it becomes the panel's 16 bits.
//
// Before including, define: MN_NOW (ms), MN_CYC (cycles), MN_MHZ, MN_POLL(), MN_TE() (level), MN_HOME(all) (draws the page), MN_BLACKOUT() (the page has to be
// drawn anew), MN_BEGIN() -> 1 (opens the panel for a whole frame in that order), MN_SEND(words, n) -> 1, MN_WAIT() -> 1, MN_END(), MN_COPY(to, from),
// MN_STATE (struct th_state *: what the pages show), MN_PAGE (the page shown), MN_GOTO(p) (makes it p), MN_GRID (address of 1 KB in the PSRAM), MN_LAYOUT (bit 0: 0 list,
// 1 knob; bits 1 to 3: the signs, MN_I_LINE and so on), MN_ART, MN_FAST (section of the code that runs from RAM), MN_LOAD() -> 1 (that code is in place), MN_DATA (section of variables in the same RAM:
// not valid before MN_LOAD).
#pragma once
#include "menu_art.h"

// What runs for every column: from RAM (MN_FAST). The flash is read through a cache of 4 KB only; code and letters threw each other out of it,
// and a frame took 64 ms. The compiler must not "vectorize" either: without vector instructions it shuffles halfwords through the stack, 55 cycles a pixel.
#define MN_HOT MN_FAST __attribute__((noinline, optimize("O2", "no-tree-loop-distribute-patterns", "no-tree-vectorize")))
#define MN_REST_MS 30000u  // left alone this long: back
#define MN_SETTLE_MS 300u  // a page that stands still gets its picture this long after it was drawn
#define MN_FP 16u          // the position's fraction bits: 1 << MN_FP = one page
#define MN_U_MS 200        // the page goes out of focus in this time,
#define MN_O_AT 90         // from here on the menu comes forward,
#define MN_O_MS 260        // in this time; it goes twice as fast
#define MN_WAYS 2u
#define MN_GX 21u
#define MN_GY 12u
#define MN_MASK 0x07E0F81Fu // green | red and blue, with room between them

#ifndef MN_NEED // before MN_FAST code is called: it is there
#define MN_NEED()
#endif

enum { MN_SHUT, MN_MOVE, MN_OPEN };
static uint8_t  mn_state, mn_go, mn_layout, mn_icons; // mn_go: 1 it opens or is open, 0 it closes
static uint8_t  mn_sel, mn_from, mn_to_page; // the choice; the page it was opened on; the page it closes to
static uint8_t  mn_first, mn_have_home, mn_plain; // a movement begins; the page's picture is good (1), or from an earlier step (2);
                                                  // there is none (the picture page)
static uint8_t  mn_te_tries;
static int16_t  mn_u, mn_o;                  // how far the page is out of focus and the menu has come forward, in ms
static uint8_t  mn_have_blur;                // the grid in the PSRAM belongs to the page's picture
static int32_t  mn_pos, mn_vel;              // where the list stands, in pages, and pages a ms (both << MN_FP)
static uint32_t mn_tick, mn_at, mn_key, mn_frame, mn_used; // ms of the last step; cycles of the key and of the last frame's start; ms of the last key
static uint32_t mn_said;                     // the hash of the second lines on the display
static uint16_t mn_te_us, mn_send_us;        // the panel's period (0: not known), what the last frame took
static MN_DATA struct { // a page that moves: what stands in its picture
    uint8_t  drawn[sizeof th_drawn];
    uint32_t step;
} mn_old;
static struct { // for each layout, in 0.1 ms: the longest time between two frames, the longest frame, getting ready to open, key to first frame
    uint16_t gap, send, prep, key;
    uint16_t frames, runs; // since the start
    uint16_t turn;         // the longest frame while only the choice moves, and of that one:
    uint16_t ground, signs, wait; // the ground; glass edge, signs and letters; handing it to the display and waiting for that
} mn_stat[MN_WAYS];
static uint32_t mn_part[3]; // the same of the frame just drawn, in clock cycles

TH_CODE static uint16_t mn_tenth(uint32_t cycles) {
    uint32_t t = cycles / (MN_MHZ * 100u);
    return (uint16_t)(t > 0xFFFFu ? 0xFFFFu : t);
}

// ---------------------------------------------------------------- the pages

TH_CODE static uint32_t mn_pages(void) { // status, picture, and the theme's other pages
    return th_page_total() + 1u;
}

TH_CODE static uint32_t mn_item(uint32_t p) { // -> which name and sign (menu_art.h)
    if (p < 2u) {
        return p;
    }
    p--; // the theme's page
    if (p == th_own_values) {
        return 2u; // the theme's system page has the name and the sign of the screen's own, which it replaces
    }
    return p < th_pages ? 11u + p : 2u + th_bk[p - th_pages < TH_BUILTIN_COUNT ? p - th_pages : 0u];
}

#define MN_DEGREE 0x7F
#define MN_DOTS 1
#define MN_TEXT 24u
// The second line: what the page would show, in a few words; empty if nothing is known. At most MN_TEXT letters.
TH_CODE static void mn_detail(uint32_t item, char *q) {
    static const char conns[6][12] TH_DATA = {"", "Bluetooth 1", "Bluetooth 2", "Bluetooth 3", "2.4 GHz", "USB cable"};
    static const char months[12][4] TH_DATA = {"Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"};
    const struct th_state *now = MN_STATE;
    char *end = q + MN_TEXT;
#define MN_HAS(n) (now->valid >> (n) & 1u)
    if (item == 0u && now->sod >= 0) {
        q    = th_num(q, (uint32_t)now->sod / 3600u, 2);
        *q++ = ':';
        q    = th_num(q, (uint32_t)now->sod / 60u % 60u, 2);
    } else if (item == 2u && MN_HAS(0) && now->val[0] > 0) {
        q    = th_num(q, (uint32_t)now->val[0], 1);
        *q++ = MN_DEGREE;
        q    = th_cat(q, " CPU", end);
    } else if (item == 3u && MN_HAS(24)) {
        int32_t t = now->val[24];
        if (t < 0) {
            *q++ = '-';
            t    = -t;
        }
        q    = th_num(q, (uint32_t)t, 1);
        *q++ = MN_DEGREE;
        if (now->str[1][0]) {
            q = th_cat(th_cat(q, " in ", end), now->str[1], end);
        }
    } else if (item == 4u && MN_HAS(30)) {
        q = now->val[30] > 0 ? th_cat(th_num(q, (uint32_t)now->val[30], 1), " new", end) : th_cat(q, "None new", end);
    } else if (item == 5u) {
        q = th_cat(q, now->str[0], end);
    } else if (item == 6u && now->tmode) {
        if (now->tsecs >= 3600u) {
            q    = th_num(q, now->tsecs / 3600u, 1);
            *q++ = ':';
        }
        q    = th_num(q, now->tsecs / 60u % 60u, 2);
        *q++ = ':';
        q    = th_num(q, now->tsecs % 60u, 2);
    } else if (item == 9u && now->year && now->month >= 1u && now->month <= 12u) {
        q    = th_num(q, now->day, 1);
        *q++ = ' ';
        q    = th_cat(q, months[now->month - 1u], end);
    } else if (item == 10u) {
        q = th_num(th_cat(q, "Layer ", end), now->layer, 1);
    } else if (item == 11u && now->conn < 6u) {
        q = th_cat(q, conns[now->conn], end);
    }
    *q = 0;
}

TH_CODE static uint32_t mn_hash(void) { // of the second lines around the choice
    char     t[MN_TEXT + 8u];
    uint32_t h = 2166136261u;
    mn_detail(mn_item(mn_sel), t);
    for (const char *p = t; *p; p++) {
        h = (h ^ (uint8_t)*p) * 16777619u;
    }
    return h;
}

// ---------------------------------------------------------------- the page's picture

TH_CODE static void mn_to(uint32_t mode, uint32_t pic) {
    sn_mode = (uint8_t)mode;
    sn_pic  = (uint8_t)pic;
}

TH_CODE static void mn_blur(void);
#ifndef MN_FILM // the page has a film: its picture is made at once, from what the film keeps anyway (film.h)
#define MN_FILM() 0
#define MN_FILM_HOME() ((void)0)
#endif
#ifndef MN_FILM_BUSY // something on it moves just now, or it is about to be drawn anew: not a moment to take its picture
#define MN_FILM_BUSY() 0
#endif
TH_CODE static void mn_take_home(void) {
    if (MN_FILM()) {
        MN_FILM_HOME();
        mn_have_home = 1;
        return;
    }
    mn_to(SN_ONLY, 0);
    MN_HOME(1);
    mn_to(SN_OFF, 0);
    mn_have_home = 1;
}

TH_CODE static void mn_swap(void) { // what th_draw knows of the display <-> what it knows of the stored picture
    uint8_t *a = (uint8_t *)th_drawn;
    for (uint32_t i = 0; i < sizeof mn_old.drawn; i++) {
        uint8_t c = a[i];
        a[i] = mn_old.drawn[i], mn_old.drawn[i] = c;
    }
    th_clock_key = 0; // the clock's last text belongs to the other of the two: the next one is drawn whole, not only the digits that changed
}

// The picture of a page that moves was taken a while ago: what has changed since, and the step from then to now. Much quicker than the whole page.
TH_CODE static void mn_catch_up(void) {
    if (MN_FILM()) {
        mn_take_home();
        return;
    }
    mn_swap();
    th_motion_at = mn_old.step;
    mn_to(SN_ONLY, 0);
    int whole = th_motion((uint8_t)(MN_PAGE ? MN_PAGE - 1u : 0u), MN_NOW, 0);
    if (!whole) {
        MN_HOME(0);
    }
    mn_to(SN_OFF, 0);
    mn_have_home = 1;
    if (whole) {
        mn_take_home();
    }
}

// The display drew something else (a new page, a banner): the page's picture is old.
TH_CODE static void mn_forget(void) {
    mn_have_home = mn_have_blur = 0;
    mn_to(SN_OFF, 0);
}

// A colour of the theme (RGB565) for the ground: its hue, no brighter than most. A real colour is also lifted up to it; a grey one never.
// -> how far it is from grey, 0 to 255
TH_COLD static uint32_t mn_shade(uint32_t c, uint32_t most, uint8_t out[3]) {
    uint32_t v[3] = {(c >> 11) * 255u / 31u, (c >> 5 & 63u) * 255u / 63u, (c & 31u) * 255u / 31u};
    uint32_t top = v[0], low = v[0];
    for (uint32_t i = 1; i < 3u; i++) {
        top = v[i] > top ? v[i] : top;
        low = v[i] < low ? v[i] : low;
    }
    uint32_t up = top && (top - low >= 40u || top > most) ? most : top;
    for (uint32_t i = 0; i < 3u; i++) {
        out[i] = (uint8_t)(top ? v[i] * up / top : 0u);
    }
    return top - low;
}

// The theme's two colours, from its status page: deep = what that page lies on, light = the strongest colour of what stands on it (the larger
// the letters, the more it counts). A theme without any colour gets a grey light.
TH_COLD static void mn_colours(uint8_t deep[3], uint8_t light[3]) {
    uint32_t base = th_bg, accent = 0, best = 0, end = th_pages > 1u ? th_page_at[1] - 1u : th_count;
    uint8_t  t[3];
    for (uint32_t i = 0; i < end; i++) {
        const uint8_t *w = th_widget_at((uint8_t)i);
        uint32_t       k = w[0], fg = th_u16(w + 12);
        if (k == TW_BACKDROP) {
            uint32_t kind = th_u16(w + 20), other = th_u16(w + 14);
            if (kind < TB_PICTURE) { // two colours: the one that has more of it
                base = mn_shade(other, 255u, t) > mn_shade(fg, 255u, t) ? other : fg;
            }
        } else if ((k >= TW_TEXT && k <= TW_RECT) || k == TW_VALUE || k == TW_BAR || k == TW_STRING || k == TW_WEEK || k == TW_TIMER ||
                   k == TW_LOCK) { // the others keep something else in that place
            uint32_t score = mn_shade(fg, 255u, t) * (w[2] ? w[2] : 1u);
            if (score > best) {
                best   = score;
                accent = fg;
            }
        }
    }
    uint32_t hue = mn_shade(base, 32u, deep);
    for (uint32_t i = 0; i < 3u; i++) {
        deep[i] = (uint8_t)(deep[i] + 5u);
    }
    if (best >= 40u) {
        mn_shade(accent, 68u, light);
    } else if (hue >= 40u) {
        mn_shade(base, 68u, light);
    } else {
        light[0] = light[1] = 52, light[2] = 58;
    }
}

// The page out of focus (lk_blur) in the theme's colours, into MN_GRID.
TH_CODE static void mn_blur(void) {
    uint8_t deep[3], light[3];
    mn_have_blur = 1;
    mn_colours(deep, light);
    lk_blur((volatile uint32_t *)MN_GRID, mn_plain, deep, light, 176, 120); // muted: the page's colours, not its full strength
}

// ---------------------------------------------------------------- what lies on a frame

enum { MN_K_INK, MN_K_SHADE, MN_K_TINT, MN_K_TILE, MN_K_GLASS }; // white letters and signs, dark signs or a shadow, signs in their own quiet colour, a coloured tile, a clear one
enum { MN_I_LINE, MN_I_TINT, MN_I_GLASS, MN_I_NONE, MN_I_TILE, MN_I_WAYS }; // the signs: thin lines, the same in colour, on clear glass, none, on coloured tiles
struct mn_spr {
    int16_t        x, y;
    uint8_t        w, h, kind, item;
    uint16_t       a; // 0 to 547: times 15 is 32 << 8
    const uint8_t *d;
};
#define MN_SPRITES 56u
struct mn_list {
    uint32_t      n;
    struct mn_spr s[MN_SPRITES];
};

TH_CODE static void mn_add(struct mn_list *l, uint32_t pic, uint32_t kind, uint32_t item, int32_t x, int32_t y, uint32_t alpha) { // alpha 0 to 256
    const struct mn_pic *p = &mn_pics[pic];
    x += p->x;
    y += p->y;
    if (alpha < 6u || l->n >= MN_SPRITES || x >= (int32_t)TH_W || x + p->w <= 0 || y >= (int32_t)TH_H || y + p->h <= 0) {
        return;
    }
    struct mn_spr *s = &l->s[l->n++];
    s->x = (int16_t)x, s->y = (int16_t)y, s->w = p->w, s->h = p->h, s->kind = (uint8_t)kind, s->item = (uint8_t)item;
    s->a = (uint16_t)(alpha * 547u >> 8), s->d = mn_ink + p->at;
}

TH_CODE static void mn_add_tile(struct mn_list *l, uint32_t item, int32_t cx, int32_t cy, uint32_t size, uint32_t alpha) { // size: even
    uint32_t n = (size - MN_SIZE0) / 2u;
    if (mn_icons != MN_I_TILE) {
        if (mn_icons == MN_I_GLASS) {
            mn_add(l, MN_P_TILE + n, MN_K_GLASS, item, cx - (int32_t)(size / 2u + MN_PAD), cy - (int32_t)(size / 2u + MN_PAD), alpha);
        }
        if (mn_icons != MN_I_NONE) {
            mn_add(l, MN_P_LINE + item * MN_SIZES + (mn_icons == MN_I_GLASS && n > 1u ? n - 2u : n), mn_icons == MN_I_TINT ? MN_K_TINT : MN_K_INK, item, cx, cy, alpha);
        }
        return;
    }
    mn_add(l, MN_P_TILE + n, MN_K_TILE, item, cx - (int32_t)(size / 2u + MN_PAD), cy - (int32_t)(size / 2u + MN_PAD), alpha);
    mn_add(l, MN_P_SIGN + item * MN_SIZES + n, item == 9u ? MN_K_SHADE : MN_K_INK, item, cx, cy, alpha); // the calendar's tile is white
}

TH_CODE static uint32_t mn_glyph(char c) {
    uint8_t u = (uint8_t)c;
    return u == MN_DOTS ? 96u : u >= 32u && u <= 127u ? u - 32u : '?' - 32u;
}

TH_CODE static uint32_t mn_wide(const char *t) { // in 1/16 pixel
    uint32_t w = 0;
    for (; *t; t++) {
        w += mn_adv[mn_glyph(*t)];
    }
    return w;
}

TH_CODE static void mn_fit(char *t, uint32_t most) { // shorter, with three dots, if it is wider than most pixels
    uint32_t n = 0;
    while (t[n]) {
        n++;
    }
    if (mn_wide(t) <= most * 16u) {
        return;
    }
    while (n > 1u) {
        t[--n]    = 0;
        t[n - 1u] = MN_DOTS;
        if (mn_wide(t) <= most * 16u && (n < 2u || t[n - 2u] != ' ')) {
            return;
        }
    }
    t[0] = 0;
}

TH_CODE static void mn_small(struct mn_list *l, const char *t, int32_t x, int32_t y, uint32_t alpha) {
    int32_t at = x * 16;
    for (; *t; t++) {
        uint32_t g = mn_glyph(*t);
        if (g) {
            mn_add(l, MN_P_SMALL + g * 4u + (uint32_t)(at >> 2 & 3), MN_K_INK, 0, at >> 4, y, alpha);
        }
        at += mn_adv[g];
    }
}

TH_CODE static int32_t mn_sin(int32_t a) { // a quarter turn = 128 << 8; at most two of them. -> 1 << 14
    int32_t  neg = a < 0;
    uint32_t u   = (uint32_t)(neg ? -a : a);
    u            = u > 65535u ? 65535u : u;
    u            = u > 32768u ? 65536u - u : u;
    uint32_t i = u >> 8, f = u & 255u;
    int32_t  v = mn_sine[i] + (i < 128u ? (int32_t)((mn_sine[i + 1u] - mn_sine[i]) * (int32_t)f) >> 8 : 0);
    return neg ? -v : v;
}
#define MN_COS(a) mn_sin(32768 - ((a) < 0 ? -(a) : (a)))
#define MN_STEP 8960 // from sign to sign on the ring: 24.6 degrees
#define MN_KX 421
#define MN_KY 86
#define MN_RING 152
#define MN_MARKS 24u

struct mn_view { // one frame
    uint32_t o, u;       // 0 to 256: the menu has come forward, the page is out of focus
    int32_t  shift;      // the ring stands this far to the right
    int32_t  thumb;      // the first row of the mark at the edge
    uint32_t thumb_a, marks;
    struct {
        int32_t  tan, x0, x1; // of a line on the ring: slope << 14, its two ends in 1/16 pixel
        uint32_t a, t;        // how strong, half as thick (1/16)
    } mark[MN_MARKS];
};

TH_CODE static uint32_t mn_abs(int32_t v) {
    return (uint32_t)(v < 0 ? -v : v);
}

TH_CODE static void mn_set_list(struct mn_view *v, struct mn_list *l) {
    char     t[MN_TEXT + 8u];
    uint32_t n = mn_pages();
    int32_t  down = (int32_t)((256u - v->o) * 14u >> 8), left = mn_icons == MN_I_NONE ? 28 : 68;
    for (uint32_t k = 0; k < n; k++) {
        int32_t  d = ((int32_t)(k << MN_FP) - mn_pos) >> 8; // 256 = one page
        uint32_t ad = mn_abs(d), nn = ad > 256u ? 256u : ad;
        if (ad > 460u) {
            continue;
        }
        uint32_t far = ad > 192u ? 256u - (ad - 192u) * 243u / 256u : 256u, item = mn_item(k);
        int32_t  y   = 86 + down + ((d * 54 + 128) >> 8);
        far          = far * v->o >> 8;
        mn_add_tile(l, item, 38, y, nn < 64u ? 38u : nn < 192u ? 36u : 34u, (256u - (nn * 36u >> 8)) * far >> 8);
        mn_add(l, MN_P_ROW + item, MN_K_INK, item, left, y, (256u - (nn * 77u >> 8)) * far >> 8);
        if (nn < 128u) {
            mn_detail(item, t);
            mn_fit(t, 290u - (uint32_t)left - 14u - mn_row_w[item]);
            mn_small(l, t, 290 - (int32_t)(mn_wide(t) + 8u) / 16, y, (184u * (256u - 2u * nn) >> 8) * v->o >> 8);
        }
    }
    int32_t at = mn_pos < 0 ? 0 : mn_pos;
    v->thumb   = 16 + (int32_t)((uint32_t)(at >> 8) * 80u / ((n - 1u) * 256u));
    v->thumb   = v->thumb > 96 ? 96 : v->thumb;
    uint32_t fast = mn_abs(mn_vel) / 8u;
    v->thumb_a = (97u + (fast > 77u ? 77u : fast)) * v->o >> 8;
}

TH_CODE static void mn_set_knob(struct mn_view *v, struct mn_list *l) {
    char     t[MN_TEXT + 8u];
    uint32_t n = mn_pages();
    v->shift   = (int32_t)((256u - v->o) * 44u >> 8);
    for (int32_t k = -1; k <= (int32_t)n; k++) {
        int32_t d = k * (1 << MN_FP) - mn_pos, a = (d >> 8) * MN_STEP / 256;
        for (int32_t m = 0; m < 5 && v->marks < MN_MARKS; m++) { // fine lines at the inner rim: they turn with the knob
            int32_t am = a + m * (MN_STEP / 5);
            if (am < -17500 || am > 17500) {
                continue;
            }
            int32_t  c = MN_COS(am), s = mn_sin(am);
            uint32_t i = v->marks++;
            v->mark[i].tan = s * 16384 / c; // it points at the knob's middle
            v->mark[i].x0  = (MN_KX + v->shift) * 16 - (112 * 16 * c >> 14);
            v->mark[i].x1  = (MN_KX + v->shift) * 16 - ((m ? 109 : 106) * 16 * c >> 14);
            v->mark[i].t   = 13u * 16384u / (uint32_t)c;
            v->mark[i].a   = (m ? 82u : 192u) * (17500u - mn_abs(am)) / 17500u * v->o >> 8;
        }
        uint32_t ad = mn_abs(d >> 8), nn = ad > 256u ? 256u : ad;
        if (k < 0 || k >= (int32_t)n || ad > 480u) {
            continue;
        }
        uint32_t item = mn_item((uint32_t)k), size = (56u - (nn * 18u >> 8) + 1u) & ~1u;
        mn_add_tile(l, item, MN_KX + v->shift - ((MN_RING * MN_COS(a) + 8192) >> 14), MN_KY + ((MN_RING * mn_sin(a) + 8192) >> 14), size,
                    (256u - (nn * 87u >> 8)) * v->o >> 8);
        if (nn < 128u) {
            uint32_t al = (256u - 2u * nn) * v->o >> 8;
            int32_t  dy = (d >> 8) * 26 / 256;
            mn_detail(item, t);
            mn_fit(t, 205);
            int32_t y = t[0] ? 73 + dy : 86 + dy;
            mn_add(l, MN_P_BIG + item, MN_K_SHADE, 255, 18, y + 1, al * 90u >> 8);
            mn_add(l, MN_P_BIG + item, MN_K_INK, item, 18, y, al);
            mn_small(l, t, 19, 109 + dy, al * 184u >> 8);
        }
    }
}

// ---------------------------------------------------------------- one column

static inline __attribute__((always_inline)) void mn_mix(uint16_t *p, uint32_t c, uint32_t a) { // c: in MN_MASK's form; a 0 to 32
    uint32_t d = *p;
    d          = (d | d << 16) & MN_MASK;
    d          = (d + ((c - d) * a >> 5)) & MN_MASK;
    *p         = (uint16_t)(d | d >> 16);
}

// Two rows of four steps of 1/8, in 1/2048: added before 5 bits are left (half of it for the 6 bits of green).
static const uint16_t mn_dots[8] MN_FAST_DATA = {128, 1152, 384, 1408, 1664, 640, 1920, 896};

struct mn_band { // rows of a column that lie under the same glass
    int32_t  y0, y1;
    uint32_t w0, w1, dark; // white light at the first and behind the last row, darkness: 0 to 256
};
struct mn_sky { // the page out of focus in one column: 12 colours, 16 rows apart, and what they change by to the next column. Red and blue in one word
    uint32_t rb[MN_GY], g[MN_GY], drb[MN_GY], dg[MN_GY]; // 5.11, 6.10 and 5.11 bits
};

MN_HOT static void mn_sky(struct mn_sky *s, const uint8_t *p) { // p: two columns of the grid; it begins with the column just left of the second
    for (uint32_t k = 0; k < MN_GY; k++, p += 3) {
        const uint8_t *q = p + 3u * MN_GY;
        int32_t        r = p[0] * 249, g = p[1] * 253, b = p[2] * 249, dr = (q[0] * 249 - r) >> 4, dg = (q[1] * 253 - g) >> 4, db = (q[2] * 249 - b) >> 4;
        s->rb[k]  = (uint32_t)(r + 15 * dr) << 16 | (uint32_t)(b + 15 * db);
        s->g[k]   = (uint32_t)(g + 15 * dg);
        s->drb[k] = (uint32_t)dr * 65536u + (uint32_t)db;
        s->dg[k]  = (uint32_t)dg;
    }
}

static inline __attribute__((always_inline)) void mn_sky_step(struct mn_sky *s) { // one column to the left
    for (uint32_t k = 0; k < MN_GY; k++) {
        s->rb[k] -= s->drb[k];
        s->g[k] -= s->dg[k];
    }
}

MN_HOT static void mn_line(uint32_t *to, const uint32_t *from) { // one column, 86 words
#ifdef __arm__
    uint32_t n = 10;
    __asm__ volatile("1: ldmia %[f]!, {r3-r6, r8-r10, r12}\n stmia %[t]!, {r3-r6, r8-r10, r12}\n subs %[n], #1\n bne 1b\n"
                     "ldmia %[f]!, {r3-r6, r8, r9}\n stmia %[t]!, {r3-r6, r8, r9}\n"
                     : [t] "+l"(to), [f] "+l"(from), [n] "+l"(n)::"r3", "r4", "r5", "r6", "r8", "r9", "r10", "r12", "cc", "memory");
#else
    memcpy(to, from, SN_LINE * 2u);
#endif
}

#define MN_PX(L) \
    do { \
        uint32_t a_ = rb + (L) * 0x01000100u, e_ = g + (L) * 0x80u; \
        *to++ = (uint16_t)((a_ >> 16 & 0xF800u) | (e_ >> 5 & 0x07E0u) | (a_ >> 11 & 0x1Fu)); \
        rb += drb, g += dg; \
    } while (0)

// n times four rows, from a row that divides by 4. v: the colour at the first row and what it changes by from row to row (rb, g, drb, dg).
#ifdef __arm__ // the same by hand: ten instructions a pixel (gcc ran out of registers and went through the stack)
#define MN_AP(at, rb_l, g_l) \
    "lsrs %[o], " rb_l ", #16\n lsrs %[u], " g_l ", #10\n bfi %[o], %[u], #5, #6\n lsrs %[u], " rb_l ", #11\n bfi %[o], %[u], #0, #5\n" \
    "strh %[o], [%[to], #" at "]\n add %[rb], %[drb]\n add %[g], %[dg]\n"
#define MN_AL(at, l24, l7) "add %[a], %[rb], #" l24 "\n add %[e], %[g], #" l7 "\n" MN_AP(at, "%[a]", "%[e]")
#define MN_ARUN(first, second, third, fourth) \
    __asm__ volatile("1:\n" first second third fourth "adds %[to], #8\n subs %[n], #1\n bne 1b\n" \
                     : [to] "+l"(to), [n] "+r"(n), [rb] "+l"(rb), [g] "+l"(g), [o] "=&l"(o), [u] "=&l"(u), [a] "=&l"(a), [e] "=&l"(e) \
                     : [drb] "r"(v[2]), [dg] "r"(v[3]) \
                     : "cc", "memory")
MN_HOT static uint16_t *mn_run(uint16_t *to, uint32_t n, uint32_t *v, uint32_t odd) {
    uint32_t rb = v[0], g = v[1], o, u, a, e;
    if (odd) {
        MN_ARUN(MN_AL("0", "0x06000600", "0x300"), MN_AL("2", "0x02000200", "0x100"), MN_AL("4", "0x07000700", "0x380"), MN_AL("6", "0x03000300", "0x180"));
    } else {
        MN_ARUN(MN_AP("0", "%[rb]", "%[g]"), MN_AL("2", "0x04000400", "0x200"), MN_AL("4", "0x01000100", "0x80"), MN_AL("6", "0x05000500", "0x280"));
    }
    v[0] = rb, v[1] = g;
    return to;
}
#else
static uint16_t *mn_run(uint16_t *to, uint32_t n, uint32_t *v, uint32_t odd) {
    uint32_t rb = v[0], g = v[1], drb = v[2], dg = v[3];
    for (; n; n--) {
        MN_PX(odd ? 6u : 0u);
        MN_PX(odd ? 2u : 4u);
        MN_PX(odd ? 7u : 1u);
        MN_PX(odd ? 3u : 5u);
    }
    v[0] = rb, v[1] = g;
    return to;
}
#endif

MN_HOT static void mn_ground(uint16_t *to, uint32_t x, struct mn_sky *s, const struct mn_band *band, uint32_t bands) {
    for (; bands; bands--, band++) {
        int32_t  y = band->y0, y1 = band->y1, slope = 0;
        uint32_t dark = band->dark, glass = band->w0 | band->w1 | dark, rb1 = 0, g1 = 0;
        if (y >= y1) {
            continue;
        }
        if (band->w1 != band->w0) {
            slope = (((int32_t)band->w1 - (int32_t)band->w0) * 65536) / (y1 - y);
        }
        for (int first = 1, ye = y;; first = 0) { // the colour at row ye; then the rows from the one before to it
            uint32_t k = (uint32_t)ye >> 4, f = (uint32_t)ye & 15u, rb2 = s->rb[k], g2 = s->g[k];
            if (f) {
                uint32_t n = s->rb[k + 1u];
                int32_t  r = (int32_t)(rb2 >> 16), b = (int32_t)(rb2 & 0xFFFFu);
                r += (((int32_t)(n >> 16) - r) * (int32_t)f) >> 4;
                b += (((int32_t)(n & 0xFFFFu) - b) * (int32_t)f) >> 4;
                rb2 = (uint32_t)r << 16 | (uint32_t)b;
                g2 += (uint32_t)((((int32_t)s->g[k + 1u] - (int32_t)g2) * (int32_t)f) >> 4);
            }
            if (glass) {
                uint32_t w = (uint32_t)((int32_t)band->w0 + (slope * (ye - band->y0) >> 16)), r = rb2 >> 16, b = rb2 & 0xFFFFu;
                r += (63479u - r) * w >> 8, b += (63479u - b) * w >> 8, g2 += (64499u - g2) * w >> 8;
                if (dark) {
                    r -= r * dark >> 8, b -= b * dark >> 8, g2 -= g2 * dark >> 8;
                }
                rb2 = r << 16 | b;
            }
            if (!first) {
                int32_t  n = ye - y, dr = (int32_t)(rb2 >> 16) - (int32_t)(rb1 >> 16), db = (int32_t)(rb2 & 0xFFFFu) - (int32_t)(rb1 & 0xFFFFu), e = (int32_t)g2 - (int32_t)g1;
                uint32_t rb = rb1 + 0x00800080u, g = g1 + 0x40u, drb, dg;
                if (n == 16) {
                    dr >>= 4, db >>= 4, e >>= 4;
                } else {
                    dr /= n, db /= n, e /= n;
                }
                drb = (uint32_t)dr * 65536u + (uint32_t)db, dg = (uint32_t)e;
                for (; y < ye && (y & 3); y++) {
                    uint32_t t = mn_dots[(x & 1u) * 4u + (uint32_t)(y & 3)] >> 8;
                    MN_PX(t);
                }
                if (y + 4 <= ye) {
                    uint32_t v[4] = {rb, g, drb, dg}, fours = (uint32_t)(ye - y) >> 2;
                    to            = mn_run(to, fours, v, x & 1u);
                    y += (int32_t)(fours * 4u);
                    rb = v[0], g = v[1];
                }
                for (; y < ye; y++) {
                    uint32_t t = mn_dots[(x & 1u) * 4u + (uint32_t)(y & 3)] >> 8;
                    MN_PX(t);
                }
                if (y >= y1) {
                    break;
                }
            }
            rb1 = rb2, g1 = g2;
            ye  = (y | 15) + 1;
            ye  = ye > y1 ? y1 : ye;
        }
    }
    mn_sky_step(s);
}

MN_HOT static void mn_fade(uint32_t *to, const uint32_t *page, uint32_t a) { // the page, a/32 of it replaced by what is there
    uint16_t       *p = (uint16_t *)to;
    const uint16_t *q = (const uint16_t *)page;
    for (uint32_t i = 0; i < SN_LINE; i++) {
        uint32_t d = q[i];
        mn_mix(p + i, (d | d << 16) & MN_MASK, 32u - a);
    }
}

MN_HOT static void mn_ink_col(uint16_t *to, const struct mn_spr *s, uint32_t col, uint32_t colour) {
    uint32_t       step = (s->h + 1u) / 2u, a = s->a;
    const uint8_t *d = s->d + col * step, *e = d + step;
    int32_t        y = s->y;
    if (y < 0) { // the bytes that lie above the display
        uint32_t n = (uint32_t)-y >> 1;
        d += n < step ? n : step;
        y += (int32_t)(2u * n);
    }
    for (; d < e && y < (int32_t)TH_H; y += 2) {
        uint32_t b = *d++;
        if (!b) {
            continue;
        }
        if ((b & 15u) && y >= 0) {
            mn_mix(to + y, colour, (b & 15u) * a >> 8);
        }
        if ((b >> 4) && y + 1 < (int32_t)TH_H) {
            mn_mix(to + y + 1, colour, (b >> 4) * a >> 8);
        }
    }
}
MN_HOT static void mn_rim_col(uint16_t *to, const uint8_t *d, uint32_t y, uint32_t n, uint32_t a) {
    uint32_t light = a * 154u >> 8, dark = a * 102u >> 8; // 0.6 and 0.4
    for (to += y; n; n--, to++) {
        while (n > 4u && !((uint32_t)(uintptr_t)d & 3u) && !*(const uint32_t *)d) { // mostly nothing
            d += 4, to += 4, n -= 4u;
        }
        uint32_t b = *d++;
        if (b & 15u) {
            mn_mix(to, 0, (b & 15u) * dark >> 8);
        }
        if (b >> 4) {
            mn_mix(to, MN_MASK, (b >> 4) * light >> 8);
        }
    }
}

MN_HOT static void mn_tile_col(uint16_t *to, const struct mn_spr *s, uint32_t col, const uint16_t *dots) {
    const uint8_t *d = s->d + col * s->h;
    uint32_t       c0 = mn_colour[s->item][0], c1 = mn_colour[s->item][1], light = s->a * 154u >> 8, dark = s->a * 102u >> 8, n = s->h - 2u * MN_PAD;
    int32_t        r = (int32_t)(c0 >> 16) * 248, g = (int32_t)(c0 >> 8 & 255u) * 252, b = (int32_t)(c0 & 255u) * 248;
    int32_t        dr = ((int32_t)(c1 >> 16) * 248 - r) / (int32_t)n, dg = ((int32_t)(c1 >> 8 & 255u) * 252 - g) / (int32_t)n, db = ((int32_t)(c1 & 255u) * 248 - b) / (int32_t)n;
    uint32_t a = s->a, full = 15u * a >> 8 >= 32u;
    for (int32_t y = s->y, i = 0, h = s->h; i < h && y < (int32_t)TH_H; i++, y++) {
        uint32_t v = *d++;
        if ((uint32_t)i - MN_PAD < n && i) {
            r += dr;
            g += dg;
            b += db;
        }
        if (!v || y < 0) {
            continue;
        }
        uint32_t cov = v >> 4;
        if ((v & 15u) && cov < 15u) {
            mn_mix(to + y, 0, (v & 15u) * dark >> 8);
        }
        if (cov) {
            uint32_t t = dots[y & 3], tr = (uint32_t)r + t, tg = (uint32_t)g + (t >> 1), tb = (uint32_t)b + t;
            if (v == 0xF0u && full) { // most of it
                to[y] = (uint16_t)((tr & 0xF800u) | (tg >> 5 & 0x07E0u) | tb >> 11);
                continue;
            }
            mn_mix(to + y, (tr & 0xF800u) | tb >> 11 | tg >> 10 << 21, cov * a >> 8);
            if ((v & 15u) && cov == 15u) {
                mn_mix(to + y, MN_MASK, (v & 15u) * light >> 8);
            }
        }
    }
}
MN_HOT static void mn_glass_col(uint16_t *to, const struct mn_spr *s, uint32_t col) { // the same tile as a pane: a little white and the light on its rim
    const uint8_t *d = s->d + col * s->h;
    uint32_t       a = s->a, light = a * 154u >> 8, dark = a * 51u >> 8;
    for (int32_t y = s->y, e = s->y + s->h; y < e && y < (int32_t)TH_H; y++) {
        uint32_t v = *d++, cov = v >> 4;
        if (!v || y < 0) {
            continue;
        }
        if (cov == 15u) {
            uint32_t k = (4u * a + (v & 15u) * light) >> 8; // 4: an eighth white
            mn_mix(to + y, MN_MASK, k > 32u ? 32u : k);
        } else {
            mn_mix(to + y, 0, (v & 15u) * dark >> 8);
            mn_mix(to + y, MN_MASK, cov * a >> 10);
        }
    }
}
MN_HOT static void mn_marks_col(uint16_t *to, uint32_t x, const struct mn_view *v) {
    for (uint32_t i = 0; i < v->marks; i++) {
        int32_t in = (int32_t)(x * 16u + 16u) - v->mark[i].x0, out = v->mark[i].x1 - (int32_t)(x * 16u); // how much of this column it covers, 1/16
        in         = in > 16 ? 16 : in;
        in         = out < in ? out : in;
        if (in <= 0) {
            continue;
        }
        int32_t mid = MN_KY * 16 + (((MN_KX + v->shift) * 16 - (int32_t)(x * 16u + 8u)) * v->mark[i].tan >> 14), t = (int32_t)v->mark[i].t;
        for (int32_t y = (mid - t) >> 4; y <= (mid + t) >> 4; y++) {
            int32_t a = mid + t < y * 16 + 16 ? mid + t : y * 16 + 16, b = mid - t > y * 16 ? mid - t : y * 16;
            if (a > b && (uint32_t)y < TH_H) {
                mn_mix(to + y, MN_MASK, (uint32_t)((a - b) * in) * v->mark[i].a >> 11);
            }
        }
    }
}

TH_CODE static uint32_t mn_ease(int32_t t, int32_t all) { // 0 to 256, quick at first
    uint32_t r = 256u - (uint32_t)(t * 256 / all);
    return 256u - ((r * r >> 8) * r >> 8);
}

// ---------------------------------------------------------------- one frame

static inline __attribute__((always_inline)) void mn_lay(struct mn_band *b, int32_t y0, int32_t y1, uint32_t w0, uint32_t w1, uint32_t dark) {
    b->y0 = y0, b->y1 = y1, b->w0 = w0, b->w1 = w1, b->dark = dark;
}

// fine = 0, while it moves: every second column of the ground is the one before it (the ground is the dearest part, and it is out of focus anyway).
MN_HOT static int mn_paint(int fine) { // -> 0: the display did not take it
    struct mn_view v; // (no memset here: it is set field by field)
    struct mn_list l;
    struct mn_sky  sky;
    uint32_t       buf[2][SN_LINE / 2u], page[SN_LINE / 2u], grid[MN_GY * 3u * 2u / 4u + 1u], have = 0xFFFFFFFFu, ground[SN_LINE / 2u], near = 0;
    uint8_t        here[MN_SPRITES]; // the signs and letters in this strip of 16 columns
    v.o = mn_ease(mn_o, MN_O_MS);
    v.u = mn_ease(mn_u, MN_U_MS);
    v.shift = v.thumb = 0;
    v.thumb_a = v.marks = 0;
    uint32_t under = v.u >> 3;
    l.n = 0;
    if (mn_layout) {
        mn_set_knob(&v, &l);
    } else {
        mn_set_list(&v, &l);
    }
    if (!MN_BEGIN()) {
        return 0;
    }
    int ok = 1;
    uint32_t a = v.o * 547u >> 8, t_ground = 0, t_signs = 0, t_wait = 0;
    for (uint32_t x = TH_W; x-- && ok;) {
        uint32_t *line = buf[x & 1u]; // the other one is on its way to the display
        uint16_t *to   = (uint16_t *)line;
        if (x >> 4 != have) {
            have                     = x >> 4;
            volatile uint32_t *from  = (volatile uint32_t *)MN_GRID + have * (MN_GY * 3u / 4u);
            for (uint32_t i = 0; i < 2u * MN_GY * 3u / 4u; i++) {
                grid[i] = from[i];
            }
            mn_sky(&sky, (const uint8_t *)grid);
            near = 0;
            for (uint32_t i = 0; i < l.n; i++) {
                int32_t at = l.s[i].x, from_x = (int32_t)(have * 16u);
                if (at < from_x + 16 && at + l.s[i].w > from_x) {
                    here[near++] = (uint8_t)i;
                }
            }
        }
        struct mn_band band[5];
        uint32_t       bands = 1, col = 0;
        const uint8_t *rim = 0;
        mn_lay(&band[0], 0, TH_H, 0, 0, 0);
        if (v.o && mn_layout) {
            int32_t at = (int32_t)x - (int32_t)MN_RING_X - v.shift;
            if (at >= 0) {
                col            = (uint32_t)at;
                rim            = mn_ink + mn_pics[MN_P_RING].at + col * TH_H;
                int32_t  t1    = mn_ring_top[col], t0 = mn_ring_in[col];
                uint32_t white = col < 6u ? 51u : col < 76u ? 51u - (col - 6u) * 26u / 70u : 25u;
                white          = white * v.o >> 8;
                bands          = 0;
                mn_lay(&band[bands++], 0, t1, 0, 0, 0);
                mn_lay(&band[bands++], t1, t0, white, white, 0);
                mn_lay(&band[bands++], t0, (int32_t)TH_H - t0, 0, 0, 56u * v.o >> 8);
                mn_lay(&band[bands++], (int32_t)TH_H - t0, (int32_t)TH_H - t1, white, white, 0);
                mn_lay(&band[bands++], (int32_t)TH_H - t1, (int32_t)TH_H, 0, 0, 0);
            }
        } else if (v.o && x >= 3u && x <= 310u) {
            col = x - 3u < 310u - x ? x - 3u : 310u - x;
            col = col < MN_BAR_W ? col : MN_BAR_W - 1u;
            rim = mn_ink + mn_pics[MN_P_BAR].at + col * 70u;
            int32_t t = mn_bar_top[col];
            if (t < 172) {
                bands         = 0;
                mn_lay(&band[bands++], 0, t, 0, 0, 0);
                mn_lay(&band[bands++], t, (int32_t)TH_H - t, (64u - ((uint32_t)t - 59u) / 2u) * v.o >> 8, (38u + ((uint32_t)t - 59u) / 2u) * v.o >> 8, 0);
                mn_lay(&band[bands++], (int32_t)TH_H - t, (int32_t)TH_H, 0, 0, 0);
            }
        }
        uint32_t t0 = MN_CYC;
        if (under || mn_plain) {
            if (fine) {
                mn_ground(to, x, &sky, band, bands);
            } else {
                if (x & 1u) {
                    mn_ground((uint16_t *)ground, x >> 1, &sky, band, bands); // x >> 1: the pattern changes from pair to pair, else there would be stripes
                    mn_sky_step(&sky);
                }
                mn_line(line, ground);
            }
        }
        if (!mn_plain && under < 32u) {
            MN_COPY(page, (const uint32_t *)SN_BASE(0) + (TH_W - 1u - x) * (SN_LINE / 2u));
            if (under) {
                mn_fade(line, page, under);
            } else {
                mn_line(line, page);
            }
        }
        uint32_t t1 = MN_CYC;
        t_ground += t1 - t0;
        if (v.o) {
            const uint16_t *dots = &mn_dots[(x & 1u) * 4u];
            if (rim) {
                mn_rim_col(to, rim, mn_layout ? 0u : 52u, mn_layout ? TH_H : 70u, a);
            }
            if (mn_layout) {
                mn_marks_col(to, x, &v);
            } else if (x >= 311u && x <= 313u) {
                for (uint32_t i = x != 312u; i < 60u - (x != 312u); i++) {
                    mn_mix(to + v.thumb + i, MN_MASK, v.thumb_a >> 3);
                }
            }
            for (uint32_t i = 0; i < near; i++) {
                const struct mn_spr *s = &l.s[here[i]];
                uint32_t c = (uint32_t)((int32_t)x - s->x);
                if (c >= s->w) {
                    continue;
                }
                if (s->kind == MN_K_TILE) {
                    mn_tile_col(to, s, c, dots);
                } else if (s->kind == MN_K_GLASS) {
                    mn_glass_col(to, s, c);
                } else if (s->kind == MN_K_TINT) {
                    mn_ink_col(to, s, c, mn_tint[s->item]);
                } else {
                    mn_ink_col(to, s, c, s->kind == MN_K_INK ? MN_MASK : s->item == 255u ? 0u : 0x04002108u); // white, black, or a dark grey sign
                }
            }
        }
        t0 = MN_CYC;
        t_signs += t0 - t1;
        ok = MN_SEND(line, SN_LINE / 2u);
        t_wait += MN_CYC - t0;
        if (!(x & 7u)) {
            MN_POLL();
        }
    }
    uint32_t t2 = MN_CYC;
    ok &= MN_WAIT();
    MN_END();
    mn_part[0] = t_ground, mn_part[1] = t_signs, mn_part[2] = t_wait + (MN_CYC - t2);
    return ok;
}

// Waits until the panel has finished a refresh; at most two of them long. A frame that takes about as long as a refresh starts a little later, so that
// the refresh runs ahead of it instead of catching up with it near the end.
TH_CODE static void mn_sync(void) {
    uint32_t t0 = MN_CYC;
    while (MN_TE() && MN_CYC - t0 < 3000u * MN_MHZ) {
        MN_POLL();
    }
    while (!MN_TE()) {
        MN_POLL();
        if (MN_CYC - t0 > 40000u * MN_MHZ) {
            return; // no signal
        }
    }
    if (mn_te_us && mn_send_us > mn_te_us - mn_te_us / 16u) {
        for (t0 = MN_CYC; MN_CYC - t0 < 2500u * MN_MHZ;) {
            MN_POLL();
        }
    }
}

TH_CODE static void mn_te_measure(void) { // the mean of four refreshes, at most 0.12 s (at rest)
    if (mn_te_us || mn_te_tries >= 3u) {
        return;
    }
    mn_te_tries++;
    uint32_t t0 = MN_CYC, first = 0, n = 0, was = 1;
    while (n < 5u && MN_CYC - t0 < 120000u * MN_MHZ) {
        uint32_t now = MN_TE() != 0;
        if (now && !was) {
            first = n ? first : MN_CYC;
            if (++n == 5u) {
                mn_te_us = (uint16_t)((MN_CYC - first) / (4u * MN_MHZ));
            }
        }
        was = now;
        MN_POLL();
    }
}

// ---------------------------------------------------------------- the movement

TH_CODE static int mn_step(uint32_t ms) { // -> 1: at rest
    int32_t goal = (int32_t)mn_sel << MN_FP;
    for (ms = ms > 100u ? 100u : ms; ms; ms--) {
        mn_vel += (((goal - mn_pos) >> 6) * 58 >> 11) - (mn_vel * 172 >> 12); // a spring without overshoot, 21 a second: there after about 0.25 s
        mn_pos += mn_vel;
        if (mn_go) {
            mn_u += mn_u < MN_U_MS;
            mn_o += mn_u >= MN_O_AT && mn_o < MN_O_MS;
        } else if (mn_o) {
            mn_o = (int16_t)(mn_o > 2 ? mn_o - 2 : 0);
        } else if (mn_to_page == MN_PAGE) { // else the other page has to be drawn first (mn_task)
            mn_u -= mn_u > 0;
        }
    }
    if (mn_abs(goal - mn_pos) < (1u << MN_FP) / 128u && mn_abs(mn_vel) < 64u) {
        mn_pos = goal;
        mn_vel = 0;
        return mn_go ? mn_u == MN_U_MS && mn_o == MN_O_MS : !mn_o && !mn_u;
    }
    return !mn_go && !mn_o && !mn_u;
}

TH_CODE static void mn_kick(void) { // something moves from now on
    if (mn_state != MN_MOVE) {
        mn_state = MN_MOVE;
        mn_first = 1;
        mn_key   = MN_CYC;
    }
}

// A key from the keyboard (0x39): 1 and 2 the knob, 3 select, 4 back. -> 1: it was for the menu.
// Shut: select opens it, and so do up and down (the knob with Ctrl): the first notch opens, the next ones choose.
TH_CODE static int mn_nav(uint8_t dir, int may_open) {
    if (dir < 1u || dir > 4u || (mn_state == MN_SHUT && (dir == 4u || !may_open))) {
        return 0;
    }
    mn_used = MN_NOW;
    if (mn_state == MN_SHUT) {
        if (!MN_LOAD()) {
            return 0;
        }
        mn_layout = MN_LAYOUT & 1u; // the owner's choice (PC app); a new one counts from the next opening
        mn_icons  = (MN_LAYOUT) >> 1 & 7u;
        mn_icons  = mn_icons < MN_I_WAYS ? mn_icons : MN_I_LINE;
        mn_from = mn_sel = mn_to_page = MN_PAGE;
        mn_pos = (int32_t)mn_sel << MN_FP;
        mn_vel = 0;
        mn_u = mn_o = 0;
        mn_go       = 1;
    } else if (dir == 3u && !mn_go) { // it was closing: open again (over the page it has reached)
        mn_go = 1;
    } else if (dir >= 3u) {
        mn_to_page = mn_go ? (dir == 3u ? mn_sel : mn_from) : mn_to_page;
        mn_go      = 0;
    } else if (mn_go) {
        uint32_t last = mn_pages() - 1u;
        if (dir == 2u) { // past the end: back to the first page, and the other way round
            mn_sel = (uint8_t)(mn_sel < last ? mn_sel + 1u : 0u);
        } else {
            mn_sel = (uint8_t)(mn_sel ? mn_sel - 1u : last);
        }
    }
    mn_kick();
    return 1;
}

TH_CODE static void mn_stop(void) { // at once, without a movement: the display goes off, an upload begins, the DMA failed
    if (mn_state != MN_SHUT) {
        mn_state = MN_SHUT;
        mn_go    = 0;
        MN_BLACKOUT();
    }
    mn_forget();
}

TH_CODE static void mn_ready(void) { // the page's picture, and the same out of focus
    mn_plain = MN_PAGE == 1u;
    if (mn_plain) {
        mn_u         = MN_U_MS; // nothing to fade from
        mn_have_blur = 0;
    } else if (mn_have_home == 2u) {
        mn_catch_up();
    } else if (!mn_have_home) {
        mn_take_home();
        mn_have_blur = 0;
    }
    if (!mn_have_blur) { // else from when the picture was taken
        mn_blur();
    }
}

// One turn of the main loop. new_page: the page has to be drawn anew (it is, into its picture). -> 1: the menu has the display.
TH_CODE static int mn_task(int new_page) {
    if (mn_state == MN_SHUT) {
        return 0;
    }
    if (new_page) {
        uint32_t last = mn_pages() - 1u; // a new theme may have fewer pages
        mn_have_home  = 0;
        mn_sel        = mn_sel > last ? (uint8_t)last : mn_sel;
        mn_from       = mn_from > last ? 0 : mn_from;
        mn_to_page    = mn_to_page > last ? 0 : mn_to_page;
        mn_said       = ~mn_hash(); // an open menu is painted again: the pages themselves may have changed
    }
    if (mn_state == MN_OPEN) {
        if (!mn_plain && !mn_have_home) {
            mn_take_home();
        } else if (!mn_plain && MN_NOW - mn_tick >= 100u) { // the page behind stays up to date, so going back shows no old values
            mn_tick = MN_NOW;
            mn_to(SN_ONLY, 0);
            MN_HOME(0);
            mn_to(SN_OFF, 0);
        }
        mn_te_measure();
        if (MN_NOW - mn_used >= MN_REST_MS) {
            mn_nav(4, 0);
        } else if (mn_hash() != mn_said) {
            mn_kick(); // the second line says something else now
        }
        return 1;
    }
    uint32_t show = mn_layout;
    if (mn_first && !mn_u) { // it opens
        uint32_t t0 = MN_CYC;
        mn_ready();
        mn_stat[show].prep = mn_tenth(MN_CYC - t0);
    }
    if (!mn_go && !mn_o && mn_to_page != MN_PAGE) { // only the blurred ground is left on the display: now the other page
        MN_GOTO(mn_to_page);
        mn_have_home = mn_have_blur = 0; // the ground stays the old page's until it has gone
        mn_plain     = 0;
        if (MN_PAGE != 1u) {
            mn_take_home();
        }
        mn_at = MN_NOW;
    }
    if (!mn_go && !mn_o && MN_PAGE == 1u) { // the picture page draws itself
        mn_stop();
        return 1;
    }
    if (mn_te_us) {
        mn_sync();
    }
    uint32_t t = MN_CYC, now = MN_NOW;
    if (mn_first) { // the first frame shows 16 ms of movement: something happens at once
        mn_at = now - 16u;
    }
    int rest = mn_step(now - mn_at);
    mn_at    = now;
    mn_said  = mn_hash();
    uint8_t go = mn_go, sel = mn_sel;
    MN_NEED();
    if (!mn_paint(rest)) { // the last frame of a movement stays: in full
        mn_stop();
        return 1;
    }
    uint32_t done = MN_CYC;
    mn_send_us    = (uint16_t)((done - t) / MN_MHZ);
    uint16_t v    = mn_tenth(done - t);
    mn_stat[show].send = v > mn_stat[show].send ? v : mn_stat[show].send;
    if (mn_u == MN_U_MS && mn_o == MN_O_MS && v > mn_stat[show].turn) {
        mn_stat[show].turn   = v;
        mn_stat[show].ground = mn_tenth(mn_part[0]);
        mn_stat[show].signs  = mn_tenth(mn_part[1]);
        mn_stat[show].wait   = mn_tenth(mn_part[2]);
    }
    if (mn_first) {
        mn_stat[show].key = mn_tenth(done - mn_key);
        mn_stat[show].runs++;
    } else {
        v                 = mn_tenth(t - mn_frame);
        mn_stat[show].gap = v > mn_stat[show].gap ? v : mn_stat[show].gap;
    }
    mn_stat[show].frames++;
    mn_frame = t;
    mn_first = 0;
    if (rest && go == mn_go && sel == mn_sel && (go || mn_to_page == MN_PAGE)) { // no key changed it meanwhile
        if (go) {
            mn_state = MN_OPEN;
        } else {
            mn_state = MN_SHUT;
            th_motion_resume(now); // what moves goes on from the step in the picture
            mn_to(SN_BOTH, 0); // what changes on the page from now on goes into its picture too (mn_page_rests ends that)
            if (!mn_have_home) { // the page became another one during the movement
                mn_forget();
                MN_BLACKOUT();
            }
        }
    }
    return 1;
}

// While a page is shown: moves = something on it moves all the time. drawn = ms when it was last drawn whole. Once it has come to rest its picture is
// taken, so that the menu opens at once. A page that moves gets on with it on the display alone: its picture is brought up to date when the key comes.
TH_CODE static void mn_page_rests(int moves, uint32_t drawn) {
    if (MN_FILM()) {
        if (mn_have_home == 1u) {
            mn_have_home = 2;
            mn_to(SN_OFF, 0);
        } else if (!mn_have_home && (MN_FILM_BUSY() || MN_NOW - drawn < MN_SETTLE_MS)) {
            // not yet
        } else if (!mn_have_home) {
            mn_take_home();
            mn_have_home = 2;
        } else if (mn_have_home && !mn_have_blur) {
            mn_plain = 0;
            mn_blur();
        } else {
            mn_te_measure();
        }
        return;
    }
    if (moves && mn_have_home == 1u) { // back from the menu: display and picture are the same
        mn_swap();
        for (uint32_t i = 0; i < sizeof mn_old.drawn; i++) {
            ((uint8_t *)th_drawn)[i] = mn_old.drawn[i];
        }
        mn_old.step  = th_motion_at;
        mn_have_home = 2;
        mn_to(SN_OFF, 0);
    } else if (!mn_have_home && MN_NOW - drawn >= MN_SETTLE_MS && moves) {
        if (!MN_LOAD()) {
            return;
        }
        uint32_t step = th_motion_at;
        for (uint32_t i = 0; i < sizeof mn_old.drawn; i++) {
            mn_old.drawn[i] = ((const uint8_t *)th_drawn)[i];
        }
        mn_take_home();
        mn_swap(); // the display goes on from what it shows
        mn_old.step  = th_motion_at;
        th_motion_at = step;
        mn_have_home = 2;
    } else if (!mn_have_home && MN_NOW - drawn >= MN_SETTLE_MS) {
        uint32_t was[THEME_WIDGETS_MAX];
        for (uint32_t i = 0; i < THEME_WIDGETS_MAX; i++) {
            was[i] = th_drawn[i].hash;
        }
        mn_take_home();
        for (uint32_t i = 0; i < THEME_WIDGETS_MAX; i++) { // changed since the display drew it: draw it there too
            th_drawn[i].hash = was[i] == th_drawn[i].hash ? was[i] : 0u;
        }
        mn_to(SN_BOTH, 0);
    } else if (mn_have_home && !mn_have_blur) {
        mn_plain = 0;
        mn_blur();
    } else {
        mn_te_measure(); // once: it holds the page up for at most 0.12 s
    }
}

// Command 0x78 00 F2 n: n = layout << 4 | field (0 longest gap, 1 longest frame, 2 getting ready, 3 key to first frame, 4 frames, 5 runs, 6 longest frame while
// only the choice moves, 7 to 9 its parts: ground, signs, display), 0xF0 the
// panel's period in us. It only asks.
TH_CODE static uint32_t mn_command(uint32_t n) {
    if (n == 0xF0u) {
        return mn_te_us;
    }
    return n >> 4 < MN_WAYS && (n & 15u) < 10u ? (&mn_stat[n >> 4].gap)[n & 15u] : 0xFFFFFFFFu;
}
