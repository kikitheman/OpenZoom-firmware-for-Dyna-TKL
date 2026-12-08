// SPDX-License-Identifier: GPL-3.0-or-later
#include "quantum.h"
#include <hal.h>
#include "zd_trace.h"

#define TRACE_MAGIC 0x5A545246u // change when the layout changes

// .ram0 is a no-init section in the ChibiOS linker rules.
__attribute__((section(".ram0"))) zd_trace_t zd_trace;

#if ZD_DIAG
__attribute__((section(".ram0"))) zd_flog_t zd_flog;

void zd_flog_add(uint8_t dir, uint8_t cmd, uint8_t len, const uint8_t *payload) {
    zd_flog_entry_t *e = &zd_flog.e[zd_flog.head];
    zd_flog.head       = (zd_flog.head + 1) % ZD_FLOG_N;
    e->ms              = timer_read32();
    e->dir             = dir;
    e->cmd             = cmd;
    e->len             = len;
    for (uint8_t i = 0; i < 5; i++) e->b[i] = (payload && i < len) ? payload[i] : 0;
}
#endif // ZD_DIAG

void zd_trace_boot(void) {
#if ZD_DIAG
    if (zd_flog.magic != 0x474F4C46u) {
        memset(&zd_flog, 0, sizeof(zd_flog));
        zd_flog.magic = 0x474F4C46u;
    }
    zd_flog_add(2, CRM->CTRLSTS >> 24, 0, 0); // boot marker, cmd = reset flags
#endif
    uint8_t flags = (CRM->CTRLSTS >> 24) & 0xFF;
    CRM->CTRLSTS |= 1u << 24; // clear the reset flags so the next start shows only its own
    if (zd_trace.magic != TRACE_MAGIC) {
        memset(&zd_trace, 0, sizeof(zd_trace));
        zd_trace.magic = TRACE_MAGIC;
    }
    memmove(&zd_trace.run[1], &zd_trace.run[0], sizeof(zd_trace.run[0]) * (ZD_TRACE_RUNS - 1));
    memset(&zd_trace.run[0], 0, sizeof(zd_trace.run[0]));
    zd_trace.run[0].reset_flags = flags;
    zd_trace.run[0].stage       = ZD_STAGE_PRE_INIT;
    zd_trace.run[0].last_low_s  = 0xFFFF;
    zd_trace.boots++;
    zd_trace.slept_ms_last = zd_trace.slept_ticks_last = 0; // fields appended later: may hold old RAM contents
    zd_trace.ms_per_tick_x10 = 0;
    zd_trace.ertc_state = zd_trace.time_fixes = 0;
    zd_trace.keep_load = zd_trace.keep_saves = 0;
    zd_trace.keep_year = 0;

    // Voltage monitor: flag set while VDD is below 2.9 V (normal is 3.3 V).
    CRM->APB1EN |= CRM_APB1EN_PWCEN;
    (void)CRM->APB1EN;
    PWC->CTRL = (PWC->CTRL & ~PWC_CTRL_PVMSEL_Msk) | PWC_CTRL_PVMSEL_LEV7 | PWC_CTRL_PVMEN;
}

void zd_trace_task(uint8_t state) {
    if (PWC->CTRLSTS & PWC_CTRLSTS_PVMOF) {
        zd_trace_run_t *r = &zd_trace.run[0];
        if (r->low_polls != 0xFFFF) r->low_polls++;
        r->last_low_s = timer_read32() / 1000;
    }
    uint32_t now                 = timer_read32();
    zd_trace.run[0].end_state    = state;
    zd_trace.run[0].end_uptime_s = now / 1000;
    zd_trace.run[0].end_ms       = now > 0xFFFF ? 0xFFFF : now;
    if (zd_trace.run[0].stage < ZD_STAGE_RUNNING) zd_trace.run[0].stage = ZD_STAGE_RUNNING;
}

uint32_t zd_cyc(void) {
    return DWT->CYCCNT;
}

void zd_stall_since(uint8_t id, uint32_t t0) {
    uint32_t us = (DWT->CYCCNT - t0) / (CPU_CLOCK / 1000000UL);
    if (id < ZD_STALL_N && us > zd_trace.stall.max_us[id]) zd_trace.stall.max_us[id] = us > 0xFFFF ? 0xFFFF : (uint16_t)us;
}

void zd_trace_screen(uint16_t tx, uint16_t rx) {
    zd_trace.run[0].screen_tx = tx;
    zd_trace.run[0].screen_rx = rx;
}

void zd_trace_stage(uint8_t stage) {
    uint32_t now           = timer_read32();
    zd_trace.run[0].stage  = stage;
    zd_trace.run[0].end_ms = now > 0xFFFF ? 0xFFFF : now;
}

void zd_trace_mark(uint8_t mark) {
    zd_trace.run[0].end_mark = mark;
}

// A fault used to stop the keyboard dead (ChibiOS loops forever). Log it and restart.
static void fault_reset(uint8_t mark, uint32_t *frame) {
    zd_trace.run[0].end_mark     = mark;
    zd_trace.run[0].end_fault_pc = frame ? frame[6] : 0;
    NVIC_SystemReset();
}

__attribute__((used)) void zd_fault_c(uint32_t *frame) {
    fault_reset(ZD_MARK_HARDFAULT, frame);
}

__attribute__((naked)) void HardFault_Handler(void) {
    __asm volatile("tst lr, #4\n ite eq\n mrseq r0, msp\n mrsne r0, psp\n b zd_fault_c\n");
}
__attribute__((naked)) void MemManage_Handler(void) {
    __asm volatile("tst lr, #4\n ite eq\n mrseq r0, msp\n mrsne r0, psp\n b zd_fault_c\n");
}
__attribute__((naked)) void BusFault_Handler(void) {
    __asm volatile("tst lr, #4\n ite eq\n mrseq r0, msp\n mrsne r0, psp\n b zd_fault_c\n");
}
__attribute__((naked)) void UsageFault_Handler(void) {
    __asm volatile("tst lr, #4\n ite eq\n mrseq r0, msp\n mrsne r0, psp\n b zd_fault_c\n");
}

#if ZD_DIAG
// Diagnostic PC sampler (ZD_WDT builds): a timer interrupt at top priority stores the interrupted
// program counter, so after a watchdog reset the last samples show where the processor was stuck.
__attribute__((section(".ram0"))) volatile uint32_t zd_pcs[8]; // [0..5] ring of PCs, [6] head, [7] last LR

__attribute__((section(".ram0"))) volatile uint32_t zd_pcs_x[8];

void zd_pcs_c(uint32_t *frame, uint32_t lr) {
    TMR6->ISTS = 0;
    uint32_t h = zd_pcs[6];
    zd_pcs[h % 6] = frame[6];
    zd_pcs[6]     = (h + 1) % 6;
    zd_pcs[7]     = lr;
    zd_pcs_x[0]   = SD5.usart->STS;
    zd_pcs_x[1]   = SD2.usart->STS;
    zd_pcs_x[2]   = SD5.usart->CTRL1 | (SD5.usart->CTRL3 << 16);
    zd_pcs_x[3]   = SD2.usart->CTRL1 | (SD2.usart->CTRL3 << 16);
    zd_pcs_x[4]   = NVIC->IABR[0];
    zd_pcs_x[5]   = NVIC->IABR[1];
    zd_pcs_x[6]   = NVIC->IABR[2];
}

__attribute__((naked)) void Vector118(void) {
    __asm volatile("mov r1, lr\n tst lr, #4\n ite eq\n mrseq r0, msp\n mrsne r0, psp\n b zd_pcs_c\n");
}

__attribute__((section(".ram0"))) volatile uint32_t zd_pcs_saved[8];
__attribute__((section(".ram0"))) volatile uint32_t zd_pcs_saved_x[8]; // copy taken at the boot after a watchdog reset

void zd_pcs_start(void) {
    if (zd_trace.run[0].reset_flags & (1u << 5)) { // WDT reset: keep the samples from the hang
        for (uint8_t i = 0; i < 7; i++) { zd_pcs_saved[i] = zd_pcs[i]; zd_pcs_saved_x[i] = zd_pcs_x[i]; }
    }
    CRM->APB1EN |= CRM_APB1EN_TMR6EN;
    (void)CRM->APB1EN;
    TMR6->DIV  = 215;
    TMR6->PR   = 999;
    TMR6->IDEN = 1;
    TMR6->CTRL1 |= 1;
    NVIC_SetPriority(TMR6_GLOBAL_IRQn, 0);
    NVIC_EnableIRQ(TMR6_GLOBAL_IRQn);
}

__attribute__((section(".ram0"))) zd_rlog_t zd_rlog;

void zd_rlog_add(uint8_t dir, const char *text) {
    if (zd_rlog.magic != 0x524C4F47u) {
        memset(&zd_rlog, 0, sizeof(zd_rlog));
        zd_rlog.magic = 0x524C4F47u;
    }
    static uint32_t last_hid;
    if (!strncmp(text, "HID=", 4) || !strncmp(text, "AT+HID=", 7)) { // key frames would flood the log: one sample per second
        if (timer_elapsed32(last_hid) < 1000) return;
        last_hid = timer_read32();
        text     = "HID frame";
    }
    if (strstr(text, "BATSTATE") || strstr(text, "LEDPAGE")) return; // chatty, not needed
    zd_rlog_entry_t *e = &zd_rlog.e[zd_rlog.head];
    zd_rlog.head       = (zd_rlog.head + 1) % ZD_RLOG_N;
    e->ms              = timer_read32();
    e->dir             = dir;
    memset(e->text, 0, sizeof(e->text));
    strncpy(e->text, text, sizeof(e->text));
}
#endif // ZD_DIAG
