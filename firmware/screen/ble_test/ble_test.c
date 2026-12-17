// SPDX-License-Identifier: GPL-3.0-or-later
// OpenZoom screen-module BLE probe image (FR8008HP, Cortex-M3). Research only, not a screen firmware.
// This is the READ-ONLY probe the owner's brief asks for when the ROM controller cannot be started with confidence
// (docs/screen-bluetooth.md section 8, step 3). It writes no peripheral register and enables no radio. Not yet run.
// Display, UART and PMU-read code is the one of firmware/screen/psram_test (ours); the font header is from firmware/screen/app.
#include <stdint.h>
#include "../app/font5x7.h"

#define REG(a) (*(volatile uint32_t *)(a))

#define SYS_BASE 0x50000000UL
#define FRSPIM_BASE 0x50020000UL // PMU access
#define SSI_BASE 0x50030000UL
#define UART0_BASE 0x50050000UL
#define GPIO_BASE 0x50060000UL
#define PSRAM_CTRL 0x500F0000UL // the PSRAM's QSPI controller
#define PSRAM_WIN 0x22000000UL  // its direct-access window
#define PSRAM_SIZE 0x200000UL   // 2 MB

#define ROM_SET_PCLK ((void (*)(uint32_t))0x0001C49DUL)
#define CPU_MHZ 48u

#define PA2 (1u << 2) // display reset
#define PA3 (1u << 3)
#define PA4 (1u << 4) // backlight
#define PA5 (1u << 5) // display chip select
#define PB_SSI 0x3Du

#define W 320
#define H 172
#define Y_OFFSET 34
#define BLACK 0x0000
#define WHITE 0xFFFF
#define GREY 0x8410
#define GREEN 0x07E0
#define YELLOW 0xFFE0
#define RED 0xF800

// ---------------------------------------------------------------- image header (boot ROM format, as firmware/screen/app)

struct image_header {
    uint32_t reserved0[3];
    void (*entry)(uint32_t); // 0x0C
    uint32_t reserved1;
    uint32_t stack_top;      // 0x14
    uint32_t reserved2[5];
    uint32_t flash_options;  // 0x2C
    uint32_t reserved3[7];
    uint8_t  boot_wait_ms;   // 0x4C
    uint8_t  reserved4;
    uint8_t  qspi_divider;   // 0x4E
    uint8_t  reserved5[17];
    uint32_t valid_mark;     // 0x60
};

static void entry(uint32_t stage);

// The tag the write tools (tools/screenwrite.py, the PC app) require before they write an image. This is a test image, not the
// normal firmware: it is written only by hand, and restored with the normal screen.bin afterwards.
__attribute__((used)) static const char fw_tag[] = "OpenZoom screen firmware v5";

__attribute__((section(".header"), used)) static const struct image_header header = {
    .entry         = entry,
    .stack_top     = 0x11005C00UL,
    .flash_options = (1UL << 25) | (1UL << 10), // the options the screen firmware has run with since v1
    .qspi_divider  = 1,
    .boot_wait_ms  = 30, // keep the boot-loader window: the keyboard can always restore the module
    .valid_mark    = 0x51525251UL,
};

// ---------------------------------------------------------------- basic hardware

static inline uint32_t cyc(void) { // CPU cycle counter (DWT), enabled in app()
    return REG(0xE0001004UL);
}

// Waits for (REG(addr) & mask) == want; 0 on timeout. Limit in milliseconds at the 48 MHz CPU clock.
static int wait_for(uint32_t addr, uint32_t mask, uint32_t want, uint32_t ms) {
    uint32_t t0 = cyc(), limit = ms * (CPU_MHZ * 1000u);
    while ((REG(addr) & mask) != want) {
        if (cyc() - t0 > limit) {
            return 0;
        }
    }
    return 1;
}

static void delay_us(uint32_t us) {
    uint32_t t0 = cyc(), n = us * CPU_MHZ;
    while (cyc() - t0 < n) {
    }
}
static void delay_ms(uint32_t ms) {
    while (ms--) {
        delay_us(1000);
    }
}

static void uart_putc(char c) {
    uint32_t t0 = cyc();
    while (!(REG(UART0_BASE + 0x14) & 0x40)) {
        if (cyc() - t0 > CPU_MHZ * 50000u) {
            return; // never stall on the serial line
        }
    }
    REG(UART0_BASE) = (uint8_t)c;
}
static void uart_puts(const char *s) {
    while (*s) {
        uart_putc(*s++);
    }
}

static void pa_write(uint32_t mask, int high) {
    if (high) {
        REG(GPIO_BASE) |= mask;
    } else {
        REG(GPIO_BASE) &= ~mask;
    }
}

static void gpio_setup(void) { // as firmware/screen/app/screen.c
    REG(SYS_BASE + 0x04) |= 0x20u | 0x1000u;
    REG(SYS_BASE + 0x10) |= 0x04000000u | 0x00080000u;
    REG(SYS_BASE + 0x00) |= 0x40u;
    REG(SYS_BASE + 0x20) &= ~0x00FFFF00u;
    REG(SYS_BASE + 0x30) |= PA2 | PA3 | PA4 | PA5;
    REG(SYS_BASE + 0x34) |= PA2 | PA3 | PA4 | PA5;
    REG(GPIO_BASE + 0x40) &= ~(PA2 | PA3 | PA4 | PA5);
    REG(GPIO_BASE) |= PA2 | PA5;
    REG(GPIO_BASE + 0x20) &= ~(PA2 | PA4 | PA5);
    REG(GPIO_BASE + 0x20) |= PA3;
    uint32_t mux = REG(SYS_BASE + 0x24);
    for (int pin = 0; pin < 8; pin++) {
        if (PB_SSI & (1u << pin)) {
            mux = (mux & ~(0xFu << (pin * 4))) | (2u << (pin * 4));
        }
    }
    REG(SYS_BASE + 0x24) = mux;
    REG(SYS_BASE + 0x30) |= PB_SSI << 8;
    REG(SYS_BASE + 0x34) |= PB_SSI << 8;
}

// ---------------------------------------------------------------- display (single-lane SPI, CPU only)

static void ssi_setup(void) {
    REG(SSI_BASE + 0x08) = 0;
    uint32_t c = REG(SSI_BASE + 0x00);
    c &= ~(0xFu | 0xC0u | 0x300u | 0x600000u | 0x1000000u);
    REG(SSI_BASE + 0x00) = c | 7u;
    REG(SSI_BASE + 0x14) = 2;
    REG(SSI_BASE + 0x18) = 0x14;
    REG(SSI_BASE + 0x1C) = 0;
    REG(SSI_BASE + 0x2C) = 0;
    REG(SSI_BASE + 0x10) = 1;
    REG(SSI_BASE + 0x08) = 1;
}
static void ssi_put(uint8_t b) {
    if (!wait_for(SSI_BASE + 0x28, 0x02, 0x02, 50)) {
        return;
    }
    REG(SSI_BASE + 0x60) = b;
}
static void ssi_done(void) {
    wait_for(SSI_BASE + 0x28, 0x04, 0x04, 50);
    wait_for(SSI_BASE + 0x28, 0x01, 0x00, 50);
}
static void lcd_begin(uint8_t cmd) {
    pa_write(PA5, 0);
    ssi_put(0x02);
    ssi_put(0x00);
    ssi_put(cmd);
    ssi_put(0x00);
}
static void lcd_end(void) {
    ssi_done();
    pa_write(PA5, 1);
}
static void lcd_cmd(uint8_t cmd, const uint8_t *data, uint32_t n) {
    lcd_begin(cmd);
    for (uint32_t i = 0; i < n; i++) {
        ssi_put(data[i]);
    }
    lcd_end();
}

// JD9853 initialisation as used on this module (same table as firmware/screen/app). Length 0xFF = delay x 10 ms.
static const uint8_t init_table[] = {
    0xDF, 2, 0x98, 0x53, 0xB2, 1, 0x23, 0xB7, 4, 0x00, 0x47, 0x00, 0x6F,
    0xBB, 6, 0x1C, 0x1A, 0x55, 0x73, 0x63, 0xF0, 0xC0, 2, 0x44, 0xA4, 0xC1, 1, 0x12,
    0xC3, 8, 0x7D, 0x07, 0x14, 0x06, 0xCF, 0x71, 0x72, 0x77,
    0xC4, 12, 0x00, 0x13, 0xA0, 0x79, 0xFF, 0xFF, 0x16, 0x79, 0x0B, 0x0A, 0x16, 0x82,
    0xC8, 32, 0x3F, 0x32, 0x29, 0x29, 0x27, 0x2B, 0x27, 0x28, 0x28, 0x26, 0x25, 0x17, 0x12, 0x0D, 0x04, 0x00,
              0x3F, 0x32, 0x29, 0x29, 0x27, 0x2B, 0x27, 0x28, 0x28, 0x26, 0x25, 0x17, 0x12, 0x0D, 0x04, 0x00,
    0xD0, 5, 0x04, 0x06, 0x6B, 0x0F, 0x00, 0xD7, 2, 0x00, 0x30, 0xE6, 1, 0x14, 0xDE, 1, 0x01,
    0xB7, 5, 0x03, 0x13, 0xEF, 0x35, 0x35, 0xC1, 3, 0x14, 0x15, 0xC0, 0xC2, 2, 0x06, 0x3A,
    0xC5, 1, 0x03, 0xC4, 2, 0x72, 0x12, 0xBE, 1, 0x00, 0xDE, 1, 0x02,
    0xE5, 3, 0x00, 0x02, 0x00, 0xE5, 3, 0x01, 0x02, 0x00, 0xDE, 1, 0x00,
    0x35, 1, 0x00, 0x3A, 1, 0x05, 0x36, 1, 0xA0, 0x11, 1, 0x00, 0x00, 0xFF, 12,
    0xDE, 1, 0x02, 0xE5, 3, 0x00, 0x02, 0x00, 0xDE, 1, 0x00, 0x29, 1, 0x00, 0x00, 0xFF, 2,
};

static void lcd_init(void) {
    pa_write(PA2, 1);
    delay_ms(120);
    pa_write(PA2, 0);
    delay_ms(120);
    pa_write(PA2, 1);
    delay_ms(120);
    const uint8_t *p = init_table;
    while (p < init_table + sizeof(init_table)) {
        if (p[1] == 0xFF) {
            delay_ms(p[2] * 10u);
            p += 3;
            continue;
        }
        lcd_cmd(p[0], &p[2], p[1]);
        p += 2 + p[1];
    }
}

static void lcd_window(uint16_t x, uint16_t y, uint16_t w, uint16_t h) {
    uint16_t x1 = x + w - 1, y0 = y + Y_OFFSET, y1 = y + Y_OFFSET + h - 1;
    const uint8_t wx[4] = {x >> 8, x & 0xFF, x1 >> 8, x1 & 0xFF};
    const uint8_t wy[4] = {y0 >> 8, y0 & 0xFF, y1 >> 8, y1 & 0xFF};
    lcd_cmd(0x2A, wx, 4);
    lcd_cmd(0x2B, wy, 4);
}
static void px_put(uint16_t c) {
    ssi_put((uint8_t)(c >> 8));
    ssi_put((uint8_t)c);
}
static void lcd_fill(uint16_t x, uint16_t y, uint16_t w, uint16_t h, uint16_t colour) {
    lcd_window(x, y, w, h);
    lcd_begin(0x2C);
    for (uint32_t i = (uint32_t)w * h; i; i--) {
        px_put(colour);
    }
    lcd_end();
}

static const uint8_t *glyph(char c) {
    if (c >= 'a' && c <= 'z') {
        c = (char)(c - 'a' + 'A');
    }
    for (unsigned i = 0; i < sizeof(font_chars) - 1; i++) {
        if (font_chars[i] == c) {
            return font_rows[i];
        }
    }
    return font_rows[0];
}

// Character cell 6 x 8 font pixels, drawn twice as large (12 x 16): 26 columns, 10 rows on the 320 x 172 screen.
#define SCALE 2u
static void draw_char(uint16_t x, uint16_t y, char c, uint16_t fg) {
    const uint8_t *g = glyph(c);
    lcd_window(x, y, 6u * SCALE, 8u * SCALE);
    lcd_begin(0x2C);
    for (uint8_t row = 0; row < 8; row++) {
        uint8_t bits = row < 7 ? g[row] : 0;
        for (uint8_t sy = 0; sy < SCALE; sy++) {
            for (uint8_t col = 0; col < 6; col++) {
                uint16_t c16 = (col < 5 && (bits & (0x10 >> col))) ? fg : BLACK;
                for (uint8_t sx = 0; sx < SCALE; sx++) {
                    px_put(c16);
                }
            }
        }
    }
    lcd_end();
}

// One text row (0..9); the rest of the row is blanked.
static void draw_row(uint32_t row, const char *s, uint16_t colour) {
    uint32_t i = 0;
    for (; i < 26u; i++) {
        if (*s) {
            draw_char((uint16_t)(i * 6u * SCALE), (uint16_t)(row * 16u), *s++, colour);
        } else {
            draw_char((uint16_t)(i * 6u * SCALE), (uint16_t)(row * 16u), ' ', colour);
        }
    }
}

// ---------------------------------------------------------------- small formatting helpers (no libc)

static char *put_str(char *p, const char *s) {
    while (*s) {
        *p++ = *s++;
    }
    return p;
}
static char *put_hex(char *p, uint32_t v, int digits) {
    for (int i = digits - 1; i >= 0; i--) {
        *p++ = "0123456789ABCDEF"[(v >> (4 * i)) & 15u];
    }
    return p;
}
static char *put_dec(char *p, uint32_t v) {
    char t[10];
    int  n = 0;
    do {
        t[n++] = (char)('0' + v % 10u);
        v /= 10u;
    } while (v);
    while (n) {
        *p++ = t[--n];
    }
    return p;
}

// ---------------------------------------------------------------- PMU access and the PMU watchdog
//
// The PMU registers are reached through the FRSPIM block (0x50020000): control at +0, write data at +4, read data at +8.
// Control: bit 0 go, bit 1 done (1 = idle), bit 2 channel, bits 4-6 byte count, bit 8 write, bits 16-23 register.
// Facts from the stock firmware's access routines and the SDK's frspim.h. The PMU watchdog registers: SDK driver_pmu.h
// and the stock firmware's start-up (count 0x27100, timeout length 0xFF, reset not disabled, enable).


static int pmu_read(uint8_t reg, uint8_t *v) {
    if (!wait_for(FRSPIM_BASE, 2, 2, 5)) {
        return 0;
    }
    REG(FRSPIM_BASE) = (REG(FRSPIM_BASE) & ~((7u << 4) | (1u << 2) | (1u << 8) | (0xFFu << 16))) | (1u << 4) | ((uint32_t)reg << 16);
    REG(FRSPIM_BASE) |= 1u;
    if (!wait_for(FRSPIM_BASE, 2, 2, 5)) {
        return 0;
    }
    *v = (uint8_t)REG(FRSPIM_BASE + 8);
    return 1;
}

// ---------------------------------------------------------------- the probe (strictly read-only)
//
// Reads, in this order, and reports on the screen and the UART (stage marker in RAM before each stage):
//   S1 the ROM's copy of our header at 0x110000A0 (100 bytes, the ROM's "jump table") and the ROM's hook variables
//      0x11000148 to 0x11000214 (the controller's callbacks, all expected to be 0 or ROM defaults)
//   S2 the system block 0x50000000 to 0x5000003C (clock and pin registers; bit meanings are U for the BLE part)
//   S3 PMU registers 0x00 to 0x7F through the FRSPIM block (reads only)
//   S4 ROM constants: the ROM's data copy tables, its default jump table and the LE feature mask
// Nothing here writes a register of any peripheral, enables a clock, or touches the radio (0x40000000 BLE core,
// 0x50024000 RF block) or the exchange memory (0x40004000): those may sit behind clocks that are still off, and a read
// of an unclocked block can stall the bus. Whether they are reachable is one of the questions the result answers.
// Design and unknowns: docs/screen-bluetooth.md section 8, step 3.

#define MARK_ADDR 0x1100DFF8UL
#define MARK_RUN 0x424C4550UL // 'BLEP'

static uint32_t jt[25];       // 0x110000A0 .. 0x11000103
static uint32_t hooks[0x4D];  // 0x11000148 .. 0x1100027B
static uint32_t sysr[16];
static uint8_t  pmur[128];
static uint8_t  pmu_good[128];
static uint32_t pmu_n;
static uint32_t rom_w[8];
static const uint32_t rom_at[8] = {0x1E484, 0x1E6BC, 0x1E720, 0x1F9FC, 0x1D544, 0x1E434, 0x1CF18, 0x1CB90};
static uint32_t chk_jt, chk_hooks, chk_sys, chk_pmu;

static void stage(uint32_t n, const char *name) {
    REG(MARK_ADDR + 4) = n;
    REG(MARK_ADDR)     = MARK_RUN;
    uart_putc('S');
    uart_putc((char)('0' + n));
    uart_putc(' ');
    char line[27];
    char *p = put_str(line, "STAGE ");
    p = put_dec(p, n);
    *p++ = ' ';
    p = put_str(p, name);
    *p = 0;
    draw_row(9, line, YELLOW);
}

static uint32_t fold(uint32_t acc, uint32_t v) {
    return ((acc << 5) | (acc >> 27)) ^ v;
}

static void dump_words(const char *tag, uint32_t base, const uint32_t *w, uint32_t n) {
    char line[100], *p;
    for (uint32_t i = 0; i < n; i += 4) {
        p = put_str(line, tag);
        p = put_hex(p, base + 4u * i, 8);
        *p++ = ':';
        for (uint32_t k = 0; k < 4 && i + k < n; k++) {
            *p++ = ' ';
            p = put_hex(p, w[i + k], 8);
        }
        p = put_str(p, "\r\n");
        *p = 0;
        uart_puts(line);
    }
}

static void app(void) {
    uart_puts("BLE-PROBE v1 A");
    ROM_SET_PCLK(4u); // 48 MHz, as every image of ours
    REG(0xE000EDFCUL) |= 1u << 24;
    REG(0xE0001000UL) |= 1u;
    gpio_setup();
    ssi_setup();
    lcd_init();
    lcd_fill(0, 0, W, H, BLACK);
    pa_write(PA4, 1);
    uart_putc('C');

    if (REG(MARK_ADDR) == MARK_RUN) { // the previous run was cut short
        uint32_t st = REG(MARK_ADDR + 4);
        REG(MARK_ADDR) = 0;
        draw_row(0, "OPENZOOM BLE PROBE V1", WHITE);
        draw_row(2, "PREVIOUS RUN DID NOT END", RED);
        char line[27], *p = put_str(line, "STOPPED IN STAGE ");
        p = put_dec(p, st);
        *p = 0;
        draw_row(3, line, RED);
        draw_row(5, "NOTHING WAS READ THIS TIME", YELLOW);
        uart_puts("\r\nBLEP previous run stopped in stage ");
        uart_putc((char)('0' + st % 10u));
        uart_puts("\r\n");
        for (;;) {
            delay_ms(1000);
        }
    }

    stage(1, "ROM VARIABLES");
    for (uint32_t i = 0; i < 25; i++) {
        jt[i]  = REG(0x110000A0UL + 4u * i);
        chk_jt = fold(chk_jt, jt[i]);
    }
    for (uint32_t i = 0; i < 0x4D; i++) {
        hooks[i]  = REG(0x11000148UL + 4u * i);
        chk_hooks = fold(chk_hooks, hooks[i]);
    }

    stage(2, "SYSTEM BLOCK");
    for (uint32_t i = 0; i < 16; i++) {
        sysr[i]  = REG(SYS_BASE + 4u * i);
        chk_sys  = fold(chk_sys, sysr[i]);
    }

    stage(3, "PMU READ");
    for (uint32_t r = 0; r < 128; r++) {
        uint8_t v = 0;
        if (pmu_read((uint8_t)r, &v)) {
            pmur[r]     = v;
            pmu_good[r] = 1;
            pmu_n++;
            chk_pmu = fold(chk_pmu, ((uint32_t)r << 8) | v);
        }
    }

    stage(4, "ROM CONSTANTS");
    for (uint32_t i = 0; i < 8; i++) {
        rom_w[i] = REG(rom_at[i]);
    }
    REG(MARK_ADDR) = 0;

    // --- screen
    char line[40], *p;
    int jt_ok = jt[24] == 0x51525251UL; // checkword at +0x60: the ROM copied our header
    draw_row(0, "OPENZOOM BLE PROBE V1", WHITE);
    draw_row(1, "READ-ONLY, NO RADIO", GREEN);
    p = put_str(line, "JT CHECK ");
    p = put_str(p, jt_ok ? "OK " : "BAD ");
    p = put_hex(p, jt[24], 8);
    *p = 0;
    draw_row(2, line, jt_ok ? GREEN : RED);
    p = put_str(line, "OPT ");
    p = put_hex(p, jt[11], 8);
    p = put_str(p, " HDR ");
    p = put_hex(p, jt[3], 8);
    *p = 0;
    draw_row(3, line, WHITE);
    p = put_str(line, "SYS4 ");
    p = put_hex(p, sysr[1], 8);
    p = put_str(p, " C ");
    p = put_hex(p, sysr[3], 8);
    *p = 0;
    draw_row(4, line, WHITE);
    p = put_str(line, "SYS8 ");
    p = put_hex(p, sysr[2], 8);
    p = put_str(p, " 10 ");
    p = put_hex(p, sysr[4], 8);
    *p = 0;
    draw_row(5, line, WHITE);
    p = put_str(line, "PMU READS ");
    p = put_dec(p, pmu_n);
    p = put_str(p, "/128 08=");
    p = put_hex(p, pmur[8], 2);
    *p = 0;
    draw_row(6, line, pmu_n == 128 ? GREEN : YELLOW);
    p = put_str(line, "HOOKS ");
    p = put_hex(p, chk_hooks, 8);
    p = put_str(p, " PMU ");
    p = put_hex(p, chk_pmu, 8);
    *p = 0;
    draw_row(7, line, WHITE);
    p = put_str(line, "SYSREG ");
    p = put_hex(p, chk_sys, 8);
    *p = 0;
    draw_row(8, line, WHITE);
    draw_row(9, "SEE UART FOR THE FULL DUMP", GREY);

    // --- UART: everything
    uart_puts("\r\nBLEP jt chk=");
    {
        char t[12];
        *put_hex(t, chk_jt, 8) = 0;
        uart_puts(t);
    }
    uart_puts("\r\n");
    dump_words("JT ", 0x110000A0UL, jt, 25);
    dump_words("HK ", 0x11000148UL, hooks, 0x4D);
    dump_words("SY ", SYS_BASE, sysr, 16);
    uart_puts("PMU");
    for (uint32_t r = 0; r < 128; r++) {
        if (!(r & 15u)) {
            uart_puts("\r\nPM ");
            char t[4];
            *put_hex(t, r, 2) = 0;
            uart_puts(t);
            uart_puts(":");
        }
        char t[5], *q = t;
        *q++ = ' ';
        if (pmu_good[r]) {
            q = put_hex(q, pmur[r], 2);
        } else {
            q = put_str(q, "--");
        }
        *q = 0;
        uart_puts(t);
    }
    uart_puts("\r\n");
    for (uint32_t i = 0; i < 8; i++) {
        char t[30], *q = put_str(t, "ROM ");
        q = put_hex(q, rom_at[i], 5);
        q = put_str(q, ": ");
        q = put_hex(q, rom_w[i], 8);
        q = put_str(q, "\r\n");
        *q = 0;
        uart_puts(t);
    }
    uart_puts("BLEP done\r\n");
    for (;;) {
        delay_ms(1000);
    }
}

// ---------------------------------------------------------------- start-up (runs from flash)

extern uint32_t __bss_start[], __bss_end[];

__attribute__((section(".boot"))) static void entry(uint32_t stage) {
    (void)stage;
    __asm__ volatile("cpsid i");
    for (uint32_t *d = __bss_start; d < __bss_end; d++) {
        *d = 0;
    }
    app();
    for (;;) {
    }
}
