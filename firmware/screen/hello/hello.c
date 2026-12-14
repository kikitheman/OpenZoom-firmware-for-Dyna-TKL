// SPDX-License-Identifier: GPL-3.0-or-later
// OpenZoom screen-module test image v0 (FR8008HP, Cortex-M3). Research only, not a usable screen firmware.
//
// It proves that our own code runs on the screen module: it prints one line on the module's UART0
// (PA0/PA1, the link to the keyboard) about once a second and does nothing else. The screen stays dark.
//
// How the module starts an image (from our analysis of the boot ROM, docs/investigation-screen-firmware.md):
// the ROM opens its boot-loader window on UART0 at 115200 baud, then, if the word at image offset 0x60 is
// the valid-image mark, copies the first 100 bytes (the header below) to RAM, loads the stack pointer from
// offset 0x14, applies the flash options at 0x2C, and calls the entry at 0x0C with a stage number (0 first).
// This image never returns from stage 0, so the ROM's later start-up (system and radio init) never runs and
// UART0 is still set up by the boot loader, which this image relies on.
#include <stdint.h>

#define UART0_BASE 0x50050000UL // 16550-style: data register at 0x00, line status at 0x14
#define UART_LSR_TEMT 0x40       // transmitter empty

struct image_header {
    uint32_t reserved0[3];   // 0x00
    void (*entry)(uint32_t); // 0x0C called with the start-up stage
    uint32_t reserved1;      // 0x10
    uint32_t stack_top;      // 0x14 initial main stack pointer
    uint32_t reserved2[5];   // 0x18
    uint32_t flash_options;  // 0x2C 0 = leave the ROM's flash settings
    uint32_t reserved3[7];   // 0x30
    uint8_t  boot_wait_ms;   // 0x4C boot-loader window (tries of 1 ms); keep it open for recovery
    uint8_t  reserved4;      // 0x4D
    uint8_t  qspi_divider;   // 0x4E 0 = keep
    uint8_t  reserved5[17];  // 0x4F
    uint32_t valid_mark;     // 0x60
};

static void entry(uint32_t stage);

__attribute__((section(".header"), used)) static const struct image_header header = {
    .entry        = entry,
    .stack_top    = 0x11005C00UL, // inside the RAM the stock image uses for its stack
    .boot_wait_ms = 30,           // same window as the stock image
    .valid_mark   = 0x51525251UL,
};

static void uart_putc(char c) {
    volatile uint8_t *u = (volatile uint8_t *)UART0_BASE;
    while (!(u[0x14] & UART_LSR_TEMT)) {
    }
    u[0] = (uint8_t)c;
}

static void uart_puts(const char *s) {
    while (*s) {
        uart_putc(*s++);
    }
}

static void delay(uint32_t n) {
    while (n--) {
        __asm__ volatile("nop");
    }
}

static void entry(uint32_t stage) {
    (void)stage;
    __asm__ volatile("cpsid i"); // no interrupt handlers here
    for (;;) {
        uart_puts("OpenZoom v0\r\n");
        delay(4000000);
    }
}
