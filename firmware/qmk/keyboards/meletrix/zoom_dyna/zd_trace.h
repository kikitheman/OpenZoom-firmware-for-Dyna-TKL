// SPDX-License-Identifier: GPL-3.0-or-later
// Reset log kept in RAM that is not cleared at start-up, so it survives software
// and pin resets (not a full power loss). Read with "tools/winhid.py trace".
#pragma once
#include <stdint.h>

enum {
    ZD_MARK_NONE         = 0,
    ZD_MARK_DFU_FALLBACK = 1, // dfu_fallback_task jumped to the bootloader
    ZD_MARK_SHUTDOWN     = 2, // QMK reset / bootloader keycode or command
    ZD_MARK_HARDFAULT    = 3, // fault handler (then reset)
    ZD_MARK_OTHER_FAULT  = 4,
};

enum {
    ZD_STAGE_PRE_INIT = 1,  // keyboard_pre_init_kb
    ZD_STAGE_POST_INIT,     // keyboard_post_init_kb entered
    ZD_STAGE_LED_POWER,     // LED supply switched on
    ZD_STAGE_SCREEN_INIT,   // screen pins and UART set up
    ZD_STAGE_RADIO_INIT,    // zw_init done
    ZD_STAGE_RUNNING,       // main loop running
};

#define ZD_TRACE_RUNS 6
typedef struct {
    uint8_t  reset_flags; // CRM CTRLSTS bits 31..24 at this start
    uint8_t  end_mark;    // how this run ended (ZD_MARK_*), 0 = unknown
    uint8_t  end_state;   // bit0 VBUS, bit1 wireless output, bit2 shift mods, bit3 screen on
    uint8_t  batt_percent; // last level from the radio, 255 = unknown
    uint16_t end_uptime_s;
    uint8_t  late_wakes;  // screen wakes sent on battery in this run
    uint8_t  stage;       // last start-up step reached (ZD_STAGE_*)
    uint32_t end_fault_pc;
    uint16_t low_polls;   // polls that saw VDD below 2.9 V (voltage monitor), saturating
    uint16_t last_low_s;  // uptime of the last such poll, 0xFFFF = never
    uint16_t screen_tx;   // frames sent to the screen
    uint16_t screen_rx;   // frames received from the screen
    uint16_t end_ms;      // uptime in ms at the last update (saturates at 65535)
    uint16_t wake_link_ms; // time from the key press that woke the radio to the link coming up (0xFFFF = 65 s or more)
} zd_trace_run_t;

// Longest time (us, since power-up, DWT cycle counter) one call of each task took. Shows which task can stall the main
// loop: read with "winhid.py trace" next to loop_max_us (longest whole pass in the last second). 0 = never ran / counter off.
enum {
    ZD_STALL_FLUSH,  // RGB frame conversion (ws2812_flush wrapper, zd_rgb_flush.c); a skipped frame counts too
    ZD_STALL_ZW,     // zw_task (connection management, power pins, radio)
    ZD_STALL_RADIO,  // radio_task (inside zw_task)
    ZD_STALL_SCREEN, // zd_screen_task (screen link, status block, weather/time resend)
    ZD_STALL_SLEEP,  // sleep_task (lights, screen blank)
    ZD_STALL_EEPROM, // flash writes for weather and per-key colours (inside zd_screen_task / the raw HID handler)
    ZD_STALL_HK,     // whole housekeeping_task_kb body
    ZD_STALL_N = 8,
};
typedef struct {
    uint16_t max_us[ZD_STALL_N];
} zd_stall_t;

typedef struct {
    uint32_t       magic;
    uint8_t        boots;
    uint8_t        dropped_keys; // key frames dropped because the link did not come up in time (since power loss)
    uint8_t        mcu_sleeps; // times the processor entered deep sleep (since power loss)
    uint8_t        mcu_wakes;  // times it came back
    uint8_t        scr_off;    // "screen off" commands sent (since power loss)
    uint8_t        scr_keep;   // keep-alive pulses sent (since power loss)
    uint8_t        blanks;     // times lights and screen were blanked for sleep
    uint8_t        sleep_reqs; // Fn+Caps requests
    uint16_t       loops_per_s; // main-loop passes (= matrix scans) in the last full second
    uint8_t        off_skip_usb;   // blank wanted the screen off but USB power was seen
    uint8_t        off_skip_state; // blank wanted the screen off but the driver thought it was already off
    uint8_t        blank_ctx;      // state at the last blank: b0 VBUS, b1 charging, b2 wireless out, b3 USB suspended, b4 USB active, b5 Fn+Caps pending, b6 screen on
    uint8_t        scan_rejects; // matrix columns whose changed reading was a glitch (second reading = previous scan), saturating
    uint16_t       loop_max_us;  // longest main-loop pass (us, DWT cycle counter) in the last full second, 0 = counter not running
    zd_trace_run_t run[ZD_TRACE_RUNS]; // run[0] = current run
    zd_stall_t     stall;              // appended after run[]: the offsets above did not move
    // Deep-sleep clock (ZD_SLEEP_TIME_FIX, zd_sleep.c). Cleared at every start. Offsets 180..191.
    uint32_t       slept_ms_last;      // last deep sleep as added to the screen clock (ms)
    uint32_t       slept_ticks_last;   // same in ERTC ticks (about 1 s each, nominal)
    uint16_t       ms_per_tick_x10;    // calibration: ms per ERTC tick x 10 (nominal 9984), 0 = not calibrated yet
    uint8_t        ertc_state;         // b0 ERTC started, b1 counter seen advancing, b2 last conversion used the calibration,
                                       // b3 ERTC and anchor kept over the last reset, b4 a deep sleep could not be measured (clock stale)
    uint8_t        time_fixes;         // wakes that added a non-zero sleep time to the clock
    // Saved screen clock (zd_screen_keep.c). Offsets 192..195.
    uint8_t        keep_load;          // b0 load ran, b1 magic ok, b2 check ok, b3 time restored from flash, b4 time rebuilt from the ERTC anchor
    uint8_t        keep_saves;         // saves of the clock block since start (saturating)
    uint16_t       keep_year;          // year found in the block when it was read at start (0 = none)
} zd_trace_t;

extern zd_trace_t zd_trace;
void              zd_trace_boot(void); // first thing in keyboard_pre_init_kb
void              zd_trace_task(uint8_t state);
void              zd_trace_mark(uint8_t mark);
void              zd_trace_screen(uint16_t tx, uint16_t rx);
void              zd_trace_stage(uint8_t stage);
uint32_t          zd_cyc(void);                          // DWT cycle counter (0 until it is switched on)
void              zd_stall_since(uint8_t id, uint32_t t0); // keep the longest (now - t0) in us for task id

// ZD_DIAG (config.h): 1 = the debug logs below are built (default build). 0 = release build
// (make ... ZD_RELEASE=yes): screen link log, radio AT log and PC sampler are left out, their
// functions become empty inlines. The reset log above is always built.
#ifndef ZD_DIAG
#    define ZD_DIAG 1
#endif

#if ZD_DIAG
// Screen link event log kept in no-init RAM (survives resets). Records only traffic while the
// screen is "off", plus power commands and boots. Read with "tools/winhid.py flog".
#define ZD_FLOG_N 24
typedef struct {
    uint32_t ms;      // uptime of that run
    uint8_t  dir;     // 0 frame from screen, 1 frame to screen, 2 boot, 3 stray byte from screen
    uint8_t  cmd;
    uint8_t  len;
    uint8_t  b[5];    // first payload bytes
} zd_flog_entry_t;
typedef struct {
    uint32_t        magic;
    uint8_t         head; // next slot
    uint8_t         pad[3];
    zd_flog_entry_t e[ZD_FLOG_N];
} zd_flog_t;
extern zd_flog_t zd_flog;
void             zd_flog_add(uint8_t dir, uint8_t cmd, uint8_t len, const uint8_t *payload);

extern volatile uint32_t zd_pcs[8];
extern volatile uint32_t zd_pcs_saved[8];
extern volatile uint32_t zd_pcs_saved_x[8];
void zd_pcs_start(void);

// Radio AT command log (what the keyboard sent to the radio module and what came back).
#define ZD_RLOG_N 120
typedef struct {
    uint32_t ms;
    uint8_t  dir; // 0 = to module, 1 = from module
    char     text[11];
} __attribute__((packed)) zd_rlog_entry_t;
typedef struct {
    uint32_t        magic;
    uint8_t         head, pad[3];
    zd_rlog_entry_t e[ZD_RLOG_N];
} zd_rlog_t;
extern zd_rlog_t zd_rlog;
void             zd_rlog_add(uint8_t dir, const char *text);
#else
static inline void zd_flog_add(uint8_t dir, uint8_t cmd, uint8_t len, const uint8_t *payload) {
    (void)dir;
    (void)cmd;
    (void)len;
    (void)payload;
}
static inline void zd_rlog_add(uint8_t dir, const char *text) {
    (void)dir;
    (void)text;
}
#endif // ZD_DIAG
