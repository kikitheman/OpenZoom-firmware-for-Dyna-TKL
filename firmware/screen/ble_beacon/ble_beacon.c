// SPDX-License-Identifier: GPL-3.0-or-later
// OpenZoom screen-module BLE beacon image (FR8008HP, Cortex-M3). Research only, not a screen firmware.
// FIRST ATTEMPT to start the ROM Bluetooth controller with our own start-up code and to advertise a non-connectable beacon named
// "OpenZoom-test" for about 60 seconds (docs/screen-bluetooth.md section 8.3). BUILT, NOT RUN ON ANY MODULE.
// This first build deliberately does NOT write the radio block's configuration table (the vendor's 84-word table): whether the
// radio transmits without it is one of the questions this image answers. Nothing here is vendor code; the start-up steps are
// facts (register addresses, values, order) written down in our own words in section 8.3.
// Display, UART, PMU-access and watchdog code is the one of firmware/screen/ble_test and psram_test (ours); the font header is from
// Diagnostic variant v6 (-DOZ_SLOW6, build.sh SLOW=6): v5 plus a live "is the radio really working" display during the advertising phase:
// the BLE core's own clock (does it run, and how fast), a count of radio interrupts in total, per second and per status bit (our wrapper
// reads the core's interrupt status register before handing over to the ROM handler), the kind and status of every HCI result, the
// number of kernel messages, and a few core registers. Nothing is written to the radio by the monitor.
// Diagnostic variant v5 (-DOZ_SLOW5, build.sh SLOW=5): v4 plus our own "external interface" for the ROM's HCI serial transport. The v4 run
// died with PC 0: hci_cmd_received sets the "external host" flag (0x11000151), after which the ROM sends every result as a serial HCI
// packet through the write entry of the interface table at 0x11000AC4 -> table, and the ROM's default table has a null write entry.
// v5 points the transport at a RAM table whose write entry reads the result packet itself and reports it as the command result.
// Also: a no-op RTOS hook at 0x110001D8 (defence; never reached while bit 8 of the option is clear), the slot-time hook at 0x11000190
// set to its ROM function if it is null, and the option halfword, hooks and counts shown on the screen.
// Diagnostic variant v4 (-DOZ_SLOW4, build.sh SLOW=4; options HCIRESET=skip -> -DOZ_HCI_RESET_SKIP, IRQ=poll -> -DOZ_IRQ_POLL): v3 with the efuse
// trim skipped, a RAM vector table (VTOR) with our own fault handler that records the fault registers for the next start, and every
// HCI command split into announced sub-steps (the radio interrupt and the first command are stage 4).
// Diagnostic variant v3 (-DOZ_SLOW3, build.sh SLOW=3, ble_beacon_slow3.bin; with EFUSE=skip / EFUSE=noapply the _skip / _noapply images): v2
// plus the efuse trim split into eleven announced sub-steps (clocks, status, command, wait, three word reads, check, three groups of
// PMU writes) with a timeout and an on-screen message for every wait, and the options to skip the trim or to read but not apply it.
// Diagnostic variant v2 (-DOZ_SLOW2, build.sh SLOW=2, ble_beacon_slow2.bin): as above, plus stage 1 split into seven announced sub-steps, the
// display re-initialised before every report (hardware reset, clock, SSI, panel; the system clock is also set again), a backlight
// blink code (one blink per step number) that does not depend on the display interface, a row of white blocks (one per step), and
// a snapshot of three system registers from before and after the PMU set-up.
// firmware/screen/app. Built with -DOZ_SLOW (build.sh SLOW=1, output ble_beacon_slow.bin) it is the DIAGNOSTIC variant: before each
// stage runs, its number and name are shown in large text and held for 1.5 s (watchdog fed), so the last text on the screen before
// a reset names the stage that died; after a reset it shows "previous run did not end, stage N" for 5 s and then runs again.
// The image never writes flash and keeps the 30 ms boot-loader window: the keyboard can always restore the module.
#include <stdint.h>
// Connectable test images (see docs/screen-bluetooth.md 8.4): -DOZ_CONN = connectable advertising with the connection events on the screen
// (build.sh MODE=conn); -DOZ_ATT additionally = our own L2CAP/ATT/GATT host layer with the RX/TX echo service (MODE=echo).
// -DOZ_DIAG (build.sh MODE=diag): connectable advertising WITH scan response data, plus receive-side diagnostics (docs 8.7): bit counts of
// the radio interrupt, the last events from the controller, read-back of the controller's event masks. Options: -DOZ_OWN_RANDOM,
// -DOZ_ADV_INT=<units of 0.625 ms>. No ATT layer in this image.
#ifdef OZ_DIAG
#ifndef OZ_CONN
#define OZ_CONN
#endif
#endif
#ifdef OZ_AUTH // the authenticated link (docs 8.11) runs on top of the diagnostic + ATT image
#ifndef OZ_ATT
#define OZ_ATT
#endif
#ifndef OZ_DIAG
#define OZ_DIAG
#endif
#endif
#ifdef OZ_ATT
#ifndef OZ_CONN
#define OZ_CONN
#endif
#endif
#ifdef OZ_CONN
#ifndef OZ_SLOW6
#define OZ_SLOW6
#endif
#endif
#ifdef OZ_SLOW6
#ifndef OZ_SLOW5
#define OZ_SLOW5
#endif
#endif
#ifdef OZ_SLOW5
#ifndef OZ_SLOW4
#define OZ_SLOW4
#endif
#endif
#ifdef OZ_SLOW4
#ifndef OZ_SLOW3
#define OZ_SLOW3
#endif
#ifndef OZ_EFUSE_SKIP
#define OZ_EFUSE_SKIP // the efuse trim killed the image in the v3 run; v4 starts from the skipped-trim image that reached stage 4
#endif
#endif
#ifdef OZ_SLOW3
#ifndef OZ_SLOW2
#define OZ_SLOW2
#endif
#endif
#ifdef OZ_SLOW2
#ifndef OZ_SLOW
#define OZ_SLOW
#endif
#endif
// Fast and quiet variant (the default of build.sh, -DOZ_SLOW6 without -DOZ_WALK): no holds before steps, no backlight signal, no white
// blocks, the display set up once (again only after a fault); the stage list is the normal screen. Add -DOZ_WALK (build.sh WALK=1) for
// the old step-by-step walkthrough with its holds and backlight blinking.
#if defined(OZ_SLOW6) && !defined(OZ_WALK)
#define OZ_QUIET
#endif
#include "../app/font5x7.h"
#ifdef OZ_ATT
#include "oz_gatt.h"
#endif
#ifdef OZ_RADIO_BLOCK
#include "oz_radioblock.h" // the radio words come from the block at 0x10025F00 (empty in every public image; the PC app fills it in on the user's own module)
#endif
#ifdef OZ_AUTH
#include "oz_auth.h"
#include "ble_key_private.h" // local-only, git-ignored: the TEST key (static const uint8_t oz_auth_key[32]); the image contains it
#endif

#define REG(a) (*(volatile uint32_t *)(a))

#define SYS_BASE 0x50000000UL
#define FRSPIM_BASE 0x50020000UL // PMU access
#define RF_BASE 0x50024000UL     // the radio's configuration block (NOT written by the first build)
#define EFUSE_BASE 0x50028000UL
#define SSI_BASE 0x50030000UL
#define UART0_BASE 0x50050000UL
#define GPIO_BASE 0x50060000UL
#define BLE_CORE 0x40000000UL // the BLE link-layer core
#define EM_BASE 0x40004000UL  // its exchange memory (8 KB)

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

// ---------------------------------------------------------------- ROM entry points (thumb bit set), from the SDK's ROM symbol list
// and checked against the ROM disassembly of the module (docs/screen-bluetooth.md section 8.3).

#define ROM_RWBLE_ISR ((void (*)(void))0x0001A6C1UL) // the radio interrupt handler of the ROM vector table
#define ROM_SLOT_2_LPCYCLES 0x0001AC25UL // the ROM routine the slot-time hook at 0x11000190 is expected to point to (U: that it is set at start)
#define ROM_RWIP_TIME_GET ((void (*)(uint32_t *))0x0001AC6BUL) // latches the core clock; out[0] = clock (28 bit), out[1] = fine counter
#define ROM_INTC_INIT ((void (*)(void))0x0000A5EDUL)
#define ROM_KE_MEM_INIT ((void (*)(uint32_t, uint32_t, uint32_t))0x0000AA21UL)
#define ROM_KE_TASK_CREATE ((uint32_t(*)(uint32_t, const void *))0x0000AC75UL)
#define ROM_EM_GEN_BASE_TABLE ((void (*)(void))0x0000474DUL)
#define ROM_BUF_INIT_ENV ((void (*)(uint32_t, uint32_t, uint32_t, uint32_t, uint32_t))0x00002C01UL)
#define ROM_LLM_INIT_ACT_INFO ((void (*)(uint32_t))0x00019419UL)
#define ROM_RWIP_INIT ((void (*)(uint32_t))0x0001A8D9UL)
#define ROM_RWIP_SCHEDULE ((void (*)(void))0x0001AADDUL)
#define ROM_RF_INIT_API ((void (*)(void *))0x0001A57DUL)
#define ROM_RF_EM_INIT ((void (*)(void))0x0001A559UL)
#define ROM_RF_INIT_CONTROLLER ((void (*)(void))0x0001A5B5UL)
#define ROM_H4TL_START ((void (*)(uint32_t))0x00005349UL) // restarts the serial transport's read: asks the interface for the packet type byte
#define ROM_HCI_CMD_RECEIVED ((void (*)(uint32_t, uint32_t, const void *))0x000058F1UL)
#define ROM_SCH_ARB_DIRECT 0x0001B1D5UL // value of the "sch_arb_event_start_direct" hook that the stock image installs (a ROM function)

// ROM variables (RAM, the ROM's data area): the jump table copy of our header, and the callbacks the ROM calls.
#define JT_BASE 0x110000A0UL
#define HOOK_LE_FEATS 0x11000148UL     // llm_local_le_feats
#define HOOK_KE_TASK_ENV 0x11000184UL  // pointer to the array of task descriptors (task_max entries)
#define HOOK_RF_INIT 0x110001B4UL
#define HOOK_GAPC_CONIDX 0x110001B8UL
#define HOOK_APPM_INIT 0x110001BCUL
#define HOOK_RWBLE_HL_INIT 0x110001C0UL
#define HOOK_SCH_ARB_DIRECT 0x110001E4UL

// Kernel message and task numbers (derived from the ROM, section 8.3).
#define MSG_CMD_CMP 0x1101u    // command complete: src = opcode, first parameter byte = status
#define MSG_CMD_STATUS 0x1102u // command status
#define TASK_HOST 7u           // where the controller sends results that are not tied to a connection
#define TASK_HOST_CONN_A 8u    // results routed by a connection index
#define TASK_HOST_CONN_B 4u

// ---------------------------------------------------------------- image header (boot ROM format; the ROM copies all of it to JT_BASE)

struct image_header {
    uint32_t reserved0;            // 0x00
    uint32_t image_size;           // 0x04
    uint32_t image_type;           // 0x08
    void (*entry)(uint32_t);       // 0x0C
    void (*memory_init)(void);     // 0x10  called by rwip_init: gives the kernel its heap and its task array
    uint32_t stack_top;            // 0x14
    uint32_t firmware_version;     // 0x18
    uint16_t local_drift;          // 0x1C
    uint16_t sleep_algo_dur;       // 0x1E
    uint16_t twext;                // 0x20
    uint16_t twosc;                // 0x22
    uint8_t (*param_get)(uint8_t, uint8_t *, void *); // 0x24
    uint8_t (*param_set)(uint8_t, uint8_t, uint8_t *); // 0x28
    uint32_t system_option;        // 0x2C
    uint32_t diag_port;            // 0x30
    uint32_t slp_max_dur;          // 0x34
    uint16_t sleep_max_during;     // 0x38
    uint16_t max_adv_buffer_size;  // 0x3A
    uint16_t max_rx_buffer_size;   // 0x3C
    uint16_t max_tx_buffer_size;   // 0x3E
    uint16_t max_rx_time;          // 0x40
    uint16_t max_tx_time;          // 0x42
    uint16_t lp_cycle_sleep_delay; // 0x44
    uint16_t lp_clk_calib_cnt;     // 0x46
    uint8_t sleep_delay_for_os;    // 0x48
    uint8_t prf_max;               // 0x49
    uint8_t task_max;              // 0x4A
    uint8_t system_clk;            // 0x4B
    uint8_t boot_wait_ms;          // 0x4C  (the ROM's boot-loader window)
    uint8_t boot_uart_pc_en_magic; // 0x4D
    uint8_t qspi_divider;          // 0x4E
    uint8_t flash_protect_mask;    // 0x4F
    uint8_t latency_calc_adjust;   // 0x50
    uint8_t chmap_update_period;   // 0x51
    uint8_t enable_activity_num;   // 0x52
    uint8_t enable_adv_activity_num; // 0x53
    uint8_t enable_con_num;        // 0x54
    uint8_t em_ble_rx_buf_num;     // 0x55
    uint8_t em_ble_tx_buf_num;     // 0x56
    uint8_t addr[6];               // 0x57  the controller's public device address (a fixed test value, see below)
    uint32_t valid_mark;           // 0x60
};

_Static_assert(__builtin_offsetof(struct image_header, entry) == 0x0C, "layout");
_Static_assert(__builtin_offsetof(struct image_header, param_get) == 0x24, "layout");
_Static_assert(__builtin_offsetof(struct image_header, system_option) == 0x2C, "layout");
_Static_assert(__builtin_offsetof(struct image_header, sleep_max_during) == 0x38, "layout");
_Static_assert(__builtin_offsetof(struct image_header, max_rx_time) == 0x40, "layout");
_Static_assert(__builtin_offsetof(struct image_header, sleep_delay_for_os) == 0x48, "layout");
_Static_assert(__builtin_offsetof(struct image_header, boot_wait_ms) == 0x4C, "layout");
_Static_assert(__builtin_offsetof(struct image_header, enable_activity_num) == 0x52, "layout");
_Static_assert(__builtin_offsetof(struct image_header, addr) == 0x57, "layout");
_Static_assert(__builtin_offsetof(struct image_header, valid_mark) == 0x60, "layout");

static void entry(uint32_t stage);
static void mem_init_cb(void);
static uint8_t param_get_cb(uint8_t id, uint8_t *len, void *buf);
static uint8_t param_set_cb(uint8_t id, uint8_t len, uint8_t *buf);

// The tag the write tools (tools/screenwrite.py, the PC app) require before they write an image. This is a test image, not the
// normal firmware: it is written only by hand, and restored with the normal screen.bin afterwards.
__attribute__((used)) static const char fw_tag[] = "OpenZoom screen firmware v5";

// Controller geometry: one link (unused by a beacon), 8 receive and 8 transmit buffers of 100 bytes, 31-byte advertising data.
// Numbers of the SDK's sample set-up; the derived values below follow the formulas of the stock start-up (section 8.3).
#define CFG_CON 1u
#ifndef OZ_CFG_NUM
#define OZ_CFG_NUM 8u
#endif
#ifndef OZ_CFG_BUF
#define OZ_CFG_BUF 100u // the speed images use 251 (the largest link-layer payload) and fewer buffers
#endif
#define CFG_RX_NUM OZ_CFG_NUM
#define CFG_TX_NUM OZ_CFG_NUM
#define CFG_BUF_SIZE OZ_CFG_BUF
#define CFG_ADV_SIZE 31u
#define CFG_ACT 6u     // activities: connections < 3 gives 6
#define CFG_ADV_ACT 3u // advertising activities
#define CFG_TASK_MAX 40u
#ifndef OZ_ADV_INT
#define OZ_ADV_INT 0xA0 // 100 ms in units of 0.625 ms
#endif
#define ADV_INT_LO (OZ_ADV_INT & 0xFF)
#define ADV_INT_HI (OZ_ADV_INT >> 8)
#ifdef OZ_OWN_RANDOM
#define ADV_OWN 0x01 // own address type: random (the static random address set with LE Set Random Address)
#else
#define ADV_OWN 0x00 // public (the address the controller gets from the parameter callback)
#endif
#ifdef OZ_CONN
#define ADV_TYPE 0x00  // ADV_IND: connectable and scannable
#define ADV_FLAGS 0x06 // LE general discoverable, no BR/EDR
#else
#define ADV_TYPE 0x03  // ADV_NONCONN_IND
#define ADV_FLAGS 0x04 // no BR/EDR
#endif

// System option word: our flash options (bits 25 and 10, as every image of ours) plus the two controller bug-fix bits (19 advertising
// end, 22 transmit packet) that the stock image also sets. Sleep (bit 3), flash protection (bit 17) and the HCI transport (bit 15) are off.
#define SYSTEM_OPTION ((1UL << 25) | (1UL << 10) | (1UL << 19) | (1UL << 22))

// The device address. NOT the module's own address (that would publish a stable identifier of the owner's module): a fixed test
// value with the top two bits set (a static random address format). Used as the public address through the parameter callback.
#define BEACON_ADDR {0x26, 0x12, 0x17, 0x20, 0x0A, 0xC0}

__attribute__((section(".header"), used)) static const struct image_header header = {
    .entry                   = entry,
    .memory_init             = mem_init_cb,
    .stack_top               = 0x11005C00UL,
    .local_drift             = 0xFA,   // values the stock start-up writes after its PMU set-up
    .sleep_algo_dur          = 0,
    .twext                   = 0x866,
    .twosc                   = 0x866,
    .param_get               = param_get_cb,
    .param_set               = param_set_cb,
    .system_option           = SYSTEM_OPTION,
    .slp_max_dur             = 0xFA00,
    .max_adv_buffer_size     = CFG_ADV_SIZE,
    .max_rx_buffer_size      = CFG_BUF_SIZE,
    .max_tx_buffer_size      = CFG_BUF_SIZE,
    .max_rx_time             = CFG_BUF_SIZE * 8u + 0x70u,
    .max_tx_time             = CFG_BUF_SIZE * 8u + 0x70u,
    .lp_cycle_sleep_delay    = 100,
    .lp_clk_calib_cnt        = 150,
    .sleep_delay_for_os      = 2,
    .prf_max                 = 0,
    .task_max                = CFG_TASK_MAX,
    .system_clk              = 4,      // 48 MHz, as ROM_SET_PCLK(4) below
    .boot_wait_ms            = 30,     // keep the boot-loader window: the keyboard can always restore the module
    .qspi_divider            = 1,
    .latency_calc_adjust     = 0x32,
    .enable_activity_num     = CFG_ACT,
    .enable_adv_activity_num = CFG_ADV_ACT,
    .enable_con_num          = CFG_CON,
    .em_ble_rx_buf_num       = CFG_RX_NUM,
    .em_ble_tx_buf_num       = CFG_TX_NUM,
    .addr                    = BEACON_ADDR,
    .valid_mark              = 0x51525251UL,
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

// ---------------------------------------------------------------- PMU access, PMU watchdog and stage report

static inline uint32_t irq_off(void) {
    uint32_t p;
    __asm__ volatile("mrs %0, primask\n\tcpsid i" : "=r"(p)::"memory");
    return p;
}
static inline void irq_restore(uint32_t p) {
    if (!p) {
        __asm__ volatile("cpsie i" ::: "memory");
    }
}

// The PMU registers are reached through the FRSPIM block (0x50020000): control at +0, write data at +4, read data at +8.
// Control: bit 0 go, bit 1 done (1 = idle), bit 2 channel (0 = analogue/always-on part, 1 = the "PD" part), bits 4-6 byte count,
// bit 8 write, bits 16-23 register. The stock routines do the same with interrupts masked, as here.
static int frspim_xfer(uint32_t ch, uint8_t reg, uint32_t len, int wr, uint32_t v, uint32_t *out) {
    uint32_t pm = irq_off();
    int      ok = 0;
    if (wait_for(FRSPIM_BASE, 2, 2, 5)) {
        uint32_t c = REG(FRSPIM_BASE) & ~((7u << 4) | (1u << 2) | (1u << 8) | (0xFFu << 16));
        c |= (len << 4) | (ch << 2) | ((uint32_t)reg << 16) | (wr ? (1u << 8) : 0u);
        REG(FRSPIM_BASE) = c;
        if (wr) {
            REG(FRSPIM_BASE + 4) = v;
        }
        REG(FRSPIM_BASE) |= 1u;
        if (wait_for(FRSPIM_BASE, 2, 2, 5)) {
            ok = 1;
            if (!wr && out) {
                *out = REG(FRSPIM_BASE + 8);
            }
        }
    }
    irq_restore(pm);
    return ok;
}
static int pmu_read(uint8_t reg, uint8_t *v) {
    uint32_t t = 0;
    if (!frspim_xfer(0, reg, 1, 0, 0, &t)) {
        return 0;
    }
    *v = (uint8_t)t;
    return 1;
}
static int pmu_write(uint8_t reg, uint8_t v) { return frspim_xfer(0, reg, 1, 1, v, 0); }

#define PMU_RST_CTRL 0x25  // bit 7: 1 = watchdog does not reset the system
#define PMU_WDT_CTRL 0x26  // bit 0 enable, bit 1 clear (feed), bit 2 interrupt enable
#define PMU_WDT_CNT0 0x27  // 24-bit count, low byte first
#define PMU_WDT_TOUT 0x2A  // length of the grace period after the count
#define PMU_PORTE_XOR 0x56 // bit 4: set by the stock firmware when it arms the watchdog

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

// ---------------------------------------------------------------- stage report

#define MARK_ADDR 0x1100DFF8UL // two words: magic, stage. Above the radio memory, below the top: not used by the ROM or this image
#define MARK_RUN 0x43414542UL  // 'BEAC'

enum { S_NOT = 0, S_RUN = 1, S_DONE = 2, S_FAIL = 3 };
#define NSTAGE 8
static const char *const stage_name[NSTAGE] = {"PMU+TRIM", "RAM+HOOK", "RWIP INIT", "HCI RESET", "ADV PARAM", "ADV DATA", "ADV ON", "BEACON"};
static struct {
    uint8_t  st;
    uint16_t a, b;
} stg[NSTAGE];

static void (*pump_hook)(void); // called between display characters once the radio runs, so a redraw does not starve the kernel

static void draw_row_p(uint32_t row, const char *s, uint16_t colour) { // like draw_row, with the pump between characters
    uint32_t i = 0;
    for (; i < 26u; i++) {
        draw_char((uint16_t)(i * 6u * SCALE), (uint16_t)(row * 16u), *s ? *s++ : ' ', colour);
        if (pump_hook) {
            pump_hook();
        }
    }
}

static char *put_dec_w(char *p, uint32_t v, int w) {
    char t[6];
    int  n = 0;
    do {
        t[n++] = (char)('0' + v % 10u);
        v /= 10u;
    } while (v && n < 5);
    for (int i = n; i < w; i++) {
        *p++ = ' ';
    }
    while (n) {
        *p++ = t[--n];
    }
    return p;
}

static void stage_text(uint32_t i, char *line) {
    char *p = line;
    *p++ = (char)('1' + i);
    *p++ = ' ';
    const char *n = stage_name[i];
    for (int k = 0; k < 9; k++) {
        *p++ = *n ? *n++ : ' ';
    }
    *p++ = ' ';
    p = put_str(p, stg[i].st == S_DONE ? "DONE" : stg[i].st == S_FAIL ? "FAIL" : stg[i].st == S_RUN ? "RUN " : "----");
    *p++ = ' ';
    if (i == NSTAGE - 1) {
        p = put_dec_w(p, stg[i].a, 4); // seconds
    } else {
        p = put_hex(p, stg[i].a, 4);
    }
    *p++ = ' ';
    p = put_hex(p, stg[i].b, 2);
    *p = 0;
}

static void stage_show(uint32_t i) {
    char line[40];
    stage_text(i, line);
#if defined(OZ_SLOW) && !defined(OZ_QUIET)
    uint32_t row = 6; // diagnostic variant: one small line (the last stage that reported), below the large text
#else
    uint32_t row = 2 + i;
#endif
    draw_row_p(row, line, stg[i].st == S_DONE ? GREEN : stg[i].st == S_FAIL ? RED : stg[i].st == S_RUN ? YELLOW : GREY);
}

#ifdef OZ_SLOW
#define BIG 4u // large text: 24 x 32 pixels per character, 13 per line
static void big_char(uint16_t x, uint16_t y, char c, uint16_t fg) {
    const uint8_t *g = glyph(c);
    lcd_window(x, y, 6u * BIG, 8u * BIG);
    lcd_begin(0x2C);
    for (uint8_t row = 0; row < 8; row++) {
        uint8_t bits = row < 7 ? g[row] : 0;
        for (uint8_t sy = 0; sy < BIG; sy++) {
            for (uint8_t col = 0; col < 6; col++) {
                uint16_t c16 = (col < 5 && (bits & (0x10 >> col))) ? fg : BLACK;
                for (uint8_t sx = 0; sx < BIG; sx++) {
                    px_put(c16);
                }
            }
        }
    }
    lcd_end();
}
static void big_line(uint32_t line, const char *s, uint16_t colour) {
    for (uint32_t i = 0; i < 13u; i++) {
        big_char((uint16_t)(i * 6u * BIG), (uint16_t)(line * 8u * BIG), *s ? *s++ : ' ', colour);
    }
}
#ifndef OZ_SLOW2
static void big_stage(uint32_t i, const char *head, uint16_t colour) { // line 0: "STAGE n" or "FAIL n", line 1: the stage's name
    char t[16], *p = put_str(t, head);
    *p++ = ' ';
    *p++ = (char)('1' + i);
    *p   = 0;
    big_line(0, t, colour);
    big_line(1, stage_name[i], colour);
}
#endif
__attribute__((unused)) static void pause_ms(uint32_t ms) { // wait, feeding the watchdog every 50 ms (and serving the controller once it runs)
    uint32_t t0 = cyc();
    while (cyc() - t0 < ms * CPU_MHZ * 1000u) {
        if (pump_hook) {
            pump_hook();
        } else {
            wdt_feed();
        }
        uint32_t t1 = cyc();
        while (cyc() - t1 < 50u * CPU_MHZ * 1000u && cyc() - t0 < ms * CPU_MHZ * 1000u) {
        }
    }
}
#endif

#ifdef OZ_SLOW5
#define OPT_HALF (*(volatile uint16_t *)(JT_BASE + 0x2C)) // low half of the system option word in the ROM's copy of our header
#define HOOK_RTOS 0x110001D8UL // called by the ROM's kernel only when the RTOS bit (bit 8) of the option is set
#define HOOK_SLOT2LP 0x11000190UL
#define HOOK_TRAMP 0x11000194UL
static volatile uint32_t rtos_calls, rtos_arg, opt_fixed, h190_before, h4_count, h4_last;
#define H4TL_ENV 0x11000AC4UL // first word: pointer to the interface table (read, write, flow on, flow off)
#ifdef OZ_ATT
// The ROM's serial transport asks its interface for bytes: (buffer, length, callback, callback argument). We keep the request and
// answer it from acl_service() when a host-to-controller ACL packet is waiting (V: reading of the ROM's h4tl state machine; U: on hardware).
static uint8_t *rd_buf;
static uint32_t rd_len;
static void   (*rd_cb)(void *, uint32_t);
static void    *rd_dummy;
static void eif_read(uint8_t *buf, uint32_t len, void *cb, void *dummy) {
    rd_buf   = buf;
    rd_len   = len;
    rd_cb    = (void (*)(void *, uint32_t))cb;
    rd_dummy = dummy;
}
#else
static void eif_read(uint8_t *buf, uint32_t len, void *cb, void *dummy) { // we never receive serial packets
    (void)buf;
    (void)len;
    (void)cb;
    (void)dummy;
}
#endif
// Our own implementation: the stock leaves this hook empty because it never has the RTOS bit set (V: all four call sites in the ROM are
// guarded by the bit). If the bit gets set (by something unknown in HCI Reset, U) the ROM would call the hook with (1, 0) from the
// message send, (2, 0) in the kernel loop (which then repeats until the bit is clear), (0, 0) and (3, 0) from start-up and sleep paths.
// Clearing the bit makes every one of those calls a no-op and ends the kernel loop.
static void eif_write(const uint8_t *buf, uint32_t len, void (*cb)(void *), void *dummy);
static uint32_t eif_tab[4]; // filled at run time: read, write, flow on, flow off
static void rtos_hook(uint32_t a, uint32_t b) {
    (void)b;
    rtos_calls++;
    rtos_arg = a;
    OPT_HALF &= (uint16_t)~0x100u;
}
#endif
#ifdef OZ_SLOW6
static volatile uint32_t irq_total, irq_seen, irq_bit[16];
static volatile uint8_t res_kind[4], res_st[4]; // result of the four commands: 'C' complete, 'S' status, 0 none; and its status byte
// Our entry for the radio interrupt (and for the poll option): note which status bits are set, then run the ROM handler. Reading the
// status register does not clear anything (the ROM handler reads it the same way and clears the bits itself).
static void irq_service(void) {
    uint32_t sv = REG(BLE_CORE + 0x10);
    irq_total++;
    irq_seen |= sv;
    for (uint32_t i = 0; i < 16u; i++) {
        if (sv & (1u << i)) {
            irq_bit[i]++;
        }
    }
    ROM_RWBLE_ISR();
}
#endif
#ifdef OZ_SLOW2
// ---- diagnostic v2: survive a disturbed display interface
static uint32_t cur_sub, cur_g, cur_fail, no_pclk;
#ifdef OZ_SLOW3
static uint32_t cur_sub2;
#endif
static const char *cur_name;
static char last_line[40];
static uint16_t last_col;
static uint32_t snap_b[3], snap_n[3];

static void snap(uint32_t *d) {
    d[0] = REG(SYS_BASE + 0x00);
    d[1] = REG(SYS_BASE + 0x04);
    d[2] = REG(SYS_BASE + 0x10);
}
__attribute__((unused)) static void hex_row(uint32_t row, char tag, const uint32_t *v, uint16_t colour, uint32_t a, uint32_t b) {
    char t[30], *p = t;
    *p++ = tag;
    *p++ = ' ';
    p = put_hex(p, v[a], 8);
    *p++ = ' ';
    p = put_hex(p, v[b], 8);
    *p = 0;
    draw_row_p(row, t, colour);
}
// Set up the display interface again from nothing: clock enables and pins, SSI, hardware reset and panel initialisation. The
// system clock is set to 48 MHz again only while the radio is not running (the stock does it after its PMU set-up too).
static void display_recover(void) {
    snap(snap_n); // BEFORE the clock is set again: shows what the PMU set-up left behind
    if (!pump_hook && !no_pclk) {
        ROM_SET_PCLK(4u);
    }
    gpio_setup();
    ssi_setup();
    lcd_init();
    lcd_fill(0, 0, W, H, BLACK);
    pa_write(PA4, 1);
    wdt_feed();
}
static void slow_screen(void) { // the whole diagnostic screen, from scratch (quiet variant: drawn over the existing display, no re-initialisation)
#ifndef OZ_QUIET
    display_recover();
#endif
    char t[16], *p = put_str(t, cur_fail ? "FAIL " : "STEP ");
    p = put_dec_w(p, cur_g, 0);
#ifdef OZ_SLOW3
    if (cur_sub2) {
        *p++ = '.';
        p    = put_dec_w(p, cur_sub2, 0);
    }
#endif
    *p = 0;
    big_line(0, t, cur_fail ? RED : YELLOW);
    big_line(1, cur_name, cur_fail ? RED : YELLOW);
#ifndef OZ_QUIET
    for (uint32_t k = 0; k < cur_g && k < 13u; k++) { // one white block per step number
        lcd_fill((uint16_t)(k * 24u), 68, 20, 12, WHITE);
    }
#endif
    draw_row_p(5, last_line, last_col);
#ifdef OZ_SLOW5
    {
        char u[30], *q = put_str(u, "OPT ");
        q = put_hex(q, OPT_HALF, 4);
        q = put_str(q, " H190 ");
        q = put_hex(q, REG(HOOK_SLOT2LP), 8);
        *q = 0;
        draw_row_p(7, u, WHITE);
        q = put_str(u, "H194 ");
        q = put_hex(q, REG(HOOK_TRAMP), 8);
        q = put_str(q, " H1D8 ");
        q = put_hex(q, REG(HOOK_RTOS) & 0xFFFFu, 4);
        *q = 0;
        draw_row_p(8, u, WHITE);
        q = put_str(u, "RTOS ");
        q = put_dec_w(q, rtos_calls, 0);
        q = put_str(q, " A ");
        q = put_dec_w(q, rtos_arg, 0);
        q = put_str(q, " FIX ");
        q = put_dec_w(q, opt_fixed, 0);
        q = put_str(q, " H4 ");
        q = put_dec_w(q, h4_count, 0);
        *q = 0;
        draw_row_p(9, u, rtos_calls || opt_fixed ? YELLOW : GREY);
    }
#else
    hex_row(7, 'B', snap_b, GREY, 0, 1); // system registers 0x00 and 0x04 at the start of the image
    hex_row(8, 'N', snap_n, WHITE, 0, 1); // ... and now (before the clock was set again)
    char u[30], *q = put_str(u, "10 ");
    q = put_hex(q, snap_b[2], 8);
    *q++ = ' ';
    q = put_hex(q, snap_n[2], 8);
    *q = 0;
    draw_row_p(9, u, WHITE);
#endif
}
// Backlight blink code, independent of the display interface: one blink per step number (0.2 s each), then lit for the rest of 3.5 s.
#ifndef OZ_QUIET
static void blink_hold(uint32_t n) {
    for (uint32_t k = 0; k < n; k++) {
        pa_write(PA4, 0);
        pause_ms(100);
        pa_write(PA4, 1);
        pause_ms(100);
    }
    pause_ms(3500u - n * 200u);
}
#endif
// Announce one step (global number g, 1..14), keep it in the marker, show it, hold it BEFORE it runs.
static void step(uint32_t stage_idx, uint32_t sub, uint32_t g, const char *name) {
    cur_sub  = sub;
    cur_g    = g;
    cur_name = name;
    cur_fail = 0;
#ifdef OZ_SLOW3
    cur_sub2 = 0;
    REG(MARK_ADDR + 4) = ((stage_idx + 1u) << 16) | (sub << 8);
#else
    REG(MARK_ADDR + 4) = ((stage_idx + 1u) << 8) | sub;
#endif
    REG(MARK_ADDR)     = MARK_RUN;
    uart_puts("BEAC STEP ");
    uart_putc((char)('0' + g / 10u));
    uart_putc((char)('0' + g % 10u));
    uart_puts(" ");
    uart_puts(name);
    uart_puts("\r\n");
#ifdef OZ_QUIET
    draw_row_p(1, name, YELLOW); // one status line, no hold
#else
    slow_screen();
    blink_hold(g);
#endif
}
#ifdef OZ_SLOW3
// Backlight code for a sub-step: g blinks, a longer gap, then sub2 blinks; lit for the rest of 3.5 s.
#ifndef OZ_QUIET
static void blink_hold2(uint32_t g, uint32_t sub2) {
    for (uint32_t k = 0; k < g; k++) {
        pa_write(PA4, 0);
        pause_ms(100);
        pa_write(PA4, 1);
        pause_ms(100);
    }
    pause_ms(400);
    for (uint32_t k = 0; k < sub2; k++) {
        pa_write(PA4, 0);
        pause_ms(100);
        pa_write(PA4, 1);
        pause_ms(100);
    }
    uint32_t used = g * 200u + 400u + sub2 * 200u;
    if (used < 3500u) {
        pause_ms(3500u - used);
    }
}
#endif
__attribute__((unused)) static void step2(uint32_t stage_idx, uint32_t sub, uint32_t sub2, uint32_t g, const char *name) {
    cur_sub  = sub;
    cur_sub2 = sub2;
    cur_g    = g;
    cur_name = name;
    cur_fail = 0;
    REG(MARK_ADDR + 4) = ((stage_idx + 1u) << 16) | (sub << 8) | sub2;
    REG(MARK_ADDR)     = MARK_RUN;
    uart_puts("BEAC STEP ");
    uart_putc((char)('0' + g / 10u));
    uart_putc((char)('0' + g % 10u));
    uart_putc('.');
    uart_putc((char)('0' + sub2 / 10u));
    uart_putc((char)('0' + sub2 % 10u));
    uart_puts(" ");
    uart_puts(name);
    uart_puts("\r\n");
#ifdef OZ_QUIET
    draw_row_p(1, name, YELLOW);
#else
    slow_screen();
    blink_hold2(g, sub2);
#endif
}
// A wait ran out: say so on the screen, in red, with where; stop (watchdog off, marker cleared) so it stays readable.
static int wdt_disarm(void);
__attribute__((noreturn, unused)) static void halt_diag(const char *msg) {
    uint32_t i = 0;
    for (; i < sizeof(last_line) - 1u && msg[i]; i++) {
        last_line[i] = msg[i];
    }
    last_line[i] = 0;
    last_col     = RED;
    cur_fail     = 1;
    uart_puts("BEAC ");
    uart_puts(last_line);
    uart_puts("\r\n");
#ifdef OZ_QUIET
    pump_hook = 0; // a fault path: the display is set up again once, then the text stays still
    display_recover();
#endif
    slow_screen();
    REG(MARK_ADDR) = 0;
    wdt_disarm();
    for (;;) {
        delay_ms(1000);
    }
}
#endif
#define STEP_PMU(n, name) step(0, n, n, name)
#else
#define STEP_PMU(n, name) ((void)0)
#endif

static void stage_set(uint32_t i, uint32_t st, uint32_t a, uint32_t b) {
    stg[i].st = (uint8_t)st;
    stg[i].a  = (uint16_t)a;
    stg[i].b  = (uint16_t)b;
#ifdef OZ_SLOW3
    REG(MARK_ADDR + 4) = ((i + 1u) << 16) | (i == 0 ? (cur_sub << 8) | cur_sub2 : 0u); // stage << 16, step << 8, sub-step
#elif defined(OZ_SLOW2)
    REG(MARK_ADDR + 4) = ((i + 1u) << 8) | (i == 0 ? cur_sub : 0u); // stage in bits 8 and up, sub-step in the low byte
#else
    REG(MARK_ADDR + 4) = i + 1u; // stage number 1..8, for "previous run did not end"
#endif
    REG(MARK_ADDR)     = MARK_RUN;
    char line[40];
    stage_text(i, line);
    uart_puts("BEAC ");
    uart_puts(line);
    uart_puts("\r\n");
#if defined(OZ_SLOW2) && !defined(OZ_QUIET)
    if (st == S_RUN) {
        if (i > 0) { // stage 1 is announced step by step by the caller
            step(i, 0, i + 7u, stage_name[i]);
        }
        return;
    }
    {
        stage_text(i, last_line);
        last_col = st == S_DONE ? GREEN : RED;
        cur_fail = st == S_FAIL;
        cur_name = stage_name[i];
        slow_screen();
        return;
    }
#elif defined(OZ_SLOW) && !defined(OZ_QUIET)
    if (st == S_RUN) {
        big_stage(i, "STAGE", YELLOW); // the marker above already names this stage; now hold it on screen BEFORE it runs
        pause_ms(1500);
        return;
    }
    if (st == S_FAIL) {
        big_stage(i, "FAIL", RED);
    }
#endif
    stage_show(i);
}

static void status_row(const char *s, uint16_t colour) { draw_row_p(1, s, colour); }

// ---------------------------------------------------------------- stage 1: PMU, efuse trim (the stock start-up's set-up of the supplies)
//
// The sequence below is what the stock start-up does to the PMU before it starts the controller (read from the stock disassembly;
// every write is a read-modify-write of one register or a plain write, in this order). The register names are the SDK's where
// it has one; several of the values (supply levels, on/off counters) are only known from the stock image, not from the SDK.
// Not done here: the on/off timing counter fix-ups, the RC clock and oscillator calibration, the TX power set-up, the PMU interrupt:
// they serve sleep and calibration, and this image never sleeps (section 8.3 lists them as open).

static uint32_t pmu_fail; // number of PMU accesses that did not complete

static void pw(uint8_t reg, uint8_t v) {
    if (!pmu_write(reg, v)) {
        pmu_fail++;
    }
}
static void pm(uint8_t reg, uint8_t clr, uint8_t set) { // read-modify-write
    uint8_t v;
    if (!pmu_read(reg, &v)) {
        pmu_fail++;
        return;
    }
    pw(reg, (uint8_t)((v & ~clr) | set));
}
static void pd_w2(uint8_t reg, uint32_t v) { // PD channel, two bytes
    if (!frspim_xfer(1, reg, 2, 1, v, 0)) {
        pmu_fail++;
    }
}

static void pmu_setup(void) {
    STEP_PMU(1, "PMU GROUP A");
    pm(0x08, 0, 0x01); // first thing the stock image does (before the hooks): bit 0 of the IO-LDO register
    // --- the stock "pmu_sub_init" ---
    pw(0x41, 0x00);
    pw(0x5F, 0x00);
    pw(0x21, 0x01); // PMU system clock select
    pm(0x60, 0, 0xC0);
    pm(0x24, 0, 0x01); // clock enable bits
    pm(0x25, 0x01, 0);
    pm(0x2F, 0, 0x04);
    pm(0x60, 0, 0x05);
    pm(0x2F, 0x01, 0);
    pm(0x2F, 0, 0x10);
    pw(0x23, 0x00);
    pw(0x22, 0x01);
    STEP_PMU(2, "PMU GROUP B");
    pw(0x31, 0xCC); // on/off timing registers
    pw(0x32, 0x22);
    pw(0x33, 0xA1);
    pw(0x34, 0x2C);
    pw(0x35, 0xA2);
    pw(0x36, 0x22);
    pw(0x37, 0xA3);
    pw(0x38, 0xA1);
    pw(0x39, 0x84);
    pw(0x3A, 0x25);
    pw(0x3B, 0x26);
    pw(0x3C, 0x47);
    pw(0x3D, 0x27);
    pw(0x1B, 0x18);
    pw(0x1C, 0x00);
    STEP_PMU(3, "PMU GROUP C");
    pm(0x19, 0, 0x70);
    pm(0x09, 0, 0x07);
    pm(0x0B, 0, 0xE0);
    pm(0x1A, 0, 0x80);
    pm(0x11, 0, 0xC0);
    pm(0x04, 0, 0x20);
    pw(0x05, 0x91);
    pm(0x40, 0x02, 0);
    {
        uint8_t d;
        pmu_read(0x40, &d); // the stock code reads this register twice more as a delay
        pmu_read(0x40, &d);
    }
    pm(0x40, 0, 0x04);
    pw(0x13, 0x18);
    pm(0x14, 0x40, 0);
    pm(0x17, 0, 0x80);
    pw(0x15, 0x90);
    STEP_PMU(4, "PMU GROUP D");
    pm(0x41, 0, 0x10);
    pm(0x3E, 0, 0x08);
    pm(0x70, 0x04, 0);
    pw(0x42, 0x50);
    pw(0x65, 0x40);
    pw(0x0C, 0x00);
    pw(0x1D, 0x3F);
    pd_w2(0x6A, 0);
    pd_w2(0x6C, 0);
    pd_w2(0x6E, 0);
    pd_w2(0x70, 0);
    if (!frspim_xfer(1, 0x72, 1, 1, 0, 0)) {
        pmu_fail++;
    }
    // --- after it, in the stock user start-up: IO supply switch on (PMU 0x08 bit 3) ---
    STEP_PMU(5, "IO LDO ON");
    pm(0x08, 0, 0x08);
}

// Efuse trim (the stock "efuse_trim_read"): read four words from the efuse controller and put bit fields of them into PMU registers.
// The command value 5 starts a read of the chip's own trim words. Nothing is ever written to the efuse array. The checks are the stock's.
// Returns 1 when the data passed the checks and was applied, 0 when it did not pass (not an error: the stock does the same).
#ifndef OZ_SLOW3
static int efuse_trim(void) {
    REG(SYS_BASE + 0x04) |= 0x10u;    // efuse clock
    REG(SYS_BASE + 0x10) |= 0x40000u; // efuse bus clock
    REG(EFUSE_BASE) = 5u;
    if (!wait_for(EFUSE_BASE, 2, 2, 20)) {
        pmu_fail += 0x100;
        return 0;
    }
    uint32_t w0 = REG(EFUSE_BASE + 4), w2 = REG(EFUSE_BASE + 12);
    uint32_t b1 = (w0 >> 8) & 0xFFu, b2 = (w0 >> 16) & 0xFFu, b3 = (w0 >> 24) & 0xFFu;
    b2 = (b2 & ~0x1Eu) | ((((b2 >> 1) - 2u) & 0xFu) << 1);
    if (!(w2 & 0x7C0u) || !((w2 >> 8) & 0x1F8u)) {
        return 0;
    }
    uint32_t hw2 = b2 | (b3 << 8);        // the halfword at byte 2
    uint32_t hw1 = b1 | (b2 << 8);        // the halfword at byte 1
    pm(0x40, 0, 0x40);
    pm(0x03, 0x1F, w0 & 0x1Fu);
    pm(0x18, 0x07, b1 & 0x07u);
    pm(0x17, 0x70, ((b1 >> 3) & 7u) << 4);
    pm(0x01, 0x0F, (hw2 >> 5) & 0xFu);
    pm(0x05, 0xF0, ((b2 >> 1) & 0xFu) << 4);
    pm(0x19, 0x70, ((hw1 >> 6) & 7u) << 4);
    return 1;
}
#else
// Diagnostic v3: the same trim, one announced step at a time; every wait has a timeout that is shown. The check and the PMU writes are
// those of the normal build. Raw efuse words are never shown (they identify the chip); only pass or fail is.
static int efuse_trim_steps(void) {
#ifdef OZ_EFUSE_SKIP
    step(0, 6, 6, "EFUSE SKIPPED"); // the stock's own result when the check below fails: no trim writes, PMU registers keep what pmu_setup left
    return 0;
#else
    step2(0, 6, 1, 6, "EFUSE CLOCKS");
    REG(SYS_BASE + 0x04) |= 0x10u;    // efuse clock
    REG(SYS_BASE + 0x10) |= 0x40000u; // efuse bus clock
    no_pclk = 1; // from here to the end of the trim the clock is not set again by the display recovery (it was set before the clock gates changed)
    step2(0, 6, 2, 6, "EFUSE STATUS");
    uint32_t st0 = REG(EFUSE_BASE); // a plain read of the controller's status register, before any command
    (void)st0;
    step2(0, 6, 3, 6, "EFUSE CMD");
    REG(EFUSE_BASE) = 5u;
    step2(0, 6, 4, 6, "EFUSE WAIT");
    if (!wait_for(EFUSE_BASE, 2, 2, 20)) {
        halt_diag("EFUSE WAIT TIMEOUT CMD");
    }
    step2(0, 6, 5, 6, "EFUSE READ W0");
    uint32_t w0 = REG(EFUSE_BASE + 4);
    step2(0, 6, 6, 6, "EFUSE READ W1");
    uint32_t w1 = REG(EFUSE_BASE + 8); // the stock reads it and does not use it for the trim
    (void)w1;
    step2(0, 6, 7, 6, "EFUSE READ W2");
    uint32_t w2 = REG(EFUSE_BASE + 12);
    step2(0, 6, 8, 6, "EFUSE CHECK");
    uint32_t b1 = (w0 >> 8) & 0xFFu, b2 = (w0 >> 16) & 0xFFu, b3 = (w0 >> 24) & 0xFFu;
    b2 = (b2 & ~0x1Eu) | ((((b2 >> 1) - 2u) & 0xFu) << 1);
    if (!(w2 & 0x7C0u) || !((w2 >> 8) & 0x1F8u)) {
        no_pclk = 0;
        return 0; // not an error: the stock skips the writes in that case
    }
#ifdef OZ_EFUSE_NOAPPLY
    (void)b1;
    (void)b2;
    (void)b3;
    step(0, 6, 6, "APPLY SKIPPED");
    no_pclk = 0;
    return 1;
#else
    uint32_t hw2 = b2 | (b3 << 8), hw1 = b1 | (b2 << 8);
    uint32_t f0  = pmu_fail;
    step2(0, 6, 9, 6, "TRIM APPLY 1");
    pm(0x40, 0, 0x40);
    pm(0x03, 0x1F, w0 & 0x1Fu);
    pm(0x18, 0x07, b1 & 0x07u);
    if (pmu_fail != f0) {
        halt_diag("EFUSE WAIT TIMEOUT PMU 1");
    }
    step2(0, 6, 10, 6, "TRIM APPLY 2");
    pm(0x17, 0x70, ((b1 >> 3) & 7u) << 4);
    pm(0x01, 0x0F, (hw2 >> 5) & 0xFu);
    if (pmu_fail != f0) {
        halt_diag("EFUSE WAIT TIMEOUT PMU 2");
    }
    step2(0, 6, 11, 6, "TRIM APPLY 3");
    pm(0x05, 0xF0, ((b2 >> 1) & 0xFu) << 4);
    pm(0x19, 0x70, ((hw1 >> 6) & 7u) << 4);
    if (pmu_fail != f0) {
        halt_diag("EFUSE WAIT TIMEOUT PMU 3");
    }
    no_pclk = 0;
    return 1;
#endif
#endif
}
#endif

// ---------------------------------------------------------------- stage 2/3: the controller's memory, callbacks and start

static uint8_t radio_ram[0x6000] __attribute__((section(".radio_ram"), aligned(4)));
static uint32_t task_env[CFG_TASK_MAX]; // the kernel's array of task descriptors, indexed by task type; zero = no task
static uint32_t heap_start, heap_size;

static void mem_init_cb(void) { // called by rwip_init (through the header), after the kernel's own reset
    ROM_KE_MEM_INIT(3, heap_start, heap_size);
    REG(HOOK_KE_TASK_ENV) = (uint32_t)task_env;
}

static uint8_t param_get_cb(uint8_t id, uint8_t *len, void *buf) { // 0 = success
    (void)len;
    if (id == 1) { // the device address: six bytes
        const uint8_t a[6] = BEACON_ADDR;
        for (int i = 0; i < 6; i++) {
            ((uint8_t *)buf)[i] = a[i];
        }
        return 0;
    }
    return 1; // no stored keys, no name: the controller uses its own defaults
}
static uint8_t param_set_cb(uint8_t id, uint8_t len, uint8_t *buf) {
    (void)id;
    (void)len;
    (void)buf;
    return 1;
}

static void stub_void(void) {}
static uint32_t stub_conidx(uint32_t handle) {
#ifdef OZ_CONN
    return handle < 8u ? handle : 0xFFu; // U: the connection index equals the handle for the first connection
#else
    (void)handle;
    return 0xFF; // "no such connection": results that carry a connection index are not used by a beacon
#endif
}

#ifdef OZ_RF_TABLE_HEADER
// Second variant (owner's decision pending; no values in this repository): a header the owner generates himself defines
// static const uint32_t oz_rf_table[84], the vendor's configuration table for the radio block.
#include OZ_RF_TABLE_HEADER
#define RF_TABLE_WORDS 84u
#ifdef OZ_RF_MASKS
// Table bisection (docs 8.9): word-index masks (no values) from the generated, git-ignored rf_mask_cfg.h. A word that a mask does not select
// is put back to what the radio block held before the table was first written (the neutral value; the ROM itself never writes this block).
#include "rf_mask_cfg.h"
static uint32_t oz_rf_neutral[RF_TABLE_WORDS];
static uint32_t cur_mask;
#ifdef OZ_BISRESET
// Reset-between-windows image (docs 8.9, bisr3): every window is a real fresh start. A small record in RAM above the radio memory (U: survives
// the system reset request, as the stage marker does; a power-up with random RAM fails the magic and checksum and starts at window 1 once) holds
// the next window, the results of the finished windows and the neutral words as read at the first start. Layout, in words: 0 magic, 1 next window,
// 2 checksum, 3 neutral stored, 4 + 5k + (0..4) = window k: receive count, error count, connections, ATT requests, flags
// (bit 0 started, bit 1 done, bits 8..15 connection state, 16..23 last disconnect reason, 24..31 neutral words that differed), 44..127 neutral.
#define BIS_ADDR 0x1100DD00UL
#define BIS_MAGIC 0x33534942UL
#define BISW(i) (*(volatile uint32_t *)(BIS_ADDR + 4u * (i)))
#define BIS_NEU 44u
static uint32_t bi_win, bi_ndiff;
static uint32_t bis_sum(void) {
    uint32_t c = 0x5A17C0DEUL;
    for (uint32_t i = 0; i < 128u; i++) {
        if (i != 2u) {
            c = ((c << 5) | (c >> 27)) ^ (BISW(i) + i);
        }
    }
    return c;
}
static void bis_save(void) { BISW(2) = bis_sum(); }
static int bis_valid(void) { return BISW(0) == BIS_MAGIC && BISW(1) <= OZ_NMASK && BISW(2) == bis_sum(); }
#endif
static void rf_apply_mask(uint32_t k) {
    cur_mask = k;
    for (uint32_t i = 0; i < RF_TABLE_WORDS; i++) {
        REG(RF_BASE + 4u * i) = ((oz_masks[k][i >> 5] >> (i & 31u)) & 1u) ? oz_rf_table[i] : oz_rf_neutral[i];
    }
}
#endif
#endif

// The "rf_init" hook, called by rwip_init with the RF function table. The first build does the stock hook's steps except the table.
#ifdef OZ_RADIO_BLOCK
static uint32_t rb_words[OZ_RB_COUNT];
#endif
static void rf_init_hook(uint32_t *rf) {
    ROM_RF_INIT_API(rf);
    rf[1] = (uint32_t)stub_void; // table slot 1: the stock image points it at a function that does nothing
    ROM_RF_EM_INIT();
    ROM_RF_INIT_CONTROLLER();
    // Six words of the link-layer core's modem interface: timing values the stock image sets after the ROM's own defaults.
    REG(BLE_CORE + 0x74) = 0x00004020UL;
    REG(BLE_CORE + 0x78) = 0x00C20100UL;
    REG(BLE_CORE + 0x90) = 0x000A0A02UL;
    REG(BLE_CORE + 0x94) = 0x00050502UL;
    REG(BLE_CORE + 0x98) = 0x27565602UL;
    REG(BLE_CORE + 0x9C) = 0x28560002UL;
#ifdef OZ_RADIO_BLOCK
    for (uint32_t i = 0; i < OZ_RB_COUNT; i++) { // the other words of the radio block stay at their reset state
        REG(RF_BASE + 4u * oz_rb_idx[i]) = rb_words[i];
    }
#elif defined(OZ_RF_TABLE_HEADER)
#ifdef OZ_RF_MASKS
#ifdef OZ_BISRESET
    {
        uint32_t d = 0;
        for (uint32_t i = 0; i < RF_TABLE_WORDS; i++) {
            uint32_t now = REG(RF_BASE + 4u * i);
            if (BISW(3)) { // a later start: the neutral words of the first start are used; how many words the block holds differently now is counted
                d += now != BISW(BIS_NEU + i);
                oz_rf_neutral[i] = BISW(BIS_NEU + i);
            } else {
                oz_rf_neutral[i]      = now;
                BISW(BIS_NEU + i) = now;
            }
        }
        BISW(3)  = 1;
        bi_ndiff = d;
        BISW(4 + 5u * bi_win + 4) |= (d > 255u ? 255u : d) << 24;
        bis_save();
        rf_apply_mask(bi_win);
    }
#else
    for (uint32_t i = 0; i < RF_TABLE_WORDS; i++) {
        oz_rf_neutral[i] = REG(RF_BASE + 4u * i);
    }
    rf_apply_mask(0);
#endif
#else
    for (uint32_t i = 0; i < RF_TABLE_WORDS; i++) {
        REG(RF_BASE + 4u * i) = oz_rf_table[i];
    }
#endif
#endif
    REG(SYS_BASE + 0x04) |= 0x7800000UL; // clock enables 23 to 26 (the modem blocks)
}

// Our host task: receives every kernel message the controller sends to the host (command results, events).
struct ke_hdl {
    uint16_t id;
    uint16_t pad;
    uint32_t fn;
};
struct ke_desc { // the layout the ROM reads: handler table at +0, instance count at +8, handler count at +0xA
    const struct ke_hdl *tbl;
    uint32_t             rsv;
    uint16_t             idx_max;
    uint16_t             count;
};

struct rxm {
    uint16_t id, src, dest;
    uint8_t  p[4];
};
#define RXLOG 12u
static struct rxm rxlog[RXLOG];
static volatile uint32_t rx_total;
static volatile uint32_t reply_op;  // opcode we wait for
static volatile uint32_t reply_got; // 0 none, else message id
static volatile uint32_t reply_st;

static uint32_t host_msg(uint16_t id, const uint8_t *param, uint16_t dest, uint16_t src) {
    uint32_t n = rx_total++;
    struct rxm *m = &rxlog[n % RXLOG];
    m->id   = id;
    m->src  = src;
    m->dest = dest;
    for (int i = 0; i < 4; i++) {
        m->p[i] = param ? param[i] : 0;
    }
    if ((id == MSG_CMD_CMP || id == MSG_CMD_STATUS) && src == reply_op && !reply_got) {
        reply_st  = param ? param[0] : 0xFF;
        reply_got = id;
    }
    return 0; // the kernel frees the message
}

#ifdef OZ_CONN
// ---- connection state, filled from the controller's events (eif_write) and shown by conn_row()
static volatile uint32_t cn_state;                  // 0 advertising, 1 connected, 2 disconnected
static volatile uint32_t cn_handle, cn_conn_n, cn_disc_n, cn_reason, cn_int, cn_lat, cn_to, cn_ev_n, cn_upd_n, cn_ncp_n, cn_acl_rx,
    cn_acl_bad, cn_errors, cn_adv_n, cn_conn_fail, cn_role;
static volatile uint32_t cn_need_adv;
static volatile uint8_t  cn_mask_kind[2], cn_mask_st[2];
static volatile uint8_t  cn_sr_kind, cn_sr_st, cn_ra_kind, cn_ra_st;
#ifdef OZ_RFSTEP
static uint32_t cal_a, cal_b, cal_c; // the three codes found by rf_calibrate(): shown on the screen
#endif
static volatile uint32_t cn_last_t, cn_last_e, cn_last_s, cn_pk4, cn_pk2, cn_pk_other;
// link speed (docs 8.14): data length and PHY reported by the controller
static volatile uint32_t cn_dl_tx, cn_dl_rx, cn_dl_ttx, cn_dl_trx, cn_dl_n, cn_phy_tx, cn_phy_rx, cn_phy_n, cn_phy_st;
#ifdef OZ_ATT
static struct oz_gatt gatt;
#ifndef OZ_TXQ
#define OZ_TXQ 8u
#endif
#define TXQ OZ_TXQ
struct txpdu {
    uint16_t cid, n;
    uint8_t  d[OZ_MTU];
};
static struct txpdu      txq[TXQ];
static volatile uint32_t txq_w, txq_r, tx_drop, ncp_to;
static uint8_t           tx_pkt[9 + OZ_MTU];
static uint32_t          tx_pos, tx_total, tx_t0;
static volatile uint8_t  tx_active, acl_inflight, in_svc;
static uint32_t          cn_acl_tx;
static void gatt_tx(void *ctx, uint16_t cid, const uint8_t *p, uint16_t n) {
    (void)ctx;
    if (txq_w - txq_r >= TXQ || n > OZ_MTU) {
        tx_drop++;
        return;
    }
    struct txpdu *q = &txq[txq_w % TXQ];
    q->cid          = cid;
    q->n            = n;
    for (uint16_t i = 0; i < n; i++) {
        q->d[i] = p[i];
    }
    txq_w++;
}
// Connection gone or new: forget what was queued.
static void acl_reset(void) {
    txq_r = txq_w;
    tx_active    = 0;
    acl_inflight = 0;
    oz_gatt_reset(&gatt);
}
// Runs after every kernel pass: puts the next queued L2CAP PDU into an HCI ACL packet and feeds it to the ROM's serial transport,
// byte groups exactly as the transport asked for them (type byte, 4-byte header, payload). One packet in flight; the controller's
// "number of completed packets" event releases the next (U: that it is sent; a 1 s timeout releases it anyway and counts).
static void acl_service(void) {
    if (in_svc) {
        return;
    }
    in_svc = 1;
    if (cn_state == 1u && !tx_active && !acl_inflight && txq_r != txq_w) {
        struct txpdu *q = &txq[txq_r % TXQ];
        uint32_t      l = q->n;
        tx_pkt[0]       = 2;
        oz_wr16(tx_pkt + 1, (uint16_t)cn_handle); // packet boundary flags 0 (first, host to controller), broadcast flags 0
        oz_wr16(tx_pkt + 3, (uint16_t)(l + 4u));
        oz_wr16(tx_pkt + 5, (uint16_t)l);
        oz_wr16(tx_pkt + 7, q->cid);
        for (uint32_t i = 0; i < l; i++) {
            tx_pkt[9 + i] = q->d[i];
        }
        tx_total = 9u + l;
        tx_pos   = 0;
        tx_active    = 1;
        acl_inflight = 1;
        tx_t0        = cyc();
        txq_r++;
    }
    while (tx_active && rd_cb) {
        uint32_t n = rd_len;
        if (tx_pos + n > tx_total) {
            tx_active = 0; // the transport wants more than we have: should not happen
            cn_errors++;
            break;
        }
        for (uint32_t i = 0; i < n; i++) {
            rd_buf[i] = tx_pkt[tx_pos + i];
        }
        tx_pos += n;
        void (*cb)(void *, uint32_t) = rd_cb;
        void *d                      = rd_dummy;
        rd_cb                        = 0;
        if (tx_pos == tx_total) {
            tx_active = 0;
            cn_acl_tx++;
        }
        cb(d, 0);
    }
    if ((acl_inflight || tx_active) && cyc() - tx_t0 > CPU_MHZ * 1000000u) {
        acl_inflight = 0;
        tx_active    = 0;
        ncp_to++;
    }
    in_svc = 0;
}
#endif
// One event or ACL packet from the controller, as the serial transport would send it: buf[0] = type (4 event, 2 ACL).
static void conn_packet(const uint8_t *buf, uint32_t len) {
    if (buf[0] == 4u && len >= 3u) {
        cn_pk4++;
        if (buf[1] != 0x0Eu && buf[1] != 0x0Fu) { // command results are not interesting here: anything else is shown
            cn_last_t = 4;
            cn_last_e = buf[1];
            cn_last_s = (buf[1] == 0x3Eu && len >= 4u) ? buf[3] : 0xFFu;
        }
    } else if (buf[0] == 2u) {
        cn_pk2++;
    } else {
        cn_pk_other++;
        cn_last_t = buf[0];
        cn_last_e = 0xFF;
        cn_last_s = 0xFF;
    }
    if (buf[0] == 2u && len >= 5u) { // ACL data: handle and flags, length, data
        uint16_t hf = (uint16_t)(buf[1] | (buf[2] << 8)), dl = (uint16_t)(buf[3] | (buf[4] << 8));
        cn_acl_rx++;
        if (dl > len - 5u) {
            dl = (uint16_t)(len - 5u);
            cn_acl_bad++;
        }
#ifdef OZ_ATT
        if ((hf & 0xFFFu) == cn_handle) {
            oz_acl_rx(&gatt, (uint8_t)((hf >> 12) & 3u), buf + 5, dl);
        } else {
            cn_acl_bad++;
        }
#else
        (void)hf;
#endif
        return;
    }
    if (buf[0] != 4u || len < 3u) {
        return;
    }
    uint32_t evt = buf[1];
    if (evt == 0x3Eu && len >= 5u) { // LE meta event
        uint32_t sub = buf[3];
        cn_ev_n++;
        if (sub == 1u && len >= 22u) { // LE Connection Complete: status, handle, role, peer address type and address, interval, latency, timeout
            if (buf[4] == 0) {
                cn_handle = (uint32_t)(buf[5] | (buf[6] << 8)) & 0xFFFu;
                cn_role   = buf[7];
                cn_int    = (uint32_t)(buf[15] | (buf[16] << 8));
                cn_lat    = (uint32_t)(buf[17] | (buf[18] << 8));
                cn_to     = (uint32_t)(buf[19] | (buf[20] << 8));
                cn_conn_n++;
                cn_state = 1;
                cn_dl_tx = cn_dl_rx = cn_dl_ttx = cn_dl_trx = cn_phy_tx = cn_phy_rx = 0;
#ifdef OZ_ATT
                acl_reset();
#endif
            } else {
                cn_conn_fail++;
                cn_need_adv = 1;
            }
        } else if (sub == 7u && len >= 14u) { // LE Data Length Change: handle, max tx octets, max tx time, max rx octets, max rx time
            cn_dl_tx  = (uint32_t)(buf[6] | (buf[7] << 8));
            cn_dl_ttx = (uint32_t)(buf[8] | (buf[9] << 8));
            cn_dl_rx  = (uint32_t)(buf[10] | (buf[11] << 8));
            cn_dl_trx = (uint32_t)(buf[12] | (buf[13] << 8));
            cn_dl_n++;
        } else if (sub == 12u && len >= 9u) { // LE PHY Update Complete: status, handle, tx phy, rx phy
            cn_phy_st = buf[4];
            if (buf[4] == 0) {
                cn_phy_tx = buf[7];
                cn_phy_rx = buf[8];
            }
            cn_phy_n++;
        } else if (sub == 3u && len >= 13u) { // LE Connection Update Complete: status, handle, interval, latency, timeout
            if (buf[4] == 0) {
                cn_int = (uint32_t)(buf[7] | (buf[8] << 8));
                cn_lat = (uint32_t)(buf[9] | (buf[10] << 8));
                cn_to  = (uint32_t)(buf[11] | (buf[12] << 8));
                cn_upd_n++;
            }
        }
    } else if (evt == 0x05u && len >= 7u) { // Disconnection Complete: status, handle, reason
        if (buf[3] == 0) {
            cn_reason = buf[6];
            cn_disc_n++;
            cn_state    = 2;
            cn_handle   = 0xFFFFu;
            cn_need_adv = 1; // the main loop switches advertising on again
#ifdef OZ_ATT
            acl_reset();
#endif
        }
    } else if (evt == 0x13u && len >= 8u) { // Number of Completed Packets: count, then (handle, packets) pairs
        cn_ncp_n++;
#ifdef OZ_ATT
        acl_inflight = 0;
#endif
    }
}
#endif
#ifdef OZ_SLOW5
// The ROM's serial transport calls this with the packet to send: buf[0] = packet type (4 = event), buf[1] = event code, buf[2] = length,
// then the parameters. Command complete (0x0E): packets allowed, opcode (2 bytes), status. Command status (0x0F): status, packets,
// opcode. We take the result from it and tell the transport the packet was sent.
static void eif_write(const uint8_t *buf, uint32_t len, void (*cb)(void *), void *dummy) {
    h4_count++;
#ifdef OZ_CONN
    conn_packet(buf, len);
#endif
    if (len >= 7u && buf[0] == 4u) {
        uint32_t evt = buf[1], op = 0, status = 0xFF, id = 0;
        if (evt == 0x0Eu) {
            op     = buf[4] | ((uint32_t)buf[5] << 8);
            status = buf[6];
            id     = MSG_CMD_CMP;
        } else if (evt == 0x0Fu) {
            status = buf[3];
            op     = buf[5] | ((uint32_t)buf[6] << 8);
            id     = MSG_CMD_STATUS;
        }
        h4_last = (evt << 24) | (op << 8) | status;
        if (id && op == reply_op && !reply_got) {
            reply_st  = status;
            reply_got = id;
        }
    }
    cb(dummy); // transmission "done"
}
#endif

static const struct ke_hdl host_tbl[1] = {{0xFFFF, 0, (uint32_t)host_msg}}; // 0xFFFF = any message id
static const struct ke_desc host_desc  = {host_tbl, 0, 1, 1};

static void pump(void) {
#ifdef OZ_SLOW5
    REG(H4TL_ENV) = (uint32_t)eif_tab; // in case the ROM set its own table again
    if (OPT_HALF & 0x100u) {
        opt_fixed++;
        OPT_HALF &= (uint16_t)~0x100u;
    }
#endif
#ifdef OZ_IRQ_POLL
#ifdef OZ_SLOW6
    irq_service();
#else
    ROM_RWBLE_ISR(); // no radio interrupt: the ROM handler is called from here, between kernel runs (one thing at a time)
#endif
#endif
    ROM_RWIP_SCHEDULE();
#ifdef OZ_ATT
    acl_service();
#endif
    wdt_feed();
}

#ifdef OZ_SLOW4
// ---------------------------------------------------------------- fault capture (diagnostic v4)
//
// V (ROM disassembly): the ROM vector table (at address 0) sends NMI, hard fault, memory, bus and usage fault, PendSV, SysTick and every
// interrupt except the radio (0), UART 0/1 and the SVC entry to ONE routine, which masks interrupts and requests a system reset. So
// any fault, and any unexpected interrupt, looks like "the screen restarts". The core is a Cortex-M3 with a vector table offset
// register; the stock image itself moves the table to RAM, so the ROM does not depend on it being at 0. Here the table is copied to
// RAM and every entry that went to the reset routine (or to nothing) goes to our handler, which records what it can and then
// resets exactly as the ROM routine did.
#define FAULT_ADDR 0x1100DF80UL // 11 words below the stage marker (U: survives a reset like the marker does)
#define FAULT_MAGIC 0x544C4146UL // 'FALT'
static uint32_t vtab[64] __attribute__((aligned(256)));

__attribute__((used, noinline, noreturn)) void oz_fault_c(const uint32_t *frame, uint32_t exc_lr, uint32_t ipsr) {
    volatile uint32_t *r = (volatile uint32_t *)FAULT_ADDR;
    r[1]  = ipsr;
    r[2]  = frame[6];
    r[3]  = frame[5];
    r[4]  = REG(0xE000ED28UL); // CFSR
    r[5]  = REG(0xE000ED2CUL); // HFSR
    r[6]  = REG(0xE000ED38UL); // BFAR
    r[7]  = (uint32_t)frame;
    r[8]  = frame[7];          // stacked PSR
    r[9]  = REG(0xE000ED34UL); // MMFAR
    r[10] = exc_lr;
    r[0]  = FAULT_MAGIC;
    REG(0xE000ED0CUL) = 0x05FA0004UL | (REG(0xE000ED0CUL) & 0x700u); // system reset request, like the ROM routine
    __asm__ volatile("dsb");
    for (;;) {
    }
}
__attribute__((naked)) static void fault_entry(void) {
    __asm__ volatile("tst lr, #4\n\t"
                     "ite eq\n\t"
                     "mrseq r0, msp\n\t"
                     "mrsne r0, psp\n\t"
                     "mov r1, lr\n\t"
                     "mrs r2, ipsr\n\t"
                     "ldr r3, =oz_fault_c\n\t"
                     "bx r3\n\t"
                     ".ltorg\n\t");
}
static void vtab_install(void) {
    const volatile uint32_t *rom = (const volatile uint32_t *)0;
    for (uint32_t i = 0; i < 64u; i++) {
        uint32_t v = i < 38u ? rom[i] : 0u; // the ROM table has 38 words (16 exceptions, 22 interrupts)
        vtab[i]    = (i >= 2u && (v == 0u || v == 0x0000071BUL)) ? (uint32_t)fault_entry : v;
    }
#ifdef OZ_SLOW6
    vtab[16] = (uint32_t)irq_service; // interrupt 0 (the radio): count, then the ROM handler
#endif
    REG(0xE000ED08UL) = (uint32_t)vtab;
    __asm__ volatile("dsb\n\tisb");
}
static void uart_hex8(uint32_t v);
static int fault_report_start(void) { // at the start: show a record left by the previous run (then clear it); 1 = there was one
    volatile uint32_t *r = (volatile uint32_t *)FAULT_ADDR;
    if (r[0] != FAULT_MAGIC) {
        return 0;
    }
    uint32_t v[11];
    for (uint32_t i = 0; i < 11u; i++) {
        v[i] = r[i];
    }
    r[0] = 0;
    char t[28], *p;
    draw_row(0, "FAULT RECORDED", RED);
    p = put_str(t, "FAULT PC ");
    p = put_hex(p, v[2], 8);
    *p = 0;
    draw_row(1, t, WHITE);
    p = put_str(t, "LR ");
    p = put_hex(p, v[3], 8);
    p = put_str(p, " PSR ");
    p = put_hex(p, v[8], 8);
    *p = 0;
    draw_row(2, t, WHITE);
    p = put_str(t, "CFSR ");
    p = put_hex(p, v[4], 8);
    *p = 0;
    draw_row(3, t, WHITE);
    p = put_str(t, "HFSR ");
    p = put_hex(p, v[5], 8);
    *p = 0;
    draw_row(4, t, WHITE);
    p = put_str(t, "BFAR ");
    p = put_hex(p, v[6], 8);
    p = put_str(p, " MM ");
    p = put_hex(p, v[9], 4);
    *p = 0;
    draw_row(5, t, WHITE);
    p = put_str(t, "EXC ");
    p = put_dec(p, v[1] & 0x1FFu);
    p = put_str(p, " (3 HARD 4 MEM 5 BUS 6 USE)");
    *p = 0;
    draw_row(6, t, YELLOW);
    p = put_str(t, "SP ");
    p = put_hex(p, v[7], 8);
    p = put_str(p, " EXCLR ");
    p = put_hex(p, v[10], 4);
    *p = 0;
    draw_row(7, t, GREY);
    uart_puts("\r\nBEAC FAULT PC ");
    uart_hex8(v[2]);
    uart_puts(" LR ");
    uart_hex8(v[3]);
    uart_puts(" CFSR ");
    uart_hex8(v[4]);
    uart_puts(" HFSR ");
    uart_hex8(v[5]);
    uart_puts(" BFAR ");
    uart_hex8(v[6]);
    uart_puts(" EXC ");
    uart_hex8(v[1]);
    uart_puts("\r\n");
    delay_ms(10000);
    lcd_fill(0, 0, W, H, BLACK);
    return 1;
}
#endif

// ---------------------------------------------------------------- HCI commands to the controller

// Sends one HCI command through the ROM's command entry (the one its serial transport uses) and waits up to 500 ms for the result
// message. Returns 1 when a result with status 0 arrived. *msg and *st always hold what was seen (0 / 0xFF: nothing).
static int hci_cmd(uint16_t opcode, const void *params, uint32_t n, uint32_t *msg, uint32_t *st) {
    reply_got = 0;
    reply_op  = opcode;
    ROM_HCI_CMD_RECEIVED(opcode, n, params);
    uint32_t t0 = cyc();
    while (!reply_got && cyc() - t0 < 500u * CPU_MHZ * 1000u) {
        pump();
    }
    *msg = reply_got;
    *st  = reply_got ? reply_st : 0xFF;
    return reply_got && !reply_st;
}

#ifdef OZ_SLOW4
// The same command in announced sub-steps (4 build, 5 send, 6 wait, 7 parse), each held 3.5 s with the backlight code, the wait with a timeout.
// The reply is usually handled during the hold of the "send" step (the kernel is served while holding); the wait step then finds it ready.
static int hci_cmd_x(uint32_t stage_idx, uint16_t opcode, const void *params, uint32_t n, uint32_t *msg, uint32_t *st, const char *what) {
    uint32_t g = stage_idx + 7u;
    step2(stage_idx, g, 4, g, "CMD BUILD");
    reply_got = 0;
    reply_op  = opcode;
    step2(stage_idx, g, 5, g, "CMD SEND");
    ROM_HCI_CMD_RECEIVED(opcode, n, params);
    step2(stage_idx, g, 6, g, "CMD WAIT");
    uint32_t t0 = cyc();
    while (!reply_got && cyc() - t0 < 500u * CPU_MHZ * 1000u) {
        pump();
    }
    if (!reply_got) {
        halt_diag(what); // "HCI WAIT TIMEOUT <command>"
    }
    step2(stage_idx, g, 7, g, "CMD PARSE");
#ifdef OZ_SLOW6
    if (stage_idx >= 3u && stage_idx <= 6u) {
        res_kind[stage_idx - 3u] = reply_got == MSG_CMD_CMP ? 'C' : 'S';
        res_st[stage_idx - 3u]   = (uint8_t)reply_st;
    }
    uart_puts("BEAC RES ");
    uart_hex8(opcode);
    uart_puts(reply_got == MSG_CMD_CMP ? " COMPLETE " : " STATUS ");
    uart_hex8(reply_st);
    uart_puts("\r\n");
#endif
    *msg = reply_got;
    *st  = reply_st;
    return !reply_st;
}
#define HCI_CMD(si, op, p, n, m, s, what) hci_cmd_x(si, op, p, n, m, s, what)
#else
#define HCI_CMD(si, op, p, n, m, s, what) hci_cmd(op, p, n, m, s)
#endif

// ---------------------------------------------------------------- the image

static uint32_t jt_diff;     // words of the ROM's copy of our header that differ from the header (information)
static uint32_t em_need;     // bytes of exchange memory the controller needs

static void uart_hex8(uint32_t v) {
    char t[10];
    *put_hex(t, v, 8) = 0;
    uart_puts(t);
}

static void dump_log(void) {
    uart_puts("BEAC msgs=");
    uart_hex8(rx_total);
    uart_puts("\r\n");
    uint32_t n = rx_total > RXLOG ? RXLOG : rx_total;
    for (uint32_t i = 0; i < n; i++) {
        const struct rxm *m = &rxlog[(rx_total - n + i) % RXLOG];
        char t[40], *p = put_str(t, "BEAC MSG ");
        p = put_hex(p, m->id, 4);
        *p++ = ' ';
        p = put_hex(p, m->src, 4);
        *p++ = ' ';
        p = put_hex(p, m->dest, 4);
        *p++ = ' ';
        for (int k = 0; k < 4; k++) {
            p = put_hex(p, m->p[k], 2);
        }
        p = put_str(p, "\r\n");
        *p = 0;
        uart_puts(t);
    }
}

__attribute__((noreturn)) static void finish(const char *msg, uint16_t colour) {
    status_row(msg, colour);
    uart_puts("BEAC RESULT ");
    uart_puts(msg);
    uart_puts("\r\n");
    dump_log();
#ifdef OZ_QUIET
    int serve = pump_hook != 0; // the controller runs: keep serving it after the result is shown
#endif
    pump_hook = 0;
    REG(MARK_ADDR) = 0; // finished (the marker is cleared only when we get here)
    if (wdt_disarm()) {
        uart_puts("BEAC watchdog off\r\n");
    }
    for (;;) {
        wdt_feed(); // only does something if the watchdog is still on
#ifdef OZ_QUIET
        if (serve) {
            ROM_RWIP_SCHEDULE();
            delay_ms(10);
            continue;
        }
#endif
        delay_ms(1000);
    }
}

__attribute__((noreturn)) static void fail(uint32_t stage_idx) {
    char line[27], *p = put_str(line, "RESULT: FAIL AT STAGE ");
    p = put_dec(p, stage_idx + 1u);
    *p = 0;
    finish(line, RED);
}

#ifdef OZ_SLOW6
static uint32_t native_clock(void) {
    uint32_t t[2], pm = irq_off();
    ROM_RWIP_TIME_GET(t);
    irq_restore(pm);
    return t[0];
}
static char *put_kv(char *p, const char *k, uint32_t v) { // "K nnnnn" with the number at most 5 digits
    p = put_str(p, k);
    return put_dec_w(p, v > 99999u ? 99999u : v, 0);
}
#define MON_SECS 180u // at least 120 s of advertising (U: whether a scanner sees it)
static uint32_t mon_secs, mon_clk, mon_dclk, mon_dirq;
// Draw ONE row of the monitor from the values taken once a second (the caller draws one row per loop pass; draw_row_p serves the
// controller between characters, so no pass keeps it waiting for more than a few ms).
__attribute__((unused)) static void monitor_row(uint32_t r) {
    char t[34], *p;
    switch (r) {
    case 0:
        p = put_kv(put_str(t, "ADV "), "", mon_secs);
        p = put_str(p, " S ");
#ifdef OZ_RF_TABLE_HEADER
        p = put_str(p, "RF TABLE: LOADED");
#else
        p = put_str(p, "RF TABLE: NO");
#endif
        *p = 0;
        draw_row_p(0, t, YELLOW);
        break;
    case 1:
        p = put_str(t, "CLK ");
        p = put_hex(p, mon_clk, 7);
        p = put_kv(p, " D ", mon_dclk);
        *p = 0;
        draw_row_p(1, t, mon_dclk ? GREEN : RED);
        break;
    case 2:
        p = put_kv(put_str(t, "IRQ "), "", irq_total);
        p = put_kv(p, " D ", mon_dirq);
        p = put_str(p, " M ");
        p = put_hex(p, irq_seen, 4);
        *p = 0;
        draw_row_p(2, t, irq_total ? GREEN : RED);
        break;
    case 3:
    case 4:
    case 5: {
        static const uint8_t rows[3][4] = {{0, 1, 2, 3}, {5, 6, 7, 9}, {10, 11, 12, 8}};
        p = t;
        for (uint32_t k = 0; k < 4u; k++) {
            *p++ = 'B';
            p    = put_dec_w(p, rows[r - 3u][k], 0);
            p    = put_kv(p, ":", irq_bit[rows[r - 3u][k]]);
            *p++ = ' ';
        }
        *p = 0;
        draw_row_p(r, t, WHITE);
        break;
    }
    case 6:
        p = put_kv(put_str(t, "MSG "), "", rx_total);
        *p++ = ' ';
        for (uint32_t k = 0; k < 4u; k++) {
            *p++ = res_kind[k] ? (char)res_kind[k] : '-';
            p    = put_hex(p, res_st[k], 2);
            *p++ = ' ';
        }
        *p = 0;
        draw_row_p(6, t, WHITE);
        break;
    case 7:
        p = put_str(t, "C0 ");
        p = put_hex(p, REG(BLE_CORE), 8);
        p = put_str(p, " IE ");
        p = put_hex(p, REG(BLE_CORE + 0x0C), 4);
        *p = 0;
        draw_row_p(7, t, GREY);
        break;
    case 8:
        p = put_str(t, "ST ");
        p = put_hex(p, REG(BLE_CORE + 0x10), 4);
        p = put_str(p, " SLP ");
        p = put_hex(p, *(volatile uint8_t *)0x11000B9EUL & 1u, 1);
        p = put_kv(p, " H4 ", h4_count);
        *p = 0;
        draw_row_p(8, t, GREY);
        break;
    default:
        p = put_str(t, "OPT ");
        p = put_hex(p, OPT_HALF, 4);
        p = put_kv(p, " FIX ", opt_fixed);
        p = put_kv(p, " RT ", rtos_calls);
        *p = 0;
        draw_row_p(9, t, GREY);
        break;
    }
}
#endif

#ifdef OZ_CONN
static char *put_state(char *p) {
    return put_str(p, cn_state == 1u ? "CONNECTED" : cn_state == 2u ? "DISCONNECTED" : "ADVERTISING");
}
// One row of the connection screen (the main loop draws one row per 100 ms, so the controller is served all the time).
#ifdef OZ_DIAG
static void diag_row(uint32_t r) {
    char t[34], *p;
    switch (r) {
    case 0:
        p = put_str(t, "DIAG ");
#ifdef OZ_RF_MASKS
        p = put_str(p, "TABLE M ");
        p = put_str(p, oz_mask_label[0]);
#elif defined(OZ_RF_TABLE_HEADER)
        p = put_str(p, "RF TABLE: LOADED");
#else
        p = put_str(p, "RF TABLE: NO");
#endif
#ifdef OZ_RF_CAL_HEADER
        p = put_str(p, " S2");
#elif defined(OZ_RFSTEP)
        p = put_str(p, " S1");
#endif
        *p = 0;
        draw_row_p(0, t, WHITE);
        break;
    case 1:
        p = put_state(t);
        if (cn_state == 1u) {
            p = put_kv(p, " H ", cn_handle);
        } else if (cn_state == 2u) {
            p = put_str(p, " R ");
            p = put_hex(p, cn_reason, 2);
        }
#ifdef OZ_OWN_RANDOM
        p = put_str(p, " RND I");
#else
        p = put_str(p, " PUB I");
#endif
        p = put_dec_w(p, (uint32_t)(OZ_ADV_INT * 5u / 8u), 0);
        *p = 0;
        draw_row_p(1, t, cn_state == 1u ? GREEN : cn_state == 2u ? RED : YELLOW);
        break;
    case 2:
        p = put_kv(put_str(t, "C"), " ", cn_conn_n);
        p = put_kv(p, " D ", cn_disc_n);
        p = put_kv(p, " A ", cn_adv_n);
        p = put_kv(p, " F ", cn_conn_fail);
#ifdef OZ_RFSTEP
        p = put_str(p, " K");
        p = put_hex(p, cal_a, 2);
        p = put_hex(p, cal_b, 2);
        p = put_hex(p, cal_c, 2);
#endif
        *p = 0;
        draw_row_p(2, t, WHITE);
        break;
    case 3: // the last event that was not a command result: type, code, LE subevent, how many events in all
        p = put_str(t, "LAST T");
        p = put_hex(p, cn_last_t, 1);
        p = put_str(p, " E");
        p = put_hex(p, cn_last_e, 2);
        p = put_str(p, " S");
        p = put_hex(p, cn_last_s, 2);
        p = put_kv(p, " #", cn_ev_n);
        *p = 0;
        draw_row_p(3, t, cn_last_t ? YELLOW : GREY);
        break;
    case 4: { // what the controller stored as its event masks (ROM RAM 0x11000820: eight bytes, then page 2, then the LE mask)
        const volatile uint8_t *m = (const volatile uint8_t *)0x11000820UL;
        p = put_str(t, "M ");
        for (uint32_t k = 0; k < 8u; k++) {
            p = put_hex(p, m[7u - k], 2);
        }
        p = put_str(p, " L");
        p = put_hex(p, m[16], 2);
        *p = 0;
        draw_row_p(4, t, GREY);
        break;
    }
    case 5:
        p = put_str(t, "MSK ");
        for (uint32_t k = 0; k < 2u; k++) {
            *p++ = cn_mask_kind[k] ? (char)cn_mask_kind[k] : '-';
            p    = put_hex(p, cn_mask_st[k], 2);
            *p++ = ' ';
        }
        p = put_str(p, "SR ");
        *p++ = cn_sr_kind ? (char)cn_sr_kind : '-';
        p    = put_hex(p, cn_sr_st, 2);
#ifdef OZ_OWN_RANDOM
        p = put_str(p, " RA ");
        *p++ = cn_ra_kind ? (char)cn_ra_kind : '-';
        p    = put_hex(p, cn_ra_st, 2);
#endif
        *p = 0;
        draw_row_p(5, t, WHITE);
        break;
    default: { // radio interrupt bits: 1 = receive, 2 = event end, 4 = error, 3, 5, 6 ..., counted by the entry in the vector table
        static const uint8_t b[4][3] = {{1, 2, 4}, {3, 5, 6}, {0, 7, 8}, {9, 10, 11}};
        p = t;
        for (uint32_t k = 0; k < 3u; k++) {
            *p++ = 'B';
            p    = put_dec_w(p, b[r - 6u][k], 0);
            p    = put_kv(p, ":", irq_bit[b[r - 6u][k]]);
            *p++ = ' ';
        }
        *p = 0;
        draw_row_p(r, t, r == 6u ? GREEN : GREY);
        break;
    }
    }
}
#endif
__attribute__((unused)) static void conn_row(uint32_t r) {
    char t[34], *p;
    switch (r) {
    case 0:
        p = put_str(t,
#ifdef OZ_ATT
                    "ECHO "
#else
                    "CONN "
#endif
        );
#ifdef OZ_RF_TABLE_HEADER
        p = put_str(p, "RF TABLE: LOADED");
#else
        p = put_str(p, "RF TABLE: NO");
#endif
        *p = 0;
        draw_row_p(0, t, WHITE);
        break;
    case 1:
        p = put_state(t);
        if (cn_state == 1u) {
            p = put_kv(p, " H ", cn_handle);
        } else if (cn_state == 2u) {
            p = put_str(p, " R ");
            p = put_hex(p, cn_reason, 2);
        }
        *p = 0;
        draw_row_p(1, t, cn_state == 1u ? GREEN : cn_state == 2u ? RED : YELLOW);
        break;
    case 2:
        p = put_kv(put_str(t, "C"), " ", cn_conn_n);
        p = put_kv(p, " D ", cn_disc_n);
        p = put_kv(p, " A ", cn_adv_n);
        p = put_kv(p, " F ", cn_conn_fail);
        *p = 0;
        draw_row_p(2, t, WHITE);
        break;
    case 3:
        p = put_kv(put_str(t, "INT "), "", cn_int);
        p = put_kv(p, " LAT ", cn_lat);
        p = put_kv(p, " TO ", cn_to);
        *p = 0;
        draw_row_p(3, t, GREY);
        break;
    case 4:
        p = put_kv(put_str(t, "EV "), "", cn_ev_n);
        p = put_kv(p, " UPD ", cn_upd_n);
        p = put_kv(p, " NCP ", cn_ncp_n);
        *p = 0;
        draw_row_p(4, t, WHITE);
        break;
    case 5:
        p = put_kv(put_str(t, "ACL RX "), "", cn_acl_rx);
#ifdef OZ_ATT
        p = put_kv(p, " TX ", cn_acl_tx);
#endif
        p = put_kv(p, " BAD ", cn_acl_bad);
        *p = 0;
        draw_row_p(5, t, WHITE);
        break;
#ifdef OZ_ATT
    case 6:
        p = put_kv(put_str(t, "ATT Q "), "", gatt.att_req);
        p = put_kv(p, " R ", gatt.att_rsp);
        p = put_kv(p, " E ", gatt.att_err);
        *p = 0;
        draw_row_p(6, t, WHITE);
        break;
    case 7:
        p = put_kv(put_str(t, "RXB "), "", gatt.rx_bytes);
        p = put_kv(p, " TXB ", gatt.tx_bytes);
        p = put_kv(p, " L ", gatt.last_len);
        *p = 0;
        draw_row_p(7, t, GREEN);
        break;
    case 8:
        p = put_kv(put_str(t, "WR "), "", gatt.writes);
        p = put_kv(p, " NTF ", gatt.notifs);
        p = put_kv(p, " CCC ", gatt.ccc_tx);
        p = put_kv(p, " ER ", cn_errors + tx_drop + ncp_to + gatt.l2_bad);
        *p = 0;
        draw_row_p(8, t, WHITE);
        break;
#else
    case 6:
    case 7:
    case 8:
        draw_row_p(r, "NO ATT LAYER IN THIS IMAGE", GREY);
        break;
#endif
    default:
        p = put_kv(put_str(t, "IRQ "), "", irq_total);
        p = put_str(p, " MSK ");
        for (uint32_t k = 0; k < 2u; k++) {
            *p++ = cn_mask_kind[k] ? (char)cn_mask_kind[k] : '-';
            p    = put_hex(p, cn_mask_st[k], 2);
            *p++ = ' ';
        }
#ifdef OZ_ATT
        p = put_str(p, rd_cb ? "RD" : "--"); // RD: the ROM's transport is waiting for bytes from us
#endif
        *p = 0;
        draw_row_p(9, t, GREY);
        break;
    }
}
#ifdef OZ_AUTH
// ---- the authenticated link (oz_auth.h): GATT writes to RX are chunks, TX notifications are chunks; the screen shows the state of the link
static struct oza oza;
static uint8_t    auth_kid[2];
static void auth_on_rx(void *ctx, const uint8_t *p, uint16_t n) {
    (void)ctx;
    oza_rx_chunk(&oza, p, n);
}
static int auth_notify(void *ctx, const uint8_t *p, uint16_t n) {
    (void)ctx;
    if (txq_w - txq_r + 2u >= TXQ) { // keep room: the ATT layer's own answers share the queue
        return 0;
    }
    return oz_notify(&gatt, p, n);
}
static char *put_2d(char *p, uint32_t v) {
    *p++ = (char)('0' + (v / 10u) % 10u);
    *p++ = (char)('0' + v % 10u);
    return p;
}
#ifdef OZ_SPEED
extern uint32_t __bss_end[];
static uint32_t fast_dle_done, fast_st_dl, fast_st_ctl, fast_stk;
static uint32_t auth_clk(void) { return cyc(); }
static void speed_row(uint32_t r) {
    char t[34], *p;
    switch (r) {
    case 2:
        p = put_kv(put_str(t, "INT "), "", cn_int);
        p = put_kv(p, " LAT ", cn_lat);
        p = put_kv(p, " TO ", cn_to);
        break;
    case 3:
        p = put_kv(put_str(t, "MTU "), "", gatt.mtu);
        p = put_kv(p, " DLE T ", cn_dl_tx);
        p = put_kv(p, " R ", cn_dl_rx);
        break;
    case 4:
        p = put_kv(put_str(t, "PHY T "), "", cn_phy_tx);
        p = put_kv(p, " R ", cn_phy_rx);
        p = put_kv(p, " EV ", cn_dl_n);
        break;
    case 5:
        p = put_hex(put_str(t, "CPU RES "), gatt.cpu_res, 2);
        p = put_kv(p, " SENT ", gatt.cpu_sent);
        p = put_hex(put_str(p, " ST "), fast_st_ctl, 2);
        break;
    case 6:
        p = put_kv(put_str(t, "AUTH "), "", oza.auth_ok);
        p = put_kv(p, " FRM ", oza.frames_ok);
        p = put_kv(p, " BAD ", oza.frames_bad + oza.pre_auth);
        break;
    case 7:
        p = put_kv(put_str(t, "MSG "), "", oza.msgs);
        p = put_kv(p, " RX ", oza.rx_bytes);
        p = put_kv(p, " TX ", oza.tx_bytes);
        break;
    case 8:
        p = put_kv(put_str(t, "FIFO PK "), "", oza.f_peak);
        p = put_kv(p, " DROP ", oza.ring_drop);
        p = put_kv(p, " US ", oza.cost_n ? oza.cost_sum / oza.cost_n / CPU_MHZ : 0u);
        break;
    default:
        p = put_kv(put_str(t, "STK "), "", fast_stk);
        p = put_kv(p, " CH ", oza.ch);
        p = put_kv(p, " BAD ", oza.chunk_bad);
        p = put_hex(put_str(p, " DR "), cn_reason, 2);
        break;
    }
    *p = 0;
    draw_row_p(r, t, WHITE);
}
#endif
static void auth_row(uint32_t r, uint32_t now) {
    char t[34], *p;
    uint16_t col = WHITE;
#ifdef OZ_SPEED
    if (r >= 2u) {
        speed_row(r);
        return;
    }
#endif
    switch (r) {
    case 0:
        p = put_str(t, "OZ AUTH V1 KEY ");
        p = put_hex(p, (uint32_t)auth_kid[0] << 8 | auth_kid[1], 4);
#ifdef OZ_SPEED
        p = put_str(p, " FAST");
#endif
        break;
    case 1:
        if (oza_lock_left(&oza, now)) {
            p   = put_kv(put_str(t, "LOCKED OUT "), "", oza_lock_left(&oza, now));
            p   = put_str(p, "S");
            col = RED;
        } else if (!oza.connected) {
            p = put_str(t, cn_state == 2u ? "DISCONNECTED" : "ADVERTISING");
            col = YELLOW;
        } else if (oza.z.open) {
            p   = put_str(t, "AUTHENTICATED");
            col = GREEN;
        } else {
            p   = put_str(t, oza.hello_sent ? "HELLO SENT, WAIT OPEN" : "LINK UP, WAIT NOTIFY");
            col = YELLOW;
        }
        break;
    case 2:
        p = put_kv(put_str(t, "AUTH OK "), "", oza.auth_ok);
        p = put_kv(p, " FAIL ", oza.auth_fail);
        break;
    case 3:
        p = put_kv(put_str(t, "FRM OK "), "", oza.frames_ok);
        p = put_kv(p, " BAD ", oza.frames_bad);
        p = put_kv(p, " RPL ", oza.replays);
        break;
    case 4:
        p = put_kv(put_str(t, "PRE-AUTH DROP "), "", oza.pre_auth);
        p = put_kv(p, " LOCK ", oza.locks);
        break;
    case 5:
        p = put_kv(put_str(t, "MSG "), "", oza.msgs);
        p = put_kv(p, " RX ", oza.rx_bytes);
        p = put_kv(p, " TX ", oza.tx_bytes);
        break;
    case 6:
        if (oza.have_cmd) {
            p = put_hex(put_str(t, "LAST CMD "), oza.last_cmd, 2);
            p = put_str(p, oza.last_res == 0 ? " OK" : oza.last_res == OZA_S_REFUSED ? " REFUSED" : " ARGS");
            p = put_kv(p, " REF ", oza.refused);
        } else {
            p = put_str(t, "LAST CMD NONE");
        }
        break;
    case 7:
        if (oza.time_set) {
            p    = put_dec_w(put_str(t, "T "), oza.t_year, 4);
            *p++ = '-';
            p    = put_2d(p, oza.t_mo);
            *p++ = '-';
            p    = put_2d(p, oza.t_d);
            *p++ = ' ';
            p    = put_2d(p, oza.t_h);
            *p++ = ':';
            p    = put_2d(p, oza.t_mi);
            *p++ = ':';
            p    = put_2d(p, oza.t_s);
        } else {
            p = put_str(t, "TIME NOT SET");
        }
        break;
    case 8:
        p = put_str(t, "TOAST ");
        p = put_str(p, oza.toast[0] ? oza.toast : "-");
        break;
    default:
        p = put_kv(put_str(t, "CH BAD "), "", oza.chunk_bad + oza.ring_drop);
        p = put_kv(p, " C ", oza.conn_n);
        p = put_kv(p, " DR ", cn_reason);
        break;
    }
    *p = 0;
    draw_row_p(r, t, col);
}
__attribute__((noreturn)) static void auth_main(void) {
    static const uint8_t one = 1;
    uint32_t             msg, st;
    lcd_fill(0, 0, W, H, BLACK);
    cn_state  = 0;
    cn_handle = 0xFFFFu;
    cn_adv_n  = 1;
    if (!rd_cb) {
        ROM_H4TL_START(H4TL_ENV);
    }
    {
        uint8_t    t[32];
        ozw_hmac_t m;
        ozw_hmac_begin(&m, oz_auth_key, OZW_KEY);
        ozw_hmac_add(&m, (const uint8_t *)"OZW1 keyid", 10);
        ozw_hmac_end(&m, t);
        auth_kid[0] = t[0];
        auth_kid[1] = t[1];
    }
    oza_init(&oza, oz_auth_key, auth_notify, 0);
    gatt.on_rx = auth_on_rx;
#ifdef OZ_SPEED
    oza.clk        = auth_clk;
    oza.cyc_per_us = CPU_MHZ;
    {
        volatile uint32_t *q = (volatile uint32_t *)(uint32_t)__bss_end;
        uint32_t           sp;
        __asm__ volatile("mov %0, sp" : "=r"(sp));
        for (; (uint32_t)q < sp - 256u; q++) { // paint the free stack, to see later how deep it was used
            *q = 0xA5A5A5A5u;
        }
    }
#endif
    uint32_t t0 = cyc(), row = 0, ms = 0, ms_c = cyc(), seen_conn = cn_conn_n;
    for (;;) {
        pump();
        uint32_t d = cyc() - ms_c, whole = d / (CPU_MHZ * 1000u); // a monotonic millisecond clock
        ms += whole;
        ms_c += whole * (CPU_MHZ * 1000u);
        if (cn_conn_n != seen_conn) { // a new connection
            seen_conn = cn_conn_n;
            if (oza.connected) {
                oza_disconnected(&oza);
            }
            (void)oza_connect(&oza, ms);
#ifdef OZ_SPEED
            fast_dle_done = 0;
#endif
        }
        if (cn_state != 1u && oza.connected) {
            oza_disconnected(&oza);
        }
        if (oza.connected && !oza.hello_sent && !oza.locked && (gatt.ccc_tx & 1u)) {
            oza_hello(&oza, ms, cyc() ^ (irq_total << 8) ^ cn_pk4);
        }
        oza.ch = gatt.mtu - 3u > OZA_CH_MAX ? OZA_CH_MAX : (uint16_t)(gatt.mtu - 3u);
#ifdef OZ_SPEED
        if (oza.connected && cn_state == 1u && !fast_dle_done && ms - oza.t_conn > 300u) { // ask for the long link-layer packets once per connection
            uint8_t dl[6] = {(uint8_t)cn_handle, (uint8_t)(cn_handle >> 8), (uint8_t)OZ_CFG_BUF, 0, 0x48, 0x08};
            fast_dle_done = 1;
            (void)hci_cmd(0x2022, dl, 6, &msg, &st);
            fast_st_dl = st;
        }
        if (oza.ctl_op && cn_state == 1u) {
            uint8_t op = oza.ctl_op, hp[8] = {(uint8_t)cn_handle, (uint8_t)(cn_handle >> 8)};
            oza.ctl_op = 0;
            if (op == OZA_C_CONNPARAMS) {
                oz_l2_conn_update(&gatt, oza.ctl_arg[0], oza.ctl_arg[1], oza.ctl_arg[2], oza.ctl_arg[3]);
            } else if (op == OZA_C_DATALEN) {
                hp[2] = (uint8_t)oza.ctl_arg[0];
                hp[3] = (uint8_t)(oza.ctl_arg[0] >> 8);
                hp[4] = (uint8_t)oza.ctl_arg[1];
                hp[5] = (uint8_t)(oza.ctl_arg[1] >> 8);
                (void)hci_cmd(0x2022, hp, 6, &msg, &st);
                fast_st_ctl = st;
            } else if (op == OZA_C_PHY) {
                hp[2] = 0;                           // all_phys: both directions are named
                hp[3] = (uint8_t)oza.ctl_arg[0];     // tx phys mask
                hp[4] = (uint8_t)oza.ctl_arg[0];     // rx phys mask
                (void)hci_cmd(0x2032, hp, 7, &msg, &st);
                fast_st_ctl = st;
            }
        }
        if (!fast_stk || ((ms >> 8) & 7u) == 0) { // stack depth: first word below the top that is no longer the paint
            volatile uint32_t *q = (volatile uint32_t *)(uint32_t)__bss_end;
            while (q[0] == 0xA5A5A5A5u && (uint32_t)q < 0x11005B00UL) {
                q++;
            }
            fast_stk = 0x11005C00UL - (uint32_t)q;
        }
        oza.info[0]  = (uint16_t)cn_int;
        oza.info[1]  = (uint16_t)cn_lat;
        oza.info[2]  = (uint16_t)cn_to;
        oza.info[3]  = (uint16_t)gatt.mtu;
        oza.info[4]  = (uint16_t)cn_dl_tx;
        oza.info[5]  = (uint16_t)cn_dl_rx;
        oza.info[6]  = (uint16_t)(cn_phy_tx << 8 | cn_phy_rx);
        oza.info[7]  = (uint16_t)(gatt.cpu_res << 8 | gatt.cpu_sent);
        oza.info[8]  = (uint16_t)fast_stk;
        oza.info[9]  = (uint16_t)cn_dl_ttx;
        oza.info[10] = (uint16_t)cn_dl_trx;
#endif
        oza_poll(&oza, ms);
        if (oza.want_disc && cn_state == 1u) { // hang up (reason 0x13: remote user terminated)
            uint8_t dc[3] = {(uint8_t)cn_handle, (uint8_t)(cn_handle >> 8), 0x13};
            oza.want_disc = 0;
            (void)hci_cmd(0x0406, dc, 3, &msg, &st);
        }
        if (cn_need_adv) {
            cn_need_adv = 0;
            if (hci_cmd(0x200A, &one, 1, &msg, &st)) {
                cn_adv_n++;
                if (cn_state == 2u) {
                    cn_state = 0;
                }
            } else {
                cn_errors++;
                cn_need_adv = 1;
            }
        }
        if (cyc() - t0 >= CPU_MHZ * 100000u) {
            auth_row(row, ms);
            row = row >= 9u ? 0u : row + 1u;
            t0  = cyc();
        }
    }
}
#endif
__attribute__((noreturn, unused)) static void conn_main(void) {
    static const uint8_t one = 1;
    uint32_t msg, st;
    lcd_fill(0, 0, W, H, BLACK);
    cn_state  = 0;
    cn_handle = 0xFFFFu;
    cn_adv_n  = 1; // advertising was switched on in stage 7
    uint32_t t0 = cyc(), row = 0;
#ifdef OZ_ATT
    if (!rd_cb) { // the transport should be waiting for its next packet; if the earlier commands disturbed that, ask again
        ROM_H4TL_START(H4TL_ENV);
    }
#endif
    for (;;) {
        pump();
        if (cn_need_adv) { // after a disconnect (or a failed connection) the controller does not advertise any more: switch it on again
            cn_need_adv = 0;
            if (hci_cmd(0x200A, &one, 1, &msg, &st)) {
                cn_adv_n++;
                if (cn_state == 2u) {
                    cn_state = 0; // the reason of the last disconnect stays in the counters row
                }
            } else {
                cn_errors++;
                cn_need_adv = 1;
            }
        }
        if (cyc() - t0 >= CPU_MHZ * 100000u) {
#ifdef OZ_DIAG
            diag_row(row);
#else
            conn_row(row);
#endif
            row = row >= 9u ? 0u : row + 1u;
            t0  = cyc();
        }
    }
}
#endif

#ifdef OZ_BISECT
// ---- table bisection image: cycles through the masks of rf_mask_cfg.h, OZ_RFWIN seconds each, and records per window what the receiver did.
// Window 0 must be the full table. Between windows: disconnect, apply the next mask to the radio block, switch advertising off and on.
static uint32_t bi_b1[8], bi_b4[8], bi_c[8], bi_a[8], bi_acl[8];
#ifndef OZ_BISRESET
static uint32_t bi_win;
#endif
static uint32_t bi_left;
static void bisect_row(uint32_t r) {
    char t[34], *p;
    if (r == 0) {
        p = put_str(t, "RF TABLE: MASKED ");
        if (bi_win >= OZ_NMASK) {
#ifdef OZ_BISRESET
            p = put_str(t, "DONE: ALL WINDOWS RAN");
#else
            p = put_str(t, "DONE: FULL TABLE ACTIVE");
#endif
        } else {
            p = put_kv(p, "W", bi_win + 1u);
            p = put_kv(p, "/", OZ_NMASK);
            p = put_kv(p, " ", bi_left);
        }
        *p = 0;
        draw_row_p(0, t, WHITE);
    } else if (r == 1) {
        if (bi_win >= OZ_NMASK) {
#ifdef OZ_BISRESET
            uint32_t mx = 0;
            for (uint32_t q = 0; q < OZ_NMASK; q++) {
                uint32_t d = BISW(4 + 5u * q + 4) >> 24;
                mx = d > mx ? d : mx;
            }
            p = put_kv(put_str(t, "NEUTRAL DIFF MAX"), " ", mx);
#else
            p = put_state(t);
#endif
        } else if (cn_state == 1u) { // what this window is doing, so nothing from the previous window is mistaken for its result
            p = put_kv(put_str(t, "W"), "", bi_win + 1u);
            p = put_str(p, " CONNECTED");
        } else {
            p = put_kv(put_str(t, "W"), "", bi_win + 1u);
            p = put_str(p, " WAITING FOR CONN DR");
            p = put_hex(p, cn_reason, 2);
        }
        *p = 0;
        draw_row_p(1, t, cn_state == 1u ? GREEN : YELLOW);
    } else if (r - 2u < OZ_NMASK) {
        uint32_t k = r - 2u;
        p = t;
        *p++ = bi_win == k ? '>' : ' ';
        p = put_dec_w(p, k + 1u, 0);
        *p++ = ' ';
        p = put_str(p, oz_mask_label[k]);
        p = put_kv(p, " R", bi_b1[k]);
        p = put_kv(p, " E", bi_b4[k]);
        p = put_kv(p, " C", bi_c[k]);
        p = put_kv(p, " A", bi_a[k]);
        *p = 0;
#ifdef OZ_BISRESET
        uint32_t fl = BISW(4 + 5u * k + 4);
        if ((fl & 1u) && !(fl & 2u) && bi_win != k) {
            p = put_str(p, " NO RESULT");
            *p = 0;
        }
#endif
        draw_row_p(r, t, bi_win == k ? YELLOW : (bi_b1[k] || bi_c[k]) ? GREEN : RED);
    }
}
#ifdef OZ_BISRESET
// Start-up part: decide which window this start runs, show the final screen after the last one. Returns only for a window to run.
static char bis_banner[28];
static void bis_boot(void) {
    if (!bis_valid()) {
        for (uint32_t i = 0; i < 128u; i++) {
            BISW(i) = 0;
        }
        BISW(0) = BIS_MAGIC;
        bis_save();
    }
    bi_win = BISW(1);
    for (uint32_t k = 0; k < OZ_NMASK; k++) {
        bi_b1[k]  = BISW(4 + 5u * k);
        bi_b4[k]  = BISW(4 + 5u * k + 1);
        bi_c[k]   = BISW(4 + 5u * k + 2);
        bi_a[k]   = BISW(4 + 5u * k + 3);
    }
    if (bi_win >= OZ_NMASK) { // all windows have run: show everything and stay (no radio, no further reset); a later reset starts again at window 1
        lcd_fill(0, 0, W, H, BLACK);
        for (uint32_t r = 0; r < 10u; r++) {
            bisect_row(r);
        }
        BISW(0) = 0;
        for (;;) {
            delay_ms(1000);
        }
    }
    char *p = put_str(bis_banner, "BIS W");
    p = put_dec(p, bi_win + 1u);
    p = put_str(p, "/");
    p = put_dec(p, OZ_NMASK);
    p = put_str(p, " ");
    p = put_str(p, oz_mask_label[bi_win]);
    *p = 0;
    BISW(1) = bi_win + 1u; // the next start runs the next window, whatever happens in this one (no reset loop is possible)
    BISW(4 + 5u * bi_win + 4) = 1u;
    bis_save();
}
__attribute__((noreturn)) static void bisect_main(void) {
    static const uint8_t one = 1;
    uint32_t msg, st;
    (void)one; (void)msg; (void)st;
    lcd_fill(0, 0, W, H, BLACK);
    cn_state  = 0;
    cn_handle = 0xFFFFu;
    cn_adv_n  = 1;
    uint32_t k = bi_win, row = 0, t_draw = cyc();
    uint32_t b1 = irq_bit[1], b4 = irq_bit[4], c0 = cn_conn_n, a0 = 0;
#ifdef OZ_ATT
    a0 = gatt.att_req;
#endif
    uint32_t t_win = cyc(), secs = 0;
    while (secs < OZ_RFWIN) {
        pump();
        if (cn_need_adv) {
            cn_need_adv = 0;
            if (hci_cmd(0x200A, &one, 1, &msg, &st)) {
                cn_adv_n++;
                if (cn_state == 2u) {
                    cn_state = 0;
                }
            } else {
                cn_need_adv = 1;
            }
        }
        if (cyc() - t_win >= CPU_MHZ * 1000000u) {
            t_win += CPU_MHZ * 1000000u;
            secs++;
        }
        bi_left   = OZ_RFWIN - secs;
        bi_b1[k]  = irq_bit[1] - b1;
        bi_b4[k]  = irq_bit[4] - b4;
        bi_c[k]   = cn_conn_n - c0;
        bi_acl[k] = cn_acl_rx;
#ifdef OZ_ATT
        bi_a[k] = gatt.att_req - a0;
#endif
        if (cyc() - t_draw >= CPU_MHZ * 100000u) {
            bisect_row(row);
            row = row >= 9u ? 0u : row + 1u;
            t_draw = cyc();
        }
    }
    (void)a0;
    BISW(4 + 5u * k)     = bi_b1[k];
    BISW(4 + 5u * k + 1) = bi_b4[k];
    BISW(4 + 5u * k + 2) = bi_c[k];
    BISW(4 + 5u * k + 3) = bi_a[k];
    BISW(4 + 5u * k + 4) = (BISW(4 + 5u * k + 4) & 0xFF000000UL) | 3u | ((cn_state & 0xFFu) << 8) | ((cn_reason & 0xFFu) << 16);
    bis_save();
    draw_row(0, "WINDOW DONE: RESTARTING", WHITE);
    REG(MARK_ADDR) = 0; // a normal end: the next start must not report "previous run did not end"
    (void)wdt_disarm();
    __asm__ volatile("cpsid i");
    REG(0xE000ED0CUL) = 0x05FA0004UL | (REG(0xE000ED0CUL) & 0x700u); // the same system reset request as the fault handler and the ROM
    __asm__ volatile("dsb");
    for (;;) {
    }
}
#else
__attribute__((noreturn)) static void bisect_main(void) {
    static const uint8_t one = 1, zero = 0;
    uint32_t msg, st;
    lcd_fill(0, 0, W, H, BLACK);
    cn_state  = 0;
    cn_handle = 0xFFFFu;
    cn_adv_n  = 1;
    uint32_t row = 0, t_draw = cyc();
    for (bi_win = 0; bi_win <= OZ_NMASK; bi_win++) {
        uint32_t k = bi_win < OZ_NMASK ? bi_win : 0u; // after the last window the full table (mask 0) stays
        if (bi_win > 0) {
            if (cn_state == 1u) { // disconnect and wait up to 2 s
                uint8_t dc[3] = {(uint8_t)cn_handle, (uint8_t)(cn_handle >> 8), 0x13};
                (void)hci_cmd(0x0406, dc, 3, &msg, &st);
                uint32_t t1 = cyc();
                while (cn_state == 1u && cyc() - t1 < 2u * CPU_MHZ * 1000000u) {
                    pump();
                }
            }
            (void)hci_cmd(0x200A, &zero, 1, &msg, &st);
            cn_reason = 0; // the "last disconnect" shown is from this window only
            for (uint32_t t2 = cyc(); cyc() - t2 < 3u * CPU_MHZ * 1000000u;) { // 3 s of silence: the phone sees the device go away
                pump();
            }
            rf_apply_mask(k);
            (void)hci_cmd(0x200A, &one, 1, &msg, &st);
            cn_need_adv = 0;
        }
        uint32_t b1 = irq_bit[1], b4 = irq_bit[4], c0 = cn_conn_n, a0 = 0;
#ifdef OZ_ATT
        a0 = gatt.att_req;
#endif
        uint32_t t_win = cyc(), secs = 0;
        uint32_t win_s = bi_win < OZ_NMASK ? OZ_RFWIN : 0xFFFFFFFFu; // the last pass (full table) runs for ever
        while (secs < win_s) {
            pump();
            if (cn_need_adv) {
                cn_need_adv = 0;
                if (hci_cmd(0x200A, &one, 1, &msg, &st)) {
                    cn_adv_n++;
                    if (cn_state == 2u) {
                        cn_state = 0;
                    }
                } else {
                    cn_need_adv = 1;
                }
            }
            if (cyc() - t_win >= CPU_MHZ * 1000000u) {
                t_win += CPU_MHZ * 1000000u;
                secs++;
            }
            bi_left = bi_win < OZ_NMASK ? OZ_RFWIN - secs : 0;
            if (bi_win < OZ_NMASK) {
                bi_b1[bi_win]  = irq_bit[1] - b1;
                bi_b4[bi_win]  = irq_bit[4] - b4;
                bi_c[bi_win]   = cn_conn_n - c0;
                bi_acl[bi_win] = cn_acl_rx;
#ifdef OZ_ATT
                bi_a[bi_win] = gatt.att_req - a0;
#endif
            }
            if (cyc() - t_draw >= CPU_MHZ * 100000u) {
                bisect_row(row);
                row = row >= 9u ? 0u : row + 1u;
                t_draw = cyc();
            }
        }
        (void)a0;
    }
    for (;;) {
        pump();
    }
}
#endif
#endif

#ifdef OZ_RFSTEP
// ---- RF analog calibration sweep (option, docs 8.8). V: the stock start-up runs it once after the efuse trim and before rwip_init (read from
// the stock disassembly; described here in our own words). It uses the radio block's control word +0x10 (bits 0 and 1 are enables) and its
// status word +0x4C (bit 5 and bit 4 are comparator or lock results), and sweeps three analog trim codes in the power-management block:
// register 0x75 (5 bits), register 0x76 (upper nibble), register 0x74 (5 bits, with bit 7 as a range select). U: what exactly the codes
// tune (the stock names do not say; the shape is a voltage-controlled-oscillator or supply calibration), and that the receiver needs it.
// Every loop is bounded (at most 32 steps), no step waits for hardware. OZ_RF_CAL_HEADER (local-only, git-ignored) adds the vendor's small
// offset table that the stock ORs into register 0x76 afterwards (RFSTEP=2).
#ifdef OZ_RF_CAL_HEADER
#include OZ_RF_CAL_HEADER
#endif
static uint8_t  cal_prev;            // the stock keeps the last register-0x75 result in RAM and limits how far a new one may move
static void rf_calibrate(void) {
    uint8_t v;
    REG(SYS_BASE + 0x00) |= 8u;
    if (pmu_read(0x0C, &v)) {
        pmu_write(0x0C, (uint8_t)(v | 0x80u));
    }
    pmu_write(0x74, 0x80);
    pmu_write(0x75, 0);
    pmu_write(0x76, 0);
    REG(RF_BASE + 0x10) |= 2u;
    delay_us(10);
    uint32_t r4 = 0, r8 = 0;
    for (; r4 <= 31u; r4++) { // A: first code of register 0x75 where status bit 5 is clear
        pmu_write(0x75, (uint8_t)r4);
        if (!(REG(RF_BASE + 0x4C) & 0x20u)) {
            break;
        }
    }
    for (; r4 <= 31u; r4++) { // B: from there, first code where bit 5 is set again; the result is one below it
        pmu_write(0x75, (uint8_t)r4);
        if (REG(RF_BASE + 0x4C) & 0x20u) {
            if (cal_prev) {
                uint32_t d = cal_prev > r4 ? cal_prev - r4 : r4 - cal_prev;
                if (d > 2u) {
                    r4 = cal_prev;
                } else {
                    cal_prev = (uint8_t)r4;
                }
            } else {
                cal_prev = (uint8_t)r4;
            }
            r4--;
            r8 = r4 & 0xFFu;
            pmu_write(0x75, (uint8_t)r8);
            break;
        }
    }
    cal_a = r8;
    uint32_t c;
    for (c = 0; c <= 15u; c++) { // C: register 0x76 upper nibble, first code where bit 5 is set
        pmu_write(0x76, (uint8_t)(c << 4));
        if (REG(RF_BASE + 0x4C) & 0x20u) {
            break;
        }
    }
    cal_b = c;
    REG(RF_BASE + 0x10) |= 3u;
    delay_us(10);
    uint32_t r7 = 0;
    if (REG(RF_BASE + 0x4C) & 0x10u) { // D: register 0x74 code, first value where bit 4 is set (range bit 7 clear if it was set at the start, else set)
        pmu_write(0x74, 0);
        for (; r7 <= 31u; r7++) {
            pmu_write(0x74, (uint8_t)r7);
            if (REG(RF_BASE + 0x4C) & 0x10u) {
                break;
            }
        }
    } else {
        for (; r7 <= 31u; r7++) {
            pmu_write(0x74, (uint8_t)(r7 | 0x80u));
            if (REG(RF_BASE + 0x4C) & 0x10u) {
                break;
            }
        }
    }
    cal_c = r7;
    REG(RF_BASE + 0x10) &= ~3u;
#ifdef OZ_RF_CAL_HEADER
    if (pmu_read(0x76, &v)) {
        pmu_write(0x76, (uint8_t)(v | oz_rf_cal_tab[r8 & 31u]));
    }
#endif
    if (pmu_read(0x0C, &v)) {
        pmu_write(0x0C, (uint8_t)(v & 0x7Fu));
    }
}
#endif

static void app(void) {
    uart_puts("BLE-BEACON v1 A");
    ROM_SET_PCLK(4u); // 48 MHz, as every image of ours (and the header's system_clk)
    REG(0xE000EDFCUL) |= 1u << 24;
    REG(0xE0001000UL) |= 1u;
    gpio_setup();
    ssi_setup();
    lcd_init();
    lcd_fill(0, 0, W, H, BLACK);
    pa_write(PA4, 1);
    uart_putc('C');
#ifdef OZ_SLOW4
    int had_fault = fault_report_start();
#endif

    // The previous run did not reach the end: say so and do nothing risky.
    if (REG(MARK_ADDR) == MARK_RUN) {
        uint32_t st = REG(MARK_ADDR + 4);
        REG(MARK_ADDR) = 0; // the next start tries again
        draw_row(0, "OPENZOOM BLE BEACON V1", WHITE);
        draw_row(2, "PREVIOUS RUN DID NOT END", RED);
        char line[27], *p = put_str(line, "STOPPED IN STAGE ");
#ifdef OZ_SLOW3
        p = put_dec(p, st >> 16);
        p = put_str(p, " STEP ");
        p = put_dec(p, (st >> 8) & 0xFFu);
        *p++ = '.';
        p = put_dec(p, st & 0xFFu);
#elif defined(OZ_SLOW2)
        p = put_dec(p, st >> 8);
        p = put_str(p, " STEP ");
        p = put_dec(p, st & 0xFFu);
#else
        p = put_dec(p, st);
#endif
        *p = 0;
        draw_row(3, line, RED);
#ifdef OZ_SLOW4
        draw_row(4, had_fault ? "A FAULT WAS SHOWN BEFORE" : "NO FAULT RECORDED (RESET)", had_fault ? WHITE : YELLOW);
#endif
        draw_row(5, "NOTHING WAS RUN THIS TIME", YELLOW);
        draw_row(6, "RESET OR REPLUG TO RETRY", YELLOW);
        uart_puts("\r\nBEAC previous run stopped in stage ");
        uart_putc((char)('0' + st % 10u));
        uart_puts("\r\n");
#ifdef OZ_SLOW
        delay_ms(5000); // the watchdog is not armed yet; show it long enough to read, then run again (a loop shows the same N each time)
        lcd_fill(0, 0, W, H, BLACK);
#else
        for (;;) {
            delay_ms(1000);
        }
#endif
    }

#ifdef OZ_RADIO_BLOCK
    if (!oz_rb_parse((const uint8_t *)OZ_RB_ADDR, rb_words)) { // no radio data on this module's image: the radio is not started at all
        draw_row(0, "OPENZOOM BLE TEST", WHITE);
        draw_row(2, "NO RADIO DATA", RED);
        draw_row(3, "RADIO IS OFF", YELLOW);
        draw_row(5, "WRITE THIS IMAGE WITH", GREY);
        draw_row(6, "THE OPENZOOM UPDATE TOOL", GREY);
        draw_row(7, "(IT ADDS THE RADIO DATA", GREY);
        draw_row(8, "FROM YOUR OWN MODULE)", GREY);
        REG(MARK_ADDR) = 0;
        for (;;) {
            delay_ms(1000);
        }
    }
#endif
#ifdef OZ_BISRESET
    bis_boot();
    draw_row(0, bis_banner, YELLOW); // the window id first, as fast as possible
#endif
#ifdef OZ_SLOW4
    vtab_install(); // from here on a fault is recorded, not just a reset
#endif
#ifdef OZ_SLOW2
    snap(snap_b);
    last_col = GREY;
#endif
    REG(MARK_ADDR + 4) = 1;
    REG(MARK_ADDR)     = MARK_RUN;
#ifdef OZ_BISRESET
    // row 0 shows the window banner (drawn above)
#elif defined(OZ_RADIO_BLOCK)
    draw_row(0, "BEACON RADIO DATA: OK", WHITE);
#elif defined(OZ_RF_TABLE_HEADER)
    draw_row(0, "BEACON RF TABLE: LOADED", WHITE);
#else
    draw_row(0, "BEACON RF TABLE: NO", WHITE);
#endif
    draw_row(1, "STARTING", YELLOW);
#if !defined(OZ_SLOW) || defined(OZ_QUIET)
    for (uint32_t i = 0; i < NSTAGE; i++) {
        stage_show(i);
    }
#endif

    // ---- stage 1: watchdog first (so a stall can be left), then the PMU set-up and the efuse trim
    stage_set(0, S_RUN, 0, 0);
    if (!wdt_arm()) {
        stage_set(0, S_FAIL, 0xFFFF, 0);
        fail(0);
    }
    pmu_setup();
#if defined(OZ_SLOW2) && !defined(OZ_SLOW3)
    step(0, 6, 6, "EFUSE TRIM");
#endif
#ifdef OZ_SLOW3
    int trimmed = efuse_trim_steps();
#else
    int trimmed = efuse_trim();
#endif
#ifdef OZ_SLOW2
    step(0, 7, 7, "SYS REG 10");
    REG(SYS_BASE + 0x10) |= 8u; // moved here from stage 2 in this variant, so it can be told apart
#endif
#ifdef OZ_RFSTEP
    rf_calibrate();
#endif
    stage_set(0, pmu_fail ? S_FAIL : S_DONE, pmu_fail, trimmed);
    if (pmu_fail) {
        fail(0);
    }

    // ---- stage 2: interrupt controller, exchange memory, controller geometry, callbacks
    stage_set(1, S_RUN, 0, 0);
    ROM_INTC_INIT();
#ifndef OZ_SLOW4
    REG(0xE000ED08UL) = 0; // the ROM's vector table (its radio interrupt handler is the right one)
#endif
#ifndef OZ_SLOW2
    REG(SYS_BASE + 0x10) |= 8u; // BLE phase match select (the stock does this first thing)
#endif
    for (uint32_t a = EM_BASE; a < EM_BASE + 0x2000u; a += 4) {
        REG(a) = 0;
    }
    for (uint32_t i = 0; i < 25; i++) {
        if (REG(JT_BASE + 4u * i) != ((const volatile uint32_t *)&header)[i]) {
            jt_diff++;
        }
    }
    {
        // The stock's formulas for the arrays that the controller's buffer code wants (all counts above are in the header).
        uint32_t base = (uint32_t)radio_ram;
        uint32_t a_act = base, a_adv = a_act + CFG_ACT * 0x10u, a_rx = a_adv + CFG_ADV_ACT * 4u, a_tx = a_rx + CFG_RX_NUM * 8u,
                 a_ext = a_tx + CFG_TX_NUM * 8u, a_inf = a_ext + CFG_ADV_ACT * 8u + 8u, a_end = a_inf + CFG_ACT * 0x3Cu;
        for (uint32_t a = base; a < a_end; a += 4) {
            REG(a) = 0;
        }
        ROM_EM_GEN_BASE_TABLE();
        em_need = (uint32_t)CFG_TX_NUM * CFG_BUF_SIZE + *(volatile uint16_t *)0x110001FCUL;
        if (em_need > 0x2000u) {
            stage_set(1, S_FAIL, em_need, jt_diff);
            fail(1);
        }
        ROM_BUF_INIT_ENV(base, a_adv, a_rx, a_tx, a_ext);
        ROM_LLM_INIT_ACT_INFO(a_inf);
        heap_start = (a_end + 3u) & ~3u;
        heap_size  = (uint32_t)radio_ram + sizeof(radio_ram) - heap_start;
    }
    REG(HOOK_LE_FEATS)       = 0x0001F9FDUL; // the stock image's value
    REG(HOOK_RF_INIT)        = (uint32_t)rf_init_hook;
    REG(HOOK_GAPC_CONIDX)    = (uint32_t)stub_conidx;
    REG(HOOK_APPM_INIT)      = (uint32_t)stub_void;
    REG(HOOK_RWBLE_HL_INIT)  = (uint32_t)stub_void;
    REG(HOOK_SCH_ARB_DIRECT) = ROM_SCH_ARB_DIRECT;
#ifdef OZ_SLOW5
    step2(1, 8, 1, 8, "HOOK 1D8 SET");
    REG(HOOK_RTOS) = (uint32_t)rtos_hook;
    OPT_HALF &= (uint16_t)~0x100u;
    step2(1, 8, 2, 8, "HOOK 190 CHECK");
    h190_before = REG(HOOK_SLOT2LP);
    if (!h190_before) {
        REG(HOOK_SLOT2LP) = ROM_SLOT_2_LPCYCLES;
    }
    uart_puts("BEAC H190 ");
    uart_hex8(h190_before);
    uart_puts(" H194 ");
    uart_hex8(REG(HOOK_TRAMP));
    uart_puts(" OPT ");
    uart_hex8(OPT_HALF);
    uart_puts("\r\n");
#endif
    stage_set(1, S_DONE, em_need, jt_diff);

    // ---- stage 3: the controller's initialisation, then our host task and the radio interrupt
    stage_set(2, S_RUN, 0, 0);
    ROM_RWIP_INIT(0);
#ifdef OZ_SLOW5
    step2(2, 9, 1, 9, "EIF WRITE SET");
    eif_tab[0] = (uint32_t)eif_read;
    eif_tab[1] = (uint32_t)eif_write;
    eif_tab[2] = *(const uint32_t *)(0x0001E434UL + 8); // flow on / off of the ROM's own table (U: only called at start-up)
    eif_tab[3] = *(const uint32_t *)(0x0001E434UL + 12);
    REG(H4TL_ENV) = (uint32_t)eif_tab;
#ifdef OZ_ATT
    oz_gatt_init(&gatt, gatt_tx, 0);
    ROM_H4TL_START(H4TL_ENV); // the transport now asks eif_read for its first byte (V: reading of the ROM; the stock starts it from its UART set-up)
#endif
#endif
    uint32_t tc = ROM_KE_TASK_CREATE(TASK_HOST, &host_desc);
    tc |= ROM_KE_TASK_CREATE(TASK_HOST_CONN_A, &host_desc);
    tc |= ROM_KE_TASK_CREATE(TASK_HOST_CONN_B, &host_desc);
    if (tc) {
        stage_set(2, S_FAIL, tc, 0);
        fail(2);
    }
#ifndef OZ_SLOW4
    REG(0xE000E100UL) = 1u; // radio interrupt (interrupt 0)
    REG(BLE_CORE) |= 0x40000000UL;
    __asm__ volatile("cpsie i" ::: "memory");
    pump_hook = pump;
#endif
#if defined(OZ_RF_TABLE_HEADER) || defined(OZ_RADIO_BLOCK)
    stage_set(2, S_DONE, 0, 1); // b = 1: the owner's RF table was written
#else
    stage_set(2, S_DONE, 0, 0); // b = 0: no RF table written (first build)
#endif

    // ---- stages 4 to 7: reset, advertising parameters, advertising data, enable
    uint32_t msg, st;
    stage_set(3, S_RUN, 0, 0);
#ifdef OZ_SLOW4
    // the radio interrupt, in three announced steps (this is where the v3 run died)
    step2(3, 10, 1, 10, "IRQ ENABLE");
#ifndef OZ_IRQ_POLL
    REG(0xE000E100UL) = 1u; // radio interrupt (interrupt 0) in the interrupt controller
#endif
    step2(3, 10, 2, 10, "CORE ENABLE");
    REG(BLE_CORE) |= 0x40000000UL;
    step2(3, 10, 3, 10, "IRQS ON");
    __asm__ volatile("cpsie i" ::: "memory");
    pump_hook = pump;
#endif
#ifdef OZ_HCI_RESET_SKIP
    int ok = 1;
    msg    = 0xFFFF; // shown as w0 = FFFF: not sent
    st     = 0;
#else
    int ok = HCI_CMD(3, 0x0C03, 0, 0, &msg, &st, "HCI WAIT TIMEOUT RESET");
#endif
#ifdef OZ_CONN
    if (ok) { // events the host wants: the LE meta event (bit 61) on top of the default event mask, and the default LE events
        static const uint8_t evm[8]  = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x1F, 0x00, 0x20};
#ifdef OZ_SPEED
        static const uint8_t levm[8] = {0x5F, 0x08, 0, 0, 0, 0, 0, 0}; // plus data length change (bit 6) and PHY update complete (bit 11)
#else
        static const uint8_t levm[8] = {0x1F, 0, 0, 0, 0, 0, 0, 0};
#endif
        uint32_t m2, s2;
        int      o1 = hci_cmd(0x0C01, evm, 8, &m2, &s2);
        cn_mask_kind[0] = m2 == MSG_CMD_CMP ? 'C' : m2 ? 'S' : 0;
        cn_mask_st[0]   = (uint8_t)s2;
        int o2 = hci_cmd(0x2001, levm, 8, &m2, &s2);
        cn_mask_kind[1] = m2 == MSG_CMD_CMP ? 'C' : m2 ? 'S' : 0;
        cn_mask_st[1]   = (uint8_t)s2;
        ok = o1 && o2;
        st = ok ? st : s2;
    }
#endif
    stage_set(3, ok ? S_DONE : S_FAIL, msg, st);
    if (!ok) {
        fail(3);
    }

    // LE set advertising parameters: interval 100 ms (0xA0 slots of 0.625 ms) twice, type 3 = ADV_NONCONN_IND, own address public,
    // no peer address, all three channels, no filter.
    static const uint8_t adv_par[15] = {ADV_INT_LO, ADV_INT_HI, ADV_INT_LO, ADV_INT_HI, ADV_TYPE, ADV_OWN, 0x00, 0, 0, 0, 0, 0, 0, 0x07, 0x00};
    stage_set(4, S_RUN, 0, 0);
#ifdef OZ_OWN_RANDOM
    {
        static const uint8_t ra[6] = BEACON_ADDR; // top two bits set: a static random address
        uint32_t m3, s3;
        (void)hci_cmd(0x2005, ra, 6, &m3, &s3);
        cn_ra_kind = m3 == MSG_CMD_CMP ? 'C' : m3 ? 'S' : 0;
        cn_ra_st   = (uint8_t)s3;
    }
#endif
    ok = HCI_CMD(4, 0x2006, adv_par, sizeof(adv_par), &msg, &st, "HCI WAIT TIMEOUT ADVPAR");
    stage_set(4, ok ? S_DONE : S_FAIL, msg, st);
    if (!ok) {
        fail(4);
    }

    // LE set advertising data: length byte then 31 bytes: flags (general discoverable not set: LE only, no BR/EDR), complete local name.
    static const uint8_t adv_dat[32] = {18, 0x02, 0x01, ADV_FLAGS, 0x0E, 0x09, 'O', 'p', 'e', 'n', 'Z', 'o', 'o', 'm', '-', 't', 'e', 's', 't'};
    stage_set(5, S_RUN, 0, 0);
    ok = HCI_CMD(5, 0x2008, adv_dat, sizeof(adv_dat), &msg, &st, "HCI WAIT TIMEOUT ADVDAT");
#ifdef OZ_DIAG
    if (ok) { // scan response data: manufacturer specific (company 0xFFFF) with the text OZ-RX-OK. A scanner shows it only if the radio RECEIVED its SCAN_REQ.
        static const uint8_t sr[32] = {12, 0x0B, 0xFF, 0xFF, 0xFF, 'O', 'Z', '-', 'R', 'X', '-', 'O', 'K'};
        uint32_t m4, s4;
        (void)hci_cmd(0x2009, sr, sizeof(sr), &m4, &s4);
        cn_sr_kind = m4 == MSG_CMD_CMP ? 'C' : m4 ? 'S' : 0;
        cn_sr_st   = (uint8_t)s4;
    }
#endif
    stage_set(5, ok ? S_DONE : S_FAIL, msg, st);
    if (!ok) {
        fail(5);
    }

    static const uint8_t one = 1, zero = 0;
    stage_set(6, S_RUN, 0, 0);
    ok = HCI_CMD(6, 0x200A, &one, 1, &msg, &st, "HCI WAIT TIMEOUT ADVON");
    stage_set(6, ok ? S_DONE : S_FAIL, msg, st);
    if (!ok) {
        fail(6);
    }

    // ---- stage 8: keep advertising for about 60 seconds, the kernel and the watchdog served all the time
    stage_set(7, S_RUN, 0, 0);
#ifdef OZ_BISECT
    bisect_main(); // never returns
#elif defined(OZ_AUTH)
    auth_main(); // never returns
#elif defined(OZ_CONN)
    conn_main(); // never returns: connections are served for as long as the module runs
#endif
#ifdef OZ_SLOW6
    // ---- live monitor: nothing here writes to the radio
    lcd_fill(0, 0, W, H, BLACK);
    uint32_t t0 = cyc(), secs = 0, next_row = 10; // next_row 10 = nothing to draw
    uint32_t clk_prev = native_clock(), irq_prev = irq_total;
    mon_secs = 0;
    while (secs < MON_SECS) {
        pump();
        if (cyc() - t0 >= CPU_MHZ * 1000000u) {
            t0 += CPU_MHZ * 1000000u;
            secs++;
            mon_secs = secs;
            mon_clk  = native_clock();
            mon_dclk = (mon_clk - clk_prev) & 0x0FFFFFFFu;
            mon_dirq = irq_total - irq_prev;
            clk_prev = mon_clk;
            irq_prev = irq_total;
            next_row = 0; // a new set of values: redraw the rows one per pass
        }
        if (next_row < 10u) {
            monitor_row(next_row++);
        }
    }
    uint32_t shown = 0;
    (void)shown;
#else
    status_row("ADVERTISING - SCAN FOR IT", YELLOW);
    uint32_t t0 = cyc(), secs = 0, shown = 0;
    while (secs < 60u) {
        pump();
        if (cyc() - t0 >= CPU_MHZ * 1000000u) { // one second (the counter is read often enough not to wrap in between)
            t0 += CPU_MHZ * 1000000u;
            secs++;
        }
        if (secs >= shown + 5u) { // redraw rarely: the pump runs between characters
            shown = secs;
            stg[7].a = (uint16_t)secs;
            stage_show(7);
        }
    }
#endif
    ok = hci_cmd(0x200A, &zero, 1, &msg, &st); // advertising off
#ifdef OZ_SLOW6
    stage_set(7, ok ? S_DONE : S_FAIL, MON_SECS, rx_total > 255 ? 255 : rx_total);
#else
    stage_set(7, ok ? S_DONE : S_FAIL, 60, rx_total > 255 ? 255 : rx_total);
#endif
    if (!ok) {
        fail(7);
    }
#ifdef OZ_SLOW6
    finish("DONE: ADVERTISING OFF", GREEN);
#else
    finish("RESULT: 60 S RAN TO END", GREEN);
#endif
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
