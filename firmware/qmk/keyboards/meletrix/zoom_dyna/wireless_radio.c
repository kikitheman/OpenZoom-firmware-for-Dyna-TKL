// SPDX-License-Identifier: GPL-3.0-or-later
// Clean-room driver for the radio module. Written only from docs/protocol-specs.md
// Part A (section references like "A.4" point there), docs/wireless.md and the
// public interface in wireless_radio.h. See README.md for every GAP.
//
// Design: one cooperative state machine, no blocking waits.
//   - phase:   reset pulse sequence / normal run / asleep / waiting to retry / quiet
//   - steps:   a small FIFO of AT commands; one is in flight at a time
//   - frames:  a FIFO of HID reports, sent only when the link is up and no command runs
//   - rx:      line splitter, then handle_line()
// Commands that must never be sent (module update, factory reset) have no op below.

#include "wireless_radio.h"
#include "zd_batlog.h"
#include "zd_trace.h"
#include "zd_game.h"

#include <hal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// ---------------------------------------------------------------- tunables
// Values marked "spec" come from protocol-specs.md. Values marked GAP are not in the
// specs: conservative defaults to be measured (README.md, "GAP list").

#ifndef RADIO_NAME_BASE
#    define RADIO_NAME_BASE "OpenZoom TKL" // spec A.4
#endif
#define RADIO_BAUD 230400  // spec A.1
#define RADIO_RESET_PIN C14 // spec A.1, active low

// Reset sequence (spec A.3, the values that are listed as working)
#define RST_AFTER_CMD_MS 20
#define RST_LOW_MS 50
#define RST_SETTLE_MS 250
#define START_MAX_FAILS 3     // spec A.3
#define START_RETRY_MS 30000  // spec A.3
#define BOOT_BANNER_GUARD_MS 3000 // spec A.3 step 6

// Per-command tries and timeouts. Spec A.4 gives AT (3 x 1 s), KEYBOARD (5 x 500 ms),
// NAME per channel (3 x 300 ms), DISCONN (2 x 300 ms).
// GAP: every other value below is a guess.
#define SCRIPT_TRIES 3        // GAP: tries for init-script commands other than AT
#define SCRIPT_TIMEOUT_MS 1000 // GAP: stock figure is 1000 ms per command (older image), spec A.4
#define VERSION_TRIES 1       // GAP: spec A.3 says "no +VERSION line = reset"; tries not given
#define CONNECT_TRIES 3       // GAP: tries for AT+CONN=3 / AT+DISCOVER=2
#define CONNECT_TIMEOUT_MS 500 // GAP
#define QUERY_BATSTATE_TIMEOUT_MS 1000 // GAP
#define QUERY_LEDPAGE_TIMEOUT_MS 500   // GAP
#define QUERY_CONN_TIMEOUT_MS 500      // GAP
#define WAKE_AT_TIMEOUT_MS 100  // spec A.5 (0x40/0x80): "wait up to 100 ms"
#define STANDBY_RECONNECT_MS 4000 // cable in, link down: retry the last host this often
#define DEEPSLEEP_HOLD_MS 100   // GAP: no reply is awaited; hold time before declaring asleep
#define ERROR_RETRY_DELAY_MS 100 // GAP: delay before re-sending after an ERROR<n> reply

// Link behaviour
#define CONNECTING_GIVE_UP_MS 17000   // spec A.4 ("about 17 s"); GAP: used as our own timer
#define PAIRING_GIVE_UP_MS 120000     // spec A.4 ("about 120 s", not measured); GAP: our own timer
#define SWITCH_EVENT_IGNORE_MS 800    // spec A.5
#define MISSED_EVENT_CHECK_MS 1500    // spec A.6
// Wake from the module's deep sleep (DESIGN, 2026-12-18): it took 3.1 s to the link (trace, 2.4 GHz). See g.quick.
#define QUICK_CHECK_MS 250            // first AT+CONN? after AT+CONN, in case the connect event was missed
#define QUICK_RECHECK_MS 500          // and again this often while connecting
#define QUICK_BATTERY_MS 2000         // battery query this long after the start instead of inside it
#define IDLELONG_DELAY_MS 3000        // longer module idle time, sent this long after the link is up
#define LEDPAGE_DELAY_MS 150          // spec A.6
#define BATTERY_REFRESH_MS 60000      // spec A.6
#define RECONNECT_MIN_INTERVAL_MS 2000 // spec A.6
#define KEY_MAX_AGE_MS 5000           // spec A.6
#define OTA_QUIET_MS 60000            // spec A.5 ("OTA:02": stock stays quiet 60 s)

// Pacing (spec A.5 / A.7). The gap between two HID frames is an OpenZoom design value (protocol-specs.md A.7 [DESIGN]),
// not a module limit that is known from the specs. The gaps may be changed at build time (-DHID_GAP_24G_MS=1) to test;
// the defaults were lowered to 1 ms (2.4 GHz) and 3 ms (Bluetooth) on 2026-12-08 and must pass a fast-roll test on hardware
// (docs/latency-wireless-and-wake.md, test W3). The module's own pause request (event 0x200) still applies on top.
#ifndef HID_GAP_BT_MS
#    define HID_GAP_BT_MS 3 // was 5 (2026-12-08): shorter gap for fast rolls; keep only if a fast-roll test shows no dropped or stuck keys
#endif
#ifndef HID_GAP_24G_MS
#    define HID_GAP_24G_MS 1 // was 2 (2026-12-08): same condition; revert with -DHID_GAP_24G_MS=2
#endif
#define PAUSE_BT_MS 50
#define PAUSE_24G_MS 20
#define HID_TO_CMD_GAP_MS 10 // spec A.2

// Queries (battery, LED page) are optional work: they must not sit in front of a key frame. While a key frame is queued
// or one left less than QUERY_TYPING_QUIET_MS ago they are held back, but never longer than QUERY_MAX_DEFER_MS past their
// due time (so the Caps/Num LED state and the battery level still arrive during long typing). Design values.
#ifndef QUERY_TYPING_QUIET_MS
#    define QUERY_TYPING_QUIET_MS 60
#endif
#ifndef QUERY_MAX_DEFER_MS
#    define QUERY_MAX_DEFER_MS 1000
#endif

// Queue sizes
#define FRAME_QUEUE_SIZE 32 // spec A.7 (OpenZoom value)
#define STEP_QUEUE_SIZE 16  // GAP: longest burst is the 11-step script; 16 leaves headroom

// Buffer sizes (spec A.2: command <= 31 chars, line < 96 chars)
#define LINE_MAX 112
#define CMD_MAX 48

// Event bits (spec A.5; all meanings are inferred in the spec)
#define EVT_DOWN_MASK 0x0Bu // 0x01 | 0x02 | 0x08
#define EVT_CONNECTED 0x04u
#define EVT_LOST 0x10u
#define EVT_IDLE_MASK 0xC0u // 0x40 | 0x80
#define EVT_IDLE_OVER 0x100u
#define EVT_PAUSE 0x200u
#define EVT_LINK_MASK (EVT_DOWN_MASK | EVT_CONNECTED | EVT_LOST)

#define LOCK_USAGE_CAPS 0x39
#define LOCK_USAGE_SCROLL 0x47
#define LOCK_USAGE_NUM 0x53

// ---------------------------------------------------------------- command table

typedef enum { X_OK, X_VERSION, X_BATSTATE, X_CONNQ, X_LEDPAGE, X_NONE } expect_t;

typedef enum {
    OP_AT,         // start-up alive check
    OP_VERSION,
    OP_NAME_BASE,
    OP_AUTOIDLE,
    OP_IDLETIMES,
    OP_IDLELONG, // the same command with a time longer than our own deep sleep timer
    OP_VIDPID,
    OP_EVENT,
    OP_MODULETYPE,
    OP_KEYBOARDQ,
    OP_BATCHARGE,
    OP_BATSTATE,
    OP_KEYBOARD,   // select host channel
    OP_NAME_CH,    // per-channel name
    OP_CONN,       // reconnect to last host
    OP_DISCOVER,   // pairing
    OP_CONNQ,
    OP_LEDPAGE,
    OP_DISCONN,
    OP_DEEPSLEEP,
    OP_QUICK_AT,   // alive check in a quick start: the module may still be booting, so ask often
    OP_WAKE_AT,    // "AT" sent before a frame when the module said it was idle
#ifdef ZD_BATPROBE
    OP_BATPROBE,   // a guessed command that might set the level the module reports (radio_bat_probe)
#endif
    OP_COUNT
} op_t;

typedef struct {
    expect_t expect;
    uint8_t  tries;
    uint16_t timeout_ms;
    bool     fatal; // GAP: running out of tries restarts the module (spec says so only for VERSION)
} op_info_t;

static const op_info_t op_info[OP_COUNT] = {
    [OP_AT]        = {X_OK, 3, 1000, true},                                       // spec A.4
    [OP_VERSION]   = {X_VERSION, VERSION_TRIES, SCRIPT_TIMEOUT_MS, true},
    [OP_NAME_BASE] = {X_OK, SCRIPT_TRIES, SCRIPT_TIMEOUT_MS, true},
    [OP_AUTOIDLE]  = {X_OK, SCRIPT_TRIES, SCRIPT_TIMEOUT_MS, true},
    [OP_IDLETIMES] = {X_OK, SCRIPT_TRIES, SCRIPT_TIMEOUT_MS, true},
    [OP_IDLELONG]  = {X_OK, 1, 200, false}, // only 600 is known to be accepted: a refusal leaves that in force
    [OP_VIDPID]    = {X_OK, SCRIPT_TRIES, SCRIPT_TIMEOUT_MS, true},
    [OP_EVENT]     = {X_OK, SCRIPT_TRIES, SCRIPT_TIMEOUT_MS, true},
    [OP_MODULETYPE] = {X_OK, SCRIPT_TRIES, SCRIPT_TIMEOUT_MS, true},
    [OP_KEYBOARDQ] = {X_OK, SCRIPT_TRIES, SCRIPT_TIMEOUT_MS, true},
    [OP_BATCHARGE] = {X_OK, SCRIPT_TRIES, SCRIPT_TIMEOUT_MS, true},
    [OP_BATSTATE]  = {X_BATSTATE, 1, QUERY_BATSTATE_TIMEOUT_MS, false},
    [OP_KEYBOARD]  = {X_OK, 5, 500, true},                                        // spec A.4
    [OP_NAME_CH]   = {X_OK, 3, 300, false},                                       // spec A.4 (not fatal: GAP)
    [OP_CONN]      = {X_OK, CONNECT_TRIES, CONNECT_TIMEOUT_MS, false},
    [OP_DISCOVER]  = {X_OK, CONNECT_TRIES, CONNECT_TIMEOUT_MS, false},
    [OP_CONNQ]     = {X_CONNQ, 1, QUERY_CONN_TIMEOUT_MS, false},
    [OP_LEDPAGE]   = {X_LEDPAGE, 1, QUERY_LEDPAGE_TIMEOUT_MS, false},
    [OP_DISCONN]   = {X_OK, 2, 300, false},                                       // spec A.6
    [OP_DEEPSLEEP] = {X_NONE, 1, DEEPSLEEP_HOLD_MS, false},
    [OP_QUICK_AT]  = {X_OK, 10, 100, true},
    [OP_WAKE_AT]   = {X_OK, 1, WAKE_AT_TIMEOUT_MS, false},
#ifdef ZD_BATPROBE
    [OP_BATPROBE]  = {X_OK, 1, 500, false},
#endif
};

// The start-up script, in the order of spec A.4.
static const op_t start_script[] = {
    OP_AT,        OP_VERSION,  OP_NAME_BASE, OP_AUTOIDLE, OP_IDLETIMES, OP_VIDPID,
    OP_EVENT,     OP_MODULETYPE, OP_KEYBOARDQ, OP_BATCHARGE, OP_BATSTATE,
};

// After a wake: the settings only. Version, channel query and battery level are not needed to send keys; the battery level is
// asked for later, and a failure falls back to the full script.
static const op_t quick_script[] = {
    OP_QUICK_AT, OP_AUTOIDLE, OP_IDLETIMES, OP_VIDPID, OP_EVENT, OP_MODULETYPE, OP_BATCHARGE,
};

// ---------------------------------------------------------------- state

typedef enum {
    PH_RESET_CMD,    // AT+RESET sent, waiting before the pin pulse
    PH_RESET_LOW,    // PC14 held low
    PH_RESET_SETTLE, // PC14 released, module booting
    PH_RUN,          // script, select and normal operation
    PH_ASLEEP,
    PH_RETRY_WAIT,   // module did not answer; waiting before trying again
    PH_QUIET,        // module said it is updating itself: send nothing
} phase_t;

typedef struct {
    uint8_t  type;
    uint8_t  len;
    uint8_t  data[ZW_FRAME_DATA_MAX];
    bool     keep; // synthetic release frame: exempt from ageing
    uint32_t t;    // time queued
} frame_t;

typedef struct {
    uint8_t op;
    uint8_t arg;
} step_t;

static struct {
    // lifecycle
    phase_t   phase;
    uint32_t  phase_t0;
    zw_link_t link;
    uint32_t  link_since;
    uint8_t   fail_count;
    bool      in_script;
    bool      quick;     // started by a wake from module deep sleep, until the link is up
    bool      sleep_req;
    bool      sleeping; // DISCONN / DEEPSLEEP sequence queued or running
    bool      uart_up;
    bool      booted;    // "System is up" seen since the reset pulse
    uint32_t  setup_done_ms;
    uint32_t  quiet_until;

    // channel
    uint8_t  channel;
    bool     pair_req;
    uint32_t switch_ms;

    // link supervision
    bool     connq_pending;
    uint32_t connq_due;
    uint32_t last_conn_req_ms;
    bool     mod_idle;
    bool     power_dirty;
    bool     idlelong_pending;
    uint32_t idlelong_due;
    bool     ledpage_pending;
    uint32_t ledpage_due;
    uint32_t bat_due;

    // module data
    uint8_t  bat_pct;
    uint16_t bat_mv;
    uint8_t  host_leds;

    // trace: time of the wake that started the module (0 = none pending), for wake_link_ms
    uint32_t woke_at;

    // pacing
    uint32_t next_tx_ms;
    uint32_t last_hid_ms;

    // queues
    frame_t  tq[FRAME_QUEUE_SIZE];
    uint8_t  tq_n;
    step_t   sq[STEP_QUEUE_SIZE];
    uint8_t  sq_n;

    // line receiver
    char    line[LINE_MAX];
    uint8_t line_n;
} g;

static struct {
    bool     active;
    uint8_t  op;
    uint8_t  arg;
    uint8_t  tries_left;
    uint32_t deadline;
} cmd;

// ---------------------------------------------------------------- helpers

static inline bool reached(uint32_t now, uint32_t t) {
    return (int32_t)(now - t) >= 0;
}

static void set_link(zw_link_t l, uint32_t now) {
    if (g.link == l) return;
    g.link       = l;
    g.link_since = now;
    if (l == ZW_LINK_UP && g.woke_at) { // wake (from module sleep) to link up, shown by winhid.py trace
        uint32_t d                   = now - g.woke_at;
        zd_trace.run[0].wake_link_ms = d > 0xFFFF ? 0xFFFF : (uint16_t)d;
        g.woke_at                    = 0;
    }
    zw_status_changed_kb();
}

static bool valid_wireless_channel(uint8_t ch) {
    return ch == ZW_CH_BT1 || ch == ZW_CH_BT2 || ch == ZW_CH_BT3 || ch == ZW_CH_24G;
}

static uint8_t hid_gap_ms(void) {
    return g.channel == ZW_CH_24G ? HID_GAP_24G_MS : HID_GAP_BT_MS;
}

static uint8_t pause_ms(void) {
    return g.channel == ZW_CH_24G ? PAUSE_24G_MS : PAUSE_BT_MS;
}

// ---------------------------------------------------------------- UART

static void uart_write(const uint8_t *p, size_t n) {
    // Short blocking write (<= 32 bytes at 230400 baud is about 1.4 ms).
    sdWriteTimeout(&SD2, p, n, TIME_MS2I(20));
}

static void uart_line(const char *s) {
    zd_rlog_add(0, s);
    uint8_t buf[CMD_MAX + 2];
    size_t  n = strnlen(s, CMD_MAX);
    memcpy(buf, s, n);
    buf[n++] = '\r';
    buf[n++] = '\n';
    uart_write(buf, n);
}

static void uart_open(void) {
    if (g.uart_up) return;
    // The board enables SERIAL with SD2 = USART2 (mcuconf.h) and a 1024 byte buffer (halconf.h).
    static const SerialConfig cfg = {.speed = RADIO_BAUD}; // other fields 0 = 8N1
    palSetPadMode(GPIOA, 2, PAL_MODE_MUX(7) | PAL_AT32_PULL_PULLUP);
    palSetPadMode(GPIOA, 3, PAL_MODE_MUX(7) | PAL_AT32_PULL_PULLUP);
    // Keep the AT32 serial driver's break-flag and error interrupts off. It enables them but cannot
    // clear the break flag in its handler, which then loops forever (docs/investigation-sleep-reset.md,
    // SOLVED). No interrupt may run between the driver start and the register change.
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    sdStart(&SD2, &cfg);
    SD2.usart->CTRL2 &= (uint16_t)~USART_CTRL2_BFIEN;
    SD2.usart->CTRL3 &= (uint16_t)~USART_CTRL3_ERRIEN;
    SD2.usart->CTRL1 &= (uint16_t)~USART_CTRL1_PERRIEN;
    __set_PRIMASK(primask);
    g.uart_up = true;
}

static void reset_pin_init(void) {
    gpio_write_pin_high(RADIO_RESET_PIN); // idle high, set before making it an output
    gpio_set_pin_output(RADIO_RESET_PIN);
}

// ---------------------------------------------------------------- step queue and commands

static bool step_push(op_t op, uint8_t arg) {
    if (g.sq_n >= STEP_QUEUE_SIZE) return false; // GAP: queue size; a full queue drops the new step
    g.sq[g.sq_n++] = (step_t){op, arg};
    return true;
}

static bool step_queued(op_t op) {
    for (uint8_t i = 0; i < g.sq_n; i++) {
        if (g.sq[i].op == op) return true;
    }
    return cmd.active && cmd.op == op;
}

#ifdef ZD_BATPROBE
// GUESSES: no command to set the reported level is known. One is sent only when tools/batprobe.py asks. Never AT+OTA or AT+FTYRESET.
static const char *const bat_guess[] = {"BATSTATE", "BATLEVEL", "BATTERY", "BATT", "BAT"};
#    define BAT_GUESSES (sizeof bat_guess / sizeof bat_guess[0])
static uint8_t probe_which, probe_pct, probe_state; // state: see wireless_radio.h
#endif

static void build_cmd(char *b, size_t n) {
    uint8_t ch = cmd.arg;
    switch (cmd.op) {
        case OP_AT:
        case OP_QUICK_AT:
        case OP_WAKE_AT: snprintf(b, n, "AT"); break;
        case OP_VERSION: snprintf(b, n, "AT+VERSION?"); break;
        case OP_NAME_BASE: snprintf(b, n, "AT+NAME=%s", RADIO_NAME_BASE); break;
        case OP_AUTOIDLE: snprintf(b, n, "AT+AUTOIDLE=%s", (zw_usb_power() || zw_is_charging() || zd_game_awake()) ? "DISABLE" : "ENABLE"); break;
        case OP_IDLETIMES: snprintf(b, n, "AT+IDLETIMES=600"); break;
        case OP_IDLELONG: { // GUESS: the unit is seconds. One minute more than our own timer, so the module does not idle first
            uint32_t s = zw_deep_seconds() + 60;
            snprintf(b, n, "AT+IDLETIMES=%lu", (unsigned long)(s < 600 ? 600 : s));
            break;
        }
        case OP_VIDPID: snprintf(b, n, "AT+VIDPID=5542C987"); break;
        case OP_EVENT: snprintf(b, n, "AT+EVENT=00FF"); break;
        case OP_MODULETYPE: snprintf(b, n, "AT+MODULETYPE=09"); break;
        case OP_KEYBOARDQ: snprintf(b, n, "AT+KEYBOARD?"); break;
        case OP_BATCHARGE: snprintf(b, n, "AT+BATCHARGE=%u", (zw_is_charging() ? 2u : 0u) + (zw_usb_power() ? 1u : 0u)); break;
        case OP_BATSTATE: snprintf(b, n, "AT+BATSTATE?"); break;
        case OP_KEYBOARD: snprintf(b, n, "AT+KEYBOARD=%u", (unsigned)ch); break;
        case OP_NAME_CH:
            // Spec A.4: BT1..BT3 names; the 2.4 GHz channel uses the BT1 name.
            snprintf(b, n, "AT+NAME=%s BT%u", RADIO_NAME_BASE, ch == ZW_CH_24G ? 1u : (unsigned)ch);
            break;
        case OP_CONN: snprintf(b, n, "AT+CONN=3"); break;
        case OP_DISCOVER: snprintf(b, n, "AT+DISCOVER=2"); break;
        case OP_CONNQ: snprintf(b, n, "AT+CONN?"); break;
        case OP_LEDPAGE: snprintf(b, n, "AT+LEDPAGE?"); break;
        case OP_DISCONN: snprintf(b, n, "AT+DISCONN"); break;
        case OP_DEEPSLEEP: snprintf(b, n, "AT+DEEPSLEEP"); break;
#ifdef ZD_BATPROBE
        case OP_BATPROBE: snprintf(b, n, "AT+%s=%u", bat_guess[probe_which], probe_pct); break;
#endif
        default: b[0] = 0; break;
    }
}

static void cmd_transmit(uint32_t now) {
    char b[CMD_MAX];
    build_cmd(b, sizeof b);
    if (b[0]) uart_line(b);
    cmd.tries_left--;
    cmd.deadline = now + op_info[cmd.op].timeout_ms;
}

static void begin_start(void);
static void on_fatal(uint32_t now);

static void enqueue_select_tail(void) {
    step_push(OP_KEYBOARD, g.channel);
    // The name matters to Bluetooth hosts and while pairing, not for going back to the 2.4 GHz receiver.
    if (!g.quick || g.pair_req || g.channel != ZW_CH_24G) step_push(OP_NAME_CH, g.channel);
    step_push(g.pair_req ? OP_DISCOVER : OP_CONN, 0);
    g.pair_req = false;
}

static void script_done(uint32_t now) {
    g.in_script     = false;
    g.fail_count    = 0;
    g.setup_done_ms = now;
    g.power_dirty   = false; // the script just sent the current power state
    g.bat_due       = now + (g.quick ? QUICK_BATTERY_MS : BATTERY_REFRESH_MS);
    g.switch_ms     = now;
    set_link(ZW_LINK_DOWN, now);
    enqueue_select_tail();
}

// A command finished (ok = got its reply) or ran out of tries.
static void cmd_finish(bool ok, uint32_t now) {
    uint8_t op = cmd.op;
    cmd.active = false;
#ifdef ZD_BATPROBE
    if (op == OP_BATPROBE && probe_state == ZD_PROBE_WAIT) probe_state = ok ? ZD_PROBE_OK : ZD_PROBE_SILENT;
#endif

    if (ok) {
        switch (op) {
            case OP_KEYBOARD: g.switch_ms = now; break; // GAP: second anchor for the 800 ms window
            case OP_CONN:
                set_link(ZW_LINK_CONNECTING, now);
                g.connq_pending = true;
                g.connq_due     = now + (g.quick ? QUICK_CHECK_MS : MISSED_EVENT_CHECK_MS);
                break;
            case OP_DISCOVER:
                set_link(ZW_LINK_PAIRING, now);
                g.connq_pending = true;
                g.connq_due     = now + MISSED_EVENT_CHECK_MS;
                break;
            case OP_DEEPSLEEP:
                g.sleeping = false;
                g.phase    = PH_ASLEEP;
                set_link(ZW_LINK_ASLEEP, now);
                return;
            default: break;
        }
    } else {
        if (op_info[op].fatal) {
            on_fatal(now);
            return;
        }
    }

    if (g.in_script && g.sq_n == 0) script_done(now);
}

static void cmd_start_next(uint32_t now) {
    if (cmd.active || g.sq_n == 0) return;
    if (!reached(now, g.last_hid_ms + HID_TO_CMD_GAP_MS)) return; // spec A.2
    step_t s = g.sq[0];
    memmove(&g.sq[0], &g.sq[1], (size_t)(g.sq_n - 1) * sizeof(step_t));
    g.sq_n--;
    cmd.active     = true;
    cmd.op         = s.op;
    cmd.arg        = s.arg;
    cmd.tries_left = op_info[s.op].tries;
    cmd_transmit(now);
}

static void cmd_poll_timeout(uint32_t now) {
    if (!cmd.active || !reached(now, cmd.deadline)) return;
    if (op_info[cmd.op].expect == X_NONE) { // fire-and-forget: the hold time elapsed
        cmd_finish(true, now);
        return;
    }
    if (cmd.tries_left > 0) {
        cmd_transmit(now);
    } else {
        cmd_finish(false, now);
    }
}

// ---------------------------------------------------------------- start / restart

static void begin_start(void) {
    uint32_t now = timer_read32();
    g.sq_n       = 0;
    cmd.active   = false;
    g.in_script  = false;
    g.sleeping   = false;
    g.sleep_req  = false;
    g.mod_idle   = false;
    g.connq_pending = false;
    g.line_n     = 0;
    g.phase      = PH_RESET_CMD;
    g.phase_t0   = now;
    set_link(ZW_LINK_STARTING, now);
    uart_line("AT+RESET"); // spec A.3 step 1
}

static void on_fatal(uint32_t now) {
    g.quick     = false; // next start with the full script
    g.sq_n      = 0;
    g.in_script = false;
    g.fail_count++;
    if (g.fail_count >= START_MAX_FAILS) {
        g.phase    = PH_RETRY_WAIT;
        g.phase_t0 = now;
        set_link(ZW_LINK_NO_RADIO, now);
    } else {
        begin_start();
    }
}

static void phase_poll(uint32_t now) {
    switch (g.phase) {
        case PH_RESET_CMD:
            if ((uint32_t)(now - g.phase_t0) >= RST_AFTER_CMD_MS) {
                gpio_write_pin_low(RADIO_RESET_PIN);
                g.phase    = PH_RESET_LOW;
                g.phase_t0 = now;
            }
            break;
        case PH_RESET_LOW:
            if ((uint32_t)(now - g.phase_t0) >= RST_LOW_MS) {
                gpio_write_pin_high(RADIO_RESET_PIN);
                g.booted   = false;
                g.phase    = PH_RESET_SETTLE;
                g.phase_t0 = now;
            }
            break;
        case PH_RESET_SETTLE:
            if ((uint32_t)(now - g.phase_t0) >= RST_SETTLE_MS || (g.quick && g.booted)) {
                g.phase     = PH_RUN;
                g.line_n    = 0; // discard anything half-received during the reset
                g.in_script = true;
                g.power_dirty = false;
                if (g.quick) {
                    for (uint8_t i = 0; i < sizeof quick_script / sizeof quick_script[0]; i++) step_push(quick_script[i], 0);
                } else {
                    for (uint8_t i = 0; i < sizeof start_script / sizeof start_script[0]; i++) step_push(start_script[i], 0);
                }
            }
            break;
        case PH_RETRY_WAIT:
            if ((uint32_t)(now - g.phase_t0) >= START_RETRY_MS) {
                g.fail_count = 0; // GAP: counter restarts after the 30 s wait
                begin_start();
            }
            break;
        case PH_QUIET:
            if (reached(now, g.quiet_until)) {
                g.fail_count = 0;
                begin_start(); // GAP: full restart after the module update window
            }
            break;
        default: break;
    }
}

// Leave sleep / retry-wait. Returns true if a start-up was begun.
static bool ensure_awake(void) {
    g.sleep_req = false;
    if (g.sleeping || g.phase == PH_ASLEEP || g.phase == PH_RETRY_WAIT) {
        g.fail_count = 0;
        g.quick = g.sleeping || g.phase == PH_ASLEEP;
        begin_start();
        g.woke_at = timer_read32() | 1; // begin_start() does not touch it; never 0
        return true;
    }
    return false;
}

// ---------------------------------------------------------------- frame queue

static void tq_remove(uint8_t i) {
    memmove(&g.tq[i], &g.tq[i + 1], (size_t)(g.tq_n - i - 1) * sizeof(frame_t));
    g.tq_n--;
}

// Spec A.7: when full, drop the oldest frame that a later frame of the same type replaces.
// With 5 valid types and 32 slots such a frame always exists.
static void tq_make_room(void) {
    if (g.tq_n < FRAME_QUEUE_SIZE) return;
    for (uint8_t i = 0; i < g.tq_n; i++) {
        for (uint8_t j = i + 1; j < g.tq_n; j++) {
            if (g.tq[j].type == g.tq[i].type) {
                tq_remove(i);
                return;
            }
        }
    }
    tq_remove(0); // unreachable; safety net only
}

uint8_t radio_tx_room(void) {
    return FRAME_QUEUE_SIZE - g.tq_n;
}

#define ROOM_KEPT 4          // places left for what cannot wait (all keys up, the other report types)
#define ROOM_WAIT_MS 200     // a radio that takes nothing for this long is not waited for again until it has taken something
#define ROOM_LINK_WAIT_MS 3000 // a link that is coming up is waited for this long (under the 5 s after which frames are dropped)

static bool link_coming(void) {
    return g.link == ZW_LINK_STARTING || g.link == ZW_LINK_CONNECTING || (g.link == ZW_LINK_DOWN && step_queued(OP_CONN));
}

void radio_make_room(void) {
    static bool stuck;
    uint32_t    start = timer_read32();
    if (radio_tx_room() > ROOM_KEPT) stuck = false; // it has taken something since
    while (radio_tx_room() <= ROOM_KEPT && (g.link == ZW_LINK_UP || link_coming())) {
        uint8_t before = radio_tx_room();
        radio_task(); // also when stuck, once: a macro does not come back to the main loop, so nothing else would send
        if (radio_tx_room() > before) {
            stuck = false;
            start = timer_read32();
            continue;
        }
        if (timer_elapsed32(start) >= (g.link == ZW_LINK_UP ? ROOM_WAIT_MS : ROOM_LINK_WAIT_MS)) stuck = true;
        if (stuck) return;
        wait_us(100);
    }
}

static void tq_push_back(const frame_t *f) {
    tq_make_room();
    g.tq[g.tq_n++] = *f;
}

static void tq_push_front(const frame_t *f) {
    tq_make_room();
    memmove(&g.tq[1], &g.tq[0], (size_t)g.tq_n * sizeof(frame_t));
    g.tq[0] = *f;
    g.tq_n++;
}

static uint8_t release_len(uint8_t type) {
    switch (type) {
        case ZW_FRAME_KEYBOARD: return 7;
        case ZW_FRAME_CONSUMER: return 6;
        case ZW_FRAME_SYSTEM: return 1;
        case ZW_FRAME_MOUSE: return 7;
        case ZW_FRAME_NKRO: return 14;
        default: return 0;
    }
}

// Spec A.6: frames older than 5 s are dropped while not connected, then an all-released
// state is sent. GAP: one zero frame per dropped type, put at the queue front, exempt from ageing.
static void tq_age(uint32_t now) {
    uint8_t dropped = 0;
    for (uint8_t i = 0; i < g.tq_n;) {
        if (!g.tq[i].keep && (uint32_t)(now - g.tq[i].t) >= KEY_MAX_AGE_MS) {
            dropped |= (uint8_t)(1u << g.tq[i].type);
            if (zd_trace.dropped_keys != 0xFF) zd_trace.dropped_keys++;
            tq_remove(i);
        } else {
            i++;
        }
    }
    for (uint8_t type = 1; type <= 6; type++) {
        if (!(dropped & (1u << type))) continue;
        frame_t f = {.type = type, .len = release_len(type), .keep = true, .t = now};
        if (f.len) tq_push_front(&f); // data is zero-initialised
    }
}

// Is there a frame that still has to leave? The "all keys up" of tq_age() stays in the queue for as long as no host comes; it is no
// reason to stay awake (wireless.c tells every host that connects the same again).
static bool tq_waiting(void) {
    if (g.link == ZW_LINK_UP) return g.tq_n != 0;
    for (uint8_t i = 0; i < g.tq_n; i++) {
        if (!g.tq[i].keep) return true;
    }
    return false;
}

static bool frame_nonzero(const frame_t *f) {
    for (uint8_t i = 0; i < f->len; i++) {
        if (f->data[i]) return true;
    }
    return false;
}

// Does the frame carry Caps, Num or Scroll lock? Used only to schedule a LED query.
static bool frame_has_lock_key(const frame_t *f) {
    static const uint8_t locks[] = {LOCK_USAGE_CAPS, LOCK_USAGE_SCROLL, LOCK_USAGE_NUM};
    if (f->type == ZW_FRAME_KEYBOARD) {
        for (uint8_t i = 1; i < f->len; i++) { // data[0] = modifiers
            for (uint8_t k = 0; k < 3; k++) {
                if (f->data[i] == locks[k]) return true;
            }
        }
    } else if (f->type == ZW_FRAME_NKRO) {
        for (uint8_t k = 0; k < 3; k++) {
            uint8_t byte = 1 + locks[k] / 8; // GAP: bit order inside the bitmap assumed LSB = lowest usage
            if (byte < f->len && (f->data[byte] & (1u << (locks[k] % 8)))) return true;
        }
    }
    return false;
}

static void frame_transmit(const frame_t *f) {
    uint8_t     buf[32];
    const char *prefix = (g.channel == ZW_CH_24G) ? "HID=" : "AT+HID="; // spec A.7
    size_t      n      = strlen(prefix);
    memcpy(buf, prefix, n);
    buf[n++]     = (uint8_t)(1 + f->len); // counts type + data
    uint8_t type = f->type | 0x80;
    if (zw_is_charging()) type |= 0x40;
    if (zw_usb_power()) type |= 0x20;
    buf[n++] = type;
    memcpy(&buf[n], f->data, f->len);
    n += f->len;
    buf[n++] = '\r';
    buf[n++] = '\n';
    uart_write(buf, n);
}

static void tx_pump(uint32_t now) {
    if (g.tq_n == 0 || g.link != ZW_LINK_UP || g.phase != PH_RUN || g.in_script || g.sleeping) return;
    if (cmd.active || g.sq_n) return; // never interleave a frame with a command
    if (!reached(now, g.next_tx_ms)) return;
    if (g.mod_idle) {
        // Spec A.5: module idle -> "AT" first. GAP: flag is cleared as soon as the AT is queued.
        g.mod_idle = false;
        step_push(OP_WAKE_AT, 0);
        return;
    }
    frame_t f = g.tq[0];
    tq_remove(0);
    frame_transmit(&f);
    g.last_hid_ms = now;
    g.next_tx_ms  = now + hid_gap_ms();
    if (frame_has_lock_key(&f)) {
        g.ledpage_pending = true;
        g.ledpage_due     = now + LEDPAGE_DELAY_MS; // spec A.6
    }
}

// ---------------------------------------------------------------- incoming lines

static void set_up(uint32_t now) {
    g.connq_pending = false;
    g.quick         = false;
    g.idlelong_pending = true;
    g.idlelong_due     = now + IDLELONG_DELAY_MS;
    set_link(ZW_LINK_UP, now);
    g.ledpage_pending = true; // spec A.6: ask for LEDs after link-up
    g.ledpage_due     = now + LEDPAGE_DELAY_MS;
}

static void handle_event(uint32_t bits, uint32_t now) {
    if (bits & EVT_IDLE_MASK) g.mod_idle = true;
    if (bits & EVT_IDLE_OVER) g.mod_idle = false;
    if (bits & EVT_PAUSE) {
        uint32_t t = now + pause_ms();
        if (!reached(g.next_tx_ms, t)) g.next_tx_ms = t; // keep the later of the two
    }
    // GAP: link events before the start script has finished are ignored; AT+CONN? settles them.
    if (g.phase != PH_RUN || g.in_script || g.sleeping) return;
    if (!(bits & EVT_LINK_MASK)) return;
    // Spec A.5: after a host change, events may still be about the old host. After a wake there is no old link (the module was
    // just reset), so a connect event that follows our AT+CONN counts at once.
    bool fresh = g.quick && g.link == ZW_LINK_CONNECTING && (bits & EVT_CONNECTED);
    if (!fresh && (uint32_t)(now - g.switch_ms) < SWITCH_EVENT_IGNORE_MS) return;

    // GAP: loss/down bits are acted on only while the link is UP; while CONNECTING or PAIRING
    // the module may report advertising bits (0x02) that must not cancel the attempt.
    if ((bits & EVT_LOST) && g.link == ZW_LINK_UP) {
        set_link(ZW_LINK_DOWN, now);
        if (!step_queued(OP_CONN)) step_push(OP_CONN, 0); // spec A.5: once
        g.last_conn_req_ms = now;
    } else if ((bits & EVT_DOWN_MASK) && g.link == ZW_LINK_UP) {
        set_link(ZW_LINK_DOWN, now);
    }
    if ((bits & EVT_CONNECTED) && g.link != ZW_LINK_UP) set_up(now);
}

static uint8_t bat_reads; // battery answers so far (wraps)
static uint8_t bat_module = ZW_BATTERY_UNKNOWN; // the module's own figure

// "+BATSTATE:a,b,c,d": b = percent, d = millivolts (spec A.5).
// GAP: number radix is not stated; decimal assumed.
static void parse_batstate(const char *p) {
    unsigned long v[4];
    uint8_t       n = 0;
    while (n < 4) {
        char *end;
        v[n] = strtoul(p, &end, 10);
        if (end == p) break;
        n++;
        if (*end != ',') break;
        p = end + 1;
    }
    if (n >= 2 && v[1] <= 100) {
        // GAP: plausibility window for a Li-ion cell in mV.
        if (n >= 4) g.bat_mv = (v[3] >= 2500 && v[3] <= 5000) ? (uint16_t)v[3] : 0;
        uint8_t pct = zd_batlog_level((uint8_t)v[1], n >= 4 ? g.bat_mv : 0, zw_usb_power() || zw_is_charging());
        bat_module = (uint8_t)v[1];
        bat_reads++;
        if (pct != g.bat_pct) {
            g.bat_pct = pct;
            zw_status_changed_kb();
        }
    }
}

static void on_boot_banner(uint32_t now) {
    // Spec A.3 step 6: "System is up" long after set-up means the module rebooted by itself.
    if (g.phase == PH_RUN && !g.in_script && !g.sleeping && (uint32_t)(now - g.setup_done_ms) > BOOT_BANNER_GUARD_MS) {
        begin_start();
    }
}

static void handle_line(const char *l, uint32_t now) {
    zd_rlog_add(1, l);
    if (!strncmp(l, "System is up", 12)) {
        g.booted = true;
        on_boot_banner(now);
        return;
    }
    if (!strncmp(l, "OTA:", 4)) {
        // Spec A.5: the module is updating itself. Stay silent and do not pulse reset.
        gpio_write_pin_high(RADIO_RESET_PIN);
        cmd.active  = false;
        g.sq_n      = 0;
        g.in_script = false;
        g.sleeping  = false;
        g.phase     = PH_QUIET;
        g.quiet_until = now + OTA_QUIET_MS;
        set_link(ZW_LINK_STARTING, now);
        return;
    }
    if (!strncmp(l, "+EVENT", 6)) {
        const char *p = l + 6;
        while (*p == ':' || *p == '=' || *p == ' ') p++; // spec shows ':'; tolerate the others
        handle_event(strtoul(p, NULL, 16), now);
        return;
    }
    if (!strncmp(l, "+BATSTATE:", 10)) {
        parse_batstate(l + 10);
        return; // the command completes on the following OK
    }
    if (!strncmp(l, "+LEDPAGE:", 9)) {
        // GAP: bit order of the value is assumed to be HID LED order (spec A.5 says UNKNOWN).
        uint8_t leds = (uint8_t)(strtoul(l + 9, NULL, 16) & 0x1F);
        if (leds != g.host_leds) {
            g.host_leds = leds;
            zw_status_changed_kb();
        }
        if (cmd.active && cmd.op == OP_LEDPAGE) cmd_finish(true, now);
        return;
    }
    if (!strncmp(l, "+VERSION", 8)) {
        if (cmd.active && cmd.op == OP_VERSION) cmd_finish(true, now);
        return;
    }
    if (!strncmp(l, "+DATA", 5)) return; // host raw HID data: not implemented (spec A.5)

    if (!strncmp(l, "ERROR", 5)) {
        // GAP: meaning of n unknown. Count it as a failed attempt and retry after a short delay.
#ifdef ZD_BATPROBE
        if (cmd.active && cmd.op == OP_BATPROBE) probe_state = ZD_PROBE_ERROR;
#endif
        if (cmd.active) cmd.deadline = now + ERROR_RETRY_DELAY_MS;
        return;
    }
    // Measured 2026-12-07: the module answers AT+CONN? with "+CONN: Connected" / "+CONN: Disconnect"
    // (the spec only listed the words), so match the words anywhere in the line.
    if (strstr(l, "Connected") || strstr(l, "Disconnect")) {
        if (cmd.active && cmd.op == OP_CONNQ) {
            bool connected = strstr(l, "Connected") != NULL;
            cmd_finish(true, now);
            if (connected && g.link != ZW_LINK_UP && g.phase == PH_RUN && !g.in_script) set_up(now);
        }
        return;
    }
    if (strstr(l, "OK")) {
        // GAP: a late OK from an earlier timed-out command can complete the wrong command.
        if (cmd.active) {
            expect_t e = op_info[cmd.op].expect;
            if (e == X_OK || e == X_BATSTATE) cmd_finish(true, now);
        }
    }
}

static void rx_poll(uint32_t now) {
    uint8_t  chunk[32];
    uint16_t budget = 256;
    while (budget) {
        size_t n = sdReadTimeout(&SD2, chunk, sizeof chunk, TIME_IMMEDIATE);
        if (n == 0) break;
        budget = (n >= budget) ? 0 : (uint16_t)(budget - n);
        for (size_t i = 0; i < n; i++) {
            uint8_t c = chunk[i];
            if (c == '\r' || c == '\n') { // spec A.2: either ends a line; empty lines skipped
                if (g.line_n) {
                    g.line[g.line_n] = 0;
                    g.line_n         = 0;
                    handle_line(g.line, now);
                }
            } else if (c != 0 && g.line_n < LINE_MAX - 1) {
                g.line[g.line_n++] = (char)c;
            }
        }
    }
}

// ---------------------------------------------------------------- periodic work

// False while a key frame is waiting or one went out a moment ago: optional queries wait (until `due + QUERY_MAX_DEFER_MS`).
static bool query_may_start(uint32_t now, uint32_t due) {
    bool busy = g.tq_n != 0 || (uint32_t)(now - g.last_hid_ms) < QUERY_TYPING_QUIET_MS;
    return !busy || (uint32_t)(now - due) >= QUERY_MAX_DEFER_MS;
}

static void run_jobs(uint32_t now) {
    if (g.phase != PH_RUN || g.in_script || g.sleeping) return;

    // Our own give-up timers for reconnect / pairing windows.
    if (g.link == ZW_LINK_CONNECTING && (uint32_t)(now - g.link_since) >= CONNECTING_GIVE_UP_MS) set_link(ZW_LINK_DOWN, now);
    if (g.link == ZW_LINK_PAIRING && (uint32_t)(now - g.link_since) >= PAIRING_GIVE_UP_MS) set_link(ZW_LINK_DOWN, now);

    if (cmd.active || g.sq_n) return;

    if (g.power_dirty) { // spec A.4: resend both after a power change
        g.power_dirty = false;
        step_push(OP_AUTOIDLE, 0);
        g.idlelong_pending = true; // the sleep time may have been changed over the cable
        g.idlelong_due     = now + IDLELONG_DELAY_MS;
        step_push(OP_BATCHARGE, 0);
        return;
    }
    if (g.sleep_req && !tq_waiting()) { // spec A.6: only when nothing is queued
        g.sleep_req = false;
        g.tq_n      = 0;
        g.sleeping  = true;
        step_push(OP_DISCONN, 0);
        step_push(OP_DEEPSLEEP, 0); // GAP: sent even if DISCONN failed
        return;
    }
    if (g.connq_pending && reached(now, g.connq_due)) {
        g.connq_pending = g.quick && g.link == ZW_LINK_CONNECTING; // GAP: one check only, except after a wake
        g.connq_due     = now + QUICK_RECHECK_MS;
        // Not while PAIRING (2026-12-07): on 2.4 GHz the module sat discoverable but the receiver only paired
        // after a replug; the first driver did no query in that state either.
        if (g.link == ZW_LINK_CONNECTING) step_push(OP_CONNQ, 0);
        return;
    }
    if (g.ledpage_pending && reached(now, g.ledpage_due) && g.link == ZW_LINK_UP && query_may_start(now, g.ledpage_due)) {
        g.ledpage_pending = false;
        step_push(OP_LEDPAGE, 0);
        return;
    }
    if (g.idlelong_pending && reached(now, g.idlelong_due) && g.link == ZW_LINK_UP && query_may_start(now, g.idlelong_due)) {
        g.idlelong_pending = false;
        step_push(OP_IDLELONG, 0);
        return;
    }
    // Hot standby (owner request 2026-12-07): with the cable in, keep the wireless link up so
    // unplugging switches over at once. Reconnect to the last host every STANDBY_RECONNECT_MS while it is down.
    if (zw_usb_power() && g.link == ZW_LINK_DOWN && !g.pair_req && valid_wireless_channel(g.channel) &&
        reached(now, g.last_conn_req_ms + STANDBY_RECONNECT_MS) && !step_queued(OP_CONN)) {
        g.last_conn_req_ms = now;
        step_push(OP_CONN, 0);
        return;
    }
    // GAP: "in use" is taken as link up or USB power present.
    if (reached(now, g.bat_due) && (g.link == ZW_LINK_UP || zw_usb_power()) && query_may_start(now, g.bat_due)) {
        g.bat_due = now + BATTERY_REFRESH_MS;
        step_push(OP_BATSTATE, 0);
    }
}

// reached() reads a time more than 2^31 ms (24.8 days) old as one still to come. A time that no longer matters is moved up,
// so that it stays in the past however long the keyboard runs (on the cable nothing is sent to the module for weeks).
#define OLD_MS 3600000u
static void forget_old_times(uint32_t now) {
    if ((uint32_t)(now - g.last_hid_ms) > OLD_MS) g.last_hid_ms = now - OLD_MS;
    if ((uint32_t)(now - g.last_conn_req_ms) > OLD_MS) g.last_conn_req_ms = now - OLD_MS;
    // These two may lie a moment ahead; further off in either direction means they are old.
    if ((uint32_t)(g.next_tx_ms - now + OLD_MS) > 2 * OLD_MS) g.next_tx_ms = now;
    if ((uint32_t)(g.bat_due - now + OLD_MS) > 2 * OLD_MS) g.bat_due = now;
}

// ---------------------------------------------------------------- public interface

// The keyboard code may call the public functions before radio_init() (staggered start-up).
// Until then they do nothing, and the getters report "unknown".
static bool initialised;

void radio_init(uint8_t channel) {
    if (initialised) return; // the UART driver must not be started twice
    initialised = true;
    memset(&g, 0, sizeof g);
    memset(&cmd, 0, sizeof cmd);
    g.channel   = valid_wireless_channel(channel) ? channel : ZW_CH_BT1; // GAP: default channel
    g.bat_pct   = ZW_BATTERY_UNKNOWN;
    g.link      = ZW_LINK_STARTING;
    g.last_hid_ms = timer_read32() - 1000;
    uart_open();
    reset_pin_init();
    begin_start();
}

void radio_task(void) {
    if (!g.uart_up) return;
    uint32_t now = timer_read32();
    forget_old_times(now);

    rx_poll(now);
    phase_poll(now);
    if (g.phase == PH_QUIET || g.phase == PH_RETRY_WAIT) return;

    if (g.phase == PH_RUN && g.link != ZW_LINK_UP) tq_age(now);
    cmd_poll_timeout(now);
    run_jobs(now);
    cmd_start_next(now);
    tx_pump(now);
}

void radio_select(uint8_t channel, bool pair) {
    if (!initialised) return;
    if (!valid_wireless_channel(channel)) return;
    uint32_t now = timer_read32();
    g.channel    = channel;
    g.pair_req   = pair;
    g.tq_n       = 0; // GAP: frames queued for the old host are dropped
    if (ensure_awake()) return; // start-up ends with the select sequence
    if (g.phase != PH_RUN || g.in_script) return; // the tail is added when the script ends
    // GAP: no AT+DISCONN before switching; the module is told only AT+KEYBOARD=<n>.
    g.sq_n = 0;
    g.sleeping = false;
    g.sleep_req = false;
    g.switch_ms = now;
    g.connq_pending = false;
    set_link(ZW_LINK_DOWN, now);
    enqueue_select_tail();
}

void radio_send(uint8_t type, const uint8_t *data, uint8_t len) {
    if (!initialised) return;
    if (release_len(type) == 0 || len > ZW_FRAME_DATA_MAX || (len && !data)) return;
    uint32_t now = timer_read32();
    frame_t  f   = {.type = type, .len = len, .keep = false, .t = now};
    if (len) memcpy(f.data, data, len);
    ensure_awake();
    tq_push_back(&f);

    // Spec A.6: a key press while disconnected asks for a reconnect, at most every 2 s.
    if (g.link == ZW_LINK_DOWN && g.phase == PH_RUN && !g.in_script && !g.sleeping && frame_nonzero(&f) && reached(now, g.last_conn_req_ms + RECONNECT_MIN_INTERVAL_MS) && !step_queued(OP_CONN)) {
        g.last_conn_req_ms = now;
        step_push(OP_CONN, 0);
    }
}

void radio_power_changed(void) {
    if (!initialised) return;
    g.power_dirty = true;
}

void radio_sleep(void) {
    if (!initialised) return;
    if (g.phase == PH_ASLEEP || g.sleeping) return;
    if (g.phase == PH_RETRY_WAIT) return; // module absent: nothing to put to sleep
    g.sleep_req = true;
}

void radio_wake(void) {
    if (!initialised) return;
    ensure_awake();
}

bool radio_tx_idle(void) {
    if (!initialised) return true;
    if (tq_waiting() || g.sq_n || cmd.active || g.sleep_req) return false;
    return g.phase == PH_RUN || g.phase == PH_ASLEEP || g.phase == PH_RETRY_WAIT;
}

uint8_t radio_channel(void) {
    return g.channel;
}

zw_link_t radio_link(void) {
    if (!initialised) return ZW_LINK_STARTING;
    return g.link;
}

uint8_t radio_host_leds(void) {
    if (!initialised) return 0;
    return g.host_leds;
}

uint8_t radio_battery_percent(void) {
    if (!initialised) return ZW_BATTERY_UNKNOWN;
    return g.bat_pct;
}

#ifdef ZD_BATPROBE
bool radio_bat_probe(uint8_t which, uint8_t percent) {
    // one at a time, and only while nothing else is going on: a late OK must not be taken for its answer
    if (!initialised || g.phase != PH_RUN || g.in_script || cmd.active || g.sq_n || which >= BAT_GUESSES || percent > 100) return false;
    probe_which = which;
    probe_pct   = percent;
    probe_state = ZD_PROBE_WAIT;
    return step_push(OP_BATPROBE, 0);
}

uint8_t radio_bat_probe_state(void) {
    return probe_state;
}
#endif

uint8_t radio_battery_module_percent(void) {
    return bat_module;
}

uint8_t radio_battery_reads(void) {
    return bat_reads;
}

uint16_t radio_battery_mv(void) {
    if (!initialised) return 0;
    return g.bat_mv;
}
