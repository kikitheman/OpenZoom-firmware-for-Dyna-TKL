// SPDX-License-Identifier: GPL-3.0-or-later
// OpenZoom screen-module PSRAM double-buffer demo (FR8008HP, Cortex-M3). Research image, not a screen firmware.
// Design note, estimates and risks: docs/screen-psram.md section 8. Built, NOT run on any module yet.
// Successor of psram_fb (section 7, run on the owner's module: DMA-PSRAM PASS, about 20.5 fps, draw 30.5 ms, flush 16.5 ms).
// The bring-up code (display, UART, PMU watchdog, PSRAM controller, DMA set-up) is that of psram_fb, unchanged where it can be.
//
// What it does, in this order (every wait has a timeout; the stage is written to RAM and the UART before it starts):
//   1. CPU to 48 MHz, display and backlight up (single-lane, CPU only, for the stage text).
//   2. If the previous run of this image never finished (marker in RAM), it only says so and stops.
//   3. PMU: IO LDO switch on, watchdog armed (the settings the passed psram_test used). Without the watchdog nothing touches the PSRAM.
//   4. PSRAM controller bring-up, exactly as psram_test and psram_fb.
//   5. One quick address-in-address pass over the whole 2 MB window, then the surface map (32 KB) is generated into it.
//   6. TWO 320 x 172 RGB565 frame buffers (110,080 bytes each) at the start of the window: A at 0x22000000, B at 0x2201AE00.
//      A test card is built into each (row by row in RAM, burst-copied) and pushed to the display by DMA from the PSRAM window
//      (7 blocks of at most 4000 words, quad display link), with a checked flush for each buffer.
//   7. Demo: the CPU draws buffer B while the DMA flushes buffer A, then the roles swap. The flush is started, the next frame is
//      drawn (the DMA's block-by-block progress is polled after every row), and the CPU waits for the flush only just before
//      the swap. The screen shows fps, draw / flush / wait times and a PASS / FAIL line for both buffers.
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
//
// The frame buffers are written only with 8-word bursts (one 640-byte row at a time, composed in RAM first); no halfword or
// single-pixel store goes to the PSRAM in this image.

#define FB_WORDS ((uint32_t)W * H / 2u)
#define FB_BYTES 0x1AE00u
#define FB_BASE(b) (PSRAM_WIN + (uint32_t)(b) * FB_BYTES)
#define TEX ((volatile uint8_t *)(PSRAM_WIN + 0x40000u))

static void fl_poll(void);
#define ROW_HOOK() fl_poll() // the display DMA is serviced after every finished row

#include "psram_fb2_render.h"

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
    make_palette();
    for (int row = 0; row < 128; row++) {
        make_map_row(row);
        burst_copy((volatile uint32_t *)(TEX + row * 256), rowbuf32, 8);
        if (!(row & 7)) {
            wdt_feed();
        }
    }
    render_init();
}

// ---------------------------------------------------------------- status text

static uint32_t fps10, frame10, draw10, flush10, wait10; // averages over the last second, tenths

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

static char       hud_s[5][56];
static struct txt hud[5];

// The five text lines of the demo. buf = the buffer this frame is drawn into.
static void build_hud(int buf) {
    char    *p;
    uint16_t col;
    hud_status(hud_s[0], &col);
    hud[0] = (struct txt){2, 1, 2, col, hud_s[0]};
    p      = hud_s[1];
    if (dma_dead) {
        p = put_str(p, "CPU FLUSH ");
    }
    p = put_str(p, "FPS ");
    p = put_rate(p, fps10);
    p = put_str(p, " FRAME ");
    p = put_rate(p, frame10);
    p = put_str(p, " MS DRAW ");
    p = put_rate(p, draw10);
    p = put_str(p, " FL ");
    p = put_rate(p, flush10);
    *p     = 0;
    hud[1] = (struct txt){2, 18, 1, WHITE, hud_s[1]};
    p      = put_str(hud_s[2], "WAIT ");
    p      = put_rate(p, wait10);
    p      = put_str(p, " HIDDEN ");
    p      = put_rate(p, flush10 > wait10 ? flush10 - wait10 : 0u);
    p      = put_str(p, " BUF ");
    p      = put_dec(p, (uint32_t)buf);
    p      = put_str(p, " SHOWN ");
    p      = put_dec(p, shown);
    *p     = 0;
    hud[2] = (struct txt){2, 28, 1, WHITE, hud_s[2]};
    p      = put_str(hud_s[3], "CHK A ");
    p      = put_dec(p, chk_total[0] - chk_bad[0]);
    *p++   = '/';
    p      = put_dec(p, chk_total[0]);
    p      = put_str(p, " B ");
    p      = put_dec(p, chk_total[1] - chk_bad[1]);
    *p++   = '/';
    p      = put_dec(p, chk_total[1]);
    p      = put_str(p, " 7 BLOCKS");
    *p     = 0;
    hud[3] = (struct txt){2, 150, 1, GREY, hud_s[3]};
    p      = put_str(hud_s[4], "TMO ");
    p      = put_dec(p, dma_timeouts);
    p      = put_str(p, " DERR ");
    p      = put_dec(p, dma_errs);
    *p     = 0;
    hud[4] = (struct txt){2, 160, 1, dma_timeouts || dma_errs ? RED : GREY, hud_s[4]};
}

// Test card of buffer `buf`, with the test result and the buffer name.
static void draw_card(int buf) {
    char            st[32];
    uint16_t        col;
    struct txt      card[3];
    hud_status(st, &col);
    card[0] = (struct txt){28, 32, 2, WHITE, "PSRAM FRAME - DMA TEST"};
    card[1] = (struct txt){28, 58, 2, col, st};
    card[2] = (struct txt){28, 80, 2, YELLOW, buf ? "BUFFER B" : "BUFFER A"};
    render_card((volatile uint32_t *)FB_BASE(buf), card, 3);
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
    draw_row(0, "OPENZOOM PSRAM FB2 V1", WHITE);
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
    uart_puts("\r\nPSRAM-FB2 stopped: ");
    uart_puts(why);
    uart_puts("\r\n");
}

// ---------------------------------------------------------------- main

static void app(void) {
    uart_puts("PSRAM-FB2 v1 A");
    ROM_SET_PCLK(4u); // 48 MHz
    REG(0xE000EDFCUL) |= 1u << 24; // trace on: the cycle counter times everything below
    REG(0xE0001000UL) |= 1u;
    uart_putc('B');
    gpio_setup();
    ssi_setup();
    lcd_init();
    lcd_fill(0, 0, W, H, BLACK);
    pa_write(PA4, 1); // backlight on
    uart_putc('C');

    // The previous run did not reach the end: say so and do nothing risky.
    if (REG(MARK_ADDR) == MARK_RUN) {
        uint32_t st = REG(MARK_ADDR + 4);
        REG(MARK_ADDR) = 0; // the next start tries again
        draw_row(0, "OPENZOOM PSRAM FB2 V1", WHITE);
        draw_row(2, "PREVIOUS RUN DID NOT END", RED);
        char line[27], *p = put_str(line, "STOPPED IN STAGE ");
        p = put_dec(p, st);
        *p = 0;
        draw_row(3, line, RED);
        draw_row(5, "NOTHING WAS RUN THIS TIME", YELLOW);
        draw_row(6, "RESET OR REPLUG TO RETRY", YELLOW);
        draw_row(8, "(5 = THE DEMO WAS RUNNING)", GREY);
        uart_puts("\r\nPSRAM-FB2 previous run stopped in stage ");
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

    // Stage 4: a test card in each buffer (built row by row in RAM, burst-copied), flushed by DMA from the PSRAM window with the
    // checks, then each card shown for 1.5 s with the result so far.
    stage_begin(4, "TEST CARDS A+B");
    dma_setup();
    for (int b = 0; b < 2; b++) {
        draw_card(b);
        flush_sync(b, 1);
        wdt_feed();
    }
    for (int b = 0; b < 2; b++) {
        draw_card(b); // now with the result of the first checks
        flush_sync(b, 1);
        for (int i = 0; i < 3; i++) { // hold: the owner compares colours, corners, checker and the buffer name
            delay_ms(500);
            wdt_feed();
        }
    }
    {
        char     st[32];
        uint16_t col;
        hud_status(st, &col);
        uart_puts("\r\nPSRAM-FB2 cards ");
        uart_puts(st);
        uart_puts("\r\n");
    }

    // Stage 5: the demo. The watchdog stays armed; the marker stays set (a reset in here shows as "stopped in stage 5").
    // Per frame: draw into buffer `cur` (the flush of the other buffer runs meanwhile and is serviced after every row), wait for
    // that flush to end (this wait is the "WAIT" figure), finish its check, feed the watchdog, start the flush of `cur`, swap.
    stage_begin(5, "DEMO");
    uint32_t t_ms = 0, rem = 0, last = cyc(), win0 = last, frames = 0, n_u = 0, s_draw = 0, s_wait = 0, s_fl = 0, fno = 0, uart_n = 0;
    int      cur = 0;
    for (;;) {
        uint32_t c0 = cyc();
        rem += c0 - last;
        last = c0;
        t_ms += rem / (CPU_MHZ * 1000u);
        rem %= CPU_MHZ * 1000u;
        build_hud(cur);
        render_frame(t_ms, (volatile uint32_t *)FB_BASE(cur), hud, 5);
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
            s_draw += c1 - c0;
            s_wait += c2 - c1;
            s_fl += last_flush_cyc;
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
            }
            frames = s_draw = s_wait = s_fl = n_u = 0;
            win0 = c3;
            if (++uart_n % 8u == 1u) { // a short line on the serial line now and then
                char  line[64], *p = put_str(line, "FB2 fps=");
                p = put_rate(p, fps10);
                p = put_str(p, " ok=");
                p = put_dec(p, chk_total[0] + chk_total[1] - chk_bad[0] - chk_bad[1]);
                p = put_str(p, "/");
                p = put_dec(p, chk_total[0] + chk_total[1]);
                p = put_str(p, " tmo=");
                p = put_dec(p, dma_timeouts);
                p = put_str(p, " shown=");
                p = put_dec(p, shown);
                p = put_str(p, "\r\n");
                *p = 0;
                uart_puts(line);
            }
        }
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
