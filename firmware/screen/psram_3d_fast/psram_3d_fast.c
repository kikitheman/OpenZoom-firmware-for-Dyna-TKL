// SPDX-License-Identifier: GPL-3.0-or-later
// OpenZoom screen-module PSRAM 3D demo, FAST variants (FR8008HP, Cortex-M3). Research image, not a screen firmware.
// Successor of psram_3d (docs/screen-psram.md section 9, run on the owner's module). Options, estimates and risks: section 10.
// Built, NOT run on any module yet. Build options (build.sh): SPEED 96|48, ROWDMA, INCEDGE, HOLEOPT, HUD full|lite|off, PROFILE.
// Successor of psram_fb2 (section 8, run on the owner's module: DMA-PSRAM PASS 52/52, about 30 fps, draw 32 ms, flush 18 ms).
// The bring-up code (display, UART, PMU watchdog, PSRAM controller, DMA set-up, checked flushes) is that of psram_fb2, unchanged.
//
// What it does, in this order (every wait has a timeout; the stage is written to RAM and the UART before it starts):
//   1. CPU clock (SPEED: 96 MHz after a check against the UART, else 48 MHz), display and backlight up (single-lane, CPU only).
//   2. If the previous run of this image never finished (marker in RAM), it only says so and stops.
//   3. PMU: IO LDO switch on, watchdog armed (the settings the passed psram_test used). Without the watchdog nothing touches the PSRAM.
//   4. PSRAM controller bring-up, as psram_test, psram_fb and psram_fb2; address-in-address pass over the whole 2 MB window.
//   5. The planet's surface map (32 KB) and, when the hole scene is built in, the lens map of the black hole (computed by integrating
//      light paths in fixed point, about 12,000 lit pixels, 50 KB) are generated into the PSRAM.
//   6. Two frame buffers (A at 0x22000000, B at 0x2201AE00), a test card in each, flushed by DMA with the checks.
//   7. THE PROFILE: micro-measurements with the cycle counter (flash against RAM instruction fetch, PSRAM burst writes with and
//      without the DMA reading the other buffer, the pieces of the planet picture), shown 12 s on the screen and on the UART.
//   8. The demo: the CPU draws one buffer while the DMA flushes the other (psram_fb2's method). Scenes in turn, 12 s each: the
//      torus (software triangle renderer), the black hole, and the planet of psram_fb2 as the baseline. Every scene reports its
//      own phase split (milliseconds per frame for each part of the drawing) next to the fps, frame, draw, flush and wait times.
// The watchdog stays armed while the demo runs and is fed once per frame (and after the long checks).
//
// Register addresses and bit meanings: FR800x SDK headers (facts only), our own analysis of the stock firmware and the boot ROM.
// The display and DMA set-up are those of firmware/screen/app/screen.c (ours). Code and comments are our own.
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

// ---- build options (build.sh passes them as -D; the defaults are the "everything on" image)
#ifndef SPEED
#define SPEED 96 // CPU clock, MHz: 96 or 48
#endif
#ifndef ROWDMA
#define ROWDMA 1 // finished rows are copied into the PSRAM by a second DMA channel (needs the self-test to pass)
#endif
#ifndef INCEDGE
#define INCEDGE 1 // torus: incremental edges (p3d_scenes.h)
#endif
#ifndef HOLEOPT
#define HOLEOPT 1 // hole: one block per row, read by a DMA channel while the row before is drawn (p3d_scenes.h)
#endif
#ifndef HUD_MODE
#define HUD_MODE 1 // 0 full HUD (as psram_3d), 1 lite (7 lines, phases packed), 2 off (only a corner readout: fps and draw ms)
#endif
#ifndef PROFILE
#define PROFILE 0 // 1 = keep the profile stage of psram_3d (12 s of micro-measurements) in the image; it needs about 3 KB of RAM
#endif
#ifndef SCENE_SEL
#define SCENE_SEL 3 // 0 planet, 1 torus, 2 hole, 3 all in turn (torus, hole; with PROFILE also the planet)
#endif
#define USES_PLANET (SCENE_SEL == 0 || PROFILE) // the planet's code and tables are compiled in only when needed (RAM)
#if SPEED != 96 && SPEED != 48
#error SPEED must be 96 or 48
#endif

// The clock in use. The cycle counter (DWT) counts CPU cycles, so every conversion from cycles to time divides by this: the HUD,
// the profile, the animation time base, the delay loops, every timeout. It is 48 until start-up has checked 96 MHz.
static uint32_t cpu_mhz; // set to 48 first thing in app() (no initialised data: .data is discarded by the linker script)
#define CPU_MHZ cpu_mhz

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

__attribute__((noreturn)) static void entry(uint32_t stage);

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

// Waits for (REG(addr) & mask) == want; 0 on timeout. Limit in milliseconds (the cycle counter counts the clock in use).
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
static char *put_rate(char *p, uint32_t tenths) { // 123 -> "12.3"
    p = put_dec(p, tenths / 10u);
    *p++ = '.';
    *p++ = (char)('0' + tenths % 10u);
    return p;
}

// ---------------------------------------------------------------- PMU access and the PMU watchdog
//
// The PMU registers are reached through the FRSPIM block (0x50020000): control at +0, write data at +4, read data at +8.
// Control: bit 0 go, bit 1 done (1 = idle), bit 2 channel, bits 4-6 byte count, bit 8 write, bits 16-23 register.
// Facts from the stock firmware's access routines and the SDK's frspim.h. The PMU watchdog registers: SDK driver_pmu.h
// and the stock firmware's start-up (count 0x27100, timeout length 0xFF, reset not disabled, enable).

static int pmu_ok;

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
static int pmu_write(uint8_t reg, uint8_t v) {
    if (!wait_for(FRSPIM_BASE, 2, 2, 5)) {
        return 0;
    }
    REG(FRSPIM_BASE) = (REG(FRSPIM_BASE) & ~((7u << 4) | (1u << 2) | (0xFFu << 16))) | (1u << 4) | (1u << 8) | ((uint32_t)reg << 16);
    REG(FRSPIM_BASE + 4) = v;
    REG(FRSPIM_BASE) |= 1u;
    return wait_for(FRSPIM_BASE, 2, 2, 5);
}

#define PMU_IOLDO_CFG_1 0x08 // bit 3: IO LDO switch (SDK pmu_ioldosw_ctrl)
#define PMU_RST_CTRL 0x25    // bit 7: 1 = watchdog does not reset the system
#define PMU_WDT_CTRL 0x26    // bit 0 enable, bit 1 clear (feed), bit 2 interrupt enable
#define PMU_WDT_CNT0 0x27    // 24-bit count, low byte first
#define PMU_WDT_TOUT 0x2A    // length of the grace period after the count
#define PMU_PORTE_XOR 0x56   // bit 4: set by the stock firmware and the SDK when it arms the watchdog

static uint32_t wdt_on;

static void wdt_feed(void) {
    uint8_t v;
    if (!wdt_on || !pmu_read(PMU_WDT_CTRL, &v)) {
        return;
    }
    pmu_write(PMU_WDT_CTRL, v | 2u);
    delay_us(50);
    pmu_write(PMU_WDT_CTRL, v & ~2u);
}

static int wdt_arm(void) { // 1 = armed and read back as enabled
    uint8_t v;
    if (!pmu_write(PMU_WDT_CNT0, 0x00) || !pmu_write(PMU_WDT_CNT0 + 1, 0x71) || !pmu_write(PMU_WDT_CNT0 + 2, 0x02) ||
        !pmu_write(PMU_WDT_TOUT, 0xFF) || !pmu_read(PMU_RST_CTRL, &v) || !pmu_write(PMU_RST_CTRL, v & 0x7Fu) ||
        !pmu_write(PMU_WDT_CTRL, 1u) || !pmu_read(PMU_PORTE_XOR, &v) || !pmu_write(PMU_PORTE_XOR, v | 0x10u) ||
        !pmu_read(PMU_WDT_CTRL, &v) || !(v & 1u)) {
        return 0;
    }
    wdt_on = 1;
    return 1;
}

static int wdt_disarm(void) { // 1 = read back as off
    uint8_t v;
    if (!wdt_on) {
        return 1;
    }
    if (!pmu_read(PMU_WDT_CTRL, &v) || !pmu_write(PMU_WDT_CTRL, v & ~1u) || !pmu_read(PMU_WDT_CTRL, &v) || (v & 1u)) {
        return 0;
    }
    wdt_on = 0;
    return 1;
}

// ---------------------------------------------------------------- PSRAM controller
//
// Registers (SDK driver_qspi.h layout, matched against the stock firmware's set-up, docs/screen-psram.md):
#define Q_CONFIG 0x00   // bit0 enable, 1 cpol, 2 cpha, 7 direct access, 8 legacy, 16 remap, 19-22 baud, 23 decoder, 31 idle
#define Q_READ 0x04     // opcode 0-7, instruction type 8-9, address type 12-13, data type 16-17, mode 20, dummy 24-28
#define Q_WRITE 0x08    // opcode 0-7, disable WEL 8, address type 12-13, data type 16-17, dummy 24-28
#define Q_DELAY 0x0C    // start offset 0-7, end offset 8-15, de-select 24-31
#define Q_CAPTURE 0x10  // loop-back clock 0, capture delay 1-4
#define Q_REMAP 0x24    // address the window is remapped to
#define Q_MODE 0x28     // mode bits
#define Q_POLL 0x38     // bit 14: disable status polling
#define Q_CMD 0x90      // command: execute 0, progress 1, read bytes 20-22, read enable 23, opcode 24-31
#define Q_RDATA 0xA0
#define Q_CS 0xB4       // read break 0, page boundary protect 1, CS off after first byte 2, boundary 16-27
#define Q_ID 0xFC

static void q_set(uint32_t off, uint32_t mask, uint32_t val) {
    REG(PSRAM_CTRL + off) = (REG(PSRAM_CTRL + off) & ~mask) | val;
}

static int q_idle(void) {
    return wait_for(PSRAM_CTRL + Q_CONFIG, 1u << 31, 1u << 31, 20);
}

// One command through the controller's own command engine (single-lane unless the PSRAM is in quad mode).
static int q_cmd(uint32_t word) {
    if (!q_idle()) {
        return 0;
    }
    REG(PSRAM_CTRL + Q_CMD) = word;
    REG(PSRAM_CTRL + Q_CMD) |= 1u;
    delay_us(2);
    return wait_for(PSRAM_CTRL + Q_CMD, 2, 0, 20);
}

static uint32_t psram_id;     // 24 bits read with command 0x9F before quad mode: informational, meaning not verified
static uint32_t ctrl_id;      // controller's id register
static uint32_t psram_step;   // how far psram_up() got (0 = nothing, 7 = done)

static int psram_up(void) {
    REG(SYS_BASE + 0x04) |= 0x20u;       // as the stock firmware: clock enable bit 5 and ...
    REG(SYS_BASE + 0x10) |= 0x04000000u; // ... bus clock bit 26 (both are already set by gpio_setup)
    // Pins PC0..PC5 to function 0xC (the stock firmware's call, six times).
    uint32_t m = REG(SYS_BASE + 0x28);
    for (uint32_t n = 0; n < 6; n++) {
        m = (m & ~(0xFu << (4u * n))) | (0xCu << (4u * n));
    }
    REG(SYS_BASE + 0x28) = m;
    psram_step = 1;
    // Controller clocks: bit 17 reference clock on, bit 19 bus clock on, bits 22-23 (pad output control) 0,
    // bits 10-11 reference select = 1 (96 MHz).
    uint32_t r = REG(SYS_BASE + 0x08);
    r &= ~((3u << 22) | (3u << 10));
    r |= (1u << 17) | (1u << 19) | (1u << 10);
    REG(SYS_BASE + 0x08) = r;
    delay_us(10);
    ctrl_id = REG(PSRAM_CTRL + Q_ID); // first access to the block, after its clocks are on
    psram_step = 2;
    if (!q_cmd(0x66u << 24) || !q_cmd(0x99u << 24)) { // reset enable, reset
        return 0;
    }
    delay_us(50);
    psram_step = 3;
    if (!q_cmd((0x9Fu << 24) | (1u << 23) | (2u << 20))) { // read id, 3 bytes
        return 0;
    }
    psram_id = REG(PSRAM_CTRL + Q_RDATA) & 0xFFFFFFu;
    psram_step = 4;
    if (!q_cmd(0x35u << 24)) { // enter quad mode
        return 0;
    }
    psram_step = 5;
    if (!q_idle()) {
        return 0;
    }
    // Direct-access read: fast read 0x0B, all phases four-wire, 4 dummy cycles, no mode byte.
    q_set(Q_READ, 0xFFu | (3u << 8) | (3u << 12) | (3u << 16) | (1u << 20) | (0x1Fu << 24),
          0x0Bu | (2u << 8) | (2u << 12) | (2u << 16) | (0u << 20) | (4u << 24));
    REG(PSRAM_CTRL + Q_MODE) = 0;
    // Direct-access write: quad page program 0x38, address and data four-wire, no dummy, no write-enable latch.
    q_set(Q_WRITE, 0xFFu | (1u << 8) | (3u << 12) | (3u << 16) | (0x1Fu << 24),
          0x38u | (1u << 8) | (2u << 12) | (2u << 16));
    // Mode 0, direct access on, legacy off, address remap on, baud divider 2, address decoder on.
    q_set(Q_CONFIG, (1u << 1) | (1u << 2) | (1u << 7) | (1u << 8) | (1u << 16) | (0xFu << 19) | (1u << 23),
          (1u << 7) | (1u << 16) | (1u << 23));
    q_set(Q_POLL, 1u << 14, 1u << 14);
    q_set(Q_CAPTURE, 0x1Fu, 1u | (3u << 1)); // loop-back clock on, capture delay 3
    q_set(Q_DELAY, 0xFF0000FFu | 0xFF00u, 2u | (2u << 8) | (2u << 24));
    q_set(Q_CS, 7u | (0xFFFu << 16), 7u | (0x40u << 16)); // read break, page protect, CS off after first byte, 0x40
    REG(PSRAM_CTRL + Q_REMAP) = (uint32_t)PSRAM_WIN;
    q_set(Q_CONFIG, 1u, 1u);                               // enable
    psram_step = 6;
    if (!(REG(PSRAM_CTRL + Q_CONFIG) & 1u)) {
        return 0;
    }
    psram_step = 7;
    return 1;
}


// ---------------------------------------------------------------- burst helpers (eight words per bus burst: LDM / STM)
//
// psram_test measured these at 21.4 MB/s write and 11.6 MB/s read against 19.1 and 5.9 for single word accesses.

static void burst_copy(volatile uint32_t *dst, const volatile uint32_t *src, uint32_t blocks) {
    __asm__ volatile("1: ldmia %1!, {r2-r9}\n"
                     "stmia %0!, {r2-r9}\n"
                     "subs %2, %2, #1\n"
                     "bne 1b\n"
                     : "+r"(dst), "+r"(src), "+r"(blocks)
                     :
                     : "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9", "memory", "cc");
}

static void burst_fill(volatile uint32_t *dst, const uint32_t *pat8, uint32_t blocks) {
    __asm__ volatile("ldmia %1, {r2-r9}\n"
                     "1: stmia %0!, {r2-r9}\n"
                     "subs %2, %2, #1\n"
                     "bne 1b\n"
                     : "+r"(dst), "+r"(pat8), "+r"(blocks)
                     :
                     : "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9", "memory", "cc");
}

// Checksum over blocks of eight words (add, xor, rotate): any changed, lost or moved word changes it.
static uint32_t cks_burst(const volatile uint32_t *p, uint32_t blocks) {
    uint32_t acc = 0x12345678u;
    __asm__ volatile("1: ldmia %0!, {r2-r9}\n"
                     "add %2, %2, r2\n"
                     "eor %2, %2, r3\n"
                     "add %2, %2, r4\n"
                     "eor %2, %2, r5\n"
                     "add %2, %2, r6\n"
                     "eor %2, %2, r7\n"
                     "add %2, %2, r8\n"
                     "eor %2, %2, r9\n"
                     "ror %2, %2, #7\n"
                     "subs %1, %1, #1\n"
                     "bne 1b\n"
                     : "+r"(p), "+r"(blocks), "+r"(acc)
                     :
                     : "r2", "r3", "r4", "r5", "r6", "r7", "r8", "r9", "memory", "cc");
    return acc;
}


// ---------------------------------------------------------------- PSRAM layout
//
//   0x22000000  frame buffer A, 320 x 172 RGB565, 110,080 bytes (27,520 words = 3,440 blocks of eight)
//   0x2201AE00  frame buffer B, the same size (section 5 of docs/screen-psram.md: second buffer at +0x1AE00)
//   0x22040000  surface map of the planet, 256 x 128 bytes
//   0x22048000  light-path table of the black hole, 129 x 129 bytes
//   0x2204C000  row table of the lens map (offset and count per row, 1,028 bytes)
//   0x22050000  lens map entries, 4 bytes each, up to 49,152 (196,608 bytes, to 0x22080000)
// Nothing else is used; the Z-buffer of the torus scene is one row long and lives in RAM (no Z-buffer in the PSRAM).
//
// The frame buffers are written only with 8-word bursts (one 640-byte row at a time, composed in RAM first); no halfword or
// single-pixel store goes to the PSRAM in this image after the start-up tests. The lens map is also written with bursts and read
// back, during the demo, with bursts; the light-path table is written and read byte by byte at start-up only.

#define FB_WORDS ((uint32_t)W * H / 2u)
#define FB_BYTES 0x1AE00u
#define FB_BASE(b) (PSRAM_WIN + (uint32_t)(b) * FB_BYTES)
#define TEX ((volatile uint8_t *)(PSRAM_WIN + 0x40000u))
#define HOLE_T ((volatile uint8_t *)(PSRAM_WIN + 0x48000u))
#define HOLE_TAB ((volatile uint16_t *)(PSRAM_WIN + 0x4C000u))
#define HOLE_ENT ((volatile uint32_t *)(PSRAM_WIN + 0x50000u))

static void fl_poll(void);
#define ROW_HOOK() fl_poll() // the display DMA is serviced after every finished row
#define CYC() cyc()
#define FEED() wdt_feed()

// The scenes call these (p3d_scenes.h): the finished row is copied into the frame buffer (by DMA when ROWDMA is on and passed its
// self-test), the hole's entry blocks are fetched. Defined below, after the DMA set-up.
static void row_out(volatile uint32_t *d);
static void row_end(void);
static void ent_fetch(uint32_t b, const volatile uint32_t *src, uint32_t n);
__attribute__((unused)) static void ent_wait(uint32_t b);
#define ROW_OUT(y, dst) row_out((dst) + (uint32_t)(y) * (W / 2))
#define ROW_END() row_end()
#define ENT_FETCH(b, src, n) ent_fetch((b), (src), (n))
#define ENT_WAIT(b) ent_wait(b)
#include "p3d_scenes.h"

// ---------------------------------------------------------------- display link in quad mode, and the DMA

#define SSI_SR (SSI_BASE + 0x28)
#define SSI_DMACR (SSI_BASE + 0x4C)
#define SSI_DMATDLR (SSI_BASE + 0x50)
#define SSI_DR (SSI_BASE + 0x60)
#define SSI_SPI_CTRLR0 (SSI_BASE + 0xF4)

// Pixel data on all four display lines, 16-bit frames, transmit only (as firmware/screen/app/screen.c ssi_quad).
static void ssi_quad(int on) {
    REG(SSI_BASE + 0x08) = 0; // registers change only while the block is off
    uint32_t c = REG(SSI_BASE + 0x00) & ~(0xFu | 0x300u | 0x600000u);
    if (on) {
        REG(SSI_BASE + 0x00) = c | 0xFu | 0x100u | 0x400000u;
        REG(SSI_SPI_CTRLR0)  = (REG(SSI_SPI_CTRLR0) & ~(0x3u | 0x3Cu | 0x300u | 0xF800u)) | 2u | 3u << 8;
    } else {
        REG(SSI_BASE + 0x00) = c | 7u; // 8-bit frames, standard SPI (as ssi_setup)
    }
    REG(SSI_BASE + 0x08) = 1;
}

// DesignWare AHB DMA controller at 0x20020000, channel 0, memory to the display block's data register, hardware
// handshake request 1 (as screen.c dma_fill). Differences from dma_fill: the SOURCE ADDRESS INCREMENTS (it walks the frame
// buffer) and the source is the PSRAM window.
#define DMA_BASE 0x20020000UL
#define DMA_CH0 DMA_BASE
#define DMA_RAW_ERR (DMA_BASE + 0x2E0) // raw error status (DW_ahb_dmac layout; read on every block, meaning on this chip not verified)
#define DMA_CLEAR_TFR (DMA_BASE + 0x338)
#define DMA_CLEAR_BLOCK (DMA_BASE + 0x340)
#define DMA_CLEAR_ERR (DMA_BASE + 0x358)
#define DMA_CFG (DMA_BASE + 0x398)
#define DMA_CHEN (DMA_BASE + 0x3A0)

static void dma_setup(void) {
    REG(SYS_BASE + 0x04) |= 0x80000u; // DMA clock
    REG(SYS_BASE + 0x14) = (REG(SYS_BASE + 0x14) & ~0x00F00000u) | 0x00100000u; // as the stock firmware's display DMA set-up
    REG(DMA_CFG)         = 1;
}

// ---- memory-to-memory DMA on channels 1 and 2 (never tried on this chip before this image; every use has a timeout and a CPU fallback)
//
// Same controller as the display flush (channel 0, above). Channel registers are 0x58 apart (DW_ahb_dmac layout, as the flush's
// channel 0 registers). Channel 1 copies a finished 640-byte row from the line buffer in RAM into the frame buffer in the PSRAM;
// channel 2 reads the entries of the next hole row from the PSRAM into RAM. Software handshake, 32-bit transfers, bursts of 8 words,
// no interrupt. Before a channel is used it is probed (its source register must hold a value written to it) and self-tested (a pattern
// copied both ways must arrive exactly); a channel that fails either stays off and the CPU does the work, as in psram_3d.
#define DMA_CH(n) (DMA_BASE + 0x58UL * (n))
#define DMX_SCRATCH (PSRAM_WIN + 0x1F0000UL) // 64 KB at the end of the window, used by nothing else
static uint32_t dmx_ok;      // bit n set: channel n passed its probe and self-test
static uint32_t dmx_fail[3]; // per channel: 0 = ok or not asked, else a code: 1 probe, 2 RAM -> PSRAM wrong, 3 PSRAM -> RAM wrong, 4 timeout, 5 error flag
static uint32_t rowdma_on, ent_dma_on;
static uint32_t rd_errs, rd_tmo, rd_chk, rd_bad, en_errs, en_tmo, en_chk, en_bad, frame_ctr;
static volatile uint32_t *rd_dst;
static uint32_t *rd_src;
static uint32_t  rd_busy, en_pend, en_b, en_n, en_verify;
static const volatile uint32_t *en_src;

static void dmx_start(uint32_t ch, uint32_t dst, uint32_t src, uint32_t words) {
    uint32_t c = DMA_CH(ch);
    REG(c + 0x00) = src;
    REG(c + 0x08) = dst;
    REG(c + 0x10) = 0;                                          // no linked list
    REG(c + 0x18) = 2u << 1 | 2u << 4 | 2u << 11 | 2u << 14;   // 32 bit both sides, both addresses increment, bursts of 8, memory to memory
    REG(c + 0x1C) = words;
    REG(c + 0x40) = 3u << 10;                                   // software handshake both sides, no suspend, priority 0
    REG(c + 0x44) = REG(c + 0x44) & ~(1u << 1 | 0xFu << 7 | 0xFu << 11); // no peripheral numbers, FIFO mode as reset
    REG(DMA_CLEAR_TFR)   = 1u << ch;
    REG(DMA_CLEAR_BLOCK) = 1u << ch;
    REG(DMA_CLEAR_ERR)   = 1u << ch;
    __asm__ volatile("dsb" ::: "memory");
    REG(DMA_CHEN) = 0x101u << ch;
}

// 1 = the channel finished within ms milliseconds without an error flag; on timeout the channel is stopped.
static int dmx_wait(uint32_t ch, uint32_t ms, uint32_t *why) {
    uint32_t t0 = cyc();
    while (REG(DMA_CHEN) & (1u << ch)) {
        if (cyc() - t0 > ms * CPU_MHZ * 1000u) {
            REG(DMA_CHEN) = 0x100u << ch;
            *why = 4;
            return 0;
        }
    }
    if (REG(DMA_RAW_ERR) & (1u << ch)) {
        REG(DMA_CLEAR_ERR) = 1u << ch;
        *why = 5;
        return 0;
    }
    return 1;
}

__attribute__((unused)) static void dmx_selftest(uint32_t ch) {
    uint32_t c = DMA_CH(ch), why = 0;
    REG(c + 0x00) = 0x12345678u;
    REG(c + 0x08) = 0xA5A5A5A4u;
    if (REG(c + 0x00) != 0x12345678u || REG(c + 0x08) != 0xA5A5A5A4u) {
        dmx_fail[ch] = 1; // the channel does not exist (or its registers do not hold values)
        return;
    }
    volatile uint32_t *scr = (volatile uint32_t *)DMX_SCRATCH;
    uint32_t          *a = line_bufs[0], *b = line_bufs[1];
    for (uint32_t i = 0; i < W / 2; i++) {
        a[i]   = i * 0x9E3779B1u ^ 0xC3A5F00Fu ^ (ch << 28);
        b[i]   = 0;
        scr[i] = 0;
    }
    scr[W / 2] = 0xDEADBEEFu; // one word after the end of the copy must stay as it is
    dmx_start(ch, DMX_SCRATCH, (uint32_t)(uintptr_t)a, W / 2); // RAM -> PSRAM
    if (!dmx_wait(ch, 5, &why)) {
        dmx_fail[ch] = why;
        return;
    }
    for (uint32_t i = 0; i < W / 2; i++) {
        if (scr[i] != a[i]) {
            dmx_fail[ch] = 2;
            return;
        }
    }
    if (scr[W / 2] != 0xDEADBEEFu) {
        dmx_fail[ch] = 2;
        return;
    }
    dmx_start(ch, (uint32_t)(uintptr_t)b, DMX_SCRATCH, 157u); // PSRAM -> RAM, an odd length (as the hole rows have)
    if (!dmx_wait(ch, 5, &why)) {
        dmx_fail[ch] = why;
        return;
    }
    for (uint32_t i = 0; i < 157u; i++) {
        if (b[i] != a[i]) {
            dmx_fail[ch] = 3;
            return;
        }
    }
    if (b[157] != 0u) {
        dmx_fail[ch] = 3;
        return;
    }
    dmx_ok |= 1u << ch;
}

// ---- the row copy (channel 1)
static void row_finish(void) {
    if (!rd_busy) {
        return;
    }
    uint32_t why = 0;
    if (!dmx_wait(1, 5, &why)) {
        if (why == 4) {
            rd_tmo++;
        } else {
            rd_errs++;
        }
        rowdma_on = 0; // from now on the CPU copies
        burst_copy(rd_dst, rd_src, LINE_BLOCKS);
    }
    rd_busy = 0;
}

static void row_out(volatile uint32_t *d) {
    if (rowdma_on) {
        row_finish(); // the channel takes one row at a time
    }
    if (!rowdma_on) {
        burst_copy(d, line_cur, LINE_BLOCKS);
        return;
    }
    rd_src  = line_cur;
    rd_dst  = d;
    rd_busy = 1;
    dmx_start(1, (uint32_t)(uintptr_t)d, (uint32_t)(uintptr_t)line_cur, W / 2);
    line_cur = line_cur == line_bufs[0] ? line_bufs[1] : line_bufs[0]; // the next row is drawn in the other buffer
}

static void row_end(void) { // after the last row of a frame
    row_finish();
    line_cur = line_bufs[0];
    en_verify = !(frame_ctr & 15u); // one frame in 16: the last row is compared with its source, the next hole row with the PSRAM
    if (rowdma_on && en_verify) {
        rd_chk++;
        const volatile uint32_t *p = rd_dst;
        for (uint32_t i = 0; i < W / 2; i++) {
            if (p[i] != rd_src[i]) {
                rd_bad++;
                rowdma_on = 0;
                burst_copy(rd_dst, rd_src, LINE_BLOCKS);
                break;
            }
        }
    }
    frame_ctr++;
}

// ---- the hole's entry blocks (channel 2)
__attribute__((unused)) static void ent_fetch(uint32_t b, const volatile uint32_t *src, uint32_t n) {
    if (!ent_dma_on) {
        burst_copy((volatile uint32_t *)ENT_BUF(b), src, (n + 7u) / 8u);
        return;
    }
    en_pend = n != 0;
    en_b = b;
    en_n = n;
    en_src = src;
    if (n) {
        dmx_start(2, (uint32_t)(uintptr_t)ENT_BUF(b), (uint32_t)(uintptr_t)src, n);
    }
}

__attribute__((unused)) static void ent_wait(uint32_t b) {
    (void)b;
    if (!ent_dma_on || !en_pend) {
        return;
    }
    uint32_t why = 0;
    en_pend = 0;
    if (!dmx_wait(2, 5, &why)) {
        if (why == 4) {
            en_tmo++;
        } else {
            en_errs++;
        }
        ent_dma_on = 0;
        burst_copy((volatile uint32_t *)ENT_BUF(en_b), en_src, (en_n + 7u) / 8u);
        return;
    }
    if (en_verify) { // checked once per 16 frames, on one row (the first one fetched after the check was armed)
        en_verify = 0;
        en_chk++;
        const uint32_t *got = ENT_BUF(en_b);
        for (uint32_t i = 0; i < en_n; i++) {
            if (got[i] != en_src[i]) {
                en_bad++;
                ent_dma_on = 0;
                burst_copy((volatile uint32_t *)ENT_BUF(en_b), en_src, (en_n + 7u) / 8u);
                break;
            }
        }
    }
}

// The flush is a small state machine. fl_begin() starts it (window, header, quad link, first DMA block); fl_poll() looks at the
// running block and starts the next one when the last has ended (called after every drawn row and while waiting); fl_wait()
// polls until it is over. While it runs the CPU must not touch the display link, and must not write the buffer being sent.
static struct {
    int      active, ok, complete, buf;
    uint32_t off, n, t_blk, t_start;
} fl;
static uint32_t dma_timeouts, dma_errs, shown;
static int      dma_dead; // a block did not finish: the CPU pushes the frames from now on
static uint32_t last_flush_cyc;

static void fl_block(void) { // one DMA block of at most 4000 words (the stock firmware's block size)
    uint32_t n = FB_WORDS - fl.off > 4000u ? 4000u : FB_WORDS - fl.off;
    fl.n       = n;
    REG(DMA_CH0 + 0x00) = FB_BASE(fl.buf) + 4u * fl.off;
    REG(DMA_CH0 + 0x08) = SSI_DR;
    REG(DMA_CH0 + 0x10) = 0;
    // to 16 bit, from 32 bit, destination fixed, source INCREMENTING, bursts 4 (to) and 16 (from), memory to peripheral
    REG(DMA_CH0 + 0x18) = 1u << 1 | 2u << 4 | 2u << 7 | 0u << 9 | 1u << 11 | 3u << 14 | 1u << 20;
    REG(DMA_CH0 + 0x1C) = n;
    REG(DMA_CH0 + 0x40) &= ~(7u << 5 | 1u << 8 | 3u << 10);
    REG(DMA_CH0 + 0x44) = (REG(DMA_CH0 + 0x44) & ~(1u << 1 | 0xFu << 11)) | 1u << 1 | 1u << 11;
    REG(DMA_CLEAR_TFR)   = 1;
    REG(DMA_CLEAR_BLOCK) = 1;
    REG(DMA_CLEAR_ERR)   = 1;
    REG(DMA_CHEN)        = 0x101;
    fl.t_blk             = cyc();
}

static void fl_finish(void) {
    REG(SSI_DMACR) = 0;
    ssi_done(); // the display block's FIFO is empty and the block idle
    ssi_quad(0);
    pa_write(PA5, 1);
    fl.active      = 0;
    last_flush_cyc = cyc() - fl.t_start;
    if (fl.complete) {
        shown++;
    }
}

static void fl_poll(void) {
    if (!fl.active) {
        return;
    }
    if (REG(DMA_CHEN) & 1u) { // the block is still running
        if (cyc() - fl.t_blk > 100u * CPU_MHZ * 1000u) {
            REG(DMA_CHEN) = 0x100; // stop the channel, give DMA up for the rest of the run
            dma_timeouts++;
            dma_dead    = 1;
            fl.ok       = 0;
            fl.complete = 0;
            fl_finish();
        }
        return;
    }
    if (REG(DMA_RAW_ERR) & 1u) {
        dma_errs++;
        REG(DMA_CLEAR_ERR) = 1;
        fl.ok              = 0;
    }
    fl.off += fl.n;
    if (fl.off < FB_WORDS) {
        fl_block();
    } else {
        fl_finish();
    }
}

static void fl_wait(void) { // every block has its own 100 ms limit inside fl_poll(), so this ends
    while (fl.active) {
        fl_poll();
    }
}

// Starts sending buffer `buf` to the display. Returns at once when the DMA is used; the CPU fallback (after a DMA timeout) pushes the
// whole frame before it returns.
static void fl_begin(int buf) {
    fl.buf      = buf;
    fl.ok       = 1;
    fl.complete = 1;
    fl.off      = 0;
    fl.t_start  = cyc();
    lcd_window(0, 0, W, H);
    pa_write(PA5, 0);
    ssi_put(0x32);
    ssi_put(0x00);
    ssi_put(0x2C);
    ssi_put(0x00);
    ssi_done();
    ssi_quad(1);
    if (!dma_dead) {
        REG(SSI_DMATDLR) = 15;
        REG(SSI_DMACR)   = 0x02; // transmit DMA
        fl.active        = 1;
        fl_block();
        return;
    }
    const volatile uint32_t *p = (const volatile uint32_t *)FB_BASE(buf); // CPU push, 16-bit frames
    for (uint32_t i = 0; i < FB_WORDS; i++) {
        uint32_t w = p[i];
        if (!wait_for(SSI_SR, 0x02, 0x02, 50)) {
            break;
        }
        REG(SSI_DR) = w & 0xFFFFu;
        if (!wait_for(SSI_SR, 0x02, 0x02, 50)) {
            break;
        }
        REG(SSI_DR) = w >> 16;
    }
    fl.ok = 0; // not the DMA path: never counts as a pass
    fl_finish();
}

// ---------------------------------------------------------------- the checks (for both buffers)
//
// A checked flush: checksum of the whole buffer and eight pixels read back before the flush starts, the same after it has ended.
// In the demo the CPU is drawing the OTHER buffer all the time in between, so an unchanged checksum also shows that neither the
// drawing nor the DMA read disturbed this buffer. Counted per buffer; PASS needs both buffers checked at least once.
static const uint16_t probe_x[8] = {0, 319, 0, 319, 160, 100, 250, 160};
static const uint16_t probe_y[8] = {0, 0, 171, 171, 86, 40, 120, 171};
static uint32_t       chk_total[2], chk_bad[2];
static struct {
    int      pend, buf;
    uint32_t s1;
    uint16_t before[8];
} ck;

static void chk_pre(int buf) {
    const volatile uint16_t *fb = (const volatile uint16_t *)FB_BASE(buf);
    for (int i = 0; i < 8; i++) {
        ck.before[i] = fb[probe_y[i] * W + probe_x[i]];
    }
    ck.s1   = cks_burst((const volatile uint32_t *)FB_BASE(buf), FB_WORDS / 8u);
    ck.buf  = buf;
    ck.pend = 1;
}

static int chk_post(void) { // call when the checked flush has ended; 1 if a check was finished
    if (!ck.pend) {
        return 0;
    }
    ck.pend = 0;
    const volatile uint16_t *fb = (const volatile uint16_t *)FB_BASE(ck.buf);
    int      ok = fl.ok;
    uint32_t s2 = cks_burst((const volatile uint32_t *)FB_BASE(ck.buf), FB_WORDS / 8u);
    for (int i = 0; i < 8; i++) {
        if (fb[probe_y[i] * W + probe_x[i]] != ck.before[i]) {
            ok = 0;
        }
    }
    if (s2 != ck.s1) {
        ok = 0;
    }
    chk_total[ck.buf]++;
    if (!ok) {
        chk_bad[ck.buf]++;
    }
    return 1;
}

static int dma_pass(void) {
    return chk_total[0] && chk_total[1] && !chk_bad[0] && !chk_bad[1] && !dma_timeouts && !dma_errs;
}

// A whole flush of one buffer, waited for (test card).
static void flush_sync(int buf, int check) {
    if (check) {
        chk_pre(buf);
    }
    fl_begin(buf);
    fl_wait();
    if (check) {
        chk_post();
    }
}

// ---------------------------------------------------------------- the PSRAM area tests and set-up

static uint32_t bad_addr, bad_got, bad_exp;

static int t_addr(void) { // every word holds its own address, then its complement (stuck lines, aliasing, a smaller window)
    volatile uint32_t *win = (volatile uint32_t *)PSRAM_WIN;
    for (uint32_t inv = 0; inv < 2; inv++) {
        uint32_t flip = inv ? 0xFFFFFFFFu : 0u;
        for (uint32_t i = 0; i < PSRAM_SIZE / 4u; i++) {
            win[i] = (PSRAM_WIN + 4u * i) ^ flip;
            if (!(i & 2047u)) {
                wdt_feed();
            }
        }
        for (uint32_t i = 0; i < PSRAM_SIZE / 4u; i++) {
            uint32_t e = (PSRAM_WIN + 4u * i) ^ flip, g = win[i];
            if (g != e) {
                bad_addr = PSRAM_WIN + 4u * i;
                bad_got  = g;
                bad_exp  = e;
                return 1;
            }
            if (!(i & 2047u)) {
                wdt_feed();
            }
        }
    }
    return 0;
}

static void make_surface(void) {
#if USES_PLANET
    make_palette();
    for (int row = 0; row < 128; row++) {
        make_map_row(row);
        burst_copy((volatile uint32_t *)(TEX + row * 256), rowbuf32, 8);
        if (!(row & 7)) {
            wdt_feed();
        }
    }
    render_init();
#else
    font_init(); // the fast images have no planet (its tables do not fit in RAM next to the options); the text still needs the glyph table
#endif
}

// ---------------------------------------------------------------- stage marker and the result of a failed start

#define MARK_ADDR 0x1100DFF8UL // two words: magic, stage. Above the stack, below the top: not used by the ROM or this image
#define MARK_RUN 0x5053524DUL
static void stage_begin(uint32_t stage, const char *name) {
    REG(MARK_ADDR + 4) = stage;
    REG(MARK_ADDR)     = MARK_RUN;
    uart_putc('S');
    uart_putc((char)('0' + stage));
    uart_putc(' ');
    char line[27];
    char *p = put_str(line, "STAGE ");
    p       = put_dec(p, stage);
    *p++    = ' ';
    p       = put_str(p, name);
    *p      = 0;
    draw_row(9, line, YELLOW);
    wdt_feed();
}

static uint32_t info; // bit 0 watchdog armed, 1 IO LDO already on, 2 IO LDO switched on by us, 8-15 psram step

static void fail_screen(const char *why, uint32_t st) {
    char line[40], *p;
    draw_row(0, "OPENZOOM PSRAM 3D FAST", WHITE);
    draw_row(2, why, RED);
    p = put_str(line, "INFO ");
    p = put_hex(p, info, 8);
    p = put_str(p, " STEP ");
    p = put_dec(p, psram_step);
    *p = 0;
    draw_row(3, line, GREY);
    if (bad_addr) {
        p = put_str(line, "BAD ");
        p = put_hex(p, bad_addr, 8);
        *p = 0;
        draw_row(4, line, RED);
        p = put_str(line, "G ");
        p = put_hex(p, bad_got, 8);
        p = put_str(p, " E ");
        p = put_hex(p, bad_exp, 8);
        *p = 0;
        draw_row(5, line, RED);
    }
    p = put_str(line, "STAGE ");
    p = put_dec(p, st);
    *p = 0;
    draw_row(7, line, YELLOW);
    draw_row(9, "NOTHING MORE WAS RUN", YELLOW);
    uart_puts("\r\nP3D stopped: ");
    uart_puts(why);
    uart_puts("\r\n");
}

// ---------------------------------------------------------------- the scenes and the status text

struct scene_def {
    const char *name;
    const char *ph[NPH]; // names of the phases (empty = not used by this scene); the order is the one of the PH_ enum
    const char *info[3]; // names of the three scene numbers in sinfo[]
    void (*enter)(void);
    void (*frame)(uint32_t, volatile uint32_t *, const struct txt *, int);
};
static const struct scene_def scenes[3] = {
#if USES_PLANET
    {"PLANET", {"CLR", "STR", "MON", "PLN", "", "", "TXT", "CPY", "POL"}, {"", "", ""}, planet_enter, planet_frame},
#else
    {"PLANET", {"", "", "", "", "", "", "", "", ""}, {"", "", ""}, 0, 0}, // not in the fast images
#endif
    {"TORUS", {"CLR", "", "VTX", "TRI", "EDG", "PIX", "TXT", "CPY", "POL"}, {"TRI", "OVF", "ACT"}, torus_enter, torus_frame},
    {"HOLE", {"CLR", "STR", "MAP", "PIX", "", "", "TXT", "CPY", "POL"}, {"ENT", "OVF", "IMG"}, hole_enter, hole_frame},
};

#ifndef SCENE_SEL
#define SCENE_SEL 3 // 0 planet, 1 torus, 2 hole, 3 all in turn
#endif
#if SCENE_SEL == 3 && PROFILE
#define NSCENE 3
static const uint8_t scene_order[3] = {1, 2, 0};
#elif SCENE_SEL == 3
#define NSCENE 2
static const uint8_t scene_order[2] = {1, 2};
#else
#define NSCENE 1
static const uint8_t scene_order[1] = {SCENE_SEL};
#endif
#define SCENE_MS 12000u // each scene runs this long, then the next one (when NSCENE > 1)
#define USES_HOLE (SCENE_SEL == 2 || SCENE_SEL == 3)

#ifdef RAMCODE
#define CODE_NAME "RAM"
#else
#define CODE_NAME "FLASH"
#endif

static uint32_t fps10, frame10, draw10, flush10, wait10;       // averages over the last second, tenths of a millisecond
static uint32_t ph100[NPH], hud100, oth100 __attribute__((unused));            // phase times in hundredths of a millisecond

static char *put_ms2(char *p, uint32_t h) { // 1234 -> "12.34"
    p    = put_dec(p, h / 100u);
    *p++ = '.';
    *p++ = (char)('0' + h / 10u % 10u);
    *p++ = (char)('0' + h % 10u);
    return p;
}

static void hud_status(char *out, uint16_t *colour) {
    char *p = put_str(out, "DMA-PSRAM ");
    if (!chk_total[0] || !chk_total[1]) {
        p       = put_str(p, "WAIT");
        *colour = YELLOW;
    } else if (dma_pass()) {
        p       = put_str(p, "PASS ");
        *colour = GREEN;
    } else {
        p       = put_str(p, "FAIL ");
        *colour = RED;
    }
    uint32_t tot = chk_total[0] + chk_total[1];
    if (tot) {
        p    = put_dec(p, tot - chk_bad[0] - chk_bad[1]);
        *p++ = '/';
        p    = put_dec(p, tot);
    }
    *p = 0;
}

#define NHUD 17
static char       hud_s[NHUD][27];
static struct txt hud[NHUD];

static uint32_t stk_free; // bytes of the stack never used (the canary, measured at the end of every second)

// "S96 R1 E1 H1 I1 U1": clock, row DMA, entry DMA, hole option, incremental edges, HUD mode  (the state in use, not the request)
static char *put_opts(char *p) {
    p    = put_str(p, "S");
    p    = put_dec(p, cpu_mhz);
    p    = put_str(p, " R");
    p    = put_dec(p, rowdma_on);
    p    = put_str(p, " E");
    p    = put_dec(p, ent_dma_on);
    p    = put_str(p, " I");
    p    = put_dec(p, INCEDGE);
    p    = put_str(p, " H");
    p    = put_dec(p, HOLEOPT);
    p    = put_str(p, " U");
    p    = put_dec(p, HUD_MODE);
    return p;
}

// The text of the demo, in a column at the left (25 characters at most per line). Returns the number of items.
// HUD_MODE 0 = the full HUD of psram_3d (plus two lines for the options); 1 = lite: the same numbers in 8 lines, the phases packed
// three to a line (milliseconds, one decimal); 2 = off: nothing but a corner readout "fps draw-ms" (the rest is on the UART).
static int build_hud(int sc, int buf) {
    char *p;
    int   n = 0;
#if HUD_MODE == 2
    (void)sc;
    (void)buf;
    p        = put_dec(hud_s[0], (fps10 + 5u) / 10u);
    *p++     = ' ';
    p        = put_dec(p, (draw10 + 5u) / 10u);
    *p       = 0;
    hud[n++] = (struct txt){1, (int16_t)(H - 8), 1, GREY, hud_s[0]};
    return n;
#else
    uint16_t col;
    hud_status(hud_s[0], &col);
#if HUD_MODE == 1
    hud[n++] = (struct txt){2, 1, 1, col, hud_s[0]};
    const int y_fps = 10, y_drw = 19, y_wait = 28, y_name = 37, y_opt = 46;
#else
    hud[n++] = (struct txt){2, 1, 2, col, hud_s[0]};
    const int y_fps = 18, y_drw = 27, y_wait = 36, y_name = 45, y_opt = 0;
#endif
    p        = put_str(hud_s[1], dma_dead ? "CPUFL " : "");
    p        = put_str(p, "FPS ");
    p        = put_rate(p, fps10);
    p        = put_str(p, " FRM ");
    p        = put_rate(p, frame10);
    *p       = 0;
    hud[n++] = (struct txt){2, (int16_t)y_fps, 1, WHITE, hud_s[1]};
    p        = put_str(hud_s[2], "DRW ");
    p        = put_rate(p, draw10);
    p        = put_str(p, " FL ");
    p        = put_rate(p, flush10);
    *p       = 0;
    hud[n++] = (struct txt){2, (int16_t)y_drw, 1, WHITE, hud_s[2]};
    p        = put_str(hud_s[3], "WAIT ");
    p        = put_rate(p, wait10);
    p        = put_str(p, " HID ");
    p        = put_rate(p, flush10 > wait10 ? flush10 - wait10 : 0u);
    p        = put_str(p, " B");
    p        = put_dec(p, (uint32_t)buf);
    *p       = 0;
    hud[n++] = (struct txt){2, (int16_t)y_wait, 1, WHITE, hud_s[3]};
    p        = put_str(hud_s[4], scenes[sc].name);
    p        = put_str(p, " " CODE_NAME " ");
    p        = put_dec(p, cpu_mhz);
    p        = put_str(p, "MHZ");
    *p       = 0;
    hud[n++] = (struct txt){2, (int16_t)y_name, 1, YELLOW, hud_s[4]};
    uint32_t sum = 0;
#if HUD_MODE == 1
    p        = put_opts(hud_s[5]);
    *p       = 0;
    hud[n++] = (struct txt){2, (int16_t)y_opt, 1, GREY, hud_s[5]};
    int row = 0, k3 = 0;
    p = hud_s[6];
    for (int k = 0; k < NPH; k++) {
        if (!scenes[sc].ph[k][0]) {
            continue;
        }
        sum += ph100[k];
        p    = put_str(p, scenes[sc].ph[k]);
        *p++ = ' ';
        p    = put_rate(p, (ph100[k] + 5u) / 10u);
        *p++ = ' ';
        if (++k3 == 3) {
            *p       = 0;
            hud[n++] = (struct txt){2, (int16_t)(55 + 9 * row), 1, WHITE, hud_s[6 + row]};
            row++;
            k3 = 0;
            p  = hud_s[6 + row];
        }
    }
    if (k3) {
        *p       = 0;
        hud[n++] = (struct txt){2, (int16_t)(55 + 9 * row), 1, WHITE, hud_s[6 + row]};
        row++;
    }
    oth100 = draw10 * 10u > sum ? draw10 * 10u - sum : 0u;
    p      = put_str(hud_s[10], "SUM ");
    p      = put_rate(p, (sum + 5u) / 10u);
    p      = put_str(p, " HUD ");
    p      = put_rate(p, (hud100 + 5u) / 10u);
    p      = put_str(p, " STK ");
    p      = put_dec(p, stk_free);
    *p     = 0;
    hud[n++] = (struct txt){2, 91, 1, GREY, hud_s[10]};
    p        = put_str(hud_s[11], "TMO ");
    p        = put_dec(p, dma_timeouts + rd_tmo + en_tmo);
    p        = put_str(p, " ERR ");
    p        = put_dec(p, dma_errs + rd_errs + en_errs + rd_bad + en_bad);
    p        = put_str(p, " OVF ");
    p        = put_dec(p, sinfo[1]);
    *p       = 0;
    hud[n++] = (struct txt){2, 100, 1, dma_timeouts || dma_errs || rd_tmo || en_tmo || rd_errs || en_errs || rd_bad || en_bad ? RED : GREY, hud_s[11]};
    return n;
#else
    (void)y_opt;
    p = hud_s[5];
    for (int k = 0; k < 3; k++) {
        if (scenes[sc].info[k][0]) {
            p    = put_str(p, scenes[sc].info[k]);
            *p++ = ' ';
            p    = put_dec(p, sinfo[k]);
            *p++ = ' ';
        }
    }
    *p     = 0;
    hud[n] = (struct txt){2, 54, 1, GREY, hud_s[5]};
    n++;
    int row = 0, half = 0;
    p = hud_s[6];
    for (int k = 0; k < NPH; k++) {
        if (!scenes[sc].ph[k][0]) {
            continue;
        }
        sum += ph100[k];
        p    = put_str(p, scenes[sc].ph[k]);
        *p++ = ' ';
        p    = put_ms2(p, ph100[k]);
        if (!half) {
            *p++ = ' ';
            half = 1;
        } else {
            *p     = 0;
            hud[n] = (struct txt){2, (int16_t)(63 + 9 * row), 1, WHITE, hud_s[6 + row]};
            n++;
            row++;
            half = 0;
            p    = hud_s[6 + row];
        }
    }
    if (half) {
        *p     = 0;
        hud[n] = (struct txt){2, (int16_t)(63 + 9 * row), 1, WHITE, hud_s[6 + row]};
        n++;
        row++;
    }
    oth100 = draw10 * 10u > sum ? draw10 * 10u - sum : 0u;
    p      = put_str(hud_s[11], "SUM ");
    p      = put_ms2(p, sum);
    p      = put_str(p, " OTH ");
    p      = put_ms2(p, oth100);
    *p     = 0;
    hud[n] = (struct txt){2, 108, 1, GREY, hud_s[11]};
    n++;
    p = put_str(hud_s[12], "HUD ");
    p = put_ms2(p, hud100);
    p = put_str(p, " STK ");
    p = put_dec(p, stk_free);
    *p     = 0;
    hud[n] = (struct txt){2, 117, 1, GREY, hud_s[12]};
    n++;
    p      = put_opts(hud_s[15]);
    *p     = 0;
    hud[n] = (struct txt){2, 126, 1, GREY, hud_s[15]};
    n++;
    p = put_str(hud_s[16], "RV ");
    p = put_dec(p, rd_chk - rd_bad);
    *p++ = '/';
    p    = put_dec(p, rd_chk);
    p    = put_str(p, " EV ");
    p    = put_dec(p, en_chk - en_bad);
    *p++ = '/';
    p    = put_dec(p, en_chk);
    p    = put_str(p, " T");
    p    = put_dec(p, rd_tmo + en_tmo);
    p    = put_str(p, " E");
    p    = put_dec(p, rd_errs + en_errs);
    *p     = 0;
    hud[n] = (struct txt){2, 135, 1, rd_bad || en_bad || rd_tmo || en_tmo || rd_errs || en_errs ? RED : GREY, hud_s[16]};
    n++;
    p = put_str(hud_s[13], "CHK A ");
    p = put_dec(p, chk_total[0] - chk_bad[0]);
    *p++ = '/';
    p    = put_dec(p, chk_total[0]);
    p    = put_str(p, " B ");
    p    = put_dec(p, chk_total[1] - chk_bad[1]);
    *p++ = '/';
    p    = put_dec(p, chk_total[1]);
    *p     = 0;
    hud[n] = (struct txt){2, 150, 1, GREY, hud_s[13]};
    n++;
    p = put_str(hud_s[14], "TMO ");
    p = put_dec(p, dma_timeouts);
    p = put_str(p, " DERR ");
    p = put_dec(p, dma_errs);
    p = put_str(p, " SHOWN ");
    p = put_dec(p, shown);
    *p     = 0;
    hud[n] = (struct txt){2, 160, 1, dma_timeouts || dma_errs ? RED : GREY, hud_s[14]};
    n++;
    return n;
#endif
#endif
}

// Test card of buffer `buf`, with the test result and the buffer name.
static void draw_card(int buf) {
    char       st[32];
    uint16_t   col;
    struct txt card[3];
    hud_status(st, &col);
    card[0] = (struct txt){28, 32, 2, WHITE, "PSRAM FRAME - DMA TEST"};
    card[1] = (struct txt){28, 58, 2, col, st};
    card[2] = (struct txt){28, 80, 2, YELLOW, buf ? "BUFFER B" : "BUFFER A"};
    render_card((volatile uint32_t *)FB_BASE(buf), card, 3);
}

static uint32_t hms(uint32_t cycles) { // cycles -> hundredths of a millisecond (at the clock in use)
    return cycles / (CPU_MHZ * 10u);
}

#if PROFILE
static uint32_t tmr_cyc;
// ---------------------------------------------------------------- the profile stage (where does the time go?)
//
// Every figure is measured with the cycle counter on this module and shown on the screen and the UART, so one run answers:
// does code run slower from flash than from RAM (instruction-fetch waits), how long does a frame of burst writes into the PSRAM
// take with and without the display DMA reading the other buffer, what do the pieces of the planet picture cost on their own.

#ifndef RAMCODE // (the RAM-code build has no room for 8 KB of test code, and its code is in RAM anyway)
__attribute__((naked, noinline)) static void alu_big(void) { // 4096 one-cycle instructions in a row (8 KB of code): more than a cache holds
    __asm__ volatile(".rept 4096\n\tadds r0, r0, #1\n\t.endr\n\tbx lr\n");
}
#else
static void alu_big(void) {
}
#endif
__attribute__((naked, noinline)) static void alu_small(void) { // 512 of them (1 KB): the template that is copied to RAM
    __asm__ volatile(".rept 512\n\tadds r0, r0, #1\n\t.endr\n\tbx lr\n");
}

static uint32_t bench_v[12]; // 0 cold, 1 warm (cycles per instruction x 100), 2 RAM, 3 write idle, 4 write with DMA, 5 flush (hundredths of ms)
                             // 6 read 160, 7 line fill, 8 planet rows, 9 text, 10 stars


static void bench_run(void) {
    uint32_t a, b, acc = 0;
    for (int i = 0; i < 64; i++) {
        a = cyc();
        b = cyc();
        acc += b - a;
    }
    tmr_cyc = acc / 64u;
    // instruction fetch: one pass of 4096 instructions that has not run before (cold), then the best of three more (warm)
    a = cyc();
    alu_big();
    bench_v[0] = (cyc() - a) * 100u / 4096u;
    uint32_t best = 0xFFFFFFFFu;
    for (int i = 0; i < 3; i++) {
        a = cyc();
        alu_big();
        b = cyc() - a;
        if (b < best) {
            best = b;
        }
    }
    bench_v[1] = best * 100u / 4096u;
    {
        uint32_t *dst = arena32;
        const uint32_t *srcw = (const uint32_t *)((uint32_t)alu_small & ~1u);
        for (int i = 0; i < 257; i++) { // 1,026 bytes of code and the return, in words
            dst[i] = srcw[i];
        }
        __asm__ volatile("dsb\n\tisb" ::: "memory");
        void (*f)(void) = (void (*)(void))((uint32_t)arena32 | 1u);
        a = cyc();
        f();
        b = cyc() - a;
        a = cyc();
        f();
        uint32_t b2 = cyc() - a;
        bench_v[2]  = (b2 < b ? b2 : b) * 100u / 512u;
    }
    wdt_feed();
    // writes of 172 rows (640 bytes each, 8-word bursts) into buffer A
    stars_build(0);
    a = cyc();
    for (int y = 0; y < H; y++) {
        burst_fill((volatile uint32_t *)line32, zero8, LINE_BLOCKS);
    }
    bench_v[7] = hms(cyc() - a);
    a = cyc();
    for (int y = 0; y < H; y++) {
        burst_copy((volatile uint32_t *)FB_BASE(0) + (uint32_t)y * (W / 2), line32, LINE_BLOCKS);
        fl_poll();
    }
    bench_v[3] = hms(cyc() - a);
    wdt_feed();
    fl_begin(1); // the display DMA now reads buffer B while the same writes go to buffer A
    a = cyc();
    for (int y = 0; y < H; y++) {
        burst_copy((volatile uint32_t *)FB_BASE(0) + (uint32_t)y * (W / 2), line32, LINE_BLOCKS);
        fl_poll();
    }
    bench_v[4] = hms(cyc() - a);
    fl_wait();
    bench_v[5] = hms(last_flush_cyc);
    wdt_feed();
    a = cyc();
    for (int y = 0; y < H; y++) {
        for (uint32_t k = 0; k < 5; k++) {
            burst_copy(rowbuf32 + 8u * k, (const volatile uint32_t *)(TEX + (y & 127) * 256 + 32u * k), 1);
        }
    }
    bench_v[6] = hms(cyc() - a);
    a = cyc();
    for (int y = 0; y < H; y++) {
        planet_row(y, 40);
    }
    bench_v[8] = hms(cyc() - a);
    wdt_feed();
    int n = build_hud(0, 0);
    a     = cyc();
    for (int y = 0; y < H; y++) {
        for (int i = 0; i < n; i++) {
            text_row(y, &hud[i]);
        }
    }
    bench_v[9] = hms(cyc() - a);
    a          = cyc();
    for (int y = 0; y < H; y++) {
        for (uint32_t s = st_head[y]; s != 0xFFu; s = st_next[s]) {
            rline[st_x[s]] = st_c[s];
        }
    }
    bench_v[10] = hms(cyc() - a);
}

static char *put_cpi(char *p, uint32_t v) { // 190 -> "1.90"
    return put_ms2(p, v);
}

static void bench_show(void) {
    char line[28], *p;
    draw_row(0, "OPENZOOM PSRAM 3D FAST", WHITE);
    p = put_str(line, "CODE " CODE_NAME " 48 MHZ");
    *p = 0;
    draw_row(1, line, GREY);
#ifndef RAMCODE
    p  = put_str(line, "ALU 8K COLD ");
    p  = put_cpi(p, bench_v[0]);
    p  = put_str(p, " C/I");
    *p = 0;
    draw_row(2, line, WHITE);
    p  = put_str(line, "ALU 8K WARM ");
    p  = put_cpi(p, bench_v[1]);
    p  = put_str(p, " C/I");
    *p = 0;
    draw_row(3, line, WHITE);
#else
    draw_row(2, "ALU 8K: NOT IN RAM BUILD", GREY);
    draw_row(3, "(CODE RUNS FROM RAM)", GREY);
#endif
    p  = put_str(line, "ALU 1K RAM  ");
    p  = put_cpi(p, bench_v[2]);
    p  = put_str(p, " C/I");
    *p = 0;
    draw_row(4, line, WHITE);
    p  = put_str(line, "WR172 ");
    p  = put_ms2(p, bench_v[3]);
    p  = put_str(p, " +DMA ");
    p  = put_ms2(p, bench_v[4]);
    *p = 0;
    draw_row(5, line, WHITE);
    p  = put_str(line, "RD160 ");
    p  = put_ms2(p, bench_v[6]);
    p  = put_str(p, " FILL ");
    p  = put_ms2(p, bench_v[7]);
    *p = 0;
    draw_row(6, line, WHITE);
    p  = put_str(line, "PLANET ");
    p  = put_ms2(p, bench_v[8]);
    p  = put_str(p, " TXT ");
    p  = put_ms2(p, bench_v[9]);
    *p = 0;
    draw_row(7, line, WHITE);
    p  = put_str(line, "FLUSH ");
    p  = put_ms2(p, bench_v[5]);
    p  = put_str(p, " STARS ");
    p  = put_ms2(p, bench_v[10]);
    *p = 0;
    draw_row(8, line, WHITE);
    p = put_str(line, "TMR ");
    p = put_dec(p, tmr_cyc);
    p = put_str(p, " CYC (MS = X.XX)");
    *p = 0;
    draw_row(9, line, GREY);
    uart_puts("\r\nP3D profile code=" CODE_NAME " v=");
    for (int i = 0; i < 11; i++) {
        p  = put_dec(line, bench_v[i]);
        *p = 0;
        uart_puts(i ? " " : "");
        uart_puts(line);
    }
    uart_puts(" tmr=");
    p  = put_dec(line, tmr_cyc);
    *p = 0;
    uart_puts(line);
    uart_puts(" (alu: cold warm ram in cycles/instr x100; then wr wrdma flush rd160 fill planet txt stars in ms x100)\r\n");
}

#endif // PROFILE
// ---------------------------------------------------------------- main

extern uint32_t __bss_end[], __stack_new[];
static uint32_t clk_measured; // MHz measured against the UART at start-up (0 = not measured)
static uint32_t clk_state;    // 0 = 48 MHz asked, 1 = 96 MHz in use, 2 = 96 MHz tried, the check failed, back at 48

// Waits (at most 20 ms) until the UART has sent everything.
__attribute__((unused)) static void uart_idle(void) {
    uint32_t t0 = cyc();
    while (!(REG(UART0_BASE + 0x14) & 0x40u)) {
        if (cyc() - t0 > 20u * 48000u * 2u) {
            return;
        }
    }
}
// CPU cycles to send 12 characters (the UART's clock is fixed at 48 MHz, docs/screen-ram-clock.md section 2, so the count doubles when the
// CPU clock doubles). The same measurement as firmware/screen/app/screen.c's self-test.
__attribute__((unused)) static uint32_t clk_uart_cycles(void) {
    uart_putc('T');
    uart_idle();
    uint32_t t0 = cyc();
    for (uint32_t i = 0; i < 12u; i++) {
        uart_putc('T');
    }
    uart_idle();
    return cyc() - t0;
}
// 96 MHz as the screen firmware does it (ROM clock routine, select 5), kept only if the UART timing says 93 to 99 MHz; else back to 48.
__attribute__((unused)) static void clk_96(void) {
    uint32_t c48 = clk_uart_cycles();
    ROM_SET_PCLK(5u);
    __asm__ volatile("dsb\n isb" ::: "memory");
    cpu_mhz = 96; // the cycle counter counts at 96 MHz from here on (uart_putc's timeout and the rest follow)
    uint32_t c96 = clk_uart_cycles();
    uint32_t mhz = c48 ? (c96 * 48u + c48 / 2u) / c48 : 0u;
    clk_measured = mhz;
    if (mhz >= 93u && mhz <= 99u) {
        clk_state = 1;
    } else {
        ROM_SET_PCLK(4u);
        __asm__ volatile("dsb\n isb" ::: "memory");
        cpu_mhz   = 48;
        clk_state = 2;
    }
}

// Bytes of the stack never used (counted from the canary).
static uint32_t stack_free(void) {
    uint32_t n = 0;
    for (const uint32_t *q = __bss_end; (uintptr_t)q < (uintptr_t)__stack_new && *q == 0xC0DEC0DEu; q++) {
        n += 4;
    }
    return n;
}

__attribute__((noinline)) static void app(void) {
    cpu_mhz = 48;
    uart_puts("P3D fast v1 A");
    ROM_SET_PCLK(4u);              // 48 MHz (the ROM's own routine, which also tells the ROM's delays)
    REG(0xE000EDFCUL) |= 1u << 24; // trace on: the cycle counter times everything below
    REG(0xE0001000UL) |= 1u;
    line_cur = line_bufs[0];
    {   // stack canary: everything between the variables and the live stack is painted; stk_free() reads how far the stack went down
        uint32_t sp;
        __asm__ volatile("mov %0, sp" : "=r"(sp));
        for (uint32_t *q = __bss_end; (uint32_t)(uintptr_t)q + 64u < sp; q++) {
            *q = 0xC0DEC0DEu;
        }
    }
    uart_putc('B');
    gpio_setup();
    pa_write(PA4, 1); // backlight on at once: a glow means the program started (a dark screen means it never got here)
    ssi_setup();
    lcd_init();
    lcd_fill(0, 0, W, H, BLACK);
    lcd_fill(0, 0, W, 12, GREEN); // solid band at the top, before any heavy work: the display works and the start-up code ran
    uart_putc('C');
#if SPEED == 96
    // The CPU to 96 MHz only now: a module that stops here shows the green band and nothing else (and 'C' without 'D' on the UART).
    clk_96();
    uart_putc('K');
#endif

    // The previous run did not reach the end: say so and do nothing risky.
    if (REG(MARK_ADDR) == MARK_RUN) {
        uint32_t st = REG(MARK_ADDR + 4);
        REG(MARK_ADDR) = 0; // the next start tries again
        draw_row(0, "OPENZOOM PSRAM 3D FAST", WHITE);
        draw_row(2, "PREVIOUS RUN DID NOT END", RED);
        char line[27], *p = put_str(line, "STOPPED IN STAGE ");
        p = put_dec(p, st);
        *p = 0;
        draw_row(3, line, RED);
        draw_row(5, "NOTHING WAS RUN THIS TIME", YELLOW);
        draw_row(6, "RESET OR REPLUG TO RETRY", YELLOW);
        draw_row(8, "(7 = THE DEMO WAS RUNNING)", GREY);
        uart_puts("\r\nP3D previous run stopped in stage ");
        uart_putc((char)('0' + st % 10u));
        uart_puts("\r\n");
        for (;;) {
            delay_ms(1000);
        }
    }

    REG(MARK_ADDR + 4) = 1;
    REG(MARK_ADDR)     = MARK_RUN;
    stage_begin(1, "CONTROLLER");

    // PMU: IO LDO on (needed: it was off on the owner's module), watchdog armed (so a stalled bus access can be left).
    uint8_t v;
    pmu_ok = pmu_read(PMU_IOLDO_CFG_1, &v);
    if (pmu_ok) {
        if (v & 8u) {
            info |= 2u;
        } else if (pmu_write(PMU_IOLDO_CFG_1, v | 8u)) {
            info |= 4u;
            delay_ms(2);
        }
        if (wdt_arm()) {
            info |= 1u;
        }
    }
    uart_putc('D');
    int up = (info & 1u) && psram_up(); // nothing touches the controller unless the watchdog is armed
    info |= psram_step << 8;
    uart_putc('E');
    if (!(up && ctrl_id != 0 && ctrl_id != 0xFFFFFFFFu)) {
        fail_screen(!(info & 1u) ? "WATCHDOG NOT ARMED" : "NO CONTROLLER RESPONSE", 1);
        wdt_disarm();
        REG(MARK_ADDR) = 0;
        for (;;) {
            wdt_feed();
            delay_ms(1000);
        }
    }

    stage_begin(2, "ADDR 2 MB");
    if (t_addr()) {
        fail_screen("WINDOW TEST FAILED", 2);
        wdt_disarm();
        REG(MARK_ADDR) = 0;
        for (;;) {
            wdt_feed();
            delay_ms(1000);
        }
    }
    stage_begin(3, "SURFACE MAP");
    make_surface();
#if USES_HOLE
    stage_begin(4, "LENS MAP");
    {
        uint32_t t0 = cyc();
        hole_enter(); // builds the map into the PSRAM (about a second at the most, watchdog fed inside)
        uint32_t ms = (cyc() - t0) / (CPU_MHZ * 1000u);
        char     line[64], *p = put_str(line, "P3D lens map ms=");
        p  = put_dec(p, ms);
        p  = put_str(p, " entries=");
        p  = put_dec(p, hole_nent);
        p  = put_str(p, " over=");
        p  = put_dec(p, hole_nover);
        p  = put_str(p, "\r\n");
        *p = 0;
        uart_puts(line);
    }
#endif

    // Stage 5: a test card in each buffer, flushed by DMA with the checks (as psram_fb2), each card shown 1.5 s.
    stage_begin(5, "TEST CARDS A+B");
    dma_setup();
    for (int b = 0; b < 2; b++) {
        draw_card(b);
        flush_sync(b, 1);
        wdt_feed();
    }
    for (int b = 0; b < 2; b++) {
        draw_card(b); // now with the result of the first checks
        flush_sync(b, 1);
        for (int i = 0; i < 3; i++) {
            delay_ms(500);
            wdt_feed();
        }
    }
    {
        char     st[32];
        uint16_t col;
        hud_status(st, &col);
        uart_puts("\r\nP3D cards ");
        uart_puts(st);
        uart_puts("\r\n");
    }

    // Stage 6: the DMA channels (probe and self-test, with the result on the screen), then the profile (PROFILE) or the report.
    stage_begin(6, PROFILE ? "PROFILE" : "REPORT");
#if ROWDMA
    dmx_selftest(1);
    rowdma_on = (dmx_ok >> 1) & 1u;
#endif
#if HOLEOPT && USES_HOLE
    dmx_selftest(2);
    ent_dma_on = (dmx_ok >> 2) & 1u;
#endif
    wdt_feed();
    {
        char line[64], *p = put_str(line, "P3D dmx ch1=");
        p  = put_dec(p, dmx_fail[1]);
        p  = put_str(p, " ch2=");
        p  = put_dec(p, dmx_fail[2]);
        p  = put_str(p, " rowdma=");
        p  = put_dec(p, rowdma_on);
        p  = put_str(p, " entdma=");
        p  = put_dec(p, ent_dma_on);
        p  = put_str(p, " clk=");
        p  = put_dec(p, cpu_mhz);
        p  = put_str(p, " meas=");
        p  = put_dec(p, clk_measured);
        p  = put_str(p, " stk=");
        p  = put_dec(p, stack_free());
        p  = put_str(p, " (dmx fail codes: 0 ok or off, 1 no channel, 2 ram->psram, 3 psram->ram, 4 timeout, 5 error flag)\r\n");
        *p = 0;
        uart_puts(line);
    }
#if PROFILE
    planet_enter(); // palette and tables of the planet (the measurements use its drawing)
    bench_run();
    lcd_fill(0, 0, W, H, BLACK);
    bench_show();
    for (int i = 0; i < 24; i++) {
        delay_ms(500);
        wdt_feed();
    }
#else
    lcd_fill(0, 0, W, H, BLACK);
    {
        char line[28], *p;
        draw_row(0, "OPENZOOM PSRAM 3D FAST", WHITE);
        p = put_str(line, "CPU ");
        p = put_dec(p, cpu_mhz);
        p = put_str(p, " MHZ");
        if (clk_measured) {
            p = put_str(p, clk_state == 1 ? " (MEAS " : " (96 FAILED ");
            p = put_dec(p, clk_measured);
            *p++ = ')';
        } else if (SPEED == 96) {
            p = put_str(p, " (NOT MEASURED)");
        }
        *p = 0;
        draw_row(1, line, clk_state == 2 ? RED : WHITE);
        p = put_str(line, "ROW DMA ");
        p = put_str(p, !ROWDMA ? "NOT ASKED" : rowdma_on ? "ON" : "OFF CODE ");
        if (ROWDMA && !rowdma_on) {
            p = put_dec(p, dmx_fail[1]);
        }
        *p = 0;
        draw_row(2, line, ROWDMA && !rowdma_on ? RED : WHITE);
        p = put_str(line, "ENT DMA ");
        p = put_str(p, !(HOLEOPT && USES_HOLE) ? "NOT USED" : ent_dma_on ? "ON" : "OFF CODE ");
        if (HOLEOPT && USES_HOLE && !ent_dma_on) {
            p = put_dec(p, dmx_fail[2]);
        }
        *p = 0;
        draw_row(3, line, HOLEOPT && USES_HOLE && !ent_dma_on ? RED : WHITE);
        p = put_str(line, "INC EDGE ");
        p = put_dec(p, INCEDGE);
        p = put_str(p, "  HOLE ");
        p = put_dec(p, HOLEOPT);
        p = put_str(p, "  HUD ");
        p = put_dec(p, HUD_MODE);
        *p = 0;
        draw_row(4, line, WHITE);
        p = put_str(line, "STACK FREE ");
        p = put_dec(p, stack_free());
        p = put_str(p, " B");
        *p = 0;
        draw_row(5, line, WHITE);
        char st[32];
        uint16_t col;
        hud_status(st, &col);
        draw_row(6, st, col);
        draw_row(7, "CODE " CODE_NAME, GREY);
        draw_row(9, "THE DEMO STARTS IN 8 S", YELLOW);
    }
    for (int i = 0; i < 16; i++) {
        delay_ms(500);
        wdt_feed();
    }
#endif

    // Stage 7: the demo. Per frame: draw into buffer `cur` (the flush of the other buffer runs meanwhile and is serviced after
    // every row), wait for that flush (the WAIT figure), finish its check, feed the watchdog, start the flush of `cur`, swap.
    stage_begin(7, "DEMO");
    uint32_t t_ms = 0, rem = 0, last = cyc(), win0 = last, frames = 0, n_u = 0, s_draw = 0, s_wait = 0, s_fl = 0, s_hud = 0, fno = 0, uart_n = 0;
    uint32_t s_ph[NPH];
    for (int k = 0; k < NPH; k++) {
        s_ph[k] = 0;
    }
    uint32_t scene_t0 = 0;
    int      sidx = 0, cur = 0;
    scenes[scene_order[0]].enter();
    for (;;) {
        uint32_t c0 = cyc();
        rem += c0 - last;
        last = c0;
        t_ms += rem / (CPU_MHZ * 1000u);
        rem %= CPU_MHZ * 1000u;
        if (NSCENE > 1 && t_ms - scene_t0 >= SCENE_MS) { // next scene: its own start-up, fresh averages
            sidx = (sidx + 1) % NSCENE;
            scenes[scene_order[sidx]].enter();
            scene_t0 = t_ms;
            frames = n_u = s_draw = s_wait = s_fl = s_hud = 0;
            for (int k = 0; k < NPH; k++) {
                s_ph[k] = 0;
            }
            win0 = cyc();
            fps10 = frame10 = draw10 = flush10 = wait10 = hud100 = 0;
            for (int k = 0; k < NPH; k++) {
                ph100[k] = 0;
            }
        }
        int sc = scene_order[sidx];
        int nh = build_hud(sc, cur);
        uint32_t c0h = cyc();
        for (int k = 0; k < NPH; k++) {
            ph[k] = 0;
        }
        scenes[sc].frame(t_ms - scene_t0, (volatile uint32_t *)FB_BASE(cur), hud, nh);
        uint32_t c1 = cyc();
        fl_wait();
        uint32_t c2   = cyc();
        int      post = chk_post(); // the check of the flush that just ended, if it was a checked one
        wdt_feed();
        int checked = !(fno % 63u); // every 63rd frame: odd step, so the checks alternate between the two buffers
        if (checked) {
            chk_pre(cur);
            wdt_feed();
        }
        fl_begin(cur);
        if (fno && !post && !checked) { // frames with a check in them (about 20 ms of CPU reading) are left out of the averages
            s_draw += c1 - c0h;
            s_wait += c2 - c1;
            s_fl += last_flush_cyc;
            s_hud += c0h - c0;
            for (int k = 0; k < NPH; k++) {
                s_ph[k] += ph[k];
            }
            n_u++;
        }
        frames++;
        fno++;
        cur ^= 1;
        uint32_t c3 = cyc();
        if (c3 - win0 >= CPU_MHZ * 1000000u) { // one second: new averages
            uint32_t ms = (c3 - win0) / (CPU_MHZ * 1000u);
            fps10       = frames * 10000u / ms;
            frame10     = ms * 10u / frames;
            if (n_u) {
                draw10  = s_draw / n_u / (CPU_MHZ * 100u);
                wait10  = s_wait / n_u / (CPU_MHZ * 100u);
                flush10 = s_fl / n_u / (CPU_MHZ * 100u);
                hud100  = hms(s_hud / n_u);
                for (int k = 0; k < NPH; k++) {
                    ph100[k] = hms(s_ph[k] / n_u);
                }
            }
            frames = s_draw = s_wait = s_fl = s_hud = n_u = 0;
            for (int k = 0; k < NPH; k++) {
                s_ph[k] = 0;
            }
            win0     = c3;
            stk_free = stack_free();
            if (++uart_n % (HUD_MODE == 2 ? 2u : 8u) == 1u) { // a short line on the serial line now and then (twice: the numbers, then the phases)
                char  line[240], *p = put_str(line, "P3D ");
                p = put_str(p, scenes[sc].name);
                p = put_str(p, " fps=");
                p = put_rate(p, fps10);
                p = put_str(p, " draw=");
                p = put_rate(p, draw10);
                p = put_str(p, " fl=");
                p = put_rate(p, flush10);
                p = put_str(p, " wait=");
                p = put_rate(p, wait10);
                p = put_str(p, " ok=");
                p = put_dec(p, chk_total[0] + chk_total[1] - chk_bad[0] - chk_bad[1]);
                p = put_str(p, "/");
                p = put_dec(p, chk_total[0] + chk_total[1]);
                p = put_str(p, " tmo=");
                p = put_dec(p, dma_timeouts);
                p = put_str(p, " shown=");
                p = put_dec(p, shown);
                p = put_str(p, " ");
                p = put_opts(p);
                p = put_str(p, " rv=");
                p = put_dec(p, rd_chk - rd_bad);
                p = put_str(p, "/");
                p = put_dec(p, rd_chk);
                p = put_str(p, " ev=");
                p = put_dec(p, en_chk - en_bad);
                p = put_str(p, "/");
                p = put_dec(p, en_chk);
                p = put_str(p, " t=");
                p = put_dec(p, rd_tmo + en_tmo);
                p = put_str(p, " e=");
                p = put_dec(p, rd_errs + en_errs);
                p = put_str(p, " stk=");
                p = put_dec(p, stk_free);
                p = put_str(p, " mhz=");
                p = put_dec(p, cpu_mhz);
                p = put_str(p, "\r\n");
                *p = 0;
                uart_puts(line);
                p = put_str(line, "P3D ph(ms)");
                for (int k = 0; k < NPH; k++) {
                    if (scenes[sc].ph[k][0]) {
                        *p++ = ' ';
                        p    = put_str(p, scenes[sc].ph[k]);
                        *p++ = '=';
                        p    = put_ms2(p, ph100[k]);
                    }
                }
                p  = put_str(p, "\r\n");
                *p = 0;
                uart_puts(line);
            }
        }
    }
}

// ---------------------------------------------------------------- start-up (runs from flash)
//
// Flash build: code and constants run in place from flash (as psram_fb2); the variables are zeroed and app() is called.
// RAM-code build (RAMCODE, psram_3d_ram.ld): all code and constants run from RAM, which removes the flash instruction fetch from
// the picture. Before anything is copied into the RAM above the window the screen firmware already uses (0x11005C00 up to
// 0x1100C000, which passed the owner's RAM test with the screen firmware) this start-up tests it (every word its own address, then
// the complement); on a fault it stops with a 'R' on the UART and a dark screen (the keyboard can restore the module). Then it copies
// the code and constants (RAM-code build only), zeroes the variables, moves the stack to the top of the tested RAM and enters app().
extern uint32_t __ram_start[], __ram_end[], __ram_load[], __bss_start[], __bss_end[], __stack_new[];

__attribute__((section(".boot"), noreturn)) static void entry(uint32_t stage) {
    (void)stage;
    __asm__ volatile("cpsid i");
    if ((uintptr_t)__ram_end != (uintptr_t)__ram_start) {
        for (uint32_t pass = 0; pass < 2; pass++) {
            uint32_t flip = pass ? 0xFFFFFFFFu : 0u;
            for (volatile uint32_t *p = (volatile uint32_t *)0x11005C00UL; p < (volatile uint32_t *)0x1100C000UL; p++) {
                *p = (uint32_t)(uintptr_t)p ^ flip ^ 0x5A5A5A5Au;
            }
            for (volatile uint32_t *p = (volatile uint32_t *)0x11005C00UL; p < (volatile uint32_t *)0x1100C000UL; p++) {
                if (*p != ((uint32_t)(uintptr_t)p ^ flip ^ 0x5A5A5A5Au)) {
                    REG(UART0_BASE) = 'R';
                    for (;;) {
                    }
                }
            }
        }
        const uint32_t *s = __ram_load;
        for (uint32_t *d = __ram_start; d < __ram_end; d++) {
            *d = *s++;
        }
        s = __ram_load;
        for (uint32_t *d = __ram_start; d < __ram_end; d++) { // read back what was copied
            if (*d != *s++) {
                REG(UART0_BASE) = 'C';
                for (;;) {
                }
            }
        }
    }
    for (uint32_t *d = __bss_start; d < __bss_end; d++) {
        *d = 0;
    }
    uint32_t a = (uint32_t)(uintptr_t)app;
    __asm__ volatile("" : "+r"(a));
    // Always switch: the flash build's linker script gives __stack_new the same value as the header's stack (0x11005C00). (An earlier
    // version tested the symbol against 0: the compiler folded the test away, because the address of an extern array is never 0, and
    // the flash build then loaded sp = 0 and died before the first picture.)
    __asm__ volatile("mov sp, %1\n\tbx %0" ::"r"(a), "r"((uintptr_t)__stack_new));
    for (;;) {
    }
}
