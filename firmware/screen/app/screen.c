// SPDX-License-Identifier: GPL-3.0-or-later
// OpenZoom screen firmware for the Zoom TKL Dyna screen module (FR8008HP, Cortex-M3, JD9853 display).
// Early development version (v5): a status page driven by the keyboard's frames and a picture page that plays
// compressed animations uploaded over USB through the keyboard (OZA1 format, docs/screen-animation-format.md).
// No Bluetooth, no settings yet; the stock firmware is restored with `winhid.py screen romrestore` from a backup.
//
// What it does:
//   - switches the CPU to 48 MHz (the boot ROM leaves it at 8 MHz),
//   - turns the backlight on, initialises the display, clears it,
//   - receives the keyboard's A5 frames on UART0 (PA0/PA1, 115200, set up by the boot ROM):
//       0x35 status: [13] charge (0 battery, 1 USB power, 2 charging), [14] battery %, [15] 1 Windows / 2 Mac,
//                    [16] connection (1..3 Bluetooth channel, 4 = 2.4 GHz, 5 = USB), [17] layer + 1
//       0x38 time:   00 01 year(2, big endian) month day hour minute second weekday (sent once a minute)
//       0x32 power:  00 n, n = 1 on, 2 off, 4 deep off (display and backlight off)
//       0x39 navigation: 00 n, n = 1 or 2 the page after or before, 3 select and 4 back (reading the notifications), 5 home at once
//       status byte [18] (OpenZoom keyboards only): host lock LEDs, bit 1 = Caps Lock
//   - picture page: plays the OpenZoom animation (OZA1; where it lies: oza_upload.h) if one is stored,
//   - takes animation uploads (commands 0x60 to 0x63, OpenZoom only) and writes them to its own flash with the
//     boot ROM's flash routines, then shows the new animation; answers the info query 0xFB with "OZSCR",
//   - keeps the time running between time frames with the Cortex-M3 SysTick (1 ms),
//   - draws connection, battery, time, layer and OS with its own 5 x 7 font (font_gen.py).
//   - acknowledges each frame it handles the way the stock module does (seen on the link): A5, the command,
//     length 00 02, payload FE 00, checksum. The keyboard's poll (0x31) is answered the same way.
//
// Hardware facts used: docs/investigation-screen-firmware.md (boot ROM image format, GPIO, pin mux, SSI,
// display command framing), all from our own analysis of the stock module. Code is our own.
#include <stdint.h>
// Code and data for flash (mapped at 0x10000000, read through the cache). Only for what never runs while the flash
// is erased or written: the upload and flash code (oza_upload.h) and everything it calls stay in RAM.
#define TH_CODE __attribute__((section(".xip.text"), noinline))
#define TH_FAR_CODE __attribute__((section(".far.code.text"), noinline)) // the same behind the first 192 KB, which are full
#define TH_DATA __attribute__((section(".xip.rodata")))
#ifdef BLE
// What a step of a moving theme runs through: in one piece, which also runs from a copy in the RAM (low_ram.h).
#define TH_PATH __attribute__((section(".path.text"), noinline))
#define TH_PATH_HOT TH_PATH __attribute__((optimize("O2")))
#define TH_VIA(f) ((__typeof__(&f))((uint32_t)(f) + th_path_off))
#define TH_OUT __attribute__((long_call)) // what the path calls outside of itself
#endif
#ifdef BLE // the pixel loops run from RAM (screen_ble.ld, .ble_hot); the normal image has no room for them
#define TH_PIX __attribute__((section(".ble_hot"), noinline, optimize("O2")))
#define TH_PIX_MORE __attribute__((section(".ble_hot"), noinline, optimize("Os"))) // the rest of what mixes pixels: seldom, so rather small
#define TH_PIX2 __attribute__((noinline, optimize("O2"))) // (the other RAM window: the first one is full)
#else
#define TH_PIX TH_CODE __attribute__((optimize("O2")))
#define TH_PIX2 TH_PIX
#define TH_PIX_MORE TH_PIX
#endif
#define FONT_DATA TH_DATA
#include "font5x7.h"

#define REG(a) (*(volatile uint32_t *)(a))

#define SYS_BASE 0x50000000UL
#define GPIO_BASE 0x50060000UL
#define SSI_BASE 0x50030000UL
#define UART0_BASE 0x50050000UL
#define SYST_CSR 0xE000E010UL
#define SYST_RVR 0xE000E014UL
#define SYST_CVR 0xE000E018UL

// The boot ROM's clock routine: sets the select bits (SYS_BASE bits 0-2) and remembers the MHz for the ROM's own delays.
#define ROM_SET_PCLK ((void (*)(uint32_t))0x0001C49DUL)
#define CLOCK_SELECT_16MHZ 1u // display off; the clock the maker's firmware always uses
#define CLOCK_SELECT_48MHZ 4u // boot ROM clock table: 0 = 8, 1 = 16, 2 = 24, 3 = 32, 4 = 48, 5 = 96 MHz
#define CLOCK_SELECT_96MHZ 5u // only after the self-test (command 0x78 00 FC)
static uint32_t clk_mhz = 48; // the CPU clock in use: tick, delays, timings and the backlight PWM follow it

#define PA2 (1u << 2) // display reset
#define PA3 (1u << 3) // display tearing signal (input, unused)
#define PA4 (1u << 4) // backlight, high = on
#define PA5 (1u << 5) // display chip select
#define PB_SSI 0x3Du  // PB0, PB2..PB5: display SPI

#define W 320
#define H 172
#define Y_OFFSET 34

#define BLACK 0x0000
#define WHITE 0xFFFF
#define GREY 0x8410
#define GREEN 0x07E0
#define YELLOW 0xFFE0
#define CYAN 0x07FF
#define RED 0xF800
#define DARK 0x2104

// ---------------------------------------------------------------- image header (boot ROM format)

#ifndef BLE // the BLE=1 test image has its own header (ble_radio.h)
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

__attribute__((section(".header"), used)) static const struct image_header header = {
    .entry        = entry,
    .stack_top    = 0x11005C00UL,
    // The ROM applies these before calling the entry (bit 25: fast dual-lane reads, bit 10: cache), with QSPI
    // divider 1; the same options the stock image asks for. Pictures are read from flash, so this speeds them up.
    .flash_options = (1UL << 25) | (1UL << 10),
    .qspi_divider  = 1,
    .boot_wait_ms  = 30, // keep the boot-loader window: the keyboard can always restore the module
    .valid_mark   = 0x51525251UL,
};
#endif

// ---------------------------------------------------------------- basic hardware

#define CYCLES() REG(0xE0001004UL) // the cycle counter (clock_setup starts it)
TH_CODE static void delay_ms(uint32_t ms) { // the clock (ms_now) follows at the next look
    for (uint32_t t0 = CYCLES(); CYCLES() - t0 < ms * 1000u * clk_mhz;) {
    }
}

static void uart_putc(char c) {
    while (!(REG(UART0_BASE + 0x14) & 0x40)) {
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

#define TICK_ONE (clk_mhz * 1000u)
#include "tick.h"
static uint32_t tick_read(void) { // cycles into the millisecond: SysTick counts down and is round when it reads 0
    uint32_t v = REG(SYST_CVR);
    return v ? TICK_ONE - v : 0u;
}
__attribute__((noinline)) static void tick_poll(void) {
    uint32_t primask;
    __asm__ volatile("mrs %0, primask\n cpsid i" : "=r"(primask)::"memory"); // both counters at one moment; the receive interrupt reads the result
    tick_look(tick_read(), CYCLES());
    __asm__ volatile("msr primask, %0" ::"r"(primask) : "memory");
}
__attribute__((noinline)) static void tick_clock(uint32_t mhz) { // the CPU clock has just changed (after a tick_poll): the next millisecond starts here
    clk_mhz       = mhz;
    REG(SYST_RVR) = mhz * 1000u - 1u;
    REG(SYST_CVR) = 0;
    tick_phase    = 0;
    tick_cyc      = CYCLES();
}

TH_CODE static void clock_setup(void) {
    ROM_SET_PCLK(CLOCK_SELECT_48MHZ);
    REG(0xE000EDFCUL) |= 1u << 24; // trace on: the cycle counter, for the clock, the delays and the timing of the draws
    REG(0xE0001000UL) |= 1u;
    REG(SYST_CSR) = 5; // processor clock, counter on, no interrupt
    tick_clock(48);
}

#define BL_PRESCALE (clk_mhz / 3u - 1u) // 15 at 48 MHz, 31 at 96: the same 30 kHz
#include "bright.h"
#ifdef BLE
TH_OUT static void px_begin(void);
TH_OUT static void px_end(void);
TH_OUT static void px_puts(const uint16_t *p, uint32_t n);
TH_OUT static void lcd_window(uint16_t x, uint16_t y, uint16_t w, uint16_t h);
TH_OUT static void lcd_fill(uint16_t x, uint16_t y, uint16_t w, uint16_t h, uint16_t colour);
TH_OUT static void uart_rx_poll(void);
TH_OUT static int  rxq_page_key(void);
TH_OUT static void ssi_done(void);
TH_OUT static void lcd_begin(uint8_t cmd);
#ifdef OZ_MENU
TH_OUT static void sn_window(uint16_t x, uint16_t y, uint16_t w, uint16_t h);
TH_OUT static void sn_puts(const uint16_t *p, uint32_t n);
TH_OUT static void sn_end(void);
#endif
static uint8_t rest_ok, rx_busy;
#include "low_ram.h"
#endif
#include "perf.h" // measuring build only (OZ_PERF), else empty

TH_CODE static void gpio_setup(void) {
    REG(SYS_BASE + 0x04) |= 0x20u | 0x1000u; // clock enables as the stock firmware sets them
    REG(SYS_BASE + 0x10) |= 0x04000000u | 0x00080000u;
    REG(SYS_BASE + 0x00) |= 0x40u;
    REG(SYS_BASE + 0x20) &= ~0x00FFFF00u; // PA2..PA5 GPIO; PA0/PA1 stay UART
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

// ---------------------------------------------------------------- display

TH_CODE static void ssi_setup(void) {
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
    while (!(REG(SSI_BASE + 0x28) & 0x02)) {
    }
    REG(SSI_BASE + 0x60) = b;
}
static void ssi_done(void) {
    PERF_T0();
    while (!(REG(SSI_BASE + 0x28) & 0x04)) {
    }
    while (REG(SSI_BASE + 0x28) & 0x01) {
    }
    PERF_WAITED();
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
static void lcd_cmd1(uint8_t cmd, uint8_t v) {
    lcd_cmd(cmd, &v, 1);
}

// ---------------------------------------------------------------- pixel streams: single lane or quad, CPU or DMA
//
// Commands always go out single-lane (0x02, address 00 cmd 00). Pixel data (memory write 0x2C) can go out on all four
// data lines, as the stock firmware does it (docs/screen-speed.md): the header 0x32 00 2C 00 single-lane, then the SPI
// block switches to quad, 16-bit frames, transmit only, with a 16-bit "instruction" phase sent in quad too, so every
// FIFO entry, the first included, is one pixel (and a FIFO that runs empty just starts the next pixel the same way).
// fast_mode (command 0x78) switches quad, DMA and the receive interrupt on and off without a new firmware write.
#define FM_QUAD 1u
#define FM_DMA 2u
#define FM_IRQ 4u
#ifndef FAST_DEFAULT
#    define FAST_DEFAULT (FM_QUAD | FM_DMA | FM_IRQ)
#endif
static uint8_t          fast_mode = FAST_DEFAULT;
static uint8_t          px_q;      // the current pixel stream is quad
static volatile uint8_t px_active; // inside a pixel stream: frames from the keyboard wait (see uart_rx_poll)

#define SSI_SR (SSI_BASE + 0x28)
#define SSI_DMACR (SSI_BASE + 0x4C)
#define SSI_DMATDLR (SSI_BASE + 0x50)
#define SSI_DR (SSI_BASE + 0x60)
#define SSI_SPI_CTRLR0 (SSI_BASE + 0xF4)

static void ssi_quad(int on) {
    REG(SSI_BASE + 0x08) = 0; // registers change only while the block is off
    uint32_t c = REG(SSI_BASE + 0x00) & ~(0xFu | 0x300u | 0x600000u);
    if (on) {
        REG(SSI_BASE + 0x00) = c | 0xFu | 0x100u | 0x400000u; // 16-bit frames, transmit only, quad
        REG(SSI_SPI_CTRLR0) = (REG(SSI_SPI_CTRLR0) & ~(0x3u | 0x3Cu | 0x300u | 0xF800u)) | 2u | 3u << 8;
    } else {
        REG(SSI_BASE + 0x00) = c | 7u; // 8-bit frames, standard SPI (as ssi_setup)
    }
    REG(SSI_BASE + 0x08) = 1;
}

static void px_begin(void) {
    px_active = 1;
    if (fast_mode & FM_QUAD) {
        pa_write(PA5, 0);
        ssi_put(0x32);
        ssi_put(0x00);
        ssi_put(0x2C);
        ssi_put(0x00);
        ssi_done();
        ssi_quad(1);
        px_q = 1;
    } else {
        lcd_begin(0x2C);
        px_q = 0;
    }
}

static inline void px_put(uint16_t c) {
    if (px_q) {
        while (!(REG(SSI_SR) & 0x02)) {
        }
        REG(SSI_DR) = c;
    } else {
        ssi_put((uint8_t)(c >> 8));
        ssi_put((uint8_t)c);
    }
}

TH_PIX2 static void px_puts(const uint16_t *p, uint32_t n) { // a piece of a row: the link's mode is looked up once (called by the drawing code in flash)
    if (!px_q) {
        for (; n; n--) {
            px_put(*p++);
        }
        return;
    }
#ifdef OZ_PERF
    PERF_T0();
    for (; n; n--) {
        if (!(REG(SSI_SR) & 0x02)) { // timed only when it is full: a pixel that need not wait costs the same
            uint32_t w = PERF_CYC;
            while (!(REG(SSI_SR) & 0x02)) {
            }
            ble_perf.wait += PERF_CYC - w;
        }
        REG(SSI_DR) = *p++;
    }
    PERF_FLUSHED();
#else
    for (; n; n--) {
        while (!(REG(SSI_SR) & 0x02)) {
        }
        REG(SSI_DR) = *p++;
    }
#endif
}

static void px_end(void) {
    ssi_done();
    if (px_q) {
        ssi_quad(0);
        px_q = 0;
    }
    pa_write(PA5, 1);
    px_active = 0;
}

// JD9853 initialisation as used on this module (see firmware/screen/v1/v1.c). Length 0xFF = delay x 10 ms.
TH_DATA static const uint8_t init_table[] = {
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

static uint32_t win_cols, win_rows;

#define LCD_RESET_MS 120u
#ifdef BLE
// The display's reset (high, low, high, each at least LCD_RESET_MS) runs beside the self-test, which looks here about every KB of flash it reads.
// In RAM: the flash may not be readable at that moment.
static uint8_t  lcd_phase; // 0 high, 1 low, 2 high, 3 ready for the set-up
static uint32_t lcd_at;
static void lcd_reset_step(void) {
    tick_poll();
    if (lcd_phase < 3u && ms_now - lcd_at > LCD_RESET_MS) { // more than: the first of these milliseconds was not a whole one
        lcd_at = ms_now;
        if (++lcd_phase < 3u) {
            pa_write(PA2, lcd_phase == 2u);
        }
    }
}
#define LCD_RESET_STEP() lcd_reset_step()
#else
#define LCD_RESET_STEP() tick_poll()
#endif

TH_CODE static void lcd_init(void) {
    win_cols = win_rows = 0xFFFFFFFFu; // the reset clears the display's window
#ifdef BLE
    while (lcd_phase < 3u) { // started in app()
        lcd_reset_step();
    }
#else
    pa_write(PA2, 1);
    delay_ms(LCD_RESET_MS);
    pa_write(PA2, 0);
    delay_ms(LCD_RESET_MS);
    pa_write(PA2, 1);
    delay_ms(LCD_RESET_MS);
#endif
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

// The column and row ranges stay set in the display until changed, so each is sent only when it differs from the
// last one sent (an animation frame opens hundreds of windows, most in the same row or as wide as the screen).
static uint32_t win_cols = 0xFFFFFFFFu, win_rows = 0xFFFFFFFFu; // last sent, all ones = unknown (see lcd_init)

static void lcd_window(uint16_t x, uint16_t y, uint16_t w, uint16_t h) {
    uint16_t x1 = x + w - 1, y0 = y + Y_OFFSET, y1 = y + Y_OFFSET + h - 1;
    uint32_t cols = (uint32_t)x << 16 | x1, rows = (uint32_t)y0 << 16 | y1;
    if (cols != win_cols) {
        const uint8_t wx[4] = {x >> 8, x & 0xFF, x1 >> 8, x1 & 0xFF};
        lcd_cmd(0x2A, wx, 4);
        win_cols = cols;
    }
    if (rows != win_rows) {
        const uint8_t wy[4] = {y0 >> 8, y0 & 0xFF, y1 >> 8, y1 & 0xFF};
        lcd_cmd(0x2B, wy, 4);
        win_rows = rows;
    }
}

static void uart_rx_poll(void);

static uint32_t dma_fill(uint16_t colour, uint32_t n);

static void lcd_fill(uint16_t x, uint16_t y, uint16_t w, uint16_t h, uint16_t colour) {
    lcd_window(x, y, w, h);
    px_begin();
    uint32_t i = (uint32_t)w * h;
    if (px_q && (fast_mode & FM_DMA) && i >= 64u) {
        i = dma_fill(colour, i); // the pixels it left (one, if the count is odd)
    }
    for (; i; i--) {
        px_put(colour);
        if ((i & 63u) == 0) {
            uart_rx_poll(); // large fills take tens of ms: keep the keyboard's bytes flowing
        }
    }
    px_end();
}

TH_CODE static void lcd_power(int on) {
    if (on) {
        lcd_cmd1(0x11, 0);
        delay_ms(50);
        lcd_cmd1(0x29, 0);
        bl_on(); // backlight at the set brightness (bright.h)
    } else {
        bl_off();
        lcd_cmd1(0x28, 0);
        delay_ms(50);
        lcd_cmd1(0x10, 0);
    }
}

// ---------------------------------------------------------------- text

TH_CODE static const uint8_t *glyph(char c) {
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

// One character cell is 6 x 8 font pixels (glyph plus one column and one row of space), each scale x scale.
TH_CODE static void draw_char(uint16_t x, uint16_t y, char c, uint8_t scale, uint16_t fg, uint16_t bg) {
    const uint8_t *g = glyph(c);
    lcd_window(x, y, 6u * scale, 8u * scale);
    px_begin();
    for (uint8_t row = 0; row < 8; row++) {
        uint8_t bits = row < 7 ? g[row] : 0;
        for (uint8_t sy = 0; sy < scale; sy++) {
            for (uint8_t col = 0; col < 6; col++) {
                uint16_t c16 = (col < 5 && (bits & (0x10 >> col))) ? fg : bg;
                for (uint8_t sx = 0; sx < scale; sx++) {
                    px_put(c16);
                }
            }
        }
    }
    px_end();
    uart_rx_poll(); // keep up with the keyboard between characters
}

TH_CODE static void draw_text(uint16_t x, uint16_t y, const char *s, uint8_t scale, uint16_t fg, uint16_t bg) {
    for (; *s; s++, x += 6u * scale) {
        draw_char(x, y, *s, scale, fg, bg);
    }
}

// ---------------------------------------------------------------- keyboard frames

static struct {
    uint8_t charge, battery, os, conn, layer, leds;
    uint8_t have_status;
} st;

static struct {
    int32_t  sod;        // seconds of the day, -1 = unknown
    uint32_t ms_at_sync; // ms_now when sod was set
    uint16_t year;       // 0 = date unknown
    uint8_t  month, day, weekday;
} clk = {-1, 0, 0, 0, 0, 0};

static uint8_t dirty_status, dirty_time, power_on = 1, power_change, page, page_change, oza_ok, theme_changed;
static uint32_t val_at; // ms_now when the PC last sent a value or string
#define FAST_SLOTS (0xFFFFFFull | 15ull << 31) // slots 0-23 and 31-34: system numbers and the player

#define TH_W W
#define TH_H H
#ifdef OZ_PERF // the same calls, timed (perf.h)
TH_PATH static void perf_fill(uint16_t x, uint16_t y, uint16_t w, uint16_t h, uint16_t colour) {
    PERF_T0();
    lcd_fill(x, y, w, h, colour);
    PERF_FLUSHED();
}
TH_PATH static void perf_window(uint16_t x, uint16_t y, uint16_t w, uint16_t h) {
    PERF_T0();
    lcd_window(x, y, w, h);
    px_begin();
    PERF_FLUSHED();
}
TH_PATH static void perf_px_end(void) {
    PERF_T0();
    px_end();
    PERF_FLUSHED();
}
TH_PATH static void perf_poll(void) {
    PERF_T0();
    uart_rx_poll();
    ble_perf.poll += PERF_CYC - perf_t;
}
#define TH_FILL(x, y, w, h, colour) perf_fill((uint16_t)(x), (uint16_t)(y), (uint16_t)(w), (uint16_t)(h), (colour))
#define TH_WINDOW(x, y, w, h) perf_window((uint16_t)(x), (uint16_t)(y), (uint16_t)(w), (uint16_t)(h))
#define TH_PUT(c) px_put((uint16_t)(c))
#define TH_PUTS(p, n) px_puts((p), (n))
#define TH_END() perf_px_end()
#define TH_POLL() perf_poll()
#elif defined(OZ_MENU) // the page menu: what is drawn can also go into a picture in the PSRAM (snap.h)
#define SN_BASE(i) (0x22020000UL + (uint32_t)(i) * 0x20000UL) // the album cover lies below
#define SN_LCD_WINDOW(x, y, w, h) (lcd_window((x), (y), (w), (h)), px_begin())
#define SN_LCD_PUTS(p, n) px_puts((p), (n))
#define SN_LCD_END() px_end()
#define SN_LCD_FILL(x, y, w, h, colour) lcd_fill((x), (y), (w), (h), (colour))
#include "snap.h"
#define TH_FILL(x, y, w, h, colour) sn_fill((uint16_t)(x), (uint16_t)(y), (uint16_t)(w), (uint16_t)(h), (colour))
#define TH_WINDOW(x, y, w, h) sn_window((uint16_t)(x), (uint16_t)(y), (uint16_t)(w), (uint16_t)(h))
#define TH_PUT(c) sn_put((uint16_t)(c))
#define TH_PUTS(p, n) sn_puts((p), (n))
#define TH_END() sn_end()
TH_OUT static void film_between(void); // film_task.h
#define TH_POLL() (uart_rx_poll(), film_between())
#define TH_ROW_POLL() film_between()
#else
#define TH_FILL(x, y, w, h, colour) lcd_fill((uint16_t)(x), (uint16_t)(y), (uint16_t)(w), (uint16_t)(h), (colour))
#define TH_WINDOW(x, y, w, h) (lcd_window((uint16_t)(x), (uint16_t)(y), (uint16_t)(w), (uint16_t)(h)), px_begin())
#define TH_PUT(c) px_put((uint16_t)(c))
#define TH_PUTS(p, n) px_puts((p), (n))
#define TH_END() px_end()
#define TH_POLL() uart_rx_poll()
#endif
#ifdef OZ_MENU // the album cover too
#define PIC_WINDOW(x, y, w, h) sn_window((x), (y), (w), (h))
#define PIC_PUT(c) sn_put(c)
#define PIC_END() sn_end()
#else
#define PIC_WINDOW(x, y, w, h) (lcd_window((x), (y), (w), (h)), px_begin())
#define PIC_PUT(c) px_put(c)
#define PIC_END() px_end()
#endif
// Theme code runs from flash through the cache (never while the flash is written: uploads run in the main loop
// only, between draws), leaving the RAM for the code that must not read flash.
static int rxq_page_key(void);
#ifdef OZ_MENU
#define TH_STOP() (page_change || (0 && rxq_page_key())) // a page key opens the menu over the page: the step is finished, or the whole page would be drawn anew
#else
#define TH_STOP() (page_change || rxq_page_key()) // a step of what moves ends early: the page is drawn anew anyway
#endif
#ifdef OZ_MENU // the looks Glass and Calm of the built-in pages (looks.h)
static uint8_t ble_psram_ok;
#define TH_LOOKS
#define TH_FAR __attribute__((section(".far.looks")))
#define LK_BSS __attribute__((section(".bss.ble_looks"))) // with the radio's variables: the firmware's own RAM is full
#define LK_BASE SN_BASE(2)
#define LK_GRID (SN_BASE(1) + 1024u)
#define LK_OK() lk_ok()
#define LK_FAST __attribute__((section(".low.text"), noinline, optimize("O2", "no-tree-loop-distribute-patterns", "no-tree-vectorize"))) // with the menu's (menu_hw.h)
#define LK_NEED() low_menu()
TH_CODE static int lk_ok(void) { // the PSRAM works and the fast code is in its place
    static uint8_t in;
    in = in || (ble_psram_ok && mn_load());
    return in; // LK_NEED brings it back whenever it is needed
}
#define LK_PIX(x, y) ((volatile uint16_t *)SN_BASE(0))[(TH_W - 1u - (x)) * SN_LINE + (y)]
#define LK_HOME_BEGIN() \
    uint8_t lk_m = sn_mode, lk_p = sn_pic; \
    sn_mode = SN_ONLY; \
    sn_pic  = 0
#define LK_HOME_END() (sn_mode = lk_m, sn_pic = lk_p)
#endif
#define TH_BSS __attribute__((section(".bss.zz_spectrum"))) // after the other variables: they keep their short offsets
#ifdef BLE
static uint8_t ble_psram_ok;
#define TH_HOLD() low_hold()
#define TH_FREE(held) low_free(held)
#define TH_ROWS() ((volatile uint32_t *)(ble_psram_ok ? 0x22080000UL : 0UL)) // 512 KB; the cover and the saved pictures lie below (snap.h)
#endif
#ifdef OZ_MENU
#include "film_hw.h"
#include "mill_hw.h"
#endif
#include "theme.h"
static struct th_state ths; // what the theme's widgets show: status, clock, and the values and strings from the PC

#ifdef BLE
static uint8_t  ble_origin; // 1 while handle_frame runs a command that came over the radio (ble_radio.h)
static volatile uint8_t via_wait, via_got; // a settings report relayed to the keyboard: asked, answered
static uint8_t  via_buf[32];
static uint8_t  ble_up, ble_rst; // an upload command of the radio that waits for the main loop, and its result
static uint32_t ble_rval;
#endif

static void send_ack(uint8_t cmd) {
#ifdef BLE
    if (ble_origin) {
        return;
    }
#endif
    const uint8_t f[6] = {0xA5, cmd, 0x00, 0x02, 0xFE, 0x00};
    uint8_t       sum = 0;
    for (int i = 1; i < 6; i++) {
        sum += f[i];
    }
    for (int i = 0; i < 6; i++) {
        uart_putc((char)f[i]);
    }
    uart_putc((char)(uint8_t)~sum);
}

// ---------------------------------------------------------------- flash (boot ROM routines)

// Mask-ROM entry points, as listed in the FR800x SDK's ROM symbol file (components/ble/library/syscall.txt):
// flash_erase 0x4881, flash_write 0x4D1D, flash_write_status_volatile 0x4DDD, system_disable_cache 0x1C3D9,
// system_enable_cache 0x1C3FD, and the variable flash_erase_write_protect at 0x11000204 (an optional hook the
// ROM calls around each erase and write; the ROM itself never sets it, we set it to none).
typedef uint8_t (*rom_erase_fn)(uint32_t offset, uint32_t size);
typedef uint8_t (*rom_write_fn)(uint32_t offset, uint32_t length, const uint8_t *buffer);
typedef void (*rom_status_fn)(uint32_t status, uint32_t write_high);
typedef void (*rom_cache_off_fn)(void);
typedef void (*rom_cache_on_fn)(uint32_t invalidate);
#define ROM_FLASH_ERASE ((rom_erase_fn)0x00004881UL)
#define ROM_FLASH_WRITE ((rom_write_fn)0x00004D1DUL)
#define ROM_FLASH_STATUS_VOLATILE ((rom_status_fn)0x00004DDDUL)
#define ROM_CACHE_OFF ((rom_cache_off_fn)0x0001C3D9UL)
#define ROM_CACHE_ON ((rom_cache_on_fn)0x0001C3FDUL)
#define ROM_FLASH_HOOK 0x11000204UL

#define XIP 0x10000000UL

// 64 KB block erase, the same sequence as the ROM's flash_erase uses for 4 KB sectors (write enable, address,
// command, wait), with the ROM command table's block-erase entry (opcode 0xD8, three address bytes). Entry points
// and the controller variable from the FR800x SDK (qspi_stig_cmd 0x1A279, flash_wait_wip_clear 0x4CF9,
// qspi_ctrl 0x11000208; command address register at +0x94). Called between FL_BEGIN and FL_DONE.
typedef int (*rom_stig_fn)(uint32_t cmd, uint32_t type, uint32_t len, uint8_t *buf);
typedef void (*rom_wait_fn)(void);
#define ROM_QSPI_STIG ((rom_stig_fn)0x0001A279UL)
#define ROM_FLASH_WAIT ((rom_wait_fn)0x00004CF9UL)
#define ROM_QSPI_CTRL 0x11000208UL
#define STIG_EXECUTE 3u
#define STIG_WRITE_ENABLE 0x06000000UL
#define STIG_BLOCK_ERASE 0xD80A0000UL

static void flash_erase_block(uint32_t offset) {
    ROM_QSPI_STIG(STIG_WRITE_ENABLE, STIG_EXECUTE, 0, 0);
    REG(REG(ROM_QSPI_CTRL) + 0x94u) = offset;
    ROM_QSPI_STIG(STIG_BLOCK_ERASE, STIG_EXECUTE, 0, 0);
    ROM_FLASH_WAIT();
}

// Keyboard link speed. UART0 is a DesignWare UART on a fixed 48 MHz clock with a fractional divider (DLF, 1/16
// steps, +0xC0), as the stock firmware's UART set-up uses it. 115200 keeps the divider the boot ROM set.
static uint32_t uart_slow_div, uart_slow_frac;

static void uart_divider(uint32_t div, uint32_t frac) {
    uint32_t primask;
    __asm__ volatile("mrs %0, primask\n cpsid i" : "=r"(primask)::"memory"); // the interrupt must not read +0x00 now
    for (uint32_t i = 0; i < 100000u && (REG(UART0_BASE + 0x7C) & 1u); i++) { // USR busy: wait for the line
    }
    REG(UART0_BASE + 0x0C) |= 0x80u; // DLAB
    REG(UART0_BASE + 0x00) = div & 0xFFu;
    REG(UART0_BASE + 0x04) = (div >> 8) & 0xFFu;
    REG(UART0_BASE + 0xC0) = (REG(UART0_BASE + 0xC0) & ~0xFu) | (frac & 0xFu);
    REG(UART0_BASE + 0x0C) &= ~0x80u;
    __asm__ volatile("msr primask, %0" ::"r"(primask) : "memory");
}

TH_CODE static void uart_keep_slow_divider(void) {
    REG(UART0_BASE + 0x0C) |= 0x80u;
    uart_slow_div  = (REG(UART0_BASE + 0x00) & 0xFFu) | (REG(UART0_BASE + 0x04) & 0xFFu) << 8;
    uart_slow_frac = REG(UART0_BASE + 0xC0) & 0xFu;
    REG(UART0_BASE + 0x0C) &= ~0x80u;
    REG(UART0_BASE + 0x08) = 0x01u; // FIFOs on (no reset): bytes wait while the display is being drawn
}

static void uart_speed(uint8_t index) {
    while (!(REG(UART0_BASE + 0x14) & 0x40u)) { // the answer has left
    }
    if (index == 2) {
        uart_divider(3, 4); // 48 MHz / 16 / 3.25 = 923077 baud (0.16 % above 921600)
    } else if (index == 1) {
        uart_divider(6, 8); // 48 MHz / 16 / 6.5 = 461538 baud
    } else {
        uart_divider(uart_slow_div, uart_slow_frac);
    }
}

#ifdef BLE
static void bhk_flash_begin(void); // ble_radio.h: the radio interrupt is masked while the flash is busy (the radio code runs from the flash)
static void bhk_flash_end(void);
// Fast flash (fl_test, below): reading, erasing and writing. A chunk that did not read back as written is repeated in the set-up the
// boot ROM made (FL_SLOW, until FL_FAST).
static uint8_t fl_mode, fl_cap; // the fast mode in use (0: the ROM's set-up) and its capture delay
static void    fl_regs(uint32_t mode, uint32_t cap);
#define FL_BEGIN() (bhk_flash_begin(), ROM_CACHE_OFF(), REG(ROM_FLASH_HOOK) = 0)
#define FL_DONE() (ROM_CACHE_ON(1), bhk_flash_end())
#define FL_SLOW() (fl_mode ? fl_regs(0, 0) : (void)0)
#define FL_FAST() (fl_mode ? fl_regs(fl_mode, fl_cap) : (void)0)
#else
#define FL_BEGIN() (ROM_CACHE_OFF(), REG(ROM_FLASH_HOOK) = 0)
#define FL_DONE() ROM_CACHE_ON(1)
#endif
#define FL_ERASE(offset, size) ROM_FLASH_ERASE((offset), (size))
#define FL_WRITE(offset, n, buf) flash_put((offset), (n), (buf))
#define FWU_WRITE(offset, n, buf) ROM_FLASH_WRITE((offset), (n), (buf)) // fwup.h copies with every interrupt off
#define FL_ERASE_BLOCK(offset) flash_erase_block(offset)
#define LINK_SPEED(index) uart_speed(index)
#define FL_STATUS(value) ROM_FLASH_STATUS_VOLATILE((value), 1)
#define FL_PTR(offset) ((const uint8_t *)(XIP + (offset)))

// The ROM's flash_write, with one difference. It copies a page into the controller, which passes it on as one write order, and it holds back only the
// interrupts of priority 0x20 and lower meanwhile. The keyboard's is above that (0): coming in the middle of the copy it ended the order, and the
// rest of the page was not written. Seen on the module on 2026-12-25, when upload frames began to arrive while the one before is stored: every try to
// store a chunk failed. So nothing interrupts the copy here, 45 us of 256 bytes at 48 MHz or 64 at 12 (one line); the receive FIFO has room for 87 us
// at 921600 baud. The wait for the flash after it, much longer, can be interrupted as before. Between FL_BEGIN and FL_DONE.
#define ROM_COPY ((void (*)(uint32_t to, const void *from, uint32_t n))0x0000077DUL)
__attribute__((noinline)) static void flash_put(uint32_t offset, uint32_t n, const uint8_t *buf) {
#ifdef BLE
    uint32_t most = fl_mode ? 256u : 64u;
#else
    uint32_t most = 64u;
#endif
    while (n) {
        uint32_t k = most - (offset & (most - 1u)), primask;
        k          = k < n ? k : n;
        __asm__ volatile("mrs %0, primask\n cpsid i" : "=r"(primask)::"memory");
        ROM_COPY(XIP + offset, buf, k);
        __asm__ volatile("msr primask, %0" ::"r"(primask) : "memory");
        ROM_FLASH_WAIT();
        offset += k;
        buf += k;
        n -= k;
    }
}

static void send_reply(uint8_t cmd, uint8_t status, uint32_t value) {
#ifdef BLE
    if (ble_origin) { // a command from the radio: nothing goes to the keyboard
        ble_rst  = status;
        ble_rval = value;
        return;
    }
#endif
    uint8_t f[11] = {0xA5, cmd, 0x00, 0x06, 0xFE, status, (uint8_t)value, (uint8_t)(value >> 8),
                     (uint8_t)(value >> 16), (uint8_t)(value >> 24), 0};
    uint8_t sum = 0;
    for (int i = 1; i < 10; i++) {
        sum += f[i];
    }
    f[10] = (uint8_t)~sum;
    for (int i = 0; i < 11; i++) {
        uart_putc((char)f[i]);
    }
}

#ifdef OZ_FWUP
TH_CODE static void send_sums(uint8_t cmd, uint8_t status, uint32_t value, const uint8_t *data, uint32_t n) { // send_reply with n more bytes (oza_upload.h)
    const uint8_t f[10] = {0xA5, cmd, 0x00, (uint8_t)(6u + n), 0xFE, status, (uint8_t)value, (uint8_t)(value >> 8), (uint8_t)(value >> 16), (uint8_t)(value >> 24)};
    uint8_t       sum = 0;
    for (uint32_t i = 0; i < 10u + n; i++) {
        uint8_t b = i < 10u ? f[i] : data[i - 10u];
        sum       = (uint8_t)(sum + (i ? b : 0u));
        uart_putc((char)b);
    }
    uart_putc((char)(uint8_t)~sum);
}
#endif

// What the PC app looks for in a file before it writes it to the screen module (pc-app/openzoom_app/screenflash.py, TAG).
TH_DATA __attribute__((used)) static const char fw_tag[] = "OpenZoom screen firmware v5";

TH_CODE static void send_info(void) { // answer to 0xFB: same length as the stock answer, "OZSCR" instead of an address
    const uint8_t f[14] = {0xA5, 0xFB, 0x00, 0x0A, 0xFE, 0x07, 'O', 'Z', 'S', 'C', 'R', 0x00, 0x00, 5};
    uint8_t       sum = 0;
    for (int i = 1; i < 14; i++) {
        sum += f[i];
    }
    for (int i = 0; i < 14; i++) {
        uart_putc((char)f[i]);
    }
    uart_putc((char)(uint8_t)~sum);
}

static uint32_t play_stats(void);
static uint32_t play_counts(void);
#ifdef OZ_FWUP // a new firmware while this one runs (fwup.h)
#define FWU_RAM 0x1100C000UL // the notifications' RAM: the ROM and the radio leave it alone (docs/screen-ram-clock.md). The code (screen_ble.ld, .fwup)
#define FWU_BUF (FWU_RAM + 0x1000UL) // and one sector
#define FWU_BSS __attribute__((section(".bss.ble_fwup")))
#define FWU_COLD TH_CODE
#define FWU_CODE __attribute__((section(".fwup.text"), noinline))
#define FWU_BOOT __attribute__((section(".boot.fwup"), noinline)) static
#define FWU_ALLOWED() (!ble_origin) // over the cable only
#define FWU_OPEN() (ROM_CACHE_OFF(), REG(ROM_FLASH_HOOK) = 0)
#define FWU_RESET() \
    do { \
        ROM_CACHE_ON(1); \
        __asm__ volatile("dsb" ::: "memory"); \
        REG(0xE000ED0CUL) = 0x05FA0004UL | (REG(0xE000ED0CUL) & 0x700u); \
        for (;;) { \
        } \
    } while (0)
#endif
TH_CODE static void up_show(void);
#define UP_SHOW() up_show()
#ifdef OZ_MENU // the receive ring (rx_ring.h) in its larger place
static uint8_t      rxq_large;
TH_FAR_CODE static int rxq_move(int large);
#define UP_ROOM() (ble_psram_ok && (fast_mode & FM_IRQ) ? 0x8000u : 512u)
#define UP_WIDE(on) ((on) ? (UP_ROOM() > 512u && rxq_move(1)) : (rxq_large && rxq_move(0)))
#endif
#ifdef TH_FAR_CODE
#define UP_FAR TH_FAR_CODE
#endif
#include "oza_upload.h"

// ---------------------------------------------------------------- toasts and the screen's own timer

static uint32_t toast_until;
#ifdef OZ_MENU
static uint8_t mn_want, mn_save; // the page menu's look: bit 0 the layout (0 list, 1 knob), bits 1 to 3 the signs (menu.h, MN_I_LINE), bits 4 and 5 th_look; it has to be stored (command 0x74, mn_keep)
#endif
static uint8_t  toast_on, toast_flags = 0x02; // auto toasts: bit 0 layer change, bit 1 low battery (command 0x74)

#ifdef OZ_MENU
static int mn_shown(void); // menu.h
#endif
TH_CODE static void toast_show(const char *text, uint32_t secs) {
#ifdef OZ_MENU
    if (mn_shown()) {
        return; // no banner over the menu
    }
#endif
    if (!power_on || up.active || page == 1 || page == PAGE_UPLOAD) {
        return; // not over a picture, an upload or a dark screen
    }
    toast_until   = ms_now + (secs ? secs : 4u) * 1000u;
    toast_on      = 1;
    th_toast(text); // drawn at once (26 characters at most), so no copy is kept
}

static struct {
    uint8_t  mode, running; // 0 ready, 1 stopwatch, 2 countdown, 3 focus, 4 break
    uint32_t start_ms, acc_ms, target_s, focus_s, break_s;
} tm;

TH_CODE static uint32_t timer_elapsed_ms(void) {
    return tm.acc_ms + (tm.running ? ms_now - tm.start_ms : 0u);
}

TH_CODE static uint32_t timer_shown_secs(void) {
    uint32_t e = timer_elapsed_ms();
    if (tm.mode == 1) {
        return e / 1000u;
    }
    if (tm.mode >= 2) {
        uint32_t t = tm.target_s * 1000u;
        return e >= t ? 0u : (t - e + 999u) / 1000u;
    }
    return 0;
}

TH_CODE static void timer_start(uint8_t mode, uint32_t secs) {
    tm.mode     = mode;
    tm.running  = 1;
    tm.start_ms = ms_now;
    tm.acc_ms   = 0;
    tm.target_s = secs;
}

TH_CODE static void timer_op(const uint8_t *p, uint16_t n) { // 00 op a b
    uint32_t arg = n >= 4 ? (uint32_t)(p[2] << 8 | p[3]) : 0u;
    switch (p[1]) {
        case 0:
            tm.mode    = 0;
            tm.running = 0;
            tm.acc_ms  = 0;
            break;
        case 1:
            timer_start(1, 0);
            break;
        case 2:
            if (tm.mode) {
                if (tm.running) {
                    tm.acc_ms  = timer_elapsed_ms();
                    tm.running = 0;
                } else {
                    tm.running  = 1;
                    tm.start_ms = ms_now;
                }
            }
            break;
        case 3:
            if (arg) {
                timer_start(2, arg);
            }
            break;
        case 4:
            tm.focus_s = (n >= 4 ? p[2] : 25u) * 60u;
            tm.break_s = (n >= 4 ? p[3] : 5u) * 60u;
            if (tm.focus_s && tm.break_s) {
                timer_start(3, tm.focus_s);
            }
            break;
        default:
            break;
    }
    dirty_status = 1;
}

TH_CODE static void timer_task(void) {
    if (tm.mode >= 2 && tm.running && timer_elapsed_ms() >= tm.target_s * 1000u) {
        if (tm.mode == 2) {
            tm.mode    = 0;
            tm.running = 0;
            toast_show("TIME IS UP", 8);
        } else if (tm.mode == 3) {
            timer_start(4, tm.break_s);
            toast_show("BREAK TIME", 8);
        } else {
            timer_start(3, tm.focus_s);
            toast_show("FOCUS TIME", 8);
        }
    }
}

// Album art: command 0x76 `00 x(2) y(2) w h` + w*h RGB565 pixels (big endian): drawn straight to the display, but only while the
// now-playing page is the one showing (the page redraw wipes it, so the PC sends the picture again every few seconds).
TH_CODE static void handle_art(const uint8_t *p, uint16_t n) {
    uint32_t x = (uint32_t)p[1] << 8 | p[2], y = (uint32_t)p[3] << 8 | p[4], w = p[5], h = p[6];
    uint32_t tp = page ? page - 1u : 0u;
#ifdef OZ_MENU
    if (mn_shown()) {
        return;
    }
#endif
    if (n < 8 || !w || !h || n != 7u + 2u * w * h || x + w > TH_W || y + h > TH_H || !page || up.active || toast_on ||
        !power_on || tp < th_pages || tp - th_pages >= th_nb || th_bk[tp - th_pages] != 3) {
        return;
    }
    PIC_WINDOW((uint16_t)x, (uint16_t)y, (uint16_t)w, (uint16_t)h);
    for (uint32_t i = 0; i < 2u * w * h; i += 2) {
        PIC_PUT((uint16_t)(p[7 + i] << 8 | p[8 + i])); // big-endian from the PC
    }
    PIC_END();
}

// Album cover kept by the screen in the RAM above the stack, usable once the self-test found that RAM good: 256 RGB565
// colours, then COVER x COVER bytes, each the number of a colour (two in a 16-bit word, the first in the high byte).
// 0x79 `00 first(2) words...` fills it (16-bit words, high byte first); 0x78 00 F9 sum(4) accepts it if the sum
// is right and shows it; 0x78 00 F8 removes it; 0x78 00 FA answers the sum of the cover in place (0 = none).
#define COVER 154u
#define COVER_X 160u // the page's free box: screentheme.COVER_X, COVER_Y
#define COVER_Y 9u
#ifdef BLE // the radio owns the RAM from 0x11006000: the cover lives in the PSRAM (ble_radio.h), the PC's pages in .bss
#define COVER_RAM 0x22000000UL
static uint8_t ble_psram_ok;
#define COVER_OK() ble_psram_ok
#else
#define COVER_RAM 0x11005D50UL // after the clock code (screen.ld HIRAM)
#define COVER_OK() hi_ram_ok()
#endif
#define COVER_WORDS (256u + COVER * COVER / 2u)
#define PC_PAGE_MAX 448u // must fit up_buf. Python: screentheme.PC_PAGE_MAX
#ifdef BLE
static uint32_t pc_page_mem[2u * PC_PAGE_MAX / 4u];
#define PC_PAGE_RAM ((uint32_t)pc_page_mem)
_Static_assert(!(COVER_WORDS & 1u) && !((COVER * COVER) & 3u), "the cover is summed and drawn in words");
#else
#define PC_PAGE_RAM (COVER_RAM + 2u * COVER_WORDS) // two pages from the PC: notifications, now playing (pc_page_command)
_Static_assert(PC_PAGE_RAM + 2u * PC_PAGE_MAX <= 0x1100C000UL && !(COVER_WORDS & 1u), "cover and pages must fit the tested RAM");
#endif
static uint32_t hi_ram_ok(void);
static uint32_t cover_id;    // sum of the cover in place, 0 = none
static uint8_t  cover_dirty; // draw it at the next turn of the main loop

TH_CODE static int builtin_shown(uint8_t k) { // built-in page k is the one showing (3 = now playing, with the cover)
    uint32_t tp = page ? page - 1u : 0u;
    return page >= 2u && page != PAGE_UPLOAD && tp >= th_pages && tp - th_pages < th_nb && th_bk[tp - th_pages] == k;
}

TH_CODE static void cover_paint(void) {
    cover_dirty = 0;
    if (!cover_id || !builtin_shown(3)) {
        return;
    }
#ifndef OZ_MENU
    lcd_window(COVER_X, COVER_Y, COVER, COVER);
#endif
#ifdef BLE
    uint16_t colour[256]; // a PSRAM read is slow: the colours once, then one word of numbers for four pixels
    for (uint32_t i = 0; i < 256u; i++) {
        colour[i] = ((volatile uint16_t *)COVER_RAM)[i];
    }
    uint32_t four = 0;
#endif
#ifdef OZ_MENU
    uint32_t round = lk_on, left = round ? 9u : COVER_X; // in a look it stands on the left, with round corners (looks.COVER_X)
    PIC_WINDOW(left, COVER_Y, COVER, COVER);
#else
    px_begin();
#endif
    for (uint32_t i = 0; i < COVER * COVER; i++) {
#ifdef BLE
        if (!(i & 3u)) {
            four = REG(COVER_RAM + 512u + i);
        }
        uint16_t c = colour[(four >> (8u * ((i & 3u) ^ 1u))) & 0xFFu];
#ifdef OZ_MENU
        if (round) {
            c = lk_corner(c, (int32_t)(i % COVER), (int32_t)(i / COVER), left, COVER_Y, COVER);
        }
#endif
        PIC_PUT(c);
#else
        uint32_t two = ((volatile uint16_t *)COVER_RAM)[256u + i / 2u];
        PIC_PUT(((volatile uint16_t *)COVER_RAM)[i & 1u ? two & 0xFFu : two >> 8]);
#endif
        if ((i & 63u) == 0) {
            uart_rx_poll(); // keep the keyboard's bytes flowing
        }
    }
    PIC_END();
}

TH_CODE static void cover_write(const uint8_t *p, uint16_t n, uint32_t ram_ok) {
    uint32_t first = n >= 3 ? (uint32_t)p[1] << 8 | p[2] : 0, count = n >= 3 ? (n - 3u) / 2u : 0;
    if (!ram_ok || !count || first + count > COVER_WORDS) {
        return;
    }
    cover_id = 0; // not complete until the sum is checked
    for (uint32_t i = 0; i < count; i++) {
        ((volatile uint16_t *)COVER_RAM)[first + i] = (uint16_t)(p[3 + 2 * i] << 8 | p[4 + 2 * i]);
    }
}

TH_CODE static uint32_t cover_sum(void) { // never 0; Python: oza.cover_sum
    uint32_t sum = 0;
    for (uint32_t i = 0; i < COVER_WORDS / 2u; i++) {
        sum = (sum << 1 | sum >> 31) + REG(COVER_RAM + 4u * i);
    }
    return sum ? sum : 1u;
}

// 0x7A (now playing) and 0x7B (notifications): `00 image...` makes a small one-page theme (OZT1, checked like an uploaded
// one) that page; `00` alone asks. Answer: the sum of the page in place, 0 = the built-in one; status 1: this screen
// cannot (RAM not tested), 4: not a valid page. From the main loop only, so a page never changes while it is drawn.
static uint32_t pc_page_id[2];
TH_CODE static void nt_drop(void);
TH_CODE static void pc_pages_drop(void) {
    pc_page_id[0] = pc_page_id[1] = 0;
    th_pc_img[0] = th_pc_img[1] = 0;
    nt_drop();
}

#define NT_LOW 0x1100C000UL
#ifdef OZ_MENU
#define NT_RAM (ble_psram_ok ? 0x221F0000UL : NT_LOW) // in the PSRAM, behind PA_ST: the live 3D has that RAM (low_scene)
#else
#define NT_RAM NT_LOW
#endif
_Static_assert(NT_LOW + 18u * PC_PAGE_MAX <= 0x1100E000UL, "the notifications must fit the RAM");
#include "notif_read.h" // reading the notifications one by one (command 0x7C, Fn+Enter)

UP_FAR static void pc_page_command(const uint8_t *p, uint32_t n) {
    uint8_t  cmd = up_cmd, status = 0;
    if (cmd == 0x7C) {
        nt_command(p, n);
        return;
    }
    uint32_t k   = cmd == 0x7A;
    up_cmd       = 0;
    if (!hi_ram_ok()) {
        status = 1;
    } else if (n > 1u) {
        uint8_t *d    = (uint8_t *)PC_PAGE_RAM + k * PC_PAGE_MAX;
        uint32_t sum  = 0;
        th_pc_img[k]  = 0;
        pc_page_id[k] = 0;
        n--;
        for (uint32_t i = 0; i < n && n <= PC_PAGE_MAX; i++) {
            d[i] = p[i + 1u];
            sum  = (sum << 1 | sum >> 31) + d[i];
        }
        if (n <= PC_PAGE_MAX && n >= THEME_HEADER && th_valid(d, n)) {
            th_pc_img[k]  = d;
            pc_page_id[k] = sum ? sum : 1u;
        } else {
            status = 4;
        }
        if (builtin_shown((uint8_t)(k + 2u)) && (k || !(nt_at || nt_was))) {
            page_change = 1;
        }
        nt_pick();
    }
    send_reply(cmd, status, pc_page_id[k]);
}

TH_CODE static void pc_gone(void) { // the PC stopped sending: "--" instead of stale numbers, and no track
    ths.valid &= ~FAST_SLOTS;
    ths.str[0][0] = ths.str[4][0] = ths.str[5][0] = 0;
    cover_id = 0;
    pc_pages_drop();
    dirty_status = 1;
    if (builtin_shown(3) || builtin_shown(2)) {
        page_change = 1;
    }
}

// Spectrum levels from the PC (docs/screen-spectrum.md): 00 count b0..b(count-1), one byte (0-255) a band. No answer is
// sent, like 0x70 and 0x71. Only the page being shown is redrawn.
TH_CODE static void handle_spectrum(const uint8_t *p, uint16_t n) {
    if (n < 3 || p[1] == 0 || p[1] > TH_BANDS_MAX || n < 2u + p[1]) {
        return;
    }
    th_bands_feed(p + 2, p[1], ms_now);
    if (page >= 2 && page != PAGE_UPLOAD && th_page_is_spectrum((uint8_t)(page - 1u))) {
        dirty_status = 1;
    }
}

TH_CODE static void handle_ext(uint8_t cmd, const uint8_t *p, uint16_t n) {
    if (cmd == 0x75) { // spectrum levels: 00 count b0..b(count-1)
        handle_spectrum(p, n);
    }
    if (cmd == 0x72 && n >= 3) { // toast from the PC: 00 seconds text
        char     t[TH_TEXT_MAX + 1];
        uint32_t len = n - 2u < TH_TEXT_MAX ? n - 2u : TH_TEXT_MAX;
        for (uint32_t i = 0; i < len; i++) {
            t[i] = (char)p[2 + i];
        }
        t[len] = 0;
        toast_show(t, p[1]);
    }
    if (cmd == 0x73 && n >= 2) { // the screen's timer: 00 op a b
        timer_op(p, n);
    }
    if (cmd == 0x74 && n >= 2) { // built-in pages and auto toasts: 00 page mask [toast flags [spectrum colours low, middle, top]]
        uint16_t mask = p[1] & 0x7Fu; // bits 7 to 9 (calendar, layers, links): byte 3 when nothing else follows, else byte 9 after the spectrum
        if (n == 4) {                 // colours; a frame without them leaves those pages off
            mask |= (uint16_t)(p[3] & 0x07u) << 7;
        } else if (n >= 10) {
            mask |= (uint16_t)(p[9] & 0x07u) << 7;
        }
#ifdef OZ_MENU
        if (n >= 10 && (p[9] & 8u)) { // the page menu's layout: bit 4 = knob, else list, bits 5 to 7 = the signs. Not given by older apps
            uint8_t want = (uint8_t)((mn_want & 0x30u) | (p[9] >> 4 & 15u));
            mn_save |= want != mn_want;
            mn_want = want;
        }
        int changed = th_bmask != mask;
        if (n >= 11 && (p[10] & 0x80u) && (p[10] & 3u) < 3u && (p[10] & 3u) != th_look) { // the look of the built-in pages
            th_look = p[10] & 3u;
            theme_changed |= th_img == th_default || ml_is(0) ? 2u : 0u; // the built-in clock is another one
            mn_want = (uint8_t)((mn_want & 15u) | th_look << 4);
            mn_save = changed = 1;
        }
#else
        int changed = th_bmask != mask;
#endif
        th_bmask    = mask;
        if (n >= 3) {
            toast_flags = p[2];
        }
        for (uint32_t i = 0; n >= 9 && i < 3u; i++) { // RGB565, high byte first (byte 9 is the high part of the page mask)
            uint16_t c = (uint16_t)(p[3 + 2 * i] << 8 | p[4 + 2 * i]);
            changed |= c != th_sp_col[i];
            th_sp_col[i] = c;
        }
        if (!changed) {
            return; // the PC repeats this every 30 s: nothing to draw again
        }
        th_builtin_rebuild();
        if (page != 1 && page != PAGE_UPLOAD && page > th_page_total()) {
            page = 0;
        }
        page_change |= page != 1 && page != PAGE_UPLOAD;
    }
}

TH_CODE static void handle_status(const uint8_t *p, uint16_t n) {
    uint8_t was_layer = st.layer, was_battery = st.battery, had = st.have_status;
    st.charge = p[13];
    st.battery = p[14];
    st.os = p[15];
    st.conn = p[16];
    st.layer = p[17];
    st.leds = n > 18 ? p[18] : 0;
    st.have_status = 1;
    if (n > 19) { // OpenZoom keyboard firmware: byte 19 words per minute, byte 20 flags (bit 0 Win lock)
        ths.val[35] = p[19];
        ths.valid |= 1ull << 35;
    }
    ths.flags = n > 20 ? p[20] : 0;
    if (had && (toast_flags & 1u) && st.layer != was_layer) {
        char t[8] = "LAYER ";
        t[6]      = (char)('0' + (st.layer ? (st.layer - 1u) % 10u : 0u));
        t[7]      = 0;
        toast_show(t, 2);
    }
    if (had && (toast_flags & 2u) && st.battery && st.battery <= 15 && was_battery > 15 && st.charge != 2) {
        toast_show("BATTERY LOW", 8);
    }
    dirty_status = 1;
}

TH_CODE static void handle_values(uint8_t cmd, const uint8_t *p, uint16_t n) {
    if (cmd == 0x70 && n >= 3) { // values from the PC: 00 first count, then count x i16 (0x8000 = no value)
        for (uint32_t i = 0; i < p[2] && 3u + 2u * (i + 1u) <= n && p[1] + i < TH_VALUES; i++) {
            int16_t v = (int16_t)(p[3 + 2 * i] | p[4 + 2 * i] << 8);
            if (v == (int16_t)0x8000) {
                ths.valid &= ~(1ull << (p[1] + i));
            } else {
                ths.val[p[1] + i] = v;
                ths.valid |= 1ull << (p[1] + i);
            }
        }
        val_at       = ms_now;
        dirty_status = 1;
    } else if (cmd == 0x71 && n >= 3 && p[1] < TH_STRINGS) { // a string from the PC: 00 slot length text
        uint32_t len = p[2] < TH_TEXT_MAX ? p[2] : TH_TEXT_MAX;
        for (uint32_t i = 0; i < len && 3u + i < n; i++) {
            ths.str[p[1]][i]      = (char)p[3 + i];
            ths.str[p[1]][i + 1u] = 0;
        }
        if (len == 0 || n < 4) {
            ths.str[p[1]][0] = 0;
        }
        val_at       = ms_now;
        dirty_status = 1;
    }
}

static void handle_fast(const uint8_t *p, uint16_t n);
#ifdef OZ_MENU
static int      mn_key_in(uint8_t dir);
static uint32_t mn_command(uint32_t n);
static void     mn_drop(void);
#endif
#ifdef OZ_ROMUPD // into the boot ROM for an update without cutting the power (every BLE=1 build; ROMUPD=no leaves it out)
#define TR_COLD TH_CODE
#include "to_rom.h"
#define TR_BUSY() (up.active || up_cmd || ble_up || link_speed)
#endif
#ifdef BLE
static uint8_t pv_buf[48], pv_cmd; // a key pairing frame from the keyboard, handled by ble_task (never from the radio)
static uint16_t pv_len;
#endif

// From flash: it runs from the main loop's poll only (never while the flash is erased or written), and the RAM is better used by the stack.
TH_CODE static void handle_frame(uint8_t cmd, const uint8_t *p, uint16_t n) {
#ifdef BLE
    if (cmd == 0x68 || cmd == 0x69) {
        if (!ble_origin && !pv_cmd && n <= sizeof pv_buf) {
            for (uint16_t i = 0; i < n; i++) {
                pv_buf[i] = p[i];
            }
            pv_len = n;
            pv_cmd = cmd;
        }
        return;
    }
#endif
#ifdef BLE
    if (cmd == 0x7D) { // the keyboard's answer to a settings report relayed from the radio: sent on by the main loop
        if (!ble_origin && via_wait && n == 33u && p[0] == 0x00) {
            for (uint32_t i = 0; i < 32u; i++) {
                via_buf[i] = p[1u + i];
            }
            via_wait = 0;
            via_got  = 1;
        }
        return;
    }
#endif
    if ((cmd >= 0x60 && cmd <= 0x64) || (cmd >= 0x7A && cmd <= 0x7C)) {
        if (!up_cmd && n <= CHUNK_MAX + 5u && n >= 1 && p[0] == 0x00) { // stop-and-wait: one at a time
            uint8_t *b = (uint8_t *)up_buf;
            for (uint16_t i = 0; i < n; i++) {
                b[i] = p[i];
            }
            up_len = n;
            up_cmd = cmd;
        }
        return;
    }
    if (cmd == 0xFB) {
        send_info();
        return;
    }
    if (cmd == 0x31 || cmd == 0x32 || cmd == 0x35 || cmd == 0x38 || cmd == 0x39) {
#ifdef BLE
        if (!ble_origin) // a command from the radio is not a frame of the keyboard: nothing is sent to it
#endif
            send_ack(cmd);
    }
    if (cmd == 0x78) {
        handle_fast(p, n);
        return;
    }
#ifdef OZ_ROMUPD
    if (cmd == TR_CMD) {
        if (!ble_origin) { // never from the radio (its list of commands does not have it either)
            send_reply(TR_CMD, tr_request(p, n, TR_BUSY(), ms_now), 0);
        }
        return;
    }
#endif
    if (cmd == 0x76) {
        handle_art(p, n);
    }
    if (cmd == 0x79) {
        cover_write(p, n, COVER_OK());
    }
    if (cmd >= 0x72 && cmd <= 0x75) {
        handle_ext(cmd, p, n);
    }
    if (cmd == 0x35 && n >= 18) {
        handle_status(p, n);
    } else if (cmd == 0x38 && n >= 10 && p[6] < 24 && p[7] < 60 && p[8] < 60) {
        clk.sod = p[6] * 3600 + p[7] * 60 + p[8];
        clk.ms_at_sync = ms_now;
        uint16_t year  = (uint16_t)(p[2] << 8 | p[3]);
        int      date  = year >= 2000 && p[4] >= 1 && p[4] <= 12 && p[5] >= 1 && p[5] <= 31 && p[9] < 7;
        clk.year       = date ? year : 0;
        clk.month      = p[4];
        clk.day        = p[5];
        clk.weekday    = p[9];
        dirty_time = 1;
#ifdef OZ_MENU
    } else if (cmd == 0x39 && n >= 2 && mn_shown() && mn_key_in(p[1])) { // an open menu has every key first: over the notifications page its press is not theirs
#endif
    } else if (cmd == 0x39 && n >= 2 && nt_nav(p[1])) { // reading the notifications
#ifdef OZ_MENU
    } else if (cmd == 0x39 && n >= 2 && mn_key_in(p[1])) { // the page menu
#endif
    } else if (cmd == 0x39 && n >= 2 && nav_home(p[1])) { // 5: home at once
    } else if (cmd == 0x39 && n >= 2 && (p[1] == 1 || p[1] == 2) && !up.active) {
        uint8_t pages = (uint8_t)(th_page_total() + 1u); // status, picture, and the theme's other pages
        page          = p[1] == 1 ? (uint8_t)((page + 1u) % pages) : (uint8_t)((page + pages - 1u) % pages);
        page_change   = 1;
        PERF_NAV();
    } else if (cmd == 0x70 || cmd == 0x71) {
        handle_values(cmd, p, n);
    } else if (cmd == 0x77) { // backlight brightness: 00 percent (0xFF = ask), see bright.h
        if (bl_command(p, n)) {
            send_reply(0x77, 0, bl_level); // status 0 = ok, value = percent
        }
    } else if (cmd == 0x32 && n >= 2) {
        uint8_t on = p[1] == 1;
        if (on != power_on) {
            power_on = on;
            power_change = 1;
        }
    }
}

#define MAX_PAYLOAD 506

static struct {
    uint8_t  buf[4 + MAX_PAYLOAD + 1];
    uint16_t have, want;
} rx;

static void rx_byte(uint8_t b) {
    if (rx.have == 0 && b != 0xA5) {
        return;
    }
    rx.buf[rx.have++] = b;
    if (rx.have == 4) {
        uint16_t len = (uint16_t)(rx.buf[2] << 8 | rx.buf[3]);
        if (len > MAX_PAYLOAD) {
            rx.have = 0;
            return;
        }
        rx.want = 4 + len + 1;
    }
    if (rx.have >= 4 && rx.have == rx.want) {
        uint8_t sum = 0;
        for (uint16_t i = 1; i < rx.want - 1; i++) {
            sum += rx.buf[i];
        }
        uint8_t got = rx.buf[rx.want - 1];
        if (got == (uint8_t)~sum || got == 0xFF) {
            handle_frame(rx.buf[1], &rx.buf[4], (uint16_t)(rx.want - 5));
        }
        rx.have = 0;
    }
}

// Received bytes go into a ring (rx_ring.h): from the UART interrupt (fast_mode FM_IRQ), or from the poll itself.
#define RXQ_SIZE 512u
#define RX_HW_READY() (REG(UART0_BASE + 0x14) & 0x01)
#define RX_HW_BYTE() REG(UART0_BASE)
#define RX_NOW tick_now(CYCLES())
#define RX_DROP_HALF() (rx.have = 0)
#define RX_BYTE(b) rx_byte(b)
#define RX_HOLD() up_cmd
#ifdef OZ_MENU // during an upload the ring lies in the PSRAM, which has its own controller: the interrupt fills it while the flash is busy (docs/screen-transfer-speed.md)
#define RXQ_BIG ((uint8_t *)0x221A0000UL) // between FM_OVER and PA_ST (film_hw.h)
#define RXQ_BIG_SIZE 0x8000u
#define RX_LOCK() \
    uint32_t primask; \
    __asm__ volatile("mrs %0, primask\n cpsid i" : "=r"(primask)::"memory")
#define RX_UNLOCK() __asm__ volatile("msr primask, %0" ::"r"(primask) : "memory")
#endif
#define RXQ_COLD TH_CODE
#define RXQ_FAR TH_FAR_CODE
#include "rx_ring.h"

static void uart0_isr(void) {
    PERF_RX();
    if ((REG(UART0_BASE + 0x08) & 0x0Fu) == 0x07u) { // busy detect (a line setting written while busy)
        (void)REG(UART0_BASE + 0x7C);
    }
    rxq_fill();
}

#ifdef BLE
static void ble_service(void); // ble_radio.h
static void bhk_irq_restore(void);
#ifdef OZ_PERF
#define BLE_SERVICE() \
    do { \
        PERF_T0(); \
        ble_service(); \
        perf_served(perf_t); \
    } while (0)
#else
#define BLE_SERVICE() ble_service()
#endif
#else
#define BLE_SERVICE()
#endif
static void uart_rx_poll(void) {
    tick_poll();
    if (!(fast_mode & FM_IRQ)) {
        rxq_fill();
    }
    rxq_dispatch();
    BLE_SERVICE();
}

// The interrupt vector table for the receive interrupt, in RAM (flash cannot be read while it is written), at the
// start of the RAM area (aligned, see screen.ld). Only the UART0 entry (interrupt 9, FR800x SDK numbering) is used.
#define SCB_VTOR 0xE000ED08UL
#define NVIC_ISER0 0xE000E100UL
#define NVIC_ICER0 0xE000E180UL
#define NVIC_ICPR0 0xE000E280UL
#define UART0_IRQ 9u
static void (*vtab[32])(void) __attribute__((section(".vtab")));

#ifdef BLE
#define CRASH_CODE TH_FAR_CODE
#include "crash.h"
#define CRASH_AT ((volatile uint32_t *)(0x1100E000UL - 4u * CRASH_WORDS)) // the end of the RAM: free in every build (screen_ble.ld)
static struct crash crash;
TH_CODE static void clk_normal(void);
__attribute__((section(".hi.text"), noinline)) static void fl_switch(uint32_t mode, uint32_t cap);

TH_FAR_CODE __attribute__((used)) static void crash_end(uint32_t pc) { // interrupts off, on a fresh stack
    uint32_t n = crash_note(CRASH_AT, &crash, ms_now, pc, REG(0xE000ED28UL), REG(0xE000ED38UL));
    clk_normal();
    if (fl_mode) {
        fl_switch(0, 0); // as before an update: what the boot ROM knows
    }
    for (uint32_t i = n < CRASH_SLOW ? 0u : 300u; i; i--) {
        delay_ms(100);
    }
    __asm__ volatile("dsb" ::: "memory");
    REG(0xE000ED0CUL) = 0x05FA0004UL | (REG(0xE000ED0CUL) & 0x700u);
    for (;;) {
    }
}

// Every fault, and what "cannot be" (low_ram.h). In RAM: the flash may be busy. Then it waits until that has ended (2 s at 48 MHz) and leaves no note.
__attribute__((naked)) static void fault_stop(void) {
    __asm__ volatile("mrs r3, primask\n cpsid i\n"
                     "mov r0, lr\n"
                     "cmn lr, #32\n" // an exception (else it was called, and lr says from where)
                     "bcc 1f\n"
                     "mov r1, sp\n"
                     "sub r1, r1, #0x11000000\n"
                     "cmp r1, #0xDF00\n" // is the stack in the RAM?
                     "bhi 1f\n"
                     "ldr r0, [sp, #24]\n"
                     "1: ldr r1, =__ble_stack_top\n mov sp, r1\n"
                     "ldr r1, =bhk_flash\n ldrb r1, [r1]\n"
                     "orrs r1, r3\n"
                     "bne 2f\n"
                     "ldr r1, =crash_end\n bx r1\n"
                     "2: mov r1, #0x2000000\n"
                     "3: subs r1, #1\n bne 3b\n"
                     "ldr r1, =0xE000ED0C\n ldr r0, =0x05FA0004\n dsb\n str r0, [r1]\n"
                     "4: b 4b\n"
                     ".ltorg\n");
}
#else
static void fault_stop(void) {
    for (;;) {
    }
}
#endif

TH_CODE static void irq_rx(int on) {
    __asm__ volatile("cpsid i" ::: "memory");
    if (on) {
        for (uint32_t i = 0; i < 32u; i++) {
            vtab[i] = fault_stop;
        }
        vtab[16u + UART0_IRQ] = uart0_isr;
#ifdef BLE
        vtab[16u] = (void (*)(void))0x0001A6C1UL; // interrupt 0: the radio, the ROM's own handler
#endif
        REG(SCB_VTOR)         = (uint32_t)vtab;
        REG(NVIC_ICER0)       = 0xFFFFFFFFu; // nothing else the boot ROM may have enabled
        REG(NVIC_ICER0 + 4u)  = 0xFFFFFFFFu;
        REG(NVIC_ICPR0)       = 1u << UART0_IRQ;
        REG(UART0_BASE + 0x08) = 0x81u; // FIFO on, interrupt at half full; the timeout interrupt fetches the rest
        REG(UART0_BASE + 0x04) |= 0x01u; // received data interrupt
        REG(NVIC_ISER0) = 1u << UART0_IRQ;
#ifdef BLE
        bhk_irq_restore(); // the lines above cleared every other interrupt, the radio's too
#endif
        __asm__ volatile("cpsie i" ::: "memory");
    } else {
        REG(UART0_BASE + 0x04) &= ~0x01u;
        REG(NVIC_ICER0)        = 1u << UART0_IRQ;
        REG(UART0_BASE + 0x08) = 0x01u;
        rxq_fill();
    }
}

#ifdef BLE
#define OZW_HOT __attribute__((section(".ble_hot"), noinline, optimize("O2")))
#include "ble_radio.h" // the Bluetooth radio (docs/screen-bluetooth.md 8.13): only in the BLE=1 test image

// An upload command from the radio: put in the keyboard's buffer (one at a time), run by the main loop.
static int ble_upload_queue(uint8_t cmd, const uint8_t *p, uint32_t n) {
    if (up_cmd || n < 1u || n > CHUNK_MAX + 5u || p[0] != 0) {
        return OZL_S_ARGS;
    }
    uint8_t *b = (uint8_t *)up_buf;
    for (uint32_t i = 0; i < n; i++) {
        b[i] = p[i];
    }
    up_len = (uint16_t)n;
    ble_up = 1;
    up_cmd = cmd;
    return OZL_S_LATER;
}
// The main loop's part: run it and send the result (status, value) back over the radio.
static void ble_up_run(void) {
    uint8_t cmd = up_cmd;
    ble_up      = 0;
    ble_rst     = UP_BAD_REQUEST;
    ble_rval    = 0;
    ble_origin = 1;
    if (cmd >= 0x7A) { // the PC pages and notification reading
        pc_page_command((const uint8_t *)up_buf, up_len);
    } else if (cmd == 0x78) { // the album cover's remove / accept / which-one
        up_cmd = 0;
        handle_fast((const uint8_t *)up_buf, up_len);
    } else {
        upload_command();
    }
    ble_origin = 0;
    uint8_t out[5] = {ble_rst, (uint8_t)ble_rval, (uint8_t)(ble_rval >> 8), (uint8_t)(ble_rval >> 16), (uint8_t)(ble_rval >> 24)};
    if (ble_oza.z.open) {
        ozl_result(&ble_oza, cmd, OZL_S_OK, out, 5);
    }
}
#endif

// ---------------------------------------------------------------- DMA for solid fills
//
// DesignWare AHB DMA controller at 0x20020000 (FR800x SDK register layout): channel 0, memory to the SPI block's data
// register, hardware handshake request 1 (the SDK's display examples use it for this SPI block), source fixed (one
// word holding the colour twice), 32-bit reads, 16-bit writes, at most 4095 words a block. Only in quad mode
// (16-bit frames). If a block does not finish in 100 ms, DMA is switched off for this start and the page redrawn.
#define DMA_BASE 0x20020000UL
#define DMA_CH0 DMA_BASE
#define DMA_CLEAR_TFR (DMA_BASE + 0x338)
#define DMA_CLEAR_BLOCK (DMA_BASE + 0x340)
#define DMA_CLEAR_ERR (DMA_BASE + 0x358)
#define DMA_CFG (DMA_BASE + 0x398)
#define DMA_CHEN (DMA_BASE + 0x3A0)
static uint32_t dma_word;
static uint16_t dma_fails;

TH_CODE static void dma_setup(void) {
    REG(SYS_BASE + 0x04) |= 0x80000u; // DMA clock (SDK: clk_gate.dma_clk_en)
    // As the stock firmware's display DMA set-up writes it (bits 20-23 = 1; not documented in the SDK headers).
    REG(SYS_BASE + 0x14) = (REG(SYS_BASE + 0x14) & ~0x00F00000u) | 0x00100000u;
    REG(DMA_CFG)         = 1;
}

TH_CODE static uint32_t dma_fill(uint16_t colour, uint32_t n) {
    dma_word           = (uint32_t)colour | (uint32_t)colour << 16;
    REG(SSI_DMATDLR)   = 15;
    REG(SSI_DMACR)     = 0x02; // transmit DMA
    while (n >= 2u) {
        uint32_t words = n / 2u > 4095u ? 4095u : n / 2u;
        REG(DMA_CH0 + 0x00) = (uint32_t)&dma_word;
        REG(DMA_CH0 + 0x08) = SSI_DR;
        REG(DMA_CH0 + 0x10) = 0;
        // to 16 bit, from 32 bit, destination fixed, source fixed, bursts 4 (to) and 16 (from), memory to peripheral
        REG(DMA_CH0 + 0x18) = 1u << 1 | 2u << 4 | 2u << 7 | 2u << 9 | 1u << 11 | 3u << 14 | 1u << 20;
        REG(DMA_CH0 + 0x1C) = words;
        // priority 0, not suspended, hardware handshake both sides; the other fields keep their reset values
        REG(DMA_CH0 + 0x40) &= ~(7u << 5 | 1u << 8 | 3u << 10);
        REG(DMA_CH0 + 0x44) = (REG(DMA_CH0 + 0x44) & ~(1u << 1 | 0xFu << 11)) | 1u << 1 | 1u << 11; // FIFO mode 1, request 1
        REG(DMA_CLEAR_TFR)   = 1;
        REG(DMA_CLEAR_BLOCK) = 1;
        REG(DMA_CLEAR_ERR)   = 1;
        REG(DMA_CHEN)        = 0x101; // enable channel 0 (bit 8 = write enable)
        tick_poll(); // the clock may be behind (the start's checks, a large theme): that is not this transfer's time
        uint32_t t0 = ms_now;
        PERF_T0();
        while (REG(DMA_CHEN) & 1u) {
            uart_rx_poll(); // keeps the clock and the receive ring going; frames wait (pixel stream)
            if (ms_now - t0 > 100u) {
                REG(DMA_CHEN) = 0x100; // stop the channel
                REG(SSI_DMACR) = 0;
                fast_mode &= (uint8_t)~FM_DMA;
                dma_fails++;
                page_change = 1; // part of this fill is missing: draw the page again without DMA
                return 0;
            }
        }
        PERF_WAITED();
        n -= 2u * words;
    }
    REG(SSI_DMACR) = 0;
    return n;
}

// Command 0x78 (docs/screen-speed.md): 00 mode sets quad (1), DMA (2) and the receive interrupt (4) for this start;
// 00 FF answers mode | DMA give-ups << 8 | bytes lost by the receive ring << 16; 00 FE answers the last and the
// slowest full page draw in 0.1 ms (low and high 16 bits). Not kept: every start begins with FAST_DEFAULT.
static uint16_t draw_last, draw_worst; // full page draws, 0.1 ms
static uint16_t step_last, step_worst; // steps of a moving theme, 0.1 ms (command 0x78 00 F5)

// ---------------------------------------------------------------- self-test: more RAM, 96 MHz (docs/screen-ram-clock.md)
//
// Runs by itself CLK_AUTO_MS after the start, when the page is already up (clk_task), or on request (0x78 00 FC).
// 1. Pattern test of the RAM above the stack, 0x11005C00 to 0x1100C000. 2. If it passed, the clock test is copied there
// (so it also runs from there, not from flash) and compares 96 MHz with 48: the time to send 12 bytes on the UART, whose
// own clock does not change, and a checksum of the firmware area read from flash with an empty cache.
// 3. Both right: the CPU stays at 96 MHz; else back to 48 MHz at once and no further try. Flash is erased and written
// at 48 MHz only; with the display off the CPU runs at 16 MHz; afterwards clk_task returns to 96 MHz.
// 0x78 00 FB keeps 48 MHz until the next start.
#define HI_RAM 0x11005C00UL
#ifdef BLE
#define HI_RAM_END 0x11006000UL // only the clock code's own RAM: the radio's stack and memory start here
#else
#define HI_RAM_END 0x1100C000UL
#endif
#define HI_CODE __attribute__((section(".hi.text"), noinline))
#define RT_CODE TH_CODE
#define RT_WRITE(i, v) (REG(HI_RAM + 4u * (i)) = (v))
#define RT_READ(i) REG(HI_RAM + 4u * (i))
#define ram_kept ram_kept_hi // not used for this area
__attribute__((unused)) TH_CODE static uint32_t ram_kept(uint32_t words);
#include "selftest.h"
#undef ram_kept
// The same for the RAM nothing uses yet, on request only (0x78 00 F7, then F6 any time later: is the pattern still
// there?): words 0 to 2047 are 0x11001000 to 0x11002FFF, 2048 to 4095 are 0x1100C000 to 0x1100DFFF, tested as one area.
#undef RT_WRITE
#undef RT_READ
#define REST_WORDS 4096u
#define REST_AT(i) REG(((i) < 2048u ? 0x11001000UL : 0x1100C000UL - 0x2000UL) + 4u * (i))
#define RT_WRITE(i, v) (REST_AT(i) = (v))
#define RT_READ(i) REST_AT(i)
#define ram_test ram_test_rest
#include "selftest.h"
#undef ram_test

extern uint32_t __hi_load[], __hi_start[], __hi_end[];

// Bits: 0 RAM tested, 1 RAM good, 2 clock tested, 3 speed right, 4 flash checksum right; 8-15 measured MHz;
// 16-23 MHz in use; 24-31 first bad KB of the RAM area.
static uint32_t test_result;
static uint32_t hi_ram_ok(void) {
    return test_result & 2u;
}
static uint32_t test_report(void) {
    return test_result | clk_mhz << 16;
}

HI_CODE static void clk_set(uint32_t select, uint32_t mhz) {
    uint32_t primask;
    __asm__ volatile("mrs %0, primask\n cpsid i" : "=r"(primask)::"memory");
    tick_poll();
    ROM_SET_PCLK(select);
    __asm__ volatile("dsb\n isb" ::: "memory");
    tick_clock(mhz);
    __asm__ volatile("msr primask, %0" ::"r"(primask) : "memory");
}

HI_CODE static uint32_t clk_uart_cycles(void) { // CPU cycles for 12 bytes (about 1 ms at 115200: the receive FIFO holds it)
    uint32_t primask;
    __asm__ volatile("mrs %0, primask\n cpsid i" : "=r"(primask)::"memory");
    uart_putc('T'); // like the start-up letters: the keyboard skips what is not a frame
    while (!(REG(UART0_BASE + 0x14) & 0x40)) {
    }
    uint32_t t0 = REG(0xE0001004UL);
    for (uint32_t i = 0; i < 12u; i++) {
        uart_putc('T');
    }
    while (!(REG(UART0_BASE + 0x14) & 0x40)) {
    }
    t0 = REG(0xE0001004UL) - t0;
    __asm__ volatile("msr primask, %0" ::"r"(primask) : "memory");
    return t0;
}

HI_CODE static uint32_t clk_flash_sum(void) {
    FL_BEGIN();
    FL_DONE(); // cache off and on: emptied, so the flash is really read
    uint32_t sum = 0;
    for (uint32_t a = 0; a < 0x26000u; a += 4u) {
        sum = (sum << 1 | sum >> 31) + REG(XIP + a);
        if (!(a & 0x3FFu)) {
            LCD_RESET_STEP();
        }
    }
    return sum;
}

HI_CODE static void clk_test(void) {
    uint32_t cycles = clk_uart_cycles(), sum = clk_flash_sum();
    clk_set(CLOCK_SELECT_96MHZ, 96);
    uint32_t mhz = (clk_uart_cycles() * 48u + cycles / 2u) / cycles;
    uint32_t ok  = (mhz >= 93u && mhz <= 99u ? 8u : 0u) | (clk_flash_sum() == sum ? 16u : 0u);
    if (ok != 24u) {
        clk_set(CLOCK_SELECT_48MHZ, 48);
        FL_BEGIN();
        FL_DONE(); // nothing read at 96 MHz stays in the cache
    }
    test_result |= 4u | ok | (mhz > 255u ? 255u : mhz) << 8;
}

#ifdef BLE
// Flash reads, measured on the module (2026-12-18): 2.9 MB/s in the set-up the boot ROM leaves (two lines, 48 MHz / 4), with a cache
// of about 4 KB: a theme of many pictures got 4 steps a second, nearly all of it waiting for the flash. The maker's firmware runs the
// flash controller from 96 MHz / 2, so the part can do it. Controller registers: docs/screen-ram-clock.md section 5.
// Runs from RAM, cache off (the caller), nothing may read the flash meanwhile.
static uint32_t fl_rom[4]; // what the ROM left: configuration, read command, capture, reference clock bits
HI_CODE static void fl_regs(uint32_t mode, uint32_t cap) {
    uint32_t q = REG(ROM_QSPI_CTRL), cfg = fl_rom[0], read = fl_rom[1], capture = fl_rom[2], ref = fl_rom[3];
    if (mode) {
        cfg &= ~(0xFu << 19);                                                                             // reference clock / 2
        read    = mode & 1u ? 0xEBu | 2u << 12 | 2u << 16 | 1u << 20 | 4u << 24 : 0xBBu | 1u << 12 | 1u << 16 | 1u << 20; // four lines / two
        capture = (capture & ~0x1Eu) | cap << 1;
        ref     = mode < 3u ? 1u << 8 : 0u; // 96 or 48 MHz
    }
    while (!(REG(q) >> 31)) { // busy
    }
    REG(q) &= ~1u;
    REG(SYS_BASE + 0x08) = (REG(SYS_BASE + 0x08) & ~0x300u) | ref;
    REG(q + 0x04) = read;
    REG(q + 0x10) = capture;
    REG(q)        = cfg & ~1u;
    REG(q)        = cfg | 1u;
    __asm__ volatile("dsb\n isb" ::: "memory");
}

HI_CODE static void fl_switch(uint32_t mode, uint32_t cap) {
    FL_BEGIN();
    fl_regs(mode, cap);
    fl_mode = (uint8_t)mode;
    fl_cap  = (uint8_t)cap;
    FL_DONE();
}

// The firmware area is read with every capture delay and must give the sum the slow reads gave. At least two delays next to each other
// have to work; the middle one is taken and has to pass four times more, one of them with the CPU at 48 MHz (uploads), one at 16 (display off). Else the next slower mode; else the ROM's set-up stays.
static uint32_t fl_report; // mode | delay << 4 | delays that worked << 8
HI_CODE static void fl_test(void) {
    uint32_t q = REG(ROM_QSPI_CTRL), sum = clk_flash_sum();
    fl_rom[0] = REG(q);
    fl_rom[1] = REG(q + 0x04);
    fl_rom[2] = REG(q + 0x10);
    fl_rom[3] = REG(SYS_BASE + 0x08) & 0x300u;
    for (uint32_t mode = 1; mode <= 4u; mode++) { // 96 MHz / 2 four lines, two lines, 48 MHz / 2 four lines, two lines
        uint32_t good = 0, run = 0, best = 0, at = 0;
        for (uint32_t cap = 0; cap < 16u; cap++) {
            fl_switch(mode, cap);
            if (clk_flash_sum() == sum) {
                good |= 1u << cap;
                if (++run > best) {
                    best = run;
                    at   = cap - run / 2u;
                }
            } else {
                run = 0;
            }
        }
        if (best >= 2u) {
            fl_switch(mode, at);
            uint32_t ok = (clk_flash_sum() == sum) + (clk_flash_sum() == sum);
            if (clk_mhz == 96u) {
                clk_set(CLOCK_SELECT_48MHZ, 48);
                ok += clk_flash_sum() == sum;
                clk_set(CLOCK_SELECT_16MHZ, 16);
                ok += clk_flash_sum() == sum;
                clk_set(CLOCK_SELECT_96MHZ, 96);
            } else {
                ok += 2u;
            }
            if (ok == 4u) {
                fl_report = mode | at << 4 | good << 8;
                return;
            }
        }
    }
    fl_switch(0, 0); // none: as the ROM left it
}
#endif

TH_CODE static void clk_normal(void) { // back to 48 MHz (clk_set is in place whenever the clock is not 48)
    if (clk_mhz != 48u) {
        clk_set(CLOCK_SELECT_48MHZ, 48);
        bl_apply(); // its PWM follows the clock (a light that is off stays off)
    }
}

#ifdef BLE
#define CLK_AUTO_MS 100u // the self-test is done by then, and so is the radio's start (ble_start waits for every answer)
#else
#define CLK_AUTO_MS 1500u // the self-test runs then, with the page up
#endif
static uint8_t  clk_auto = 1; // go to 96 MHz when it is allowed
static uint32_t clk_at;       // not before this time (ms_now)

TH_CODE static void self_test(void) {
    clk_normal();
#ifdef BLE
    if (fl_mode) { // fl_regs is in the RAM that is tested now
        fl_switch(0, 0);
    }
#endif
    cover_id = 0; // the test writes over it and the pages
    pc_pages_drop();
#ifdef OZ_MENU
    mn_drop();
#endif
#ifdef BLE
    low_drop();
#endif
    rest_ok        = ram_test_rest(REST_WORDS) == REST_WORDS;
    uint32_t words = (HI_RAM_END - HI_RAM) / 4u, bad = ram_test(words);
    test_result = bad == words ? 3u : 1u | (bad / 256u) << 24;
    if (bad != words) {
        return;
    }
    for (uint32_t *s = __hi_load, *d = __hi_start; d < __hi_end;) {
        *d++ = *s++;
    }
    __asm__ volatile("dsb\n isb" ::: "memory");
    clk_test();
#ifdef BLE
    if (!crash.n) { // the fast reads may be what crashed: they pass the test on some modules and go wrong later
        fl_test();
    }
#endif
    bl_apply(); // the backlight PWM follows the clock
}

#ifdef OZ_ROMUPD
// The same reset request the boot ROM uses itself. Before it: the clock and the flash set-up the ROM knows, and the line's last bit sent.
TH_CODE static void to_rom(void) {
    clk_normal();
    if (fl_mode) {
        fl_switch(0, 0);
    }
    while (!(REG(UART0_BASE + 0x14) & 0x40)) {
    }
    __asm__ volatile("cpsid i\n dsb" ::: "memory");
    REG(0xE000ED0CUL) = 0x05FA0004UL | (REG(0xE000ED0CUL) & 0x700u);
    __asm__ volatile("dsb" ::: "memory");
    for (;;) {
    }
}
#endif

// Main loop, display on, no upload: to 96 MHz, with the self-test the first time after the start.
TH_CODE static void clk_task(void) {
    if (clk_mhz != 48u) {
        clk_at = ms_now; // stays near: after 25 days an old time would look like one to come, and the clock would stay at 48 MHz
        return;
    }
    if (!clk_auto || up.active || !power_on || (int32_t)(ms_now - clk_at) < 0) {
        return;
    }
    if (!(test_result & 4u)) {
        self_test();
        clk_auto = clk_mhz == 96u; // failed: stay at 48 MHz
    } else {
        clk_set(CLOCK_SELECT_96MHZ, 96);
        bl_apply();
    }
}

// Command 0x78 00 F4 what n: microseconds for one part of the drawing, on its own.
// 0: n KB of the theme read from flash with an empty cache; 1: the same again straight after (fits the cache: fast);
// 5: the fast flash reads in use (fl_report); 6: the same, after switching them off (n = 0) or on again (1), to compare.
// 2: a screen of one colour sent pixel by pixel; 3: the page's backdrop; 4: backdrop and everything that moves.
TH_CODE __attribute__((optimize("O2"))) static uint32_t speed_test(uint32_t what, uint32_t n) {
    uint32_t t0 = REG(0xE0001004UL);
#ifdef BLE
    if (what == 5u || what == 6u) {
        if (what == 6u && (fl_report & 15u)) {
            fl_switch(n ? fl_report & 15u : 0u, n ? fl_report >> 4 & 15u : 0u);
        }
        return fl_report | (uint32_t)fl_mode << 24;
    }
#endif
    if (what < 2u) {
        FL_BEGIN();
        FL_DONE(); // the cache is empty now
        for (uint32_t pass = 0; pass <= what; pass++) {
            t0 = REG(0xE0001004UL);
            for (uint32_t a = XIP + THEME_ADDR, end = a + n * 1024u; a < end; a += 16u) {
                (void)REG(a);
                (void)REG(a + 4u);
                (void)REG(a + 8u);
                (void)REG(a + 12u);
            }
        }
    } else if (what == 2u) {
        uint16_t row[64];
        for (uint32_t i = 0; i < 64u; i++) {
            ((volatile uint16_t *)row)[i] = 0; // (no memset here)
        }
        TH_WINDOW(0, 0, W, H);
        for (uint32_t i = 0; i < W * H / 64u; i++) {
            px_puts(row, 64);
        }
        TH_END();
    } else if (page && page - 1u >= th_pages) {
        return 0; // a built-in page
    } else if (what == 3u) {
        th_back_rect(0, 0, W, H);
    } else {
        TH_VIA(th_layer_paint)(page ? (uint8_t)(page - 1u) : 0, th_motion_at, 0, 0, W, H);
    }
    return (REG(0xE0001004UL) - t0) / clk_mhz;
}

#if defined(OZ_PERF) || defined(OZ_MENU)
TH_CODE static uint32_t perf_marks(int heap) { // the patterns of ble_bringup, counted as command 0xE2 of the radio does
    if (heap) {
        return ble_words_touched((const uint32_t *)ble_heap_start, __ble_mem_end, 0xA5A5A5A5UL, 0) | ble_heap_size << 16;
    }
    const uint32_t *low = (const uint32_t *)__ble_stack_low;
    return (ble_words_touched(low, low + 0x1C00u / 4u, 0xA5A5A5A5UL, 1) + 0x400u) | 0x2000u << 16;
}
#endif
#ifdef OZ_PERF
TH_CODE static uint32_t perf_link(void) {
    return (ble_cn_state == 1u) | (uint32_t)(ble_oza.z.open != 0) << 1;
}
#include "probe.h"
#endif

#ifdef OZ_L3D
#include "../live3d/l3d.h" // the tournament build only
#endif

TH_CODE static void handle_fast(const uint8_t *p, uint16_t n) {
    if (n < 2) {
        return;
    }
#ifdef OZ_L3D
    if (p[1] == 0xF1 && n >= 3) {
        uint32_t v = 0, status = l3_command(p[2], &v);
        send_reply(0x78, (uint8_t)status, v);
        return;
    }
#endif
#ifdef OZ_PERF
    if (p[1] == 0xF3 && n >= 3) {
        send_reply(0x78, 0, perf_command(p[2]));
        return;
    }
    if (p[1] == 0xF1 && n >= 4) { // the speed of the memories (probe.h)
        uint32_t v = 0, bad = up.active || !power_on ? 1u : pr_command(p[2], p[3], &v);
        send_reply(0x78, (uint8_t)bad, v);
        page_change |= p[2] >= 0x20u;
        return;
    }
#endif
#ifdef OZ_MENU
    if (p[1] == 0xF2 && n >= 3 && (p[2] == 0xE0 || p[2] == 0xE1)) { // the most stack, the most radio heap used since the start | size << 16
        send_reply(0x78, 0, perf_marks(p[2] & 1u));
        return;
    }
    if (p[1] == 0xF2 && n >= 3 && p[2] == 0xE2) { // who has the fast RAM | how often it was filled << 16 (low_ram.h)
        send_reply(0x78, 0, low_has | (uint32_t)low_swaps << 16);
        return;
    }
    if (p[1] == 0xF2 && n >= 3 && p[2] >= 0xE4 && p[2] <= 0xE7) { // the crash before this start (crash.h): how many in a row, where, why, address
        send_reply(0x78, 0, (&crash.n)[p[2] & 3u]);
        return;
    }
    if (p[1] == 0xF2 && n >= 3) {
        send_reply(0x78, 0, mn_command(p[2]));
        return;
    }
#endif
    if (p[1] >= 0xFB && p[1] <= 0xFD) { // FB: back to 48 MHz, FC: run the self-test, FD: its last result
        if (p[1] != 0xFD && up.active) {
            send_reply(0x78, 1, test_report()); // not during an upload
            return;
        }
#ifdef BLE
        if (p[1] == 0xFC) {
            send_reply(0x78, 1, test_report()); // refused: the test ran before the radio started, and runs only then
            return;
        }
#endif
        if (p[1] == 0xFC) {
            self_test();
            clk_auto = clk_mhz == 96u;
        } else if (p[1] == 0xFB) {
            clk_auto = 0;
            clk_normal();
        }
        if (p[1] != 0xFD) {
            draw_worst  = 0;
            page_change = 1; // draw again (and time it) at the clock in use
        }
        send_reply(0x78, 0, test_report());
        return;
    }
#ifdef OZ_PERF
    if (p[1] == 0xF6 || p[1] == 0xF7) { // the measuring build runs code from there
        send_reply(0x78, 1, 0);
        return;
    }
#endif
    if (p[1] == 0xF6 || p[1] == 0xF7) { // the unused RAM: first bad word, or REST_WORDS if all is right
#ifdef BLE
        if (up.active || (p[1] == 0xF7 && ble_state == BLE_RUN)) { // F7 writes RAM the ROM's radio code is not proven to leave alone
#else
        if (up.active) {
#endif
            send_reply(0x78, 1, 0);
            return;
        }
        uint32_t r = 0;
        if (p[1] == 0xF7) { // it writes over the notifications
            pc_pages_drop();
#ifdef OZ_MENU
            mn_drop(); // and over what the menu has there
            scene_in = 0;
#endif
#ifdef BLE
            low_drop();
#endif
            r           = ram_test_rest(REST_WORDS);
            rest_ok     = r == REST_WORDS;
            page_change = 1;
        } else if (rest_ok == 2u) { // the upper half is in use
            r = ram_kept(REST_WORDS / 2u);
            r = r == REST_WORDS / 2u ? REST_WORDS : r;
        } else {
            r = ram_kept(REST_WORDS);
        }
        send_reply(0x78, 0, r);
        return;
    }
    if (p[1] >= 0xF8 && p[1] <= 0xFA) { // album cover: F8 remove, F9 sum(4) accept, FA which one
        if (!COVER_OK()) {
            send_reply(0x78, 1, 0);
            return;
        }
        if (p[1] == 0xF8) {
            cover_id = 0;
            if (builtin_shown(3)) {
                page_change = 1;
            }
        } else if (p[1] == 0xF9) {
            uint32_t want = n >= 6 ? (uint32_t)p[2] << 24 | (uint32_t)p[3] << 16 | (uint32_t)p[4] << 8 | p[5] : 0;
            if (!want || cover_sum() != want) {
                send_reply(0x78, 4, 0); // not what was sent
                return;
            }
            cover_id    = want;
            cover_dirty = 1;
        }
        send_reply(0x78, 0, cover_id);
        return;
    }
    if (p[1] == 0xFF) {
        send_reply(0x78, 0, fast_mode | (uint32_t)(dma_fails > 255u ? 255u : dma_fails) << 8 | (uint32_t)rxq_lost << 16);
        return;
    }
    if (p[1] == 0xF5) {
        send_reply(0x78, 0, step_last | (uint32_t)step_worst << 16);
        step_worst = 0;
        return;
    }
    if (p[1] == 0xF4 && n >= 4) { // where the time goes (speed_test)
        uint32_t ok = !up.active && power_on && PAGE_IS_THEME(page);
        send_reply(0x78, ok ? 0 : 1, ok ? speed_test(p[2], p[3]) : 0);
        page_change = (uint8_t)(page_change | ok);
        return;
    }
    if (p[1] == 0xFE) {
        send_reply(0x78, 0, draw_last | (uint32_t)draw_worst << 16);
        return;
    }
    if (p[1] > 7u) {
        send_reply(0x78, 1, fast_mode);
        return;
    }
    uint8_t m = p[1];
    if ((m ^ fast_mode) & FM_IRQ) {
        irq_rx(m & FM_IRQ);
    }
    fast_mode   = m;
    draw_worst  = 0;
    page_change = 1; // draw again in the new mode
    send_reply(0x78, 0, fast_mode);
}

// ---------------------------------------------------------------- status page

TH_CODE static uint8_t month_days(uint16_t year, uint8_t month) {
    static const uint8_t d[12] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    int leap = (year % 4u == 0 && year % 100u != 0) || year % 400u == 0;
    return (uint8_t)(d[month - 1u] + (month == 2 && leap));
}

// The theme's widgets, with the keyboard's latest status and the clock moved on by the time since it was set.
TH_CODE static void draw_status(int all) {
    struct th_state *t = &ths;
    t->charge = st.charge;
    t->battery = st.battery;
    t->os = st.os;
    t->conn = st.conn;
    t->layer = st.layer;
    t->leds = st.leds;
    t->sod = -1;
    t->year = 0;
    t->month = t->day = t->weekday = 0;
    t->ms = ms_now;
    t->tsecs = timer_shown_secs();
    t->tmode = tm.mode;
#ifdef TH_LOOKS
    t->ttotal = tm.mode >= 2 ? tm.target_s : 0u;
#endif
    t->flags = ths.flags;
    uint8_t tp = page == 0 ? 0 : (uint8_t)(page - 1u); // the theme page this page shows
    if (clk.sod >= 0) {
        uint32_t secs = (uint32_t)clk.sod + (ms_now - clk.ms_at_sync) / 1000u;
        t->sod        = (int32_t)(secs % 86400u);
        if (clk.year) {
            uint16_t y = clk.year;
            uint8_t  m = clk.month, d = clk.day;
            for (uint32_t days = secs / 86400u; days; days--) { // past midnight since the keyboard sent it
                if (++d > month_days(y, m)) {
                    d = 1;
                    if (++m > 12) {
                        m = 1;
                        y++;
                    }
                }
            }
            t->year    = y;
            t->month   = m;
            t->day     = d;
            t->weekday = (uint8_t)((clk.weekday + secs / 86400u) % 7u);
        }
    }
    if (all) {
        th_page_paint(tp);
    }
    th_draw(t, tp, all);
}

#ifdef OZ_MENU
#include "menu_hw.h"

// How often the display refreshes: 60.1 a second while the keyboard has USB power, 47.1 on battery (the start-up table's, as the stock
// firmware has it). Two bytes of register C4 are the empty lines around the picture: a refresh takes 0.0370 ms x (320 + both, without
// their bit 7), measured (docs/screen-mcu-analysis.md, question 4).
static uint8_t hz_fast;
#include "film_task.h"

TH_CODE static void hz_task(void) { // main loop only: no pixel stream and no DMA runs here
    uint8_t want = st.have_status && st.charge;
    if (want == hz_fast || mn_state != MN_SHUT || up.active) {
        return;
    }
    hz_fast        = want;
    uint8_t blank  = want ? 0xC1 : 0xFF;
    uint8_t c4[12] = {0x00, 0x13, 0xA0, 0x79, blank, blank, 0x16, 0x79, 0x0B, 0x0A, 0x16, 0x82};
    lcd_cmd1(0xDE, 0x00); // the first page of registers
    lcd_cmd(0xC4, c4, sizeof(c4));
    mn_te_us = mn_te_tries = 0; // the menu measures it again
}
#endif

#ifdef OZ_MENU
// Which look is chosen, before the first page is drawn: the built-in clock depends on it. Only reads; the key store is opened later, at the clock at which it
// may be written (oks_open).
TH_FAR_CODE static void look_peek(void) {
    struct oks_scan r[2];
    oks_t           o;
    for (uint32_t i = 0; i < sizeof o; i++) {
        ((volatile uint8_t *)&o)[i] = 0;
    }
    o.fl          = &ble_flash;
    uint8_t want  = 0x10u; // nothing chosen yet: glass
    if (!oks_scan_sector(&o, 0, &r[0]) && !oks_scan_sector(&o, 1, &r[1]) && (r[0].hdr || r[1].hdr)) {
        uint8_t pref = r[r[1].hdr && (!r[0].hdr || oks_newer(r[1].seq, r[0].seq))].pref;
        want         = pref < 48u ? pref : want;
    }
    oks_zero(r, sizeof r); // it holds the key too
    th_look = want >> 4;
}
#endif
TH_CODE static void load_theme(void) {
#ifdef BLE
    if (crash.n >= CRASH_MANY) {
        th_use(0, 0); // it crashed again and again: the built-in clock
        return;
    }
#endif
    if (!th_valid(FL_PTR(THEME_ADDR), THEME_AREA) && th_valid(FL_PTR(THEME_OLD), THEME_OLD_AREA)) {
        th_use(FL_PTR(THEME_OLD), THEME_OLD_AREA); // sent before the areas moved (oza_upload.h)
        return;
    }
    th_use(FL_PTR(THEME_ADDR), THEME_AREA);
}

// ---------------------------------------------------------------- picture page

// ---------------------------------------------------------------- OZA1 animations (docs/screen-animation-format.md)

struct oza_header {
    uint32_t magic;
    uint16_t header_size, width, height, frames, colours, reserved;
    uint32_t total, crc, palette, table, key;
};

static uint16_t pal[256];
static struct {
    const uint8_t *base, *end;
    uint32_t       frames, cur, next_at;
} oza;

TH_CODE static int oza_fits(const struct oza_header *h) {
    return h->magic == OZA_MAGIC && h->header_size == 64 && h->width == W && h->height == H && h->frames != 0 && h->colours != 0 &&
           h->colours <= 256 && h->total >= 64 && h->total <= OZA_AREA && h->palette <= h->total && 2u * h->colours <= h->total - h->palette &&
           h->table <= h->total && 8u * h->frames <= h->total - h->table && h->key < h->total;
}

TH_CODE static int oza_open(void) {
    const struct oza_header *h = (const struct oza_header *)(XIP + OZA_ADDR);
    if (!oza_fits(h)) {
        h = (const struct oza_header *)(XIP + OZA_OLD); // sent before the areas moved (oza_upload.h)
        if (!oza_fits(h)) {
            return 0;
        }
    }
    oza.base   = (const uint8_t *)h;
    oza.end    = oza.base + h->total;
    oza.frames = h->frames;
    const uint8_t *q = oza.base + h->palette;
    for (uint32_t i = 0; i < 256; i++) {
        pal[i] = i < h->colours ? (uint16_t)(q[2 * i] | q[2 * i + 1] << 8) : 0;
    }
    return 1;
}

static int oza_poll(void) {
    uart_rx_poll();
    return page_change || power_change; // an upload-protocol query waits for the end of the frame (a status query must not restart the animation)
}
#define OZA_WINDOW(x, y, w, h) (lcd_window((x), (y), (w), (h)), px_begin())
#define OZA_PUT(c) px_put((uint16_t)(c))
#define OZA_END() px_end()
#define OZA_POLL() oza_poll()
#include "oza_decode.h"

// Playback timing (command 0x63 n = 5): how long the change lists take to draw, from the CPU's cycle counter.
#define DEMCR 0xE000EDFCUL
#define DWT_CTRL 0xE0001000UL
#define DWT_CYCCNT 0xE0001004UL
static struct {
    uint32_t sum, max, n, late; // in 0.1 ms; late = frames that took longer than their delay
} play_stat;

static uint32_t play_stats(void) { // average | worst << 16, both in 0.1 ms (0 = nothing measured)
    uint32_t avg = play_stat.n ? play_stat.sum / play_stat.n : 0u;
    return (avg > 0xFFFFu ? 0xFFFFu : avg) | (play_stat.max > 0xFFFFu ? 0xFFFFu : play_stat.max) << 16;
}

static uint32_t play_counts(void) { // frames measured | frames that took longer than their delay << 16
    return (play_stat.n > 0xFFFFu ? 0xFFFFu : play_stat.n) | (play_stat.late > 0xFFFFu ? 0xFFFFu : play_stat.late) << 16;
}

static int oza_draw(uint32_t offset) { // returns 0 if the frame was cut short
    return oza_decode(oza.base, oza.end, offset);
}

static uint32_t oza_delay(uint32_t i) {
    const struct oza_header *h = (const struct oza_header *)oza.base;
    const uint8_t           *e = oza.base + h->table + 8u * i;
    uint32_t                 d = e[4] | (uint32_t)e[5] << 8;
    return d < 10u ? 10u : d;
}

static uint32_t oza_frame_offset(uint32_t i) {
    const struct oza_header *h = (const struct oza_header *)oza.base;
    return get32(oza.base + h->table + 8u * i);
}

static void oza_task(int first) {
    const struct oza_header *h = (const struct oza_header *)oza.base;
    if (first) {
        REG(DEMCR) |= 1u << 24; // trace enable: turns the cycle counter on
        REG(DWT_CTRL) |= 1u;
        play_stat.sum = play_stat.max = play_stat.n = play_stat.late = 0;
        oza.cur = 0;
        if (!oza_draw(h->key)) {
            page_change = 1; // cut short: start again
            return;
        }
        oza.next_at = ms_now + oza_delay(0);
        return;
    }
    if (oza.frames < 2 || (int32_t)(ms_now - oza.next_at) < 0) {
        return;
    }
    uint32_t j = oza.cur + 1u >= oza.frames ? 0u : oza.cur + 1u; // entry j changes frame j-1 into frame j
    uint32_t t0 = REG(DWT_CYCCNT);
    PERF_BEGIN();
    if (!oza_draw(oza_frame_offset(j))) {
        page_change = 1; // the display no longer holds frame j-1: redraw from the key frame
        return;
    }
    uint32_t took = (REG(DWT_CYCCNT) - t0) / (clk_mhz * 100u);
    PERF_END(PK_ANIM);
    oza.cur = j;
    uint32_t d = oza_delay(j);
    play_stat.sum += took;
    play_stat.n++;
    play_stat.max = took > play_stat.max ? took : play_stat.max;
    play_stat.late += took > 10u * d;
    oza.next_at += d;
    if ((int32_t)(ms_now - oza.next_at) > (int32_t)d) {
        oza.next_at = ms_now + d; // fell behind (slow frame): do not race to catch up
    }
}

TH_CODE static void picture_task(int first) { // (in flash: the RAM is nearly full, and the decoder stays there)
    if (first) {
        oza_ok = oza_open();
    }
    if (oza_ok) {
        oza_task(first);
        return;
    }
    if (!first) {
        return;
    }
#ifdef TH_LOOKS
    struct th_state s;
    th_state_basic(&s, 0, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0);
    if (th_look == 1u && LK_OK()) {
        lk_grid();
    }
    if (lk_extra(LK_NOTHING, &s, 1)) {
        return;
    }
#endif
    lcd_fill(0, 0, W, H, BLACK);
    draw_text(52, 74, "NO PICTURE", 4, GREY, BLACK);
}

// ---------------------------------------------------------------- upload page

static uint16_t up_bar; // pixels of the progress bar drawn

#ifdef TH_LOOKS
TH_CODE static void up_ready(void) { // before an upload begins: it erases the theme, and Glass needs its status page
    if (up_cmd != 0x60) {
        return;
    }
    mn_stop(); // an upload takes the screen
    if (th_look == 1u && !lk_grid_ok && !up.active && LK_OK()) {
        lk_grid();
        page_change = 1; // whatever becomes of the upload, the page that is shown has to be drawn anew
    }
}

TH_CODE static int look_upload(int first) { // the same page in a look (looks.h)
    uint32_t pct = up.total ? 100u * up.next / up.total : 0; // next < 0x940000: no overflow
    if (!first && lk_on && pct == up_bar) {
        return 1;
    }
    struct th_state s;
    th_state_basic(&s, 0, 0, 0, 0, 0, 0, -1, 0, 0, 0, 0);
    s.val[32] = (int16_t)pct;
    s.valid   = 1ull << 32;
#ifdef OZ_FWUP
    if (fwu_size) {
        return lk_extra(LK_INSTALL, &s, first);
    }
#endif
    th_cat(s.str[5], up.target == 1 ? "Uploading theme" : up.target == 2 ? "Uploading firmware" : "Uploading picture", s.str[5] + TH_TEXT_MAX);
    up_bar = (uint16_t)pct; // here: the per cent that is shown
    return lk_extra(LK_UPLOAD, &s, first);
}
#endif

TH_CODE static void draw_upload(int first) {
#ifdef TH_LOOKS
    if (look_upload(first)) {
        return;
    }
#endif
    if (first) {
        lcd_fill(0, 0, W, H, BLACK);
#ifdef OZ_FWUP
        draw_text(52, 40, fwu_size ? "INSTALLING" : "UPLOADING", 4, CYAN, BLACK);
#else
        draw_text(52, 40, "UPLOADING", 4, CYAN, BLACK);
#endif
        lcd_fill(18, 100, 284, 2, GREY);
        lcd_fill(18, 122, 284, 2, GREY);
        lcd_fill(18, 100, 2, 24, GREY);
        lcd_fill(300, 100, 2, 24, GREY);
        up_bar = 0;
    }
    uint16_t w = up.total ? (uint16_t)(276u * up.next / up.total) : 0; // next < 0x940000: no overflow
    if (w > up_bar) {
        lcd_fill((uint16_t)(22 + up_bar), 104, (uint16_t)(w - up_bar), 16, GREEN);
        up_bar = w;
    }
}

TH_CODE static void up_show(void) { // oza_upload.h: main loop only
    if (!power_on || page != PAGE_UPLOAD) {
        return;
    }
    if (page_change || up_progress_dirty) {
        uint8_t first     = page_change;
        page_change       = 0;
        up_progress_dirty = 0;
        draw_upload(first);
    }
}

#ifdef OZ_FWUP
static uint16_t fwu_colour FWU_BSS, fwu_x FWU_BSS;
static uint8_t  fwu_y FWU_BSS, fwu_h FWU_BSS;

// The bar during the copy: a column at a time (lcd_fill uses nothing outside the RAM for fewer than 64 pixels), round at both ends.
FWU_CODE static void fwu_bar(uint32_t done, uint32_t all) {
    uint32_t to = 276u * (done >> 12) / (all >> 12);
    for (; fwu_x < to; fwu_x++) {
        uint32_t end = fwu_x < 138u ? fwu_x : 275u - fwu_x, cut = fwu_h > 8u || end > 1u ? 0u : 2u - end;
        lcd_fill((uint16_t)(22u + fwu_x), (uint16_t)(fwu_y + cut), 1, (uint16_t)(fwu_h - 2u * cut), fwu_colour);
    }
}

extern uint32_t __fwup_start[], __fwup_end[], __fwup_load[];

TH_CODE static void fwu_go(void) { // the main loop, once the PC has its answer: does not come back
    clk_normal();
    draw_upload(1);
    fwu_colour = lk_on == 1u ? 0x9ED8u : lk_on ? 0x8E77u : GREEN; // the accent of the look (looks.py)
    fwu_y      = lk_on ? 126u : 104u;
    fwu_h      = lk_on ? 8u : 16u;
    fwu_x      = 0;
    if (fl_mode) {
        fl_switch(0, 0);
    }
    while (!(REG(UART0_BASE + 0x14) & 0x40)) {
    }
    __asm__ volatile("cpsid i\n dsb" ::: "memory"); // the radio falls silent with it
    for (uint32_t *s = __fwup_load, *d = __fwup_start; d < __fwup_end;) {
        *d++ = *s++;
    }
    __asm__ volatile("dsb\n isb" ::: "memory");
    void (*volatile copy)(uint32_t, fwu_tick_fn) = fwu_copy;
    copy(fwu_size, fwu_bar);
}
#endif

// ---------------------------------------------------------------- main

// The clock, the status and the live pages: one turn of the main loop (from flash, as everything it calls).
TH_CODE static void pages_task(void) {
    static uint32_t last_sec = 0xFFFFFFFFu, last_tick;
    if ((ths.valid & FAST_SLOTS) && ms_now - val_at > 10000u) {
        pc_gone();
    }
    timer_task();
    if (nt_task()) {
        return;
    }
    if (toast_on) {
        if ((int32_t)(ms_now - toast_until) >= 0) { // also when the clock goes round (every 49.7 days)
            toast_on    = 0;
            page_change = 1; // draw the page again over the banner
        }
        return; // while the banner stays, the page under it is not redrawn
    }
    uint32_t sec = (ms_now - clk.ms_at_sync) / 1000u, tick = ms_now / 100u;
    if (dirty_status || dirty_time || (clk.sod >= 0 && sec != last_sec) || tick != last_tick) {
        dirty_status = dirty_time = 0;
        last_sec                  = sec;
        last_tick                 = tick;
        PERF_BEGIN();
        draw_status(0); // only the widgets whose text changed are drawn
        PERF_END(PK_WIDGETS);
    }
#ifdef OZ_MENU
    uint8_t tp = page ? (uint8_t)(page - 1u) : 0u;
    if (tp < th_pages && FM_OK() && fm_of(tp)) {
        film_task(tp);
        return;
    }
    if (ml_is(tp)) {
        mill_task();
        return;
    }
#endif
    uint32_t step = th_motion_at, t0 = REG(0xE0001004UL);
    PERF_BEGIN();
#ifdef BLE
    low_steps = 1;
#endif
    if (th_motion(page ? (uint8_t)(page - 1u) : 0, ms_now, 0)) {
        page_change = 1; // it ended early, half drawn: the whole page follows at once
    }
#ifdef BLE
    low_steps = 0;
#endif
    if (step != th_motion_at) {
        PERF_END(PK_STEP);
        t0         = (REG(0xE0001004UL) - t0) / (clk_mhz * 100u);
        step_last  = (uint16_t)(t0 > 0xFFFFu ? 0xFFFFu : t0);
        step_worst = step_last > step_worst ? step_last : step_worst;
    }
    if (cover_dirty) {
        cover_paint();
    }
}

// A short fade of the backlight (start and wake: up, sleep: down): FADE_STEPS steps of FADE_STEP_MS, through the hardware PWM
// (bright.h), so it costs no drawing. It ends with bl_level = to. Not while a theme or animation is being written.
#define FADE_STEPS 12u
#define FADE_STEP_MS 20u
TH_CODE __attribute__((noinline)) static void bl_fade(uint32_t from, uint32_t to) { // in flash: the RAM window is nearly full
    for (uint32_t i = 1; i <= FADE_STEPS; i++) {
        bl_set((uint32_t)((int32_t)from + ((int32_t)to - (int32_t)from) * (int32_t)i / (int32_t)FADE_STEPS));
        delay_ms(FADE_STEP_MS);
    }
}

// Display and backlight on or off with a fade: on = the display comes on dim and the light fades in (also the start);
// off = the light fades out, then the display goes off, and the brightness is remembered. No fade while a theme is written.
TH_CODE __attribute__((noinline)) static void light_up(int on) {
    uint8_t keep = bl_level;
    if (on) {
        bl_level = up.active ? keep : BL_MIN;
        lcd_power(1);
        if (!up.active) {
            bl_fade(BL_MIN, keep);
        }
    } else {
        if (!up.active) {
            bl_fade(keep, BL_MIN);
        }
        lcd_power(0);
        bl_level = keep;
    }
}

TH_CODE __attribute__((noinline)) static void boot_light(void) { // the start: the light fades in over the first page
    uint8_t want = bl_level;
    bl_level     = BL_MIN;
    bl_on();
    bl_fade(BL_MIN, want);
}

// ---------------------------------------------------------------- doze between events (race to sleep)
//
// The main loop polls, so between events it would spin at full clock. cpu_idle() stops the core (WFI, plain sleep: every
// peripheral and the radio keep running) until an interrupt is pending: the keyboard's UART, the radio, or SysTick, which
// is allowed to interrupt only here. It sleeps with interrupts masked (a pending one still ends WFI), clears SysTick's
// pending bit and unmasks: the UART and radio handlers then run at once, and no SysTick handler or vector is needed.
// What is polled therefore waits at most 1 ms. The cycle counter may stop in sleep: nothing that spans a sleep uses it.
#define SCB_ICSR 0xE000ED04UL // bit 25: clear a pending SysTick, bit 26: it is pending
#define SCB_SCR 0xE000ED10UL  // bit 2: deep sleep (kept off)
TH_CODE __attribute__((noinline)) static void cpu_idle(void) {
    PERF_BUSY();
#ifdef OZ_MENU
    if (mn_state == MN_MOVE) {
        return;
    }
#endif
#ifdef OZ_L3D
    if (l3_left) {
        return; // the time of the refresh is counted in cycles
    }
#endif
    if (!(fast_mode & FM_IRQ) || up.active || up_cmd || rxq_head != rxq_tail) {
        return; // without the receive interrupt the UART is polled: never sleep then
    }
#ifdef BLE
    if (ble_up || via_got || pv_cmd || ble_tx_active || (ble_txq_r != ble_txq_w && !ble_acl_inflight)) {
        return;
    }
#endif
    __asm__ volatile("cpsid i" ::: "memory");
    REG(SCB_SCR) &= ~4u;
    REG(SYST_CSR) = 7; // the millisecond interrupts while we sleep
    tick_poll();
    if (rxq_head == rxq_tail && !(REG(SCB_ICSR) & 1u << 26)) { // round since the line before: no sleep, the next look counts it
        PERF_SLEEP();
        __asm__ volatile("dsb\n wfi\n isb" ::: "memory");
        PERF_WOKE();
        uint32_t phase = tick_read(); // before the pending bit (tick.h)
        tick_slept(phase, REG(SCB_ICSR) & 1u << 26, CYCLES());
    }
    REG(SYST_CSR) = 5;
    REG(SCB_ICSR) = 1u << 25;
#ifdef BLE
    ble_last_pump = br_cyc() - BR_MHZ * 500u; // whatever woke us: run the radio's kernel on the next pass
#endif
    __asm__ volatile("cpsie i" ::: "memory");
}

// The start-up and the main loop run from flash (1 KB of RAM back). They only call the flash erase and write functions,
// which stay in RAM and return when the flash is readable again.
TH_CODE __attribute__((noinline)) static void app(void) {
#ifdef BLE
    crash_read(CRASH_AT, &crash); // before the self-test writes over it
#endif
    uart_puts("v5A");
    uart_keep_slow_divider();
    clock_setup();
    PERF_START();
    uart_putc('B');
    gpio_setup();
    ssi_setup();
    dma_setup();
#ifdef BLE
    irq_rx(fast_mode & FM_IRQ); // before the waits: what the keyboard sends meanwhile is kept
    pa_write(PA2, 1);
    tick_poll();
    lcd_at = ms_now; // the display's reset begins (lcd_reset_step)
    ble_power_first(); // the PSRAM's supply gets the whole start of the display to settle
    self_test(); // before the radio exists, and while the display has to be waited for anyway: the first page is drawn at 96 MHz
    PERF_PATH_LOAD();
    clk_auto = clk_mhz == 96u;
    PERF_BOOT(4);
    lcd_init();
    PERF_BOOT(0);
    clk_normal(); // the PSRAM is set up at 48 MHz; clk_task goes to 96 again
    ble_psram_ok = (uint8_t)ble_psram_start();
#else
    lcd_init();
    PERF_BOOT(0);
    irq_rx(fast_mode & FM_IRQ);
#endif
    uart_putc('c'); // progress letters: a boot capture shows how far the start-up got
#ifdef OZ_MENU
    look_peek();
#endif
    load_theme();
    uart_putc('d');
    page = th_start_page();
    if (page) {
        lcd_fill(0, 0, W, H, BLACK);
    } else {
        th_page_paint(0);
    }
    uart_putc('e');
    PERF_BOOT(1);
    if (page) {
        page_change = 1;
    } else {
        draw_status(1);
    }
    PERF_BOOT(3);
    boot_light(); // over the finished page
    PERF_BOOT(2);
    uart_puts("C\r\n");
#ifdef BLE
    clk_normal(); // the radio starts at 48 MHz; clk_task goes to 96 again
    ble_keys_ok = oks_open(&ble_keys, &ble_flash) == OKS_OK && oks_boot(&ble_keys) != 0; // before the radio: counts this start
#ifdef OZ_MENU
    mn_want = ble_keys.pref < 48u ? ble_keys.pref : 0x10u; // nothing chosen yet: glass
    th_look = mn_want >> 4;
#endif
    oprx_init(&ble_pv);
    ble_start(); // the radio: advertises, the authenticated link, SET_TIME and SHOW_TOAST (a failure leaves the screen as it is)
#endif

    tick_poll();
    clk_at = ms_now + CLK_AUTO_MS;
    th_motion_resume(ms_now); // the light and the radio took their time: what moves starts where the page shows it
    PERF_BOOT(5);
    for (;;) {
        cpu_idle();
        uart_rx_poll();
#ifdef BLE
        if (via_got) { // the keyboard answered: on to the PC
            via_got = 0;
            if (ble_oza.z.open) {
                ozl_result(&ble_oza, 0x7D, OZL_S_OK, via_buf, 32u);
            }
        }
#ifdef OZ_MENU
        up_ready();
#endif
#endif
        const uint8_t *q = (const uint8_t *)up_buf;
        if (up_cmd == 0x60 || (up_cmd == 0x63 && (q[1] == 2 || q[1] == 3 || q[1] == 8))) {
            clk_normal(); // from the cable or the radio: flash is erased and written at the proven clock only
            clk_at = ms_now + 1000u;
        }
#ifdef BLE
        if (ble_up) { // before the cable paths below: its answer goes back over the radio
            ble_up_run();
            tick_poll();
            up.at = ms_now;
            continue;
        }
#endif
        if (up_cmd) {
            if (up_cmd >= 0x7A) {
                pc_page_command(q, up_len);
                continue;
            }
            upload_command();
            tick_poll(); // erasing can take part of a second: the time-outs of the link and of the upload begin when it is done
            link_at = up.at = ms_now;
#ifdef OZ_FWUP
            if (fwu_size) {
                fwu_go();
            }
#endif
            continue;
        }
        link_task();
#ifdef OZ_ROMUPD
        if (tr_due(ms_now, rxq_at, TR_BUSY() || rxq_head != rxq_tail)) {
            to_rom();
        }
#endif
        clk_task();
        if (up.active && ms_now - up.at > 15000u) {
            upload_stop(0); // the PC went quiet: give up, keep the flash protected
        }
#ifdef OZ_FWUP
        if (page == PAGE_UPLOAD && !up.active && ms_now - up.at > 15000u) {
            upload_stop(0); // a new firmware has come in, but nobody said "install"
        }
#endif
        if (power_change) {
            power_change = 0;
#ifdef OZ_MENU
            mn_stop();
#endif
            clk_normal(); // from 96 MHz before the display goes off, from 16 before it comes on
            light_up(power_on);
            if (power_on) {
                tick_poll();
                th_motion_resume(ms_now); // what moves goes on where it stopped
                dirty_status = dirty_time = 1;
                page_change |= page == 1; // redraw the picture page (or a page asked for just before the display went off)
            }
        }
        if (!power_on) { // nothing to draw: 16 MHz, and asleep between events (cpu_idle)
            if (clk_mhz != 16u && hi_ram_ok() && !up.active) {
                clk_set(CLOCK_SELECT_16MHZ, 16);
            }
            continue;
        }
#ifdef OZ_L3D
        if (l3_left) {
            l3_step();
            continue;
        }
#endif
#ifdef OZ_MENU
        hz_task();
#endif
        if (theme_changed) {
#ifdef BLE
            if (theme_changed & 1u) {
                crash.n = 0; // another theme: it gets its chance
            }
#endif
            theme_changed = 0;
            load_theme();
            if (page > th_page_total()) {
                page = 0; // the new theme has fewer pages
            }
            page_change |= PAGE_IS_THEME(page);
        }
#ifdef OZ_MENU
        mn_keep();
        if (page == PAGE_UPLOAD || up.active) {
            mn_stop();
        } else if (mn_state != MN_SHUT) {
            uint8_t fresh = page_change;
            page_change   = 0;
            mn_task(fresh);
            continue;
        }
        if (page_change) {
            mn_forget(); // drawn anew below: its picture is taken when it has come to rest
            mn_drawn_at = ms_now;
        }
#endif
        if (page_change) {
            page_change = 0;
            if (PAGE_IS_THEME(page)) {
                dirty_status = dirty_time = 0;
                nt_pick();
                uint32_t t0  = REG(0xE0001004UL);
                PERF_BEGIN();
                draw_status(1);
                cover_paint();
                PERF_END(PK_PAGE);
                PERF_NAV_DONE();
                uint32_t t = (REG(0xE0001004UL) - t0) / (clk_mhz * 100u);
                draw_last  = (uint16_t)(t > 0xFFFFu ? 0xFFFFu : t);
                draw_worst = draw_last > draw_worst ? draw_last : draw_worst;
            } else if (page == PAGE_UPLOAD) {
                draw_upload(1);
            } else {
                picture_task(1);
            }
            continue;
        }
        if (page == PAGE_UPLOAD) {
            if (up_progress_dirty) {
                up_progress_dirty = 0;
                draw_upload(0);
            }
            continue;
        }
        if (page == 1) {
            dirty_status = dirty_time = 0;
            picture_task(0);
            continue;
        }
        pages_task();
#ifdef OZ_MENU
        if (!toast_on && !page_change) {
            uint32_t tp = page ? page - 1u : 0u;
            mn_page_rests(tp < th_pages && th_has_motion((uint8_t)tp), mn_drawn_at);
        }
#endif
    }
}

// ---------------------------------------------------------------- start-up (runs from flash)

extern uint32_t __ram_load[], __ram_start[], __ram_end[], __bss_start[], __bss_end[];
#ifdef BLE
extern uint32_t __ble_bss_start[], __ble_mem_start[], __hot_load[], __hot_start[], __hot_end[];
#endif

__attribute__((section(".boot"))) static void entry(uint32_t stage) {
    (void)stage;
    __asm__ volatile("cpsid i");
#ifdef OZ_FWUP
    uint32_t size = fwu_begun(); // the power went while a new firmware was being copied: finish it, before anything else of the old one is used
    if (size) {
        for (uint32_t *a = __fwup_load, *b = __fwup_start; b < __fwup_end;) {
            *b++ = *a++;
        }
        __asm__ volatile("dsb\n isb" ::: "memory");
        void (*volatile copy)(uint32_t, fwu_tick_fn) = fwu_copy;
        copy(size, 0);
    }
#endif
    uint32_t *s = __ram_load, *d = __ram_start;
    while (d < __ram_end) {
        *d++ = *s++;
    }
    for (d = __bss_start; d < __bss_end; d++) {
        *d = 0;
    }
#ifdef BLE
    s = __hot_load;
    for (d = __hot_start; d < __hot_end; d++) {
        *d = *s++;
    }
    for (d = __ble_bss_start; d < __ble_mem_start; d++) {
        *d = 0;
    }
#endif
    void (*volatile go)(void) = app; // long call into RAM
    go();
}
