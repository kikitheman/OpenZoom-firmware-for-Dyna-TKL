// SPDX-License-Identifier: GPL-3.0-or-later
// Part of screen.c, only in the prototype build of the menu (MENU=1 BLE=1 sh build.sh, flag OZ_MENU; docs/ux-screen-menus.md).
// Two whole pictures of the screen in the PSRAM, and a switch that sends whatever is drawn there as well or there only.
//
// A picture is stored in the order in which the panel itself is refreshed: the panel stands upright (172 x 320) and is refreshed along OUR x axis, so
// one stored line is one column of ours, 172 pixels from top to bottom. Two reasons: a picture written in that order can stay ahead of (or behind) the
// refresh, so nothing tears, and a sideways movement becomes a change of the line to start from. sn_rev = 1: line 0 is our right edge (x = 319).
//
// Before including, define: SN_BASE(i) (address of picture i), SN_LCD_WINDOW, SN_LCD_PUT, SN_LCD_PUTS, SN_LCD_END, SN_LCD_FILL (the display's own).
#pragma once
#define SN_LINE 172u // pixels of a stored line
#define SN_BYTES (TH_W * SN_LINE * 2u)

enum { SN_OFF, SN_BOTH, SN_ONLY }; // drawing goes to the display; to it and to the picture; to the picture only
static uint8_t sn_mode, sn_pic, sn_rev = 1;
static struct {
    volatile uint16_t *row, *p;
    uint32_t           w, left;
} sn;

TH_CODE static volatile uint16_t *sn_at(uint32_t x, uint32_t y) {
    return (volatile uint16_t *)SN_BASE(sn_pic) + (sn_rev ? TH_W - 1u - x : x) * SN_LINE + y;
}

TH_CODE static void sn_window(uint16_t x, uint16_t y, uint16_t w, uint16_t h) {
    if (sn_mode != SN_ONLY) {
        SN_LCD_WINDOW(x, y, w, h);
    }
    sn.row = sn.p = sn_at(x, y);
    sn.w = sn.left = w;
}

TH_CODE static void sn_keep(const uint16_t *p, uint32_t n) { // the next n pixels of the window
    int32_t step = sn_rev ? -(int32_t)SN_LINE : (int32_t)SN_LINE;
    for (; n; n--) {
        *sn.p = *p++;
        sn.p += step;
        if (!--sn.left) {
            sn.left = sn.w;
            sn.p    = ++sn.row;
        }
    }
}

TH_CODE static void sn_puts(const uint16_t *p, uint32_t n) {
    if (sn_mode != SN_ONLY) {
        SN_LCD_PUTS(p, n);
    }
    if (sn_mode) {
        sn_keep(p, n);
    }
}

TH_CODE static void sn_put(uint16_t c) {
    sn_puts(&c, 1);
}

TH_CODE static void sn_end(void) {
    if (sn_mode != SN_ONLY) {
        SN_LCD_END();
    }
}

TH_CODE static void sn_fill(uint16_t x, uint16_t y, uint16_t w, uint16_t h, uint16_t c) {
    if (sn_mode != SN_ONLY) {
        SN_LCD_FILL(x, y, w, h, c);
    }
    for (uint32_t i = 0; sn_mode && i < w; i++) {
        volatile uint16_t *p = sn_at(x + i, y);
        uint32_t           n = h;
        if (n && ((uint32_t)(uintptr_t)p & 2u)) {
            *p++ = c;
            n--;
        }
        for (; n >= 2u; n -= 2u, p += 2) {
            *(volatile uint32_t *)p = (uint32_t)c << 16 | c;
        }
        if (n) {
            *p = c;
        }
    }
}
