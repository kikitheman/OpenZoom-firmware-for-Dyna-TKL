// SPDX-License-Identifier: GPL-3.0-or-later
// Clean-room driver for the screen module link. Written from docs/protocol-specs.md Part B and
// docs/lcd.md (frame format, commands, boot and wake timing, status block layout, pin sets),
// the host-side zoom-sync project (MIT, Ossian Mapes and contributors) for the Raw-HID side,
// and public ChibiOS / AT32 register documentation. Independently written, no vendor code.
// See docs/lcd.md for the verification status.

#include "zd_screen_clean.h"
#include "zd_btvia.h"
#include "zd_screen_keep.h"
#include "zd_screen_rom.h"

#include <hal.h>
#include <string.h>

#include "quantum.h"
#include "timer.h"
#include "wireless.h" // zw_usb_power()

// ------------------------------------------------------------------ settings

#define SCR_DRIVER SD5
#define SCR_BAUD 115200

// Select pins PA4 / PA11 / PC15 (role unknown, protocol-specs B.2). Bit 0 = PA4, bit 1 = PA11, bit 2 = PC15.
#define SCR_PINS_USB 0x7
// Level set used on battery. 0x7 = all high, as the original firmware keeps them (investigation-sleep-reset.md,
// "SOLVED": the pin levels were not the cause of the screen-off hang). 0x4 = PC15 only, the older workaround.
#ifndef ZD_CLEAN_BATTERY_PINS
#    define ZD_CLEAN_BATTERY_PINS 0x7
#endif

// Wake repeats after the cable is pulled, in ms (protocol-specs B.5). 0 entries disable it.
#ifndef ZD_CLEAN_UNPLUG_WAKE
#    define ZD_CLEAN_UNPLUG_WAKE 1
#endif

#define SCR_CMD_POLL 0x31
#define SCR_CMD_POWER 0x32
#define SCR_CMD_STATUS 0x35
#define SCR_CMD_NAV 0x39

#define SCR_POWER_ON 0x01
#define SCR_POWER_OFF 0x02
#define SCR_POWER_DEEP 0x04

#define SCR_BOOT_DELAY1_MS 100
#define SCR_BOOT_DELAY2_MS 200
#define SCR_POLL_RETRY_MS 200
#define SCR_POLL_TRIES 2
#define SCR_STATUS_CHECK_MS 200
#define SCR_STATUS_REPEAT_MS 2000
#define SCR_RX_GAP_MS 50

// ------------------------------------------------------------------ state

typedef enum { PH_STOPPED, PH_BOOT_WAIT1, PH_BOOT_WAIT2, PH_RUN } phase_t;

static struct {
    phase_t  phase;
    uint32_t phase_at; // when the current phase began
    bool     user_off; // switched off by the user (Fn+Del), survives sleep and wake
    bool     lit;      // we have told the screen "on" and not "off" since
    bool     usb;      // last sampled USB power
    uint8_t  pins;     // select-pin set currently applied

    // poll handshake
    bool     poll_open; // a poll was sent and no reply seen yet
    uint8_t  poll_tries;
    uint32_t poll_at;

    // status block
    uint8_t  status_sent[ZD_SCREEN_STATUS_LEN];
    bool     status_valid;
    uint32_t status_check_at;
    uint32_t status_sent_at;

    // wake repeats after unplug
    bool     unplug_active;
    uint8_t  unplug_next;
    uint32_t unplug_at;
} scr;

static const uint16_t unplug_schedule_ms[] = {300, 600, 1000, 1500, 2500, 4000};

// Receive parser
static struct {
    uint8_t  buf[ZD_SCREEN_MAX_FRAME];
    uint16_t have;   // bytes collected
    uint16_t want;   // total frame length once the head is known, else 0
    uint32_t last_at;
} rx;

static uint8_t tx[ZD_SCREEN_MAX_FRAME];

zd_screen_diag_t zd_screen_diag;

__attribute__((weak)) void zd_screen_status_user(uint8_t status[ZD_SCREEN_STATUS_LEN]) {
    (void)status;
}

// ------------------------------------------------------------------ pins and UART

#define LINE_PA4 PAL_LINE(GPIOA, 4)
#define LINE_PA11 PAL_LINE(GPIOA, 11)
#define LINE_PC15 PAL_LINE(GPIOC, 15)
#define LINE_PB6 PAL_LINE(GPIOB, 6) // MCU TX, UART5 TX, mux 8
#define LINE_PB4 PAL_LINE(GPIOB, 4) // MCU RX, UART5 RX, mux 10

static uint32_t boot_capture_at;

static void boot_capture_start(void) {
    zd_screen_diag.boot_raw_len  = 0;
    zd_screen_diag.boot_first_ms = 0xFFFF;
    zd_screen_diag.boot_pins     = scr.pins;
    boot_capture_at              = timer_read32();
}

static void apply_pin_set(uint8_t mask) {
    palSetLineMode(LINE_PA4, PAL_MODE_OUTPUT_PUSHPULL);
    palSetLineMode(LINE_PA11, PAL_MODE_OUTPUT_PUSHPULL);
    palSetLineMode(LINE_PC15, PAL_MODE_OUTPUT_PUSHPULL);
    palWriteLine(LINE_PA4, (mask & 1) ? PAL_HIGH : PAL_LOW);
    palWriteLine(LINE_PA11, (mask & 2) ? PAL_HIGH : PAL_LOW);
    palWriteLine(LINE_PC15, (mask & 4) ? PAL_HIGH : PAL_LOW);
    scr.pins = mask;
}

// For zd_screen_rom.c: drive the pins in low_mask low on top of the applied set (0 = back to the set).
void zd_screen_pins_override(uint8_t low_mask) {
    uint8_t m = scr.pins & (uint8_t)~low_mask;
    palWriteLine(LINE_PA4, (m & 1) ? PAL_HIGH : PAL_LOW);
    palWriteLine(LINE_PA11, (m & 2) ? PAL_HIGH : PAL_LOW);
    palWriteLine(LINE_PC15, (m & 4) ? PAL_HIGH : PAL_LOW);
}

static uint8_t pin_set_for(bool usb) {
    return usb ? SCR_PINS_USB : ZD_CLEAN_BATTERY_PINS;
}

// The screen module drives a break on its TX line some seconds after it is switched off. The default
// AT32 serial driver leaves the break-flag interrupt (and the error interrupts) on, but cannot clear
// that flag in its handler, so the handler runs forever and the main loop starves
// (docs/investigation-sleep-reset.md, SOLVED). Keep those interrupt enables off. Received bytes still
// use the receive-buffer-full interrupt.
static void mute_error_irqs(void) {
    USART_TypeDef *u = SCR_DRIVER.usart;
    u->CTRL2 &= (uint16_t)~USART_CTRL2_BFIEN;
    u->CTRL3 &= (uint16_t)~USART_CTRL3_ERRIEN;
    u->CTRL1 &= (uint16_t)~USART_CTRL1_PERRIEN;
}

static uint8_t link_speed, link_want = 0xFF, link_pending = 0xFF;
static void uart_open(void) {
    link_speed   = 0;
    link_want    = 0xFF;
    link_pending = 0xFF;
    palSetLineMode(LINE_PB6, PAL_MODE_MUX(8) | PAL_AT32_OMODE_PUSHPULL | PAL_AT32_PULL_PULLUP);
    palSetLineMode(LINE_PB4, PAL_MODE_MUX(10) | PAL_AT32_PULL_PULLUP);

    static const SerialConfig cfg = {.speed = SCR_BAUD, .ctrl1 = 0, .ctrl2 = 0, .ctrl3 = 0};

    // No interrupt may run between the driver enabling its interrupts and our register change.
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    sdStart(&SCR_DRIVER, &cfg);
    mute_error_irqs();
    __set_PRIMASK(primask);
}

// ------------------------------------------------------------------ fast link during screen uploads

// The OpenZoom screen firmware can switch the link to 460800 or 921600 baud for an animation upload (command
// 0x64, docs/screen-animation-format.md). The keyboard marks the host's 0x64 frame (third payload byte 0xA5) to
// say it can follow; the screen answers at the old speed and switches; the keyboard switches when that answer has
// arrived and its own queue is empty. Both ends go back to 115200 after 3 s without upload commands (0x60-0x64).
static const uint32_t link_baud[3] = {SCR_BAUD, 460800, 921600};
static uint32_t       link_at;

static void uart_reopen(uint32_t baud) {
    static SerialConfig cfg;
    cfg.speed        = baud;
    cfg.ctrl1        = 0;
    cfg.ctrl2        = 0;
    cfg.ctrl3        = 0;
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    sdStop(&SCR_DRIVER);
    sdStart(&SCR_DRIVER, &cfg);
    mute_error_irqs();
    __set_PRIMASK(primask);
}

void zd_screen_link_host_frame(uint8_t *frame, uint16_t len) {
    if (len < 5 || frame[0] != 0xA5 || frame[1] < 0x60 || frame[1] > 0x64) {
        return;
    }
    link_at = timer_read32();
    uint16_t plen = ((uint16_t)frame[2] << 8) | frame[3];
    if (frame[1] == 0x64 && plen >= 3 && plen + 5u <= len && frame[5] <= 2) {
        frame[6]        = 0xA5;
        frame[4 + plen] = zd_screen_checksum(&frame[1], plen + 3);
        link_want       = frame[5];
    }
}

static void link_screen_frame(const uint8_t *frame, uint16_t len) {
    if (link_want != 0xFF && len >= 7 && frame[1] == 0x64 && frame[4] == 0xFE) {
        if (frame[5] == 0) {
            link_pending = link_want; // the screen switches now
        }
        link_want = 0xFF;
    }
}

static void link_task(void) {
    if (link_pending == 0xFF && link_speed && timer_elapsed32(link_at) > 3000) {
        link_pending = 0;
    }
    if (link_pending == 0xFF) {
        return;
    }
    osalSysLock();
    bool empty = oqIsEmptyI(&SCR_DRIVER.oqueue);
    osalSysUnlock();
    if (!empty || !(SCR_DRIVER.usart->STS & USART_STS_TDC)) {
        return; // our own bytes still on the way: switch when they are out
    }
    uart_reopen(link_baud[link_pending]);
    link_speed   = link_pending;
    link_pending = 0xFF;
}

// ------------------------------------------------------------------ frame transmit

uint8_t zd_screen_checksum(const uint8_t *data, uint16_t len) {
    uint8_t sum = 0;
    for (uint16_t i = 0; i < len; i++) {
        sum += data[i];
    }
    return (uint8_t)~sum;
}

static bool uart_running(void) {
    return SCR_DRIVER.state == SD_READY;
}

static bool put_bytes(const uint8_t *data, uint16_t len) {
    if (!uart_running() || zd_screen_rom_busy()) { // no stray bytes inside the boot window
        return false;
    }
    osalSysLock();
    size_t room = oqGetEmptyI(&SCR_DRIVER.oqueue);
    osalSysUnlock();
    if (room < len) {
        return false; // never send half a frame
    }
    return sdWriteTimeout(&SCR_DRIVER, data, len, TIME_IMMEDIATE) == len;
}

// For zd_screen_rom.c only: queue bytes even while the boot-loader test holds the line.
bool zd_screen_put_raw(const uint8_t *data, uint16_t len) {
    if (!uart_running()) {
        return false;
    }
    osalSysLock();
    size_t room = oqGetEmptyI(&SCR_DRIVER.oqueue);
    osalSysUnlock();
    if (room < len) {
        return false;
    }
    return sdWriteTimeout(&SCR_DRIVER, data, len, TIME_IMMEDIATE) == len;
}

bool zd_screen_send(uint8_t cmd, const uint8_t *payload, uint16_t len) {
    if (len > ZD_SCREEN_MAX_PAYLOAD || (len && !payload) || scr.phase == PH_STOPPED) {
        return false;
    }
    tx[0] = 0xA5;
    tx[1] = cmd;
    tx[2] = len >> 8;
    tx[3] = len & 0xFF;
    if (len) {
        memcpy(&tx[4], payload, len);
    }
    tx[4 + len] = zd_screen_checksum(&tx[1], len + 3);
    return put_bytes(tx, len + 5);
}

bool zd_screen_send_raw(const uint8_t *data, uint16_t len) {
    if (!data || len < 5 || len > ZD_SCREEN_MAX_FRAME || scr.phase == PH_STOPPED) {
        return false;
    }
    return put_bytes(data, len);
}

static void send_power(uint8_t what) {
    const uint8_t p[2] = {0x00, what};
    zd_screen_send(SCR_CMD_POWER, p, 2);
}

static void send_poll(void) {
    const uint8_t p[1] = {0x00};
    if (zd_screen_send(SCR_CMD_POLL, p, 1)) {
        scr.poll_open = true;
        scr.poll_at   = timer_read32();
    }
}

// ------------------------------------------------------------------ frame receive

static void frame_done(void) {
    uint16_t total = rx.have;
    zd_screen_diag.frames++;
    zd_screen_diag.last_len = total > 255 ? 255 : (uint8_t)total;
    memset(zd_screen_diag.last, 0, sizeof(zd_screen_diag.last));
    memcpy(zd_screen_diag.last, rx.buf, total < sizeof(zd_screen_diag.last) ? total : sizeof(zd_screen_diag.last));

    uint16_t payload = total - 5;
    if (scr.poll_open && payload >= 2) {
        scr.poll_open = false; // the screen is talking, polling is over
    }
    if (rx.buf[1] == ZD_BTVIA_CMD && payload == 33 && rx.buf[4] == 0x00) { // settings from the PC over the screen's Bluetooth
        uint8_t r[33] = {0x00};
        zd_btvia_handle(&rx.buf[5], &r[1]);
        zd_screen_send(ZD_BTVIA_CMD, r, sizeof r);
        return;
    }
    link_screen_frame(rx.buf, total);
    zd_screen_hid_reply(rx.buf, total);
}

static void rx_feed(uint8_t b) {
    zd_screen_diag.rx_bytes++;
    if (zd_screen_diag.boot_raw_len < sizeof(zd_screen_diag.boot_raw)) {
        if (zd_screen_diag.boot_raw_len == 0) {
            uint32_t t = timer_elapsed32(boot_capture_at);
            zd_screen_diag.boot_first_ms = t > 0xFFFE ? 0xFFFE : (uint16_t)t;
        }
        zd_screen_diag.boot_raw[zd_screen_diag.boot_raw_len++] = b;
    }
    if (zd_screen_rom_busy()) {
        rx.have = 0;
        rx.want = 0;
        zd_screen_rom_feed(b);
        return;
    }
    if (rx.have == 0) {
        if (b != 0xA5) {
            return; // noise, including the zero bytes of a break
        }
    }
    rx.buf[rx.have++] = b;
    rx.last_at        = timer_read32();

    if (rx.have == 4) {
        uint16_t len = ((uint16_t)rx.buf[2] << 8) | rx.buf[3];
        if (len > ZD_SCREEN_MAX_PAYLOAD) {
            rx.have = 0;
            rx.want = 0;
            return;
        }
        rx.want = len + 5;
    }
    if (rx.want && rx.have == rx.want) {
        if (zd_screen_checksum(&rx.buf[1], rx.want - 2) == rx.buf[rx.want - 1]) {
            frame_done();
        }
        rx.have = 0;
        rx.want = 0;
    }
}

static void rx_pump(void) {
    uint8_t chunk[32];
    for (uint8_t round = 0; round < 8; round++) {
        size_t n = sdReadTimeout(&SCR_DRIVER, chunk, sizeof(chunk), TIME_IMMEDIATE);
        for (size_t i = 0; i < n; i++) {
            rx_feed(chunk[i]);
        }
        if (n < sizeof(chunk)) {
            break;
        }
    }
    if (rx.have && timer_elapsed32(rx.last_at) >= SCR_RX_GAP_MS) {
        rx.have = 0; // half a frame went stale
        rx.want = 0;
    }
}

// ------------------------------------------------------------------ status block

static void build_status(uint8_t s[ZD_SCREEN_STATUS_LEN]) {
    memset(s, 0, ZD_SCREEN_STATUS_LEN);
    s[13] = 0;                                  // charge state, filled by the keyboard code
    s[14] = 0;                                  // battery percent, filled by the keyboard code
    s[15] = 1;                                  // 1 = probably Windows mode
    s[16] = 5;                                  // connection, 5 = USB, filled by the keyboard code
    s[17] = get_highest_layer(layer_state) + 1; // mode index + 1
    zd_screen_status_user(s);
}

static void status_task(void) {
    if (!scr.lit || scr.user_off || timer_elapsed32(scr.status_check_at) < SCR_STATUS_CHECK_MS) {
        return;
    }
    scr.status_check_at = timer_read32();

    uint8_t now[ZD_SCREEN_STATUS_LEN];
    build_status(now);
    bool changed = !scr.status_valid || memcmp(now, scr.status_sent, sizeof(now)) != 0;
    if (changed || timer_elapsed32(scr.status_sent_at) >= SCR_STATUS_REPEAT_MS) {
        if (zd_screen_send(SCR_CMD_STATUS, now, sizeof(now))) {
            memcpy(scr.status_sent, now, sizeof(now));
            scr.status_valid   = true;
            scr.status_sent_at = timer_read32();
        }
    }
}

// ------------------------------------------------------------------ public control

void zd_screen_wake(void) {
    if (scr.phase == PH_STOPPED) {
        return;
    }
    send_poll();
    send_power(SCR_POWER_ON);
}

void zd_screen_on(void) {
    if (scr.phase == PH_STOPPED) {
        return;
    }
    send_power(SCR_POWER_ON);
    scr.lit          = true;
    scr.status_valid = false; // make the next pass resend the block
}

void zd_screen_off(void) {
    zd_screen_diag.off_calls++;
    if (scr.phase == PH_STOPPED) {
        return;
    }
    send_power(SCR_POWER_OFF);
    scr.lit = false;
}

void zd_screen_deep_off(void) {
    if (scr.phase == PH_STOPPED) {
        return;
    }
    send_power(SCR_POWER_DEEP);
    scr.lit = false;
}

void zd_screen_nav(uint8_t direction) {
    if (scr.phase != PH_RUN || direction < 1 || direction > 5) {
        return;
    }
    const uint8_t p[2] = {0x00, direction};
    zd_screen_send(SCR_CMD_NAV, p, 2);
}

void zd_screen_toggle(void) {
    if (scr.user_off) {
        scr.user_off = false;
        zd_screen_wake();
        zd_screen_on();
    } else {
        scr.user_off = true;
        zd_screen_off();
    }
}

void zd_screen_key_wake(void) {
    if (scr.phase == PH_RUN && !scr.user_off && !scr.lit) {
        zd_screen_wake();
        zd_screen_on();
    }
}

bool zd_screen_user_off(void) {
    return scr.user_off;
}

bool zd_screen_is_on(void) {
    return scr.lit;
}

// ------------------------------------------------------------------ start-up and task

static void begin_boot(void) {
    scr.phase    = PH_BOOT_WAIT1;
    scr.phase_at = timer_read32();
    scr.lit      = false;
    scr.poll_open = false;
    scr.status_valid = false;
}

// After the boot-loader test the module starts its firmware again: rerun the start-up commands.
void zd_screen_restart(void) {
    if (scr.phase != PH_STOPPED) {
        boot_capture_start(); // `winhid.py screen boot` then shows the first bytes the module sends after it
        begin_boot();
    }
}

void zd_screen_init(void) {
    if (scr.phase != PH_STOPPED) {
        return; // already running (the keyboard code may call init twice)
    }
    scr.usb = zw_usb_power();
    apply_pin_set(pin_set_for(scr.usb));
    boot_capture_start();
    uart_open();
    memset(&rx, 0, sizeof(rx));
    begin_boot();
}

static void boot_task(void) {
    uint32_t waited = timer_elapsed32(scr.phase_at);
    if (scr.phase == PH_BOOT_WAIT1 && waited >= SCR_BOOT_DELAY1_MS) {
        send_power(SCR_POWER_ON);
        scr.phase    = PH_BOOT_WAIT2;
        scr.phase_at = timer_read32();
    } else if (scr.phase == PH_BOOT_WAIT2 && waited >= SCR_BOOT_DELAY2_MS) {
        send_power(SCR_POWER_ON);
        scr.poll_tries = 1;
        send_poll();
        scr.lit   = !scr.user_off;
        scr.phase = PH_RUN;
        if (scr.user_off) {
            send_power(SCR_POWER_OFF);
        }
    }
}

static void poll_task(void) {
    if (scr.poll_open && timer_elapsed32(scr.poll_at) >= SCR_POLL_RETRY_MS) {
        if (scr.poll_tries < SCR_POLL_TRIES) {
            scr.poll_tries++;
            send_poll();
        } else {
            scr.poll_open = false; // gave up; the screen may simply be off
        }
    }
}

static void power_source_task(void) {
    bool usb = zw_usb_power();
    if (usb == scr.usb) {
        return;
    }
    scr.usb = usb;
    uint8_t want = pin_set_for(usb);
    if (want != scr.pins) {
        apply_pin_set(want);
        boot_capture_start();
        begin_boot(); // a changed pin set restarts the boot sequence
        return;
    }
#if ZD_CLEAN_UNPLUG_WAKE
    scr.unplug_active = !usb;
    scr.unplug_next   = 0;
    scr.unplug_at     = timer_read32();
#endif
}

static void unplug_wake_task(void) {
    if (!scr.unplug_active) {
        return;
    }
    if (scr.unplug_next >= sizeof(unplug_schedule_ms) / sizeof(unplug_schedule_ms[0])) {
        scr.unplug_active = false;
        return;
    }
    if (timer_elapsed32(scr.unplug_at) >= unplug_schedule_ms[scr.unplug_next]) {
        scr.unplug_next++;
        if (!scr.user_off && scr.lit) {
            zd_screen_wake();
            zd_screen_diag.late_wakes++;
        }
    }
}

void zd_screen_task(void) {
    if (scr.phase == PH_STOPPED) {
        return;
    }
    mute_error_irqs(); // cheap; guards against anything re-arming them
    rx_pump();
    link_task();
    zd_screen_rom_task();
    if (zd_screen_rom_busy()) {
        return; // the boot-loader test owns the line
    }
    zd_screen_diag.pb4_high = palReadLine(LINE_PB4) ? 1 : 0;
    zd_screen_diag.pb6_high = palReadLine(LINE_PB6) ? 1 : 0;
    zd_screen_diag.state    = scr.phase;
    zd_screen_diag.probes   = scr.poll_tries;

    power_source_task();
    if (scr.phase != PH_RUN) {
        boot_task();
        return;
    }
    poll_task();
    unplug_wake_task();
    status_task();
    zd_keep_task();
}
