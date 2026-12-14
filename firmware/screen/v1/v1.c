// SPDX-License-Identifier: GPL-3.0-or-later
// OpenZoom screen-module test image v1 (FR8008HP, Cortex-M3). Research only, not a usable screen firmware.
//
// Builds on v0 (firmware/screen/hello), which printed one line and then went silent. v1:
//   A  copies its code to RAM and runs from there (v0 ran from flash without cache),
//   B  turns the backlight on (PA4),
//   C  resets and initialises the display controller (Jadard JD9853, single-line SPI commands),
//   D  draws three colour bars (red, green, blue) with single-line pixel writes,
//   then prints a running counter on UART0 (the keyboard link) about twice a second.
// Progress goes out on UART0 as it happens: "v1" then A, B, C, D, then "\r\n" and the counter. The keyboard
// keeps the first 24 bytes after the boot-loader session (winhid.py screen boot), so a stop shows where.
//
// Hardware facts used (docs/investigation-screen-firmware.md, from our analysis of the stock module):
//   GPIO data 0x50060000 (port A +0, B +4), direction +0x20/+0x24 (1 = input), function +0x40 (0 = GPIO);
//   pin mux 0x50000020 + 4 * port, 4 bits per pin (0 = GPIO); pull enable 0x50000030, pull-up 0x50000034
//   (8 bits per port); display SPI = DesignWare SSI at 0x50030000; PA2 display reset, PA3 tearing input,
//   PA4 backlight (high = on), PA5 display chip select (software), PB0 and PB2..PB5 SSI pins (function 2).
#include <stdint.h>

#define REG(a) (*(volatile uint32_t *)(a))

#define SYS_BASE 0x50000000UL
#define GPIO_BASE 0x50060000UL
#define SSI_BASE 0x50030000UL
#define UART0_BASE 0x50050000UL

#define PA2 (1u << 2)
#define PA3 (1u << 3)
#define PA4 (1u << 4)
#define PA5 (1u << 5)
#define PB_SSI 0x3Du // PB0, PB2..PB5

#define W 320
#define H 172
#define Y_OFFSET 34 // panel rows 34..205 are visible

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
    .boot_wait_ms = 30,
    .valid_mark   = 0x51525251UL,
};

// ---------------------------------------------------------------- runs from RAM

#define RAMFUNC __attribute__((section(".ramtext"), noinline))

RAMFUNC static void delay(uint32_t n) {
    while (n--) {
        __asm__ volatile("nop");
    }
}
// Clock not measured: about 1 ms at 96 MHz, longer at slower clocks (the waits below only need a minimum).
RAMFUNC static void delay_ms(uint32_t ms) {
    delay(ms * 32000u);
}

RAMFUNC static void uart_putc(char c) {
    while (!(REG(UART0_BASE + 0x14) & 0x40)) {
    }
    REG(UART0_BASE) = (uint8_t)c;
}
RAMFUNC static void uart_puts(const char *s) {
    while (*s) {
        uart_putc(*s++);
    }
}
RAMFUNC static void uart_putu(uint32_t v) {
    char b[11];
    int  i = 10;
    b[i]   = 0;
    do {
        b[--i] = (char)('0' + v % 10);
        v /= 10;
    } while (v);
    uart_puts(&b[i]);
}

RAMFUNC static void pa_write(uint32_t mask, int high) {
    if (high) {
        REG(GPIO_BASE) |= mask;
    } else {
        REG(GPIO_BASE) &= ~mask;
    }
}

RAMFUNC static void gpio_setup(void) {
    // Clock enables as the stock firmware sets them before using GPIO and the display SPI (bit meaning not
    // documented; observed values).
    REG(SYS_BASE + 0x04) |= 0x20u | 0x1000u;
    REG(SYS_BASE + 0x10) |= 0x04000000u | 0x00080000u;
    REG(SYS_BASE + 0x00) |= 0x40u;

    // Port A: PA2..PA5 as GPIO (mux nibbles 2..5 = 0; PA0/PA1 keep the UART), pull-ups on.
    REG(SYS_BASE + 0x20) &= ~0x00FFFF00u;
    REG(SYS_BASE + 0x30) |= PA2 | PA3 | PA4 | PA5;
    REG(SYS_BASE + 0x34) |= PA2 | PA3 | PA4 | PA5;
    REG(GPIO_BASE + 0x40) &= ~(PA2 | PA3 | PA4 | PA5); // GPIO, not external interrupt
    REG(GPIO_BASE) |= PA2 | PA5;                        // reset released, chip select idle (high)
    REG(GPIO_BASE + 0x20) &= ~(PA2 | PA4 | PA5);        // outputs
    REG(GPIO_BASE + 0x20) |= PA3;                       // tearing signal: input

    // Port B: PB0, PB2..PB5 to the SSI (function 2), pull-ups on.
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

RAMFUNC static void ssi_setup(void) {
    REG(SSI_BASE + 0x08) = 0;                                    // SSIENR: off while configuring
    uint32_t c = REG(SSI_BASE + 0x00);
    c &= ~(0xFu | 0xC0u | 0x300u | 0x600000u | 0x1000000u);      // DFS, CPOL/CPHA mode 0, TMOD, frame format
    REG(SSI_BASE + 0x00) = c | 7u;                               // 8-bit frames
    REG(SSI_BASE + 0x14) = 2;                                    // BAUDR: SSI clock / 2
    REG(SSI_BASE + 0x18) = 0x14;                                 // TXFTLR
    REG(SSI_BASE + 0x1C) = 0;                                    // RXFTLR
    REG(SSI_BASE + 0x2C) = 0;                                    // IMR: no interrupts
    REG(SSI_BASE + 0x10) = 1;                                    // SER: slave 0
    REG(SSI_BASE + 0x08) = 1;
}

RAMFUNC static void ssi_put(uint8_t b) {
    while (!(REG(SSI_BASE + 0x28) & 0x02)) { // TFNF: room in the transmit FIFO
    }
    REG(SSI_BASE + 0x60) = b;
}
RAMFUNC static void ssi_done(void) {
    while (!(REG(SSI_BASE + 0x28) & 0x04)) { // TFE
    }
    while (REG(SSI_BASE + 0x28) & 0x01) { // BUSY
    }
}

// Single-line command write as used on this module: 0x02, then a 24-bit address = command << 8, then data.
RAMFUNC static void lcd_begin(uint8_t cmd) {
    pa_write(PA5, 0);
    ssi_put(0x02);
    ssi_put(0x00);
    ssi_put(cmd);
    ssi_put(0x00);
}
RAMFUNC static void lcd_end(void) {
    ssi_done();
    pa_write(PA5, 1);
}
RAMFUNC static void lcd_cmd(uint8_t cmd, const uint8_t *data, uint32_t n) {
    lcd_begin(cmd);
    for (uint32_t i = 0; i < n; i++) {
        ssi_put(data[i]);
    }
    lcd_end();
}

// JD9853 initialisation. The values are the controller's reference initialisation as used on this module;
// the same table is also published for a 172 x 320 JD9853 panel (LovyanGFX issue 746), differing in C1, C4,
// MADCTL and inversion. Format: command, length, data...; length 0xFF = delay of data[0] * 10 ms.
static const uint8_t init_table[] __attribute__((section(".ramdata"))) = {
    0xDF, 2, 0x98, 0x53,
    0xB2, 1, 0x23,
    0xB7, 4, 0x00, 0x47, 0x00, 0x6F,
    0xBB, 6, 0x1C, 0x1A, 0x55, 0x73, 0x63, 0xF0,
    0xC0, 2, 0x44, 0xA4,
    0xC1, 1, 0x12,
    0xC3, 8, 0x7D, 0x07, 0x14, 0x06, 0xCF, 0x71, 0x72, 0x77,
    0xC4, 12, 0x00, 0x13, 0xA0, 0x79, 0xFF, 0xFF, 0x16, 0x79, 0x0B, 0x0A, 0x16, 0x82,
    0xC8, 32, 0x3F, 0x32, 0x29, 0x29, 0x27, 0x2B, 0x27, 0x28, 0x28, 0x26, 0x25, 0x17, 0x12, 0x0D, 0x04, 0x00,
              0x3F, 0x32, 0x29, 0x29, 0x27, 0x2B, 0x27, 0x28, 0x28, 0x26, 0x25, 0x17, 0x12, 0x0D, 0x04, 0x00,
    0xD0, 5, 0x04, 0x06, 0x6B, 0x0F, 0x00,
    0xD7, 2, 0x00, 0x30,
    0xE6, 1, 0x14,
    0xDE, 1, 0x01,
    0xB7, 5, 0x03, 0x13, 0xEF, 0x35, 0x35,
    0xC1, 3, 0x14, 0x15, 0xC0,
    0xC2, 2, 0x06, 0x3A,
    0xC5, 1, 0x03,
    0xC4, 2, 0x72, 0x12,
    0xBE, 1, 0x00,
    0xDE, 1, 0x02,
    0xE5, 3, 0x00, 0x02, 0x00,
    0xE5, 3, 0x01, 0x02, 0x00,
    0xDE, 1, 0x00,
    0x35, 1, 0x00,       // tearing signal on
    0x3A, 1, 0x05,       // 16 bits per pixel
    0x36, 1, 0xA0,       // landscape, as on this keyboard
    0x11, 1, 0x00,       // sleep out
    0x00, 0xFF, 12,      // 120 ms
    0xDE, 1, 0x02,
    0xE5, 3, 0x00, 0x02, 0x00,
    0xDE, 1, 0x00,
    0x29, 1, 0x00,       // display on
    0x00, 0xFF, 2,
};

RAMFUNC static void lcd_init(void) {
    pa_write(PA2, 1);
    delay_ms(120);
    pa_write(PA2, 0);
    delay_ms(120);
    pa_write(PA2, 1);
    delay_ms(120);
    const uint8_t *p = init_table;
    while (p < init_table + sizeof(init_table)) {
        uint8_t cmd = p[0], n = p[1];
        if (n == 0xFF) {
            delay_ms(p[2] * 10u);
            p += 3;
            continue;
        }
        lcd_cmd(cmd, &p[2], n);
        p += 2 + n;
    }
}

RAMFUNC static void lcd_bars(void) {
    const uint8_t win_x[4] = {0, 0, (W - 1) >> 8, (W - 1) & 0xFF};
    const uint8_t win_y[4] = {0, Y_OFFSET, (Y_OFFSET + H - 1) >> 8, (Y_OFFSET + H - 1) & 0xFF};
    lcd_cmd(0x2A, win_x, 4);
    lcd_cmd(0x2B, win_y, 4);
    lcd_begin(0x2C); // memory write, pixels as big-endian RGB565
    for (uint32_t y = 0; y < H; y++) {
        for (uint32_t x = 0; x < W; x++) {
            uint16_t c = x < W / 3 ? 0xF800 : x < 2 * W / 3 ? 0x07E0 : 0x001F;
            ssi_put((uint8_t)(c >> 8));
            ssi_put((uint8_t)c);
        }
    }
    lcd_end();
}

RAMFUNC static void ram_main(void) {
    uart_puts("v1A");
    gpio_setup();
    pa_write(PA4, 1); // backlight on
    uart_putc('B');
    ssi_setup();
    lcd_init();
    uart_putc('C');
    lcd_bars();
    uart_puts("D\r\n");
    for (uint32_t n = 1;; n++) {
        uart_putu(n);
        uart_puts("\r\n");
        delay_ms(500);
    }
}

// ---------------------------------------------------------------- runs from flash

extern uint32_t __ram_load[], __ram_start[], __ram_end[];

static void entry(uint32_t stage) {
    (void)stage;
    __asm__ volatile("cpsid i");
    uint32_t *s = __ram_load, *d = __ram_start;
    while (d < __ram_end) {
        *d++ = *s++;
    }
    void (*volatile go)(void) = ram_main; // a long call into RAM
    go();
}
