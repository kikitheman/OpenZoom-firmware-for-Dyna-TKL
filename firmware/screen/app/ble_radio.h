// SPDX-License-Identifier: GPL-3.0-or-later
// The Bluetooth radio inside the real screen firmware (docs/screen-bluetooth.md section 8.13, stage 1). Included by screen.c ONLY when it is built with
// -DBLE (build.sh BLE=1 -> screen_ble.bin); the normal screen.bin does not contain any of it.
//
// What it is: the radio start-up, the controller's memory set-up, the HCI link to the ROM controller and the host task, copied and cut down from the
// beacon images in firmware/screen/ble_beacon (our own code; the diagnostics, the display code, the watchdog and the fault capture are gone), on top
// of the host layer oz_gatt.h and the authenticated link oz_auth.h (snapshots of the files in ble_beacon, see section 8.13 for the state they were
// copied in). It advertises, accepts ONE connection, runs the authenticated protocol, and passes SET_TIME and SHOW_TOAST to the screen's own handler.
// Status: compiles (-Wall -Wextra -Werror); NOT run on any module.
//
// How it lives next to the screen (details in section 8.13):
//   * ble_service() is called from uart_rx_poll(), which the screen's drawing code already calls all the time: it runs the controller's kernel and moves
//     packets (never draws). The commands run only when no pixel stream is open and no keyboard frame is being handled (the guard of rxq_dispatch),
//     so they behave like a frame from the keyboard.
//   * the radio interrupt is masked while the flash is written or erased (FL_BEGIN/FL_DONE), because the radio code runs in place from flash.
//   * the radio words come from the block at 0x25F00 (oz_radioblock.h). Without them the radio is not started and the screen says so once.
#ifndef BLE_RADIO_H
#define BLE_RADIO_H
#include <stdint.h>

#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#include "oz_radioblock.h"
#include "oz_gatt.h"
#define OZL_FIFO 1024u // received chunks waiting
#include "oz_auth.h"
#pragma GCC diagnostic pop
#include "ble_provision_rx.h" // the paired key and the boot counter (ble_key_store.h): no key is built into the image

#define BR_FRSPIM 0x50020000UL // PMU access
#define BR_RF 0x50024000UL     // the radio's configuration block
#define BR_CORE 0x40000000UL   // the BLE link-layer core
#define BR_EM 0x40004000UL     // its exchange memory (8 KB)
#define BR_MHZ clk_mhz         // the CPU clock: 96, also while connected (48 while flash is written)

// ---------------------------------------------------------------- ROM entry points (thumb bit set), as in the beacon images (section 8.3)
#define ROM_RWBLE_ISR 0x0001A6C1UL // the radio interrupt handler of the ROM vector table
#define ROM_SLOT_2_LPCYCLES 0x0001AC25UL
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
#define ROM_H4TL_START ((void (*)(uint32_t))0x00005349UL)
#define ROM_HCI_CMD_RECEIVED ((void (*)(uint32_t, uint32_t, const void *))0x000058F1UL)
#define ROM_SCH_ARB_DIRECT 0x0001B1D5UL

#define JT_BASE 0x110000A0UL // the ROM's copy of our header
#define HOOK_LE_FEATS 0x11000148UL
#define HOOK_KE_TASK_ENV 0x11000184UL
#define HOOK_RF_INIT 0x110001B4UL
#define HOOK_GAPC_CONIDX 0x110001B8UL
#define HOOK_APPM_INIT 0x110001BCUL
#define HOOK_RWBLE_HL_INIT 0x110001C0UL
#define HOOK_SCH_ARB_DIRECT 0x110001E4UL
#define HOOK_RTOS 0x110001D8UL
#define HOOK_SLOT2LP 0x11000190UL
#define OPT_HALF (*(volatile uint16_t *)(JT_BASE + 0x2C)) // low half of the system option word in the ROM's copy of our header
#define H4TL_ENV 0x11000AC4UL

#define MSG_CMD_CMP 0x1101u
#define MSG_CMD_STATUS 0x1102u
#define TASK_HOST 7u
#define TASK_HOST_CONN_A 8u
#define TASK_HOST_CONN_B 4u

// ---------------------------------------------------------------- image header: the screen's own fields plus the controller's configuration (section 8.3)
struct ble_header {
    uint32_t reserved0;
    uint32_t image_size;
    uint32_t image_type;
    void (*entry)(uint32_t);
    void (*memory_init)(void);
    uint32_t stack_top;
    uint32_t firmware_version;
    uint16_t local_drift, sleep_algo_dur, twext, twosc;
    uint8_t (*param_get)(uint8_t, uint8_t *, void *);
    uint8_t (*param_set)(uint8_t, uint8_t, uint8_t *);
    uint32_t system_option, diag_port, slp_max_dur;
    uint16_t sleep_max_during, max_adv_buffer_size, max_rx_buffer_size, max_tx_buffer_size, max_rx_time, max_tx_time, lp_cycle_sleep_delay, lp_clk_calib_cnt;
    uint8_t  sleep_delay_for_os, prf_max, task_max, system_clk, boot_wait_ms, boot_uart_pc_en_magic, qspi_divider, flash_protect_mask, latency_calc_adjust,
        chmap_update_period, enable_activity_num, enable_adv_activity_num, enable_con_num, em_ble_rx_buf_num, em_ble_tx_buf_num;
    uint8_t  addr[6];
    uint32_t valid_mark;
};
_Static_assert(__builtin_offsetof(struct ble_header, entry) == 0x0C, "layout");
_Static_assert(__builtin_offsetof(struct ble_header, param_get) == 0x24, "layout");
_Static_assert(__builtin_offsetof(struct ble_header, system_option) == 0x2C, "layout");
_Static_assert(__builtin_offsetof(struct ble_header, sleep_max_during) == 0x38, "layout");
_Static_assert(__builtin_offsetof(struct ble_header, max_rx_time) == 0x40, "layout");
_Static_assert(__builtin_offsetof(struct ble_header, sleep_delay_for_os) == 0x48, "layout");
_Static_assert(__builtin_offsetof(struct ble_header, boot_wait_ms) == 0x4C, "layout");
_Static_assert(__builtin_offsetof(struct ble_header, enable_activity_num) == 0x52, "layout");
_Static_assert(__builtin_offsetof(struct ble_header, addr) == 0x57, "layout");
_Static_assert(__builtin_offsetof(struct ble_header, valid_mark) == 0x60, "layout");

#define CFG_CON 1u
#define CFG_RX_NUM 4u
#define CFG_TX_NUM 4u
#define CFG_BUF_SIZE 251u // the longest link-layer packet (measured: several times faster than 27 bytes)
#define CFG_ADV_SIZE 31u
#define CFG_ACT 6u
#define CFG_ADV_ACT 3u
#define CFG_TASK_MAX 40u
#define BR_ADV_INT 0xA0u // 100 ms in units of 0.625 ms
// flash options (bits 25 and 10, as every image of ours) plus the two controller bug-fix bits (19, 22) that the stock image also sets
#define BR_SYSTEM_OPTION ((1UL << 25) | (1UL << 10) | (1UL << 19) | (1UL << 22))
#define BR_ADDR {0x26, 0x12, 0x17, 0x20, 0x0A, 0xC0} // fixed test value (static random address format), NOT the module's own address

static void entry(uint32_t stage);
static void ble_mem_init_cb(void);
static uint8_t ble_param_get_cb(uint8_t id, uint8_t *len, void *buf);
static uint8_t ble_param_set_cb(uint8_t id, uint8_t len, uint8_t *buf);

__attribute__((section(".header"), used)) static const struct ble_header header = {
    .entry                   = entry,
    .memory_init             = ble_mem_init_cb,
    .stack_top               = 0x11008000UL, // the top of the 8 KB stack at the start of the radio area (screen_ble.ld)
    .local_drift             = 0xFA,
    .twext                   = 0x866,
    .twosc                   = 0x866,
    .param_get               = ble_param_get_cb,
    .param_set               = ble_param_set_cb,
    .system_option           = BR_SYSTEM_OPTION,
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
    .system_clk              = 4, // 48 MHz, as clock_setup()
    .boot_wait_ms            = 30, // keep the boot-loader window: the keyboard can always restore the module
    .qspi_divider            = 1,
    .latency_calc_adjust     = 0x32,
    .enable_activity_num     = CFG_ACT,
    .enable_adv_activity_num = CFG_ADV_ACT,
    .enable_con_num          = CFG_CON,
    .em_ble_rx_buf_num       = CFG_RX_NUM,
    .em_ble_tx_buf_num       = CFG_TX_NUM,
    .addr                    = BR_ADDR,
    .valid_mark              = 0x51525251UL,
};

// ---------------------------------------------------------------- state (all in the radio area: screen_ble.ld puts .bss.ble_* there)
enum { BLE_OFF = 0, BLE_RUN = 1, BLE_NODATA = 2, BLE_FAIL = 3 };
extern uint32_t __ble_mem_start[], __ble_mem_end[], __ble_stack_low[], __ble_stack_top[];

static uint8_t ble_state;           // BLE_*
static uint8_t ble_stage;           // where it failed (1 PMU, 2 memory, 3 init, 4 reset, 5 advertising)
static volatile uint8_t ble_held;   // the radio interrupt is masked for a flash operation
static uint8_t ble_in_svc;
static uint32_t ble_last_pump, ble_seen_conn, ble_speed_t;
// The 2M PHY is not asked for: tried on hardware, the link stopped working (the radio set-up is only proven at 1M).
static uint8_t  ble_speed_step; // after a connection: 0 ask for long packets, 1 ask for a short interval, 2 done
static uint32_t ble_rb_words[OZ_RB_COUNT];
static uint32_t ble_task_env[CFG_TASK_MAX]; // the kernel's array of task descriptors, indexed by task type; zero = no task
static uint32_t ble_heap_start, ble_heap_size;
static struct ozl ble_oza;
static struct oz_gatt ble_gatt;
static volatile uint32_t ble_cn_state; // 0 advertising, 1 connected, 2 disconnected
static volatile uint32_t ble_cn_handle, ble_cn_conn_n, ble_cn_reason, ble_cn_errors;
static volatile uint8_t ble_need_adv;
static volatile uint32_t ble_reply_op, ble_reply_got, ble_reply_st;
static uint32_t ble_eif_tab[4]; // read, write, flow on, flow off
static uint8_t *ble_rd_buf;
static uint32_t ble_rd_len;
static void (*ble_rd_cb)(void *, uint32_t);
static void *ble_rd_dummy;
#define BR_TXQ 4u
struct ble_txpdu {
    uint16_t cid, n;
    uint8_t  d[OZ_MTU];
};
static struct ble_txpdu ble_txq[BR_TXQ];
static volatile uint32_t ble_txq_w, ble_txq_r, ble_tx_drop, ble_ncp_to;
static uint8_t ble_tx_pkt[9 + OZ_MTU];
static uint32_t ble_tx_pos, ble_tx_total, ble_tx_t0;
static volatile uint8_t ble_tx_active, ble_acl_inflight, ble_in_acl;

static inline uint32_t br_cyc(void) { return REG(0xE0001004UL); } // CPU cycle counter, enabled in app()
static int br_wait_for(uint32_t addr, uint32_t mask, uint32_t want, uint32_t ms) {
    uint32_t t0 = br_cyc(), limit = ms * (BR_MHZ * 1000u);
    while ((REG(addr) & mask) != want) {
        if (br_cyc() - t0 > limit) {
            return 0;
        }
    }
    return 1;
}
static inline uint32_t br_irq_off(void) {
    uint32_t p;
    __asm__ volatile("mrs %0, primask\n\tcpsid i" : "=r"(p)::"memory");
    return p;
}
static inline void br_irq_restore(uint32_t p) {
    if (!p) {
        __asm__ volatile("cpsie i" ::: "memory");
    }
}

// ---------------------------------------------------------------- tiny RAM functions the radio interrupt or the flash code may reach (named bhk_*: stay in RAM)
static void bhk_stub_void(void) {}
static uint32_t bhk_stub_conidx(uint32_t handle) { return handle < 8u ? handle : 0xFFu; } // U: the connection index equals the handle for the first connection
static void bhk_rtos_hook(uint32_t a, uint32_t b) { // the stock leaves this hook empty; the option bit that would call it is cleared again in ble_pump()
    (void)a;
    (void)b;
    OPT_HALF &= (uint16_t)~0x100u;
}
// Flash is written or erased: the radio code is in the flash, so the radio interrupt must not run. The kernel catches up afterwards.
__attribute__((used)) static volatile uint8_t bhk_flash; // the flash is being written: no code can be read from it
static void bhk_flash_begin(void) {
    bhk_flash = 1;
    if (ble_state == BLE_RUN && !ble_held) {
        REG(0xE000E180UL) = 1u; // clear-enable: interrupt 0 (the radio)
        ble_held          = 1;
    }
}
static void bhk_flash_end(void) {
    bhk_flash = 0;
    if (ble_held) {
        ble_held          = 0;
        REG(0xE000E100UL) = 1u;
    }
}
// After the screen re-initialises the interrupt controller (irq_rx): the radio interrupt and its place in the vector table
static void bhk_irq_restore(void) {
    if (ble_state == BLE_RUN && !ble_held) {
        REG(0xE000E100UL) = 1u;
    }
}

// ---------------------------------------------------------------- PMU access (through the FRSPIM block): as the beacon images
static int br_frspim(uint32_t ch, uint8_t reg, uint32_t len, int wr, uint32_t v, uint32_t *out) {
    uint32_t pm = br_irq_off();
    int      ok = 0;
    if (br_wait_for(BR_FRSPIM, 2, 2, 5)) {
        uint32_t c = REG(BR_FRSPIM) & ~((7u << 4) | (1u << 2) | (1u << 8) | (0xFFu << 16));
        c |= (len << 4) | (ch << 2) | ((uint32_t)reg << 16) | (wr ? (1u << 8) : 0u);
        REG(BR_FRSPIM) = c;
        if (wr) {
            REG(BR_FRSPIM + 4) = v;
        }
        REG(BR_FRSPIM) |= 1u;
        if (br_wait_for(BR_FRSPIM, 2, 2, 5)) {
            ok = 1;
            if (!wr && out) {
                *out = REG(BR_FRSPIM + 8);
            }
        }
    }
    br_irq_restore(pm);
    return ok;
}
static int br_pmu_read(uint8_t reg, uint8_t *v) {
    uint32_t t = 0;
    if (!br_frspim(0, reg, 1, 0, 0, &t)) {
        return 0;
    }
    *v = (uint8_t)t;
    return 1;
}
static uint32_t ble_pmu_fail;
static void br_pw(uint8_t reg, uint8_t v) {
    if (!br_frspim(0, reg, 1, 1, v, 0)) {
        ble_pmu_fail++;
    }
}
static void br_pm(uint8_t reg, uint8_t clr, uint8_t set) { // read-modify-write
    uint8_t v;
    if (!br_pmu_read(reg, &v)) {
        ble_pmu_fail++;
        return;
    }
    br_pw(reg, (uint8_t)((v & ~clr) | set));
}
static void br_pd_w2(uint8_t reg, uint32_t v) { // PD channel, two bytes
    if (!br_frspim(1, reg, 2, 1, v, 0)) {
        ble_pmu_fail++;
    }
}
// The stock start-up's PMU set-up (section 8.3: read from the stock disassembly, facts only), as the beacon images do it. The efuse trim is skipped
// (the beacon images ran without it). The PMU watchdog is NOT armed here (the screen firmware does not use it).
static void ble_pmu_setup(void) {
    br_pm(0x08, 0, 0x01);
    br_pw(0x41, 0x00);
    br_pw(0x5F, 0x00);
    br_pw(0x21, 0x01);
    br_pm(0x60, 0, 0xC0);
    br_pm(0x24, 0, 0x01);
    br_pm(0x25, 0x01, 0);
    br_pm(0x2F, 0, 0x04);
    br_pm(0x60, 0, 0x05);
    br_pm(0x2F, 0x01, 0);
    br_pm(0x2F, 0, 0x10);
    br_pw(0x23, 0x00);
    br_pw(0x22, 0x01);
    br_pw(0x31, 0xCC);
    br_pw(0x32, 0x22);
    br_pw(0x33, 0xA1);
    br_pw(0x34, 0x2C);
    br_pw(0x35, 0xA2);
    br_pw(0x36, 0x22);
    br_pw(0x37, 0xA3);
    br_pw(0x38, 0xA1);
    br_pw(0x39, 0x84);
    br_pw(0x3A, 0x25);
    br_pw(0x3B, 0x26);
    br_pw(0x3C, 0x47);
    br_pw(0x3D, 0x27);
    br_pw(0x1B, 0x18);
    br_pw(0x1C, 0x00);
    br_pm(0x19, 0, 0x70);
    br_pm(0x09, 0, 0x07);
    br_pm(0x0B, 0, 0xE0);
    br_pm(0x1A, 0, 0x80);
    br_pm(0x11, 0, 0xC0);
    br_pm(0x04, 0, 0x20);
    br_pw(0x05, 0x91);
    br_pm(0x40, 0x02, 0);
    {
        uint8_t d;
        br_pmu_read(0x40, &d); // the stock code reads this register twice more as a delay
        br_pmu_read(0x40, &d);
    }
    br_pm(0x40, 0, 0x04);
    br_pw(0x13, 0x18);
    br_pm(0x14, 0x40, 0);
    br_pm(0x17, 0, 0x80);
    br_pw(0x15, 0x90);
    br_pm(0x41, 0, 0x10);
    br_pm(0x3E, 0, 0x08);
    br_pm(0x70, 0x04, 0);
    br_pw(0x42, 0x50);
    br_pw(0x65, 0x40);
    br_pw(0x0C, 0x00);
    br_pw(0x1D, 0x3F);
    br_pd_w2(0x6A, 0);
    br_pd_w2(0x6C, 0);
    br_pd_w2(0x6E, 0);
    br_pd_w2(0x70, 0);
    if (!br_frspim(1, 0x72, 1, 1, 0, 0)) {
        ble_pmu_fail++;
    }
} // the IO supply switch (0x08 bit 3) is on already: ble_power_first

// ---------------------------------------------------------------- the PSRAM (2 MB at 0x22000000) for the album cover
// The set-up psram_test proved on the owner's module (docs/screen-psram.md sections 2 and 6), plus the IO supply switch. Data only: never code, never
// anything of the radio's controller.
#define BR_PSRAM 0x500F0000UL // the PSRAM's QSPI controller
static void br_delay_us(uint32_t us) {
    uint32_t t0 = br_cyc();
    while (br_cyc() - t0 < us * BR_MHZ) {
    }
}
static int br_q_cmd(uint32_t word) { // one command of the controller's command engine
    if (!br_wait_for(BR_PSRAM, 1u << 31, 1u << 31, 20)) {
        return 0;
    }
    REG(BR_PSRAM + 0x90) = word;
    REG(BR_PSRAM + 0x90) = word | 1u;
    br_delay_us(2);
    return br_wait_for(BR_PSRAM + 0x90, 2, 0, 20);
}
static const struct {
    uint32_t off, clr, set;
} br_q_setup[] = {
    {0x04, 0x1F1333FFUL, 0x0402220BUL}, // read 0x0B, all on four lines, 4 dummy cycles
    {0x28, 0xFFFFFFFFUL, 0},            // mode bits
    {0x08, 0x1F0331FFUL, 0x00022138UL}, // write 0x38
    {0x00, 0x00F90186UL, 0x00810080UL}, // direct access, remap, divider 2, decoder
    {0x38, 1u << 14, 1u << 14},         // no status polling
    {0x10, 0x1FUL, 0x07UL},             // loop-back clock, capture delay 3
    {0x0C, 0xFF00FFFFUL, 0x02000202UL}, // start, end and de-select delays
    {0xB4, 0x0FFF0007UL, 0x00400007UL}, // chip select: page boundary 0x40
    {0x24, 0xFFFFFFFFUL, COVER_RAM},    // the window's address
    {0x00, 1u, 1u},                     // enable
};
TH_FAR_CODE static int ble_psram_up(void) { // 1 = the commands went through; the cover's sum checks the data
    br_pm(0x08, 0, 0x08); // IO supply switch (on since ble_power_first; ble_pmu_setup changes other bits of this register only)
    REG(SYS_BASE + 0x04) |= 0x20u;
    REG(SYS_BASE + 0x10) |= 0x04000000u;
    REG(SYS_BASE + 0x28) = (REG(SYS_BASE + 0x28) & ~0x00FFFFFFUL) | 0x00CCCCCCUL; // PC0 to PC5
    REG(SYS_BASE + 0x08) = (REG(SYS_BASE + 0x08) & ~((3u << 22) | (3u << 10))) | (1u << 17) | (1u << 19) | (1u << 10);
    br_delay_us(10);
    if (!br_q_cmd(0x66u << 24) || !br_q_cmd(0x99u << 24)) { // reset
        return 0;
    }
    br_delay_us(50);
    if (!br_q_cmd(0x35u << 24) || !br_wait_for(BR_PSRAM, 1u << 31, 1u << 31, 20)) { // quad mode
        return 0;
    }
    for (uint32_t i = 0; i < sizeof br_q_setup / sizeof br_q_setup[0]; i++) {
        REG(BR_PSRAM + br_q_setup[i].off) = (REG(BR_PSRAM + br_q_setup[i].off) & ~br_q_setup[i].clr) | br_q_setup[i].set;
    }
    return 1;
}

// Not every module's PSRAM is ready 10 us after its supply is switched on, with the rest of the power set-up still to come: one stopped dead soon after its
// first page (docs/screen-psram.md section 2). So all of the supplies first, then the display's start, then the PSRAM, and it counts as working only if it
// gives back what was written.
TH_FAR_CODE static void ble_power_first(void) {
    ble_pmu_setup();
    br_pm(0x08, 0, 0x08);
}
TH_FAR_CODE static int ble_psram_start(void) {
    for (uint32_t n = 0; n < 3u; n++) {
        br_delay_us(2000); // as psram_test
        if (!ble_psram_up()) {
            continue;
        }
        uint32_t bad = 0;
        for (uint32_t i = 0; i < 256u; i++) {
            REG(COVER_RAM + 4u * i) = i * 0x9E3779B1u;
        }
        for (uint32_t i = 0; i < 256u; i++) {
            bad |= REG(COVER_RAM + 4u * i) ^ i * 0x9E3779B1u;
        }
        if (!bad) {
            return 1;
        }
    }
    return 0;
}

// ---------------------------------------------------------------- the controller's memory, callbacks and hooks
static void ble_mem_init_cb(void) { // called by rwip_init (through the header), after the kernel's own reset
    ROM_KE_MEM_INIT(3, ble_heap_start, ble_heap_size);
    REG(HOOK_KE_TASK_ENV) = (uint32_t)ble_task_env;
}
static uint8_t ble_param_get_cb(uint8_t id, uint8_t *len, void *buf) { // 0 = success
    (void)len;
    if (id == 1) { // the device address: six bytes
        const uint8_t a[6] = BR_ADDR;
        for (int i = 0; i < 6; i++) {
            ((uint8_t *)buf)[i] = a[i];
        }
        return 0;
    }
    return 1;
}
static uint8_t ble_param_set_cb(uint8_t id, uint8_t len, uint8_t *buf) {
    (void)id;
    (void)len;
    (void)buf;
    return 1;
}
// The "rf_init" hook, called by rwip_init with the RF function table: the stock hook's steps, with the owner's own radio words (section 8.10).
static void ble_rf_init_hook(uint32_t *rf) {
    ROM_RF_INIT_API(rf);
    rf[1] = (uint32_t)bhk_stub_void; // table slot 1: the stock image points it at a function that does nothing
    ROM_RF_EM_INIT();
    ROM_RF_INIT_CONTROLLER();
    REG(BR_CORE + 0x74) = 0x00004020UL; // six words of the link-layer core's modem interface (the stock's values)
    REG(BR_CORE + 0x78) = 0x00C20100UL;
    REG(BR_CORE + 0x90) = 0x000A0A02UL;
    REG(BR_CORE + 0x94) = 0x00050502UL;
    REG(BR_CORE + 0x98) = 0x27565602UL;
    REG(BR_CORE + 0x9C) = 0x28560002UL;
    for (uint32_t i = 0; i < OZ_RB_COUNT; i++) { // the other words of the radio block stay at their reset state
        REG(BR_RF + 4u * oz_rb_idx[i]) = ble_rb_words[i];
    }
    REG(SYS_BASE + 0x04) |= 0x7800000UL; // clock enables 23 to 26 (the modem blocks)
}

// ---------------------------------------------------------------- host task and the serial-transport replacement (the ROM thinks it talks to a UART)
struct ble_hdl {
    uint16_t id, pad;
    uint32_t fn;
};
struct ble_desc { // the layout the ROM reads: handler table at +0, instance count at +8, handler count at +0xA
    const struct ble_hdl *tbl;
    uint32_t              rsv;
    uint16_t              idx_max, count;
};

static uint32_t ble_host_msg(uint16_t id, const uint8_t *param, uint16_t dest, uint16_t src) {
    (void)dest;
    if ((id == MSG_CMD_CMP || id == MSG_CMD_STATUS) && src == ble_reply_op && !ble_reply_got) {
        ble_reply_st  = param ? param[0] : 0xFF;
        ble_reply_got = id;
    }
    return 0; // the kernel frees the message
}
static const struct ble_hdl ble_host_tbl[1] = {{0xFFFF, 0, (uint32_t)ble_host_msg}}; // 0xFFFF = any message id
static const struct ble_desc ble_host_desc  = {ble_host_tbl, 0, 1, 1};

static void ble_eif_read(uint8_t *buf, uint32_t len, void *cb, void *dummy) { // the transport asks for bytes: we keep the request, acl_service answers it
    ble_rd_buf   = buf;
    ble_rd_len   = len;
    ble_rd_cb    = (void (*)(void *, uint32_t))cb;
    ble_rd_dummy = dummy;
}
static void ble_acl_reset(void) { // connection gone or new: forget what was queued
    ble_txq_r        = ble_txq_w;
    ble_tx_active    = 0;
    ble_acl_inflight = 0;
    oz_gatt_reset(&ble_gatt);
}
static void ble_gatt_tx(void *ctx, uint16_t cid, const uint8_t *p, uint16_t n) {
    (void)ctx;
    if (ble_txq_w - ble_txq_r >= BR_TXQ || n > OZ_MTU) {
        ble_tx_drop++;
        return;
    }
    struct ble_txpdu *q = &ble_txq[ble_txq_w % BR_TXQ];
    q->cid              = cid;
    q->n                = n;
    for (uint16_t i = 0; i < n; i++) {
        q->d[i] = p[i];
    }
    ble_txq_w++;
}
// After every kernel pass: puts the next queued L2CAP PDU into an HCI ACL packet and feeds it to the ROM's serial transport, in the byte groups the
// transport asked for (type byte, 4-byte header, payload). One packet in flight; the controller's "number of completed packets" releases the next.
static void ble_acl_service(void) {
    if (ble_in_acl) {
        return;
    }
    ble_in_acl = 1;
    if (ble_cn_state == 1u && !ble_tx_active && !ble_acl_inflight && ble_txq_r != ble_txq_w) {
        struct ble_txpdu *q = &ble_txq[ble_txq_r % BR_TXQ];
        uint32_t          l = q->n;
        ble_tx_pkt[0]       = 2;
        oz_wr16(ble_tx_pkt + 1, (uint16_t)ble_cn_handle);
        oz_wr16(ble_tx_pkt + 3, (uint16_t)(l + 4u));
        oz_wr16(ble_tx_pkt + 5, (uint16_t)l);
        oz_wr16(ble_tx_pkt + 7, q->cid);
        for (uint32_t i = 0; i < l; i++) {
            ble_tx_pkt[9 + i] = q->d[i];
        }
        ble_tx_total     = 9u + l;
        ble_tx_pos       = 0;
        ble_tx_active    = 1;
        ble_acl_inflight = 1;
        ble_tx_t0        = ms_now; // not the cycle counter: the core sleeps between events
        ble_txq_r++;
    }
    while (ble_tx_active && ble_rd_cb) {
        uint32_t n = ble_rd_len;
        if (ble_tx_pos + n > ble_tx_total) {
            ble_tx_active = 0; // the transport wants more than we have: should not happen
            ble_cn_errors++;
            break;
        }
        for (uint32_t i = 0; i < n; i++) {
            ble_rd_buf[i] = ble_tx_pkt[ble_tx_pos + i];
        }
        ble_tx_pos += n;
        void (*cb)(void *, uint32_t) = ble_rd_cb;
        void *d                      = ble_rd_dummy;
        ble_rd_cb                    = 0;
        if (ble_tx_pos == ble_tx_total) {
            ble_tx_active = 0;
        }
        cb(d, 0);
    }
    if ((ble_acl_inflight || ble_tx_active) && ms_now - ble_tx_t0 > 1000u) {
        ble_acl_inflight = 0;
        ble_tx_active    = 0;
        ble_ncp_to++;
    }
    ble_in_acl = 0;
}
// One event or ACL packet from the controller, as the serial transport would send it: buf[0] = type (4 event, 2 ACL).
static void ble_conn_packet(const uint8_t *buf, uint32_t len) {
    if (buf[0] == 2u && len >= 5u) { // ACL data: handle and flags, length, data
        uint16_t hf = (uint16_t)(buf[1] | (buf[2] << 8)), dl = (uint16_t)(buf[3] | (buf[4] << 8));
        if (dl > len - 5u) {
            dl = (uint16_t)(len - 5u);
        }
        if ((hf & 0xFFFu) == ble_cn_handle) {
            oz_acl_rx(&ble_gatt, (uint8_t)((hf >> 12) & 3u), buf + 5, dl);
        }
        return;
    }
    if (buf[0] != 4u || len < 3u) {
        return;
    }
    uint32_t evt = buf[1];
    if (evt == 0x3Eu && len >= 5u) { // LE meta event
        if (buf[3] == 1u && len >= 22u) { // LE Connection Complete
            if (buf[4] == 0) {
                ble_cn_handle = (uint32_t)(buf[5] | (buf[6] << 8)) & 0xFFFu;
                ble_cn_conn_n++;
                ble_cn_state = 1;
                ble_acl_reset();
            } else {
                ble_need_adv = 1;
            }
        }
    } else if (evt == 0x05u && len >= 7u) { // Disconnection Complete: status, handle, reason
        if (buf[3] == 0) {
            ble_cn_reason = buf[6];
            ble_cn_state  = 2;
            ble_cn_handle = 0xFFFFu;
            ble_need_adv  = 1; // ble_task switches advertising on again
            ble_acl_reset();
        }
    } else if (evt == 0x13u && len >= 8u) { // Number of Completed Packets
        ble_acl_inflight = 0;
    }
}
// The ROM's serial transport calls this with the packet to send. We take command results from it and tell the transport the packet was sent.
static void ble_eif_write(const uint8_t *buf, uint32_t len, void (*cb)(void *), void *dummy) {
    ble_conn_packet(buf, len);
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
        if (id && op == ble_reply_op && !ble_reply_got) {
            ble_reply_st  = status;
            ble_reply_got = id;
        }
    }
    cb(dummy);
}

static void ble_pump(void) { // the kernel, then the packets
    REG(H4TL_ENV) = (uint32_t)ble_eif_tab; // in case the ROM set its own table again
    if (OPT_HALF & 0x100u) {
        OPT_HALF &= (uint16_t)~0x100u;
    }
    ROM_RWIP_SCHEDULE();
    ble_acl_service();
}

// Sends one HCI command and waits up to 500 ms for the result. 1 = a result with status 0 arrived.
static int ble_hci_cmd(uint16_t opcode, const void *params, uint32_t n) {
    ble_reply_got = 0;
    ble_reply_op  = opcode;
    ROM_HCI_CMD_RECEIVED(opcode, n, params);
    uint32_t t0 = br_cyc();
    while (!ble_reply_got && br_cyc() - t0 < 500u * BR_MHZ * 1000u) {
        ble_pump();
    }
    return ble_reply_got && !ble_reply_st;
}

// ---------------------------------------------------------------- start-up (called once from app(), when the first page is up)
// A banner, for pairing and for a radio that does not start. Not for what is normal (started, connected, not paired): the page stands still under a banner,
// so every connection stopped the theme for 5 seconds. The app shows the state of the link.
#define BR_NOTICE(text) toast_show((text), 5u)

static uint32_t ble_ms_now(void) { // the screen's millisecond clock (SysTick): the cycle counter stops while the core dozes
    return ms_now;
}

static const uint8_t ble_adv_par[15] = {BR_ADV_INT & 0xFF, BR_ADV_INT >> 8, BR_ADV_INT & 0xFF, BR_ADV_INT >> 8, 0x00 /* ADV_IND */, 0x00 /* public */, 0x00, 0, 0, 0, 0, 0, 0, 0x07, 0x00};
static const uint8_t ble_adv_dat[32] = {18, 0x02, 0x01, 0x06, 0x0E, 0x09, 'O', 'p', 'e', 'n', 'Z', 'o', 'o', 'm', '-', 't', 'e', 's', 't'};
static const uint8_t ble_evm[8]  = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x1F, 0x00, 0x20};
static const uint8_t ble_levm[8] = {0x1F, 0, 0, 0, 0, 0, 0, 0};
static const uint8_t ble_one = 1;

static int ble_notify(void *ctx, const uint8_t *p, uint16_t n) {
    (void)ctx;
    if (ble_txq_w - ble_txq_r + 2u >= BR_TXQ) { // keep room: the ATT layer's own answers share the queue
        return 0;
    }
    return oz_notify(&ble_gatt, p, n);
}
static void ble_on_rx(void *ctx, const uint8_t *p, uint16_t n) {
    (void)ctx;
    ozl_rx_chunk(&ble_oza, p, n);
}
static int ble_real_cmd(struct ozl *a, const uint8_t *m, uint32_t n, uint8_t *out, uint32_t *outn);
static int ble_upload_queue(uint8_t cmd, const uint8_t *p, uint32_t n); // screen.c

// Returns 0 when the radio runs, else the stage that failed (1 PMU, 2 memory, 3 controller start, 4 reset or masks, 5 advertising).
static uint32_t ble_bringup(void) {
    uint8_t *stk = (uint8_t *)__ble_stack_low;
    for (uint32_t i = 0; i < 0x1C00u; i++) { // stack high-water mark: the part below the current stack pointer is filled with a pattern
        stk[i] = 0xA5;
    }
    ble_pmu_setup();
    REG(SYS_BASE + 0x10) |= 8u; // BLE phase match select (the stock does this at the start)
    if (ble_pmu_fail) {
        return 1;
    }
    uint32_t pm = br_irq_off(); // the controller's interrupt-controller set-up and memory set-up run with interrupts off, as in the beacon images
    ROM_INTC_INIT();
    for (uint32_t a = BR_EM; a < BR_EM + 0x2000u; a += 4) {
        REG(a) = 0;
    }
    {
        // The stock's formulas for the arrays that the controller's buffer code wants (all counts are in the header).
        uint32_t base  = (uint32_t)__ble_mem_start;
        uint32_t a_act = base, a_adv = a_act + CFG_ACT * 0x10u, a_rx = a_adv + CFG_ADV_ACT * 4u, a_tx = a_rx + CFG_RX_NUM * 8u,
                 a_ext = a_tx + CFG_TX_NUM * 8u, a_inf = a_ext + CFG_ADV_ACT * 8u + 8u, a_end = a_inf + CFG_ACT * 0x3Cu;
        ble_heap_start = (a_end + 3u) & ~3u;
        ble_heap_size  = (uint32_t)__ble_mem_end - ble_heap_start;
        for (uint32_t a = base; a < (uint32_t)__ble_mem_end; a += 4) { // zero the arrays; the heap gets a pattern (high-water mark, command 0xE2)
            REG(a) = a < a_end ? 0u : 0xA5A5A5A5UL;
        }
        ROM_EM_GEN_BASE_TABLE();
        if ((uint32_t)CFG_TX_NUM * CFG_BUF_SIZE + *(volatile uint16_t *)0x110001FCUL > 0x2000u) {
            br_irq_restore(pm);
            return 2;
        }
        ROM_BUF_INIT_ENV(base, a_adv, a_rx, a_tx, a_ext);
        ROM_LLM_INIT_ACT_INFO(a_inf);
    }
    REG(HOOK_LE_FEATS)       = 0x0001F9FDUL; // the stock image's value
    REG(HOOK_RF_INIT)        = (uint32_t)ble_rf_init_hook;
    REG(HOOK_GAPC_CONIDX)    = (uint32_t)bhk_stub_conidx;
    REG(HOOK_APPM_INIT)      = (uint32_t)bhk_stub_void;
    REG(HOOK_RWBLE_HL_INIT)  = (uint32_t)bhk_stub_void;
    REG(HOOK_SCH_ARB_DIRECT) = ROM_SCH_ARB_DIRECT;
    REG(HOOK_RTOS)           = (uint32_t)bhk_rtos_hook;
    OPT_HALF &= (uint16_t)~0x100u;
    if (!REG(HOOK_SLOT2LP)) {
        REG(HOOK_SLOT2LP) = ROM_SLOT_2_LPCYCLES;
    }
    ROM_RWIP_INIT(0);
    ble_eif_tab[0] = (uint32_t)ble_eif_read;
    ble_eif_tab[1] = (uint32_t)ble_eif_write;
    ble_eif_tab[2] = *(const uint32_t *)(0x0001E434UL + 8); // flow on / off of the ROM's own table
    ble_eif_tab[3] = *(const uint32_t *)(0x0001E434UL + 12);
    REG(H4TL_ENV)  = (uint32_t)ble_eif_tab;
    oz_gatt_init(&ble_gatt, ble_gatt_tx, 0);
    ROM_H4TL_START(H4TL_ENV); // the transport now asks ble_eif_read for its first byte
    uint32_t tc = ROM_KE_TASK_CREATE(TASK_HOST, &ble_host_desc);
    tc |= ROM_KE_TASK_CREATE(TASK_HOST_CONN_A, &ble_host_desc);
    tc |= ROM_KE_TASK_CREATE(TASK_HOST_CONN_B, &ble_host_desc);
    if (tc) {
        br_irq_restore(pm);
        return 3;
    }
    // The screen's interrupt set-up again (the controller's init may have changed the controller of interrupts): UART receive interrupt, vector table
    // with the radio entry (BLE_VTAB in irq_rx), priorities: the keyboard's UART above the radio, so a long radio interrupt never costs received bytes.
    irq_rx(fast_mode & FM_IRQ);
    *(volatile uint8_t *)0xE000E400UL = 0x80u; // interrupt 0 (radio): lower urgency
    *(volatile uint8_t *)(0xE000E400UL + UART0_IRQ) = 0x00u; // the UART: highest
    ble_state = BLE_RUN; // from here on irq_rx / the flash hooks keep the radio interrupt in order
    REG(0xE000E100UL) = 1u; // radio interrupt (interrupt 0) in the interrupt controller
    REG(BR_CORE) |= 0x40000000UL;
    br_irq_restore(pm);
    __asm__ volatile("cpsie i" ::: "memory");
    if (!ble_hci_cmd(0x0C03, 0, 0)) { // HCI reset
        return 4;
    }
    if (!ble_hci_cmd(0x0C01, ble_evm, 8) || !ble_hci_cmd(0x2001, ble_levm, 8)) { // the LE meta event on top of the default masks
        return 4;
    }
    if (!ble_hci_cmd(0x2006, ble_adv_par, sizeof ble_adv_par) || !ble_hci_cmd(0x2008, ble_adv_dat, sizeof ble_adv_dat)) {
        return 5;
    }
    if (!ble_hci_cmd(0x200A, &ble_one, 1)) { // advertising on
        return 5;
    }
    return 0;
}

// ---------------------------------------------------------------- the paired key (docs/screen-bluetooth.md 8.12)
// The flash functions run from RAM (their names are not matched by the .xip rules): the flash cannot be read while it is written.
static int ks_read(void *ctx, uint32_t addr, uint8_t *dst, uint32_t n) {
    (void)ctx;
    for (uint32_t i = 0; i < n; i++) {
        dst[i] = FL_PTR(addr)[i];
    }
    return 0;
}

__attribute__((noinline)) static int ks_erase(void *ctx, uint32_t addr) {
    (void)ctx;
    if (addr != OKS_ADDR_A && addr != OKS_ADDR_B) {
        return -1;
    }
    flash_protect(0);
    FL_BEGIN();
    FL_ERASE(addr, OKS_SECTOR);
    FL_DONE();
    flash_protect(1);
    return 0;
}

__attribute__((noinline)) static int ks_write(void *ctx, uint32_t addr, const uint8_t *src, uint32_t n) {
    (void)ctx;
    uint8_t b[OKS_SLOT];
    if (!oks_inside(addr, n) || n > sizeof b) {
        return -1;
    }
    for (uint32_t i = 0; i < n; i++) {
        b[i] = src[i]; // the source may be in flash
    }
    flash_protect(0);
    FL_BEGIN();
    FL_WRITE(addr, n, b);
    FL_DONE();
    flash_protect(1);
    return 0;
}

static const oks_flash_t ble_flash = {0, ks_read, ks_erase, ks_write};
static oks_t             ble_keys;
static oprx_t            ble_pv;
static uint8_t           ble_keys_ok; // the store opened and this boot is counted: without it the radio stays off

__attribute__((noinline)) static uint32_t ble_start(void) {
    if (!oz_rb_parse((const uint8_t *)OZ_RB_ADDR, ble_rb_words)) { // no radio data in this image: the radio is not started at all
        ble_state = BLE_NODATA;
        return 0;
    }
    if (!ble_keys_ok || !oks_has_key(&ble_keys)) { // not paired: the radio does not advertise
        return 0;
    }
    uint32_t r = ble_bringup();
    if (r) {
        ble_state = BLE_FAIL;
        ble_stage = (uint8_t)r;
        REG(0xE000E180UL) = 1u; // radio interrupt off again
        REG(BR_CORE) &= ~0x40000000UL;
        char t[12] = "BLE FAIL 0";
        t[9]       = (char)('0' + r);
        BR_NOTICE(t);
        return r;
    }
    ozl_init(&ble_oza, oks_key(&ble_keys), ble_notify, 0); // points into the store: a new key is used at once
    ble_oza.real     = ble_real_cmd;
    ble_gatt.on_rx   = ble_on_rx;
    ble_cn_state     = 0;
    ble_cn_handle    = 0xFFFFu;
    ble_seen_conn    = ble_cn_conn_n;
    return 0;
}

// ---------------------------------------------------------------- the commands that reach the screen (stage 1: SET_TIME and SHOW_TOAST, plus a test command)
// A command that comes over the radio is a frame from the keyboard link for the screen's own handler, with two differences: the answers that the handler
// would send to the keyboard (send_ack) are not sent, and only the commands listed here are accepted. Everything else is answered "refused".
#define BR_C_STATS 0xE2u // test: how much of the heap and the stack was touched (2 bytes each: heap size, heap used, stack size, stack used)

static uint32_t ble_words_touched(const uint32_t *lo, const uint32_t *hi, uint32_t pat, int from_end) { // size in bytes of the part that is not untouched
    const uint32_t *p;
    if (from_end) { // the stack grows down: the touched part is at the end
        for (p = lo; p < hi && *p == pat; p++) {
        }
        return (uint32_t)(hi - p) * 4u;
    }
    for (p = hi; p > lo && p[-1] == pat; p--) {
    }
    return (uint32_t)(p - lo) * 4u;
}

static int ble_real_cmd(struct ozl *a, const uint8_t *m, uint32_t n, uint8_t *out, uint32_t *outn) {
    (void)a;
    uint8_t        cmd = m[0];
    const uint8_t *p   = m + 1;
    uint32_t       pn  = n - 1u;
    if (cmd == BR_C_STATS) {
        uint32_t hs = ble_heap_size, hu = ble_words_touched((const uint32_t *)ble_heap_start, __ble_mem_end, 0xA5A5A5A5UL, 0);
        uint32_t ss = 0x2000u, su = ble_words_touched((const uint32_t *)__ble_stack_low, (const uint32_t *)((uint32_t)__ble_stack_low + 0x1C00u), 0xA5A5A5A5UL, 1);
        su = su ? su + 0x400u : 0x400u; // the top 1 KB was not pattern-filled (the stack in use at the start); counted as used
        out[0] = (uint8_t)(hs >> 8);
        out[1] = (uint8_t)hs;
        out[2] = (uint8_t)(hu >> 8);
        out[3] = (uint8_t)hu;
        out[4] = (uint8_t)(ss >> 8);
        out[5] = (uint8_t)ss;
        out[6] = (uint8_t)(su >> 8);
        out[7] = (uint8_t)su;
        *outn  = 8;
        return OZL_S_OK;
    }
    if (!ozw_cmd_allowed(m, n)) { // the outer limit shared with the PC side (wireless_auth.h): the keyboard's own frames, link speed, self-tests, unknown commands
        return OZL_S_REFUSED;
    }
    if (cmd == 0x38) { // time: 00 01 year(2) month day hour minute second weekday, as the keyboard link; the same range checks as the screen's handler
        if (pn < 10u || p[6] >= 24u || p[7] >= 60u || p[8] >= 60u || p[9] >= 7u || p[4] < 1u || p[4] > 12u || p[5] < 1u || p[5] > 31u) {
            return OZL_S_ARGS;
        }
        ble_origin = 1;
        handle_frame(cmd, p, (uint16_t)pn);
        ble_origin = 0;
        return OZL_S_OK;
    }
    if (cmd == 0x70 || cmd == 0x71 || cmd == 0x74 || cmd == 0x75) { // live values, texts, which pages, spectrum: as over the cable
        if (pn < 2u) {
            return OZL_S_ARGS;
        }
        ble_origin = 1;
        handle_frame(cmd, p, (uint16_t)pn);
        ble_origin = 0;
        return OZL_S_OK;
    }
    if (cmd >= 0x60 && cmd <= 0x63) { // theme and animation upload: the main loop does it and answers (flash is not written from here)
        return ble_upload_queue(cmd, p, pn);
    }
    if (cmd == 0x72) { // toast: 00 seconds text (printable ASCII only)
        if (pn < 3u) {
            return OZL_S_ARGS;
        }
        uint8_t  t[2 + OZL_TOAST_MAX];
        uint32_t len = pn - 2u < OZL_TOAST_MAX ? pn - 2u : OZL_TOAST_MAX;
        t[0]         = 0;
        t[1]         = p[1];
        for (uint32_t i = 0; i < len; i++) {
            uint8_t c = p[2 + i];
            t[2 + i]  = (c >= 0x20u && c < 0x7Fu) ? c : (uint8_t)'?';
        }
        ble_origin = 1;
        handle_frame(cmd, t, (uint16_t)(2u + len));
        ble_origin = 0;
        return OZL_S_OK;
    }
    if (cmd == 0x79) { // album cover pixels
        if (pn < 5u || p[0] != 0) {
            return OZL_S_ARGS;
        }
        ble_origin = 1;
        handle_frame(cmd, p, (uint16_t)pn);
        ble_origin = 0;
        return OZL_S_OK;
    }
    if ((cmd == 0x78 && pn >= 2u && p[1] >= 0xF8u && p[1] <= 0xFAu) || (cmd >= 0x7A && cmd <= 0x7C)) {
        return ble_upload_queue(cmd, p, pn); // the main loop runs it and answers, as for the cable
    }
    if (cmd == 0x7D) { // a 32-byte settings report for the keyboard (which decides what it accepts): relayed, answered later
        if (pn != 33u || p[0] != 0) {
            return OZL_S_ARGS;
        }
        uint8_t sum = (uint8_t)(0x7Du + pn);
        via_wait    = 1;
        uart_putc((char)0xA5);
        uart_putc(0x7D);
        uart_putc(0x00);
        uart_putc((char)pn);
        for (uint32_t i = 0; i < pn; i++) {
            sum = (uint8_t)(sum + p[i]);
            uart_putc((char)p[i]);
        }
        uart_putc((char)(uint8_t)~sum);
        return OZL_S_LATER;
    }
    (void)out;
    (void)outn;
    return OZL_S_REFUSED;
}

// ---------------------------------------------------------------- the service points
// The commands and the session logic: only when no pixel stream is open and no frame from the keyboard is being handled.
static void clk_normal(void); // screen.c
// A pairing frame from the keyboard, the timeouts, and what follows from a changed key.
static void ble_pair_task(void) {
    oprx_tick(&ble_pv, ms_now);
    if (!pv_cmd || up.active) {
        return;
    }
    if (!ble_keys_ok) { // the PC's questions are still answered (the reply says the store failed); a chord opens nothing on it
        ble_keys.fault = 1;
        if (pv_cmd == OPRX_PRESENCE) {
            pv_cmd = 0;
            return;
        }
    }
    clk_normal(); // the flash is written at 48 MHz only
    uint8_t  f[4 + OPRX_REPLY + 1] = {0xA5, OPRX_CMD, 0, 0};
    uint16_t k = oprx_frame(&ble_pv, &ble_keys, ms_now, pv_cmd, pv_buf, pv_len, f + 4);
    if (ble_pv.state == OPRX_STAGED) { // one hold of the keys pairs: the offer passed the keyboard only inside the window that hold opened
        oprx_presence(&ble_pv, &ble_keys, ms_now, 1);
    }
    for (uint32_t i = 0; i < sizeof pv_buf; i++) {
        pv_buf[i] = 0; // may hold the key
    }
    uint8_t from_keys = pv_cmd == OPRX_PRESENCE;
    pv_cmd            = 0;
    if (k) {
        uint8_t sum = 0;
        f[3]        = (uint8_t)k;
        for (uint32_t i = 1; i < 4u + k; i++) {
            sum += f[i];
        }
        f[4 + k] = (uint8_t)~sum;
        for (uint32_t i = 0; i < 5u + k; i++) {
            uart_putc((char)f[i]);
        }
    }
    uint8_t changed = oprx_key_changed(&ble_pv);
    char    t[24];
    oprx_line(&ble_pv, &ble_keys, t);
    if (from_keys || changed) { // not for the PC's status questions: the screen would blink
        BR_NOTICE(t);
    }
    if (!changed) {
        return;
    }
    if (ble_state != BLE_RUN) {
        if (oks_has_key(&ble_keys)) {
            ble_start(); // first pairing: the radio starts now
        }
        return;
    }
    uint8_t on = oks_has_key(&ble_keys) ? 1u : 0u;
    if (ble_oza.connected) {
        ble_oza.want_disc = 1;
    }
    (void)ble_hci_cmd(0x200A, &on, 1); // revoked: stop advertising
}

static void ble_task(void) {
    ble_pair_task();
    if (ble_state != BLE_RUN) {
        return;
    }
    uint32_t now = ble_ms_now();
    if (ble_cn_conn_n != ble_seen_conn) { // a new connection
        ble_seen_conn  = ble_cn_conn_n;
        ble_speed_t    = now;
        ble_speed_step = 0;
        if (ble_oza.connected) {
            ozl_disconnected(&ble_oza);
        }
        (void)ozl_connect(&ble_oza, now);
        if (!oks_has_key(&ble_keys)) {
            ble_oza.want_disc = 1;
        }
    }
    if (ble_cn_state != 1u && ble_oza.connected) {
        ozl_disconnected(&ble_oza);
    }
    if (ble_oza.connected && !ble_oza.hello_sent && !ble_oza.locked && (ble_gatt.ccc_tx & 1u)) {
        uint8_t nd[OZW_NONCE]; // the boot counter goes into the nonce: it never repeats over restarts
        if (oks_nonce(&ble_keys, br_cyc(), nd)) {
            for (uint32_t i = 0; i < OZW_NONCE; i++) {
                ble_oza.nd_prev[i] = nd[i];
            }
            ozl_hello(&ble_oza, now, br_cyc() ^ (ble_cn_conn_n << 8) ^ ble_cn_handle);
        }
    }
    if (ble_cn_state == 1u && ble_speed_step == 0 && now - ble_speed_t > 300u) {
        uint8_t dl[6]  = {(uint8_t)ble_cn_handle, (uint8_t)(ble_cn_handle >> 8), 251, 0, 0x48, 0x08}; // LE Set Data Length: 251 octets, 2120 us
        ble_speed_step = 1;
        (void)ble_hci_cmd(0x2022, dl, 6);
    }
    if (ble_cn_state == 1u && ble_speed_step == 1 && now - ble_speed_t > 1500u) {
        // L2CAP Connection Parameter Update Request: interval 7.5 to 15 ms, no latency, timeout 4 s (the PC decides)
        static const uint8_t up_req[12] = {0x12, 1, 8, 0, 6, 0, 12, 0, 0, 0, 0x90, 0x01};
        ble_speed_step = 2;
        ble_gatt_tx(0, 5, up_req, sizeof up_req);
    }
    ble_oza.ch = ble_gatt.mtu > 23u ? (uint16_t)(ble_gatt.mtu - 3u > OZL_CH_MAX ? OZL_CH_MAX : ble_gatt.mtu - 3u) : OZL_CH; // chunks as long as the PC allows
    ozl_poll(&ble_oza, now);
    if (ble_oza.want_disc && ble_cn_state == 1u) { // hang up (reason 0x13: remote user terminated)
        uint8_t dc[3] = {(uint8_t)ble_cn_handle, (uint8_t)(ble_cn_handle >> 8), 0x13};
        ble_oza.want_disc = 0;
        (void)ble_hci_cmd(0x0406, dc, 3);
    }
    if (ble_need_adv && oks_has_key(&ble_keys)) { // after a disconnect (or a failed connection) the controller does not advertise any more
        ble_need_adv = 0;
        if (ble_hci_cmd(0x200A, &ble_one, 1)) {
            if (ble_cn_state == 2u) {
                ble_cn_state = 0;
            }
        } else {
            ble_cn_errors++;
            ble_need_adv = 1;
        }
    }
}

// Called from uart_rx_poll(). Cheap when nothing is going on: the kernel pass at most every 0.5 ms.
__attribute__((noinline)) static void ble_service(void) {
    if (ble_in_svc || ble_held) {
        return;
    }
    if (ble_state != BLE_RUN) { // not paired yet: the radio is off, but the pairing frames must still be handled
        if (pv_cmd && !px_active && !rx_busy) {
            ble_in_svc = 1;
            rx_busy    = 1;
            ble_pair_task();
            rx_busy    = 0;
            ble_in_svc = 0;
        }
        return;
    }
    uint32_t c = br_cyc();
    if (c - ble_last_pump < BR_MHZ * 500u) {
        return;
    }
    ble_last_pump = c;
    ble_in_svc    = 1;
    ble_pump();
    if (!px_active && !rx_busy) {
        rx_busy = 1; // a keyboard frame must not be handled inside a command of the radio (and the other way round)
        ble_task();
        rx_busy = 0;
    }
    ble_in_svc = 0;
}
#endif
