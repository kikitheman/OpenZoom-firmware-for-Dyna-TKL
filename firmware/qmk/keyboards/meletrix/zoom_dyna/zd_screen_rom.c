// SPDX-License-Identifier: GPL-3.0-or-later
// Test of the screen module's ROM boot loader (FR8008HP) over the keyboard's screen UART. Research only,
// built with ZD_SCREEN_ROM=yes. Written from the protocol notes in docs/investigation-screen-firmware.md
// (greeting, answer, 7-byte command header, read enable, read, leave, block erase, write). Independently
// written, no vendor code. Reads tested on hardware; erase and write not yet.
//
// Use: arm it (tools/winhid.py screen rom), then reconnect the screen module's cable so the module
// powers up. Its ROM sends "freqchip" and waits about 30 ms for "FR8000OK". We answer, enable reading,
// read one block of flash, and tell the ROM to leave the boot loader, which then starts the module's
// own firmware as on a normal power-up. Reads change nothing. Erase and write exist only for the write
// test and are refused outside ZD_SCREEN_ROM_TEST_START..END (zd_screen_rom.h), checked twice: in the HID
// handler and again in send_cmd().

#include "zd_screen_rom.h"

#include <string.h>

#include "quantum.h"
#include "raw_hid.h"
#include "timer.h"

#define ARM_TIMEOUT_MS 120000 // time the owner has to reconnect the screen
#define STEP_TIMEOUT_MS 400   // per boot-loader reply (a 256-byte read takes about 23 ms at 115200)
#define DEFAULT_READ 128
#define OPEN_IDLE_MS 10000 // an open session with no host request for this long is left

#define CMD_READ_ENABLE 0x06
#define CMD_READ_FLASH 0x08
#define CMD_LEAVE 0x10
#define CMD_ERASE_BLOCK 0x0C
#define CMD_READ_STATUS 0x1B // reply 0x1C, status register(s) at bytes 5..6
#define CMD_READ_ID 0x23     // reply 0x24, flash ID at bytes 1..4
#define CMD_MD5 0x1F         // address = memory address, 4 data bytes = length; reply 0x20, digest at 7..22
#define RSP_MD5 0x20
#define CMD_WRITE_SR 0x1D    // address bit 17 = permanent (never used here), bit 16 = write SR1 and SR2
#define RSP_WRITE_SR 0x1E
// Volatile writes only (bit 17 clear): SR1 in bits 0..7, SR2 in bits 8..15, bit 16 = both registers.
#define SR_VOLATILE_UNPROTECT 0x00010200UL // SR1 0x00 (no block protection), SR2 0x02 (QE on)
#define SR_VOLATILE_PROTECT 0x0001027CUL   // SR1 0x7C (as found on the stock module), SR2 0x02
#define CMD_WRITE_FLASH 0x02
#define RSP_ERASE 0x0D
#define RSP_WRITE 0x03
#define ERASE_TIMEOUT_MS 1500 // a 4 KB erase is far shorter; generous margin
#define HASH_TIMEOUT_MS 10000 // MD5 of up to 1 MB on the module
#define HASH_MAX_LEN 0x100000UL
#define FLASH_SIZE 0x1000000UL
#define FLASH_XIP_BASE 0x10000000UL // the ROM hashes memory: the flash as mapped for execution
#define RSP_READ_ENABLE_OK 0x07
#define RSP_READ_FLASH 0x09
#define RSP_LEAVE 0x11
#define RSP_REFUSED 0x14

static const uint8_t greeting[8] = {'f', 'r', 'e', 'q', 'c', 'h', 'i', 'p'};
static const uint8_t answer[8]   = {'F', 'R', '8', '0', '0', '0', 'O', 'K'};

static struct {
    uint8_t  step, err;
    uint32_t addr;
    uint16_t len;
    uint32_t step_at, armed_at;
    uint16_t greet_after_s; // seconds from arming to the greeting
    uint8_t  win[8];        // last bytes seen while matching text
    uint16_t have;          // bytes collected for the current reply
    uint16_t want;
    uint8_t  reply[7 + ZD_SCREEN_ROM_MAX_READ];
    uint16_t session_rx;    // bytes received since the greeting
    uint8_t  last_rsp;      // first byte of the last reply
    bool     restart_due;
    bool     data_ok;       // a complete read reply with the right echo arrived
    bool     stay;          // keep the session open after a read (host reads more blocks)
    uint32_t open_at;       // last host request while open
    uint8_t  pulse_mask;    // control pins held low for a pulse (0 = none)
    uint16_t pulse_ms;
    uint32_t pulse_at;
    uint16_t greet_ms;      // ms from the start of the last pulse to the greeting (0xFFFF = none)
    uint8_t  wbuf[ZD_SCREEN_ROM_MAX_READ]; // data staged by the host for the next write
    uint8_t  info[7];        // last query reply, raw
    bool     restore;        // session armed for a firmware-area restore (restore build only)
} rom;

bool zd_screen_rom_busy(void) {
    return (rom.step >= ZD_ROM_ARMED && rom.step <= ZD_ROM_WAIT_LEAVE) || rom.step == ZD_ROM_WAIT_ERASE || rom.step == ZD_ROM_WAIT_WRITE ||
           rom.step == ZD_ROM_STUCK || rom.step == ZD_ROM_WAIT_INFO || rom.step == ZD_ROM_WAIT_SR || rom.step == ZD_ROM_WAIT_HASH;
}

static bool in_test_window(uint32_t addr, uint32_t len) {
    if (!len) {
        return false;
    }
    if (addr >= ZD_SCREEN_ROM_TEST_START && addr < ZD_SCREEN_ROM_TEST_END && len <= ZD_SCREEN_ROM_TEST_END - addr) {
        return true;
    }
#if ZD_SCREEN_ROM_RESTORE
    if (rom.restore && addr < ZD_SCREEN_ROM_FW_END && len <= ZD_SCREEN_ROM_FW_END - addr) {
        return true;
    }
#endif
    return false;
}

static void set_step(uint8_t step, uint16_t want) {
    rom.step    = step;
    rom.step_at = timer_read32();
    rom.have    = 0;
    rom.want    = want;
}

static void pulse_end(void);

// The module may still be in its boot loader: stay silent (no restart of the normal traffic).
static void finish_stuck(uint8_t err) {
    pulse_end();
    rom.err  = err ? err : ZD_ROM_ERR_LEAVE;
    rom.step = ZD_ROM_STUCK;
}

static void finish(uint8_t err) {
    pulse_end();
    rom.err         = err;
    rom.step        = err ? ZD_ROM_FAILED : ZD_ROM_DONE;
    rom.restart_due = true;
}

// Flash offsets 0xFFB000 to 0xFFD000 hold the key and the boot counter of the radio link (ble_key_store.h).
static bool overlaps_key_store(uint32_t off, uint32_t len) {
    uint64_t end = (uint64_t)off + len;
    return len != 0 && off < 0xFFD000UL && end > 0xFFB000UL;
}

static bool send_cmd(uint8_t cmd, uint32_t addr, uint16_t len, const uint8_t *data, uint16_t data_len) {
    static uint8_t p[7 + ZD_SCREEN_ROM_MAX_READ];
    if (data_len > ZD_SCREEN_ROM_MAX_READ) {
        return false;
    }
    // The key store of the module's Bluetooth key (docs/screen-bluetooth.md 8.12) is never readable through this path: a PC program
    // could otherwise arm a read and fetch the key sectors. Refuses read, MD5 and (already refused) erase/write overlapping them.
    if (cmd == CMD_READ_FLASH && overlaps_key_store(addr, len)) {
        return false;
    }
    if (cmd == CMD_MD5) {
        uint32_t md5_len = data_len >= 4 ? (uint32_t)data[0] | (uint32_t)data[1] << 8 | (uint32_t)data[2] << 16 | (uint32_t)data[3] << 24 : 0xFFFFFFFFUL;
        if (addr < FLASH_XIP_BASE || overlaps_key_store(addr - FLASH_XIP_BASE, md5_len)) {
            return false;
        }
    }
    // Last guard for the two commands that change the module: only inside the test window.
    if ((cmd == CMD_ERASE_BLOCK || cmd == CMD_WRITE_FLASH) && !in_test_window(addr, cmd == CMD_ERASE_BLOCK ? 0x1000 : len)) {
        return false;
    }
    // Status register: only the two volatile values (never bit 17, the permanent form).
    if (cmd == CMD_WRITE_SR && addr != SR_VOLATILE_UNPROTECT && addr != SR_VOLATILE_PROTECT) {
        return false;
    }
    p[0] = cmd;
    p[1] = addr & 0xFF;
    p[2] = (addr >> 8) & 0xFF;
    p[3] = (addr >> 16) & 0xFF;
    p[4] = (addr >> 24) & 0xFF;
    p[5] = len & 0xFF;
    p[6] = len >> 8;
    if (data_len) {
        memcpy(&p[7], data, data_len);
    }
    return zd_screen_put_raw(p, 7 + data_len);
}

static void leave(uint8_t err_if_no_reply) {
    rom.err = err_if_no_reply; // kept if the leave reply also fails
    // addr 1: the ROM returns from its command loop and starts the module's firmware (as after the window).
    if (!send_cmd(CMD_LEAVE, 1, 0, NULL, 0)) {
        finish_stuck(err_if_no_reply ? err_if_no_reply : ZD_ROM_ERR_SEND);
        return;
    }
    set_step(ZD_ROM_WAIT_LEAVE, 7);
}

static bool window_matches(const uint8_t *text, uint8_t n) {
    return memcmp(&rom.win[sizeof(rom.win) - n], text, n) == 0;
}

void zd_screen_rom_feed(uint8_t b) {
    if (rom.step != ZD_ROM_ARMED) {
        rom.session_rx++;
    }
    switch (rom.step) {
        case ZD_ROM_ARMED:
        case ZD_ROM_WAIT_OK:
            memmove(rom.win, rom.win + 1, sizeof(rom.win) - 1);
            rom.win[sizeof(rom.win) - 1] = b;
            if (rom.step == ZD_ROM_ARMED && window_matches(greeting, 8)) {
                rom.greet_after_s = timer_elapsed32(rom.armed_at) / 1000;
                if (rom.pulse_at) {
                    uint32_t t   = timer_elapsed32(rom.pulse_at);
                    rom.greet_ms = t > 0xFFFE ? 0xFFFE : (uint16_t)t;
                }
                if (!zd_screen_put_raw(answer, sizeof(answer))) {
                    finish(ZD_ROM_ERR_SEND);
                    return;
                }
                memset(rom.win, 0, sizeof(rom.win));
                set_step(ZD_ROM_WAIT_OK, 0);
            } else if (rom.step == ZD_ROM_WAIT_OK && window_matches((const uint8_t *)"ok", 2)) {
                if (!send_cmd(CMD_READ_ENABLE, 0, 5, (const uint8_t *)"MAGIC", 5)) {
                    leave(ZD_ROM_ERR_SEND);
                    return;
                }
                set_step(ZD_ROM_WAIT_ENABLE, 7);
            }
            return;
        case ZD_ROM_WAIT_ENABLE:
        case ZD_ROM_WAIT_DATA:
        case ZD_ROM_WAIT_LEAVE:
        case ZD_ROM_WAIT_ERASE:
        case ZD_ROM_WAIT_WRITE:
        case ZD_ROM_WAIT_INFO:
        case ZD_ROM_WAIT_SR:
        case ZD_ROM_WAIT_HASH:
            break;
        default: // includes ZD_ROM_OPEN: the ROM sends nothing unasked
            return;
    }

    if (rom.have < sizeof(rom.reply)) {
        rom.reply[rom.have] = b;
    }
    rom.have++;
    if (rom.have == 1) {
        rom.last_rsp = b;
        if (b == RSP_REFUSED && rom.step == ZD_ROM_WAIT_DATA) {
            rom.want = 7; // a refused read has no data part
        }
    }
    if (rom.have < rom.want) {
        return;
    }

    switch (rom.step) {
        case ZD_ROM_WAIT_ENABLE:
            if (rom.reply[0] != RSP_READ_ENABLE_OK) {
                leave(ZD_ROM_ERR_ENABLE);
            } else if (!send_cmd(CMD_READ_FLASH, rom.addr, rom.len, NULL, 0)) {
                leave(ZD_ROM_ERR_SEND);
            } else {
                set_step(ZD_ROM_WAIT_DATA, 7 + rom.len);
            }
            break;
        case ZD_ROM_WAIT_DATA: {
            uint32_t a = rom.reply[1] | ((uint32_t)rom.reply[2] << 8) | ((uint32_t)rom.reply[3] << 16) | ((uint32_t)rom.reply[4] << 24);
            uint16_t n = rom.reply[5] | ((uint16_t)rom.reply[6] << 8);
            bool     ok = rom.reply[0] == RSP_READ_FLASH && a == rom.addr && n == rom.len && rom.have == 7u + rom.len;
            rom.data_ok = ok;
            if (ok && rom.stay) {
                set_step(ZD_ROM_OPEN, 0);
                rom.open_at = timer_read32();
            } else {
                leave(ok ? ZD_ROM_ERR_NONE : ZD_ROM_ERR_READ);
            }
            break;
        }
        case ZD_ROM_WAIT_ERASE:
        case ZD_ROM_WAIT_WRITE: {
            uint32_t a  = rom.reply[1] | ((uint32_t)rom.reply[2] << 8) | ((uint32_t)rom.reply[3] << 16) | ((uint32_t)rom.reply[4] << 24);
            uint16_t n  = rom.reply[5] | ((uint16_t)rom.reply[6] << 8);
            bool     ok = rom.reply[0] == (rom.step == ZD_ROM_WAIT_ERASE ? RSP_ERASE : RSP_WRITE) && a == rom.addr && n == rom.len;
            if (ok) {
                set_step(ZD_ROM_OPEN, 0);
                rom.open_at = timer_read32();
            } else {
                leave(ZD_ROM_ERR_WRITE);
            }
            break;
        }
        case ZD_ROM_WAIT_INFO:
            memcpy(rom.info, rom.reply, sizeof(rom.info));
            set_step(ZD_ROM_OPEN, 0);
            rom.open_at = timer_read32();
            break;
        case ZD_ROM_WAIT_HASH:
            rom.data_ok = rom.reply[0] == RSP_MD5;
            if (rom.data_ok) {
                set_step(ZD_ROM_OPEN, 0);
                rom.open_at = timer_read32();
            } else {
                leave(ZD_ROM_ERR_READ);
            }
            break;
        case ZD_ROM_WAIT_SR:
            if (rom.reply[0] == RSP_WRITE_SR) {
                set_step(ZD_ROM_OPEN, 0);
                rom.open_at = timer_read32();
            } else {
                leave(ZD_ROM_ERR_WRITE);
            }
            break;
        case ZD_ROM_WAIT_LEAVE:
            if (rom.reply[0] != RSP_LEAVE) {
                finish_stuck(rom.err); // not a leave reply: the ROM's state is unknown
            } else {
                finish(rom.err);
            }
            break;
    }
}

static void pulse_end(void) {
    if (rom.pulse_mask) {
        rom.pulse_mask = 0;
        zd_screen_pins_override(0);
    }
}

void zd_screen_rom_task(void) {
    if (rom.pulse_mask && timer_elapsed32(rom.pulse_at) >= rom.pulse_ms) {
        pulse_end();
    }
    if (rom.restart_due) {
        rom.restart_due = false;
        zd_screen_restart();
    }
    if (!zd_screen_rom_busy()) {
        return;
    }
    if (rom.step == ZD_ROM_ARMED) {
        if (timer_elapsed32(rom.armed_at) >= ARM_TIMEOUT_MS) {
            finish(ZD_ROM_ERR_NO_GREETING);
        }
        return;
    }
    if (rom.step == ZD_ROM_OPEN) {
        if (timer_elapsed32(rom.open_at) >= OPEN_IDLE_MS) {
            if (rom.restore) {
                // The firmware area may be half written: do not start it. The module stays in its boot
                // loader (where a new restore can reach it after a cable reconnect), the keyboard stays silent.
                finish_stuck(ZD_ROM_ERR_IDLE);
            } else {
                leave(ZD_ROM_ERR_NONE); // host went away: let the module start
            }
        }
        return;
    }
    uint32_t limit = rom.step == ZD_ROM_WAIT_ERASE ? ERASE_TIMEOUT_MS : rom.step == ZD_ROM_WAIT_HASH ? HASH_TIMEOUT_MS : STEP_TIMEOUT_MS;
    if (timer_elapsed32(rom.step_at) < limit) {
        return;
    }
    switch (rom.step) {
        case ZD_ROM_WAIT_OK:
            // The ROM did not take our answer; it has already started the module's firmware.
            finish_stuck(ZD_ROM_ERR_NO_OK); // it may have taken our answer after all
            break;
        case ZD_ROM_WAIT_ENABLE:
            leave(ZD_ROM_ERR_ENABLE);
            break;
        case ZD_ROM_WAIT_DATA:
            leave(ZD_ROM_ERR_READ);
            break;
        case ZD_ROM_WAIT_ERASE:
        case ZD_ROM_WAIT_WRITE:
            leave(ZD_ROM_ERR_WRITE);
            break;
        case ZD_ROM_WAIT_INFO:
        case ZD_ROM_WAIT_HASH:
            leave(ZD_ROM_ERR_READ);
            break;
        case ZD_ROM_WAIT_SR:
            leave(ZD_ROM_ERR_WRITE);
            break;
        case ZD_ROM_WAIT_LEAVE:
            finish_stuck(rom.err);
            break;
    }
}

// Raw HID: [0]=0x2C [1]=sub
//   sub 0 arm:    [2..5] flash address LE, [6..7] length LE (0 = 128, at most 256),
//                 [8] = 1: keep the session open after the read (then sub 4 / sub 5)
//                 [9..10] = 5A A5 with [8] = 1, restore build only: allow erase/write of the firmware area
//                 status [3] bit 6 = restore session
//   sub 1 status: reply [2]=step [3]=error (bit 7: data read OK) [4..5]=length [6..9]=address [10]=first byte of the last reply
//                       [11..12]=bytes received since the greeting [13..14]=seconds from arming to the greeting
//                       [15..22]=last 8 bytes seen while waiting for text
//   sub 2 data:   [2..3] offset LE; reply [2..3]=offset [4]=count [5..31]=data
//   sub 3 cancel; when stuck: clear (only after the module was power-cycled)
//   sub 4 read:   only while open: [2..5] address, [6..7] length (as for arm); reply [2] = 1 if sent
//   sub 5 leave:  only while open: leave the boot loader, the module starts its firmware
//   sub 7 erase:  only while open: 4 KB block at [2..5] (4 KB aligned, inside the test window); reply [2] = 1 if sent
//   sub 8 stage:  [2..3] offset, [4] count (1..26), [5..] bytes into the write buffer; reply [2] = 1 if taken
//   sub 9 write:  only while open: write [6..7] staged bytes (1..256) at [2..5] (inside the test window); reply [2] = 1 if sent
//   sub 10 query: only while open: [2] = 0x1B (flash status) or 0x23 (flash ID); reply [2] = 1 if sent.
//                 The raw 7-byte answer is in the status report [25..31].
//   sub 11 sr:    only while open: volatile status-register write, [2] = 0: protection off, 1: back on
//                 (fixed values, see SR_VOLATILE_*); reply [2] = 1 if sent
//   sub 12 md5:   only while open: [2..5] flash offset, [6..9] length (1 byte .. 1 MB); reply [2] = 1 if sent.
//                 When the session is open again with data ok, sub 2 fetches the 16-byte digest.
//   sub 6 pulse:  only while armed: drive control pins [2] (bit 0 PA4, bit 1 PA11, bit 2 PC15) low for
//                 [3..4] ms (1..2000), then back to their normal level; reply [2] = 1 if started.
//                 Status [23..24] = ms from the start of the pulse to the greeting (0xFFFF = none).
bool zd_screen_rom_hid(uint8_t *data, uint8_t length) {
    if (length < 32) {
        return false;
    }
    uint8_t r[32] = {ZD_SCREEN_ROM_HID_ID, data[1]};
    switch (data[1]) {
        case 0: {
            if (zd_screen_rom_busy() && rom.step != ZD_ROM_STUCK) {
                r[2] = 0; // already armed or running
                break;
            }
            uint16_t len = data[6] | ((uint16_t)data[7] << 8);
            if (len == 0) {
                len = DEFAULT_READ;
            }
            if (len > ZD_SCREEN_ROM_MAX_READ) {
                len = ZD_SCREEN_ROM_MAX_READ;
            }
            if (overlaps_key_store(data[2] | ((uint32_t)data[3] << 8) | ((uint32_t)data[4] << 16) | ((uint32_t)data[5] << 24), len)) {
                r[2] = 0; // the key sectors are not readable through this tool (checked again in send_cmd)
                break;
            }
            memset(&rom, 0, sizeof(rom));
            rom.addr     = data[2] | ((uint32_t)data[3] << 8) | ((uint32_t)data[4] << 16) | ((uint32_t)data[5] << 24);
            rom.len      = len;
            rom.stay     = data[8] == 1;
#if ZD_SCREEN_ROM_RESTORE
            rom.restore = rom.stay && data[9] == 0x5A && data[10] == 0xA5; // explicit restore request
#endif
            rom.armed_at = timer_read32();
            rom.greet_ms = 0xFFFF;
            zd_screen_pins_override(0);
            set_step(ZD_ROM_ARMED, 0);
            r[2] = 1;
            break;
        }
        case 1:
            if (rom.step == ZD_ROM_OPEN) {
                rom.open_at = timer_read32();
            }
            r[2]  = rom.step;
            r[3]  = rom.err | (rom.data_ok ? 0x80 : 0) | (rom.restore ? 0x40 : 0);
            r[4]  = rom.len & 0xFF;
            r[5]  = rom.len >> 8;
            r[6]  = rom.addr & 0xFF;
            r[7]  = (rom.addr >> 8) & 0xFF;
            r[8]  = (rom.addr >> 16) & 0xFF;
            r[9]  = (rom.addr >> 24) & 0xFF;
            r[10] = rom.last_rsp;
            r[11] = rom.session_rx & 0xFF;
            r[12] = rom.session_rx >> 8;
            r[13] = rom.greet_after_s & 0xFF;
            r[14] = rom.greet_after_s >> 8;
            memcpy(&r[15], rom.win, sizeof(rom.win));
            r[23] = rom.greet_ms & 0xFF;
            r[24] = rom.greet_ms >> 8;
            memcpy(&r[25], rom.info, sizeof(rom.info));
            break;
        case 2: {
            uint16_t off = data[2] | ((uint16_t)data[3] << 8);
            uint8_t  n   = 0;
            if (rom.data_ok && (rom.step == ZD_ROM_OPEN || !zd_screen_rom_busy()) && off < rom.len) {
                rom.open_at = timer_read32();
                n = rom.len - off > 27 ? 27 : (uint8_t)(rom.len - off);
                memcpy(&r[5], &rom.reply[7 + off], n);
            }
            r[2] = off & 0xFF;
            r[3] = off >> 8;
            r[4] = n;
            break;
        }
        case 3:
            if (rom.step == ZD_ROM_STUCK) { // host confirms the module was power-cycled
                rom.step        = ZD_ROM_IDLE;
                rom.restart_due = true;
            } else if (rom.step == ZD_ROM_ARMED) {
                finish(ZD_ROM_ERR_CANCELLED);
            } else if (rom.step == ZD_ROM_WAIT_ENABLE || rom.step == ZD_ROM_WAIT_DATA || rom.step == ZD_ROM_OPEN) {
                leave(ZD_ROM_ERR_CANCELLED);
            }
            r[2] = rom.step;
            break;
        case 4: {
            if (rom.step != ZD_ROM_OPEN) {
                r[2] = 0;
                break;
            }
            uint16_t len = data[6] | ((uint16_t)data[7] << 8);
            if (len == 0 || len > ZD_SCREEN_ROM_MAX_READ) {
                r[2] = 0;
                break;
            }
            rom.addr    = data[2] | ((uint32_t)data[3] << 8) | ((uint32_t)data[4] << 16) | ((uint32_t)data[5] << 24);
            rom.len     = len;
            rom.data_ok = false;
            if (!send_cmd(CMD_READ_FLASH, rom.addr, rom.len, NULL, 0)) {
                leave(ZD_ROM_ERR_SEND);
                r[2] = 0;
                break;
            }
            set_step(ZD_ROM_WAIT_DATA, 7 + rom.len);
            r[2] = 1;
            break;
        }
        case 7: {
            uint32_t a = data[2] | ((uint32_t)data[3] << 8) | ((uint32_t)data[4] << 16) | ((uint32_t)data[5] << 24);
            r[2]       = 0;
            if (rom.step != ZD_ROM_OPEN || (a & 0xFFF) || !in_test_window(a, 0x1000)) {
                break;
            }
            rom.addr    = a;
            rom.len     = 0; // length 0 = one 4 KB block, and no data bytes follow (see zd_screen_rom.h)
            rom.data_ok = false;
            if (!send_cmd(CMD_ERASE_BLOCK, a, 0, NULL, 0)) {
                leave(ZD_ROM_ERR_SEND);
                break;
            }
            set_step(ZD_ROM_WAIT_ERASE, 7);
            r[2] = 1;
            break;
        }
        case 8: {
            uint16_t off = data[2] | ((uint16_t)data[3] << 8);
            uint8_t  n   = data[4];
            r[2]         = 0;
            if (n == 0 || n > 26 || off + n > sizeof(rom.wbuf)) {
                break;
            }
            memcpy(&rom.wbuf[off], &data[5], n);
            if (rom.step == ZD_ROM_OPEN) {
                rom.open_at = timer_read32();
            }
            r[2] = 1;
            break;
        }
        case 9: {
            uint32_t a   = data[2] | ((uint32_t)data[3] << 8) | ((uint32_t)data[4] << 16) | ((uint32_t)data[5] << 24);
            uint16_t len = data[6] | ((uint16_t)data[7] << 8);
            r[2]         = 0;
            if (rom.step != ZD_ROM_OPEN || len == 0 || len > sizeof(rom.wbuf) || !in_test_window(a, len)) {
                break;
            }
            rom.addr    = a;
            rom.len     = len;
            rom.data_ok = false;
            if (!send_cmd(CMD_WRITE_FLASH, a, len, rom.wbuf, len)) {
                leave(ZD_ROM_ERR_SEND);
                break;
            }
            set_step(ZD_ROM_WAIT_WRITE, 7);
            r[2] = 1;
            break;
        }
        case 10:
            r[2] = 0;
            if (rom.step != ZD_ROM_OPEN || (data[2] != CMD_READ_STATUS && data[2] != CMD_READ_ID)) {
                break;
            }
            memset(rom.info, 0, sizeof(rom.info));
            if (!send_cmd(data[2], 0, 0, NULL, 0)) {
                leave(ZD_ROM_ERR_SEND);
                break;
            }
            set_step(ZD_ROM_WAIT_INFO, 7);
            r[2] = 1;
            break;
        case 12: {
            r[2]         = 0;
            uint32_t off = data[2] | ((uint32_t)data[3] << 8) | ((uint32_t)data[4] << 16) | ((uint32_t)data[5] << 24);
            uint32_t n   = data[6] | ((uint32_t)data[7] << 8) | ((uint32_t)data[8] << 16) | ((uint32_t)data[9] << 24);
            if (rom.step != ZD_ROM_OPEN || n == 0 || n > HASH_MAX_LEN || off >= FLASH_SIZE || n > FLASH_SIZE - off) {
                break;
            }
            uint8_t len_le[4] = {n & 0xFF, (n >> 8) & 0xFF, (n >> 16) & 0xFF, n >> 24};
            rom.len           = 16; // the digest, for sub 2
            rom.data_ok       = false;
            if (!send_cmd(CMD_MD5, FLASH_XIP_BASE + off, sizeof(len_le), len_le, sizeof(len_le))) {
                leave(ZD_ROM_ERR_SEND);
                break;
            }
            set_step(ZD_ROM_WAIT_HASH, 7 + 16);
            r[2] = 1;
            break;
        }
        case 11: {
            r[2] = 0;
            if (rom.step != ZD_ROM_OPEN || data[2] > 1) {
                break;
            }
            uint32_t v = data[2] ? SR_VOLATILE_PROTECT : SR_VOLATILE_UNPROTECT;
            if (!send_cmd(CMD_WRITE_SR, v, 0, NULL, 0)) {
                leave(ZD_ROM_ERR_SEND);
                break;
            }
            set_step(ZD_ROM_WAIT_SR, 7);
            r[2] = 1;
            break;
        }
        case 6: {
            uint8_t  mask = data[2] & 0x7;
            uint16_t ms   = data[3] | ((uint16_t)data[4] << 8);
            if (rom.step != ZD_ROM_ARMED || rom.pulse_mask || !mask || ms == 0 || ms > 2000) {
                r[2] = 0;
                break;
            }
            rom.pulse_mask = mask;
            rom.pulse_ms   = ms;
            rom.pulse_at   = timer_read32();
            zd_screen_pins_override(mask);
            r[2] = 1;
            break;
        }
        case 5:
            if (rom.step == ZD_ROM_OPEN) {
                leave(ZD_ROM_ERR_NONE);
                r[2] = 1;
            }
            break;
        default:
            return false;
    }
    raw_hid_send(r, sizeof(r));
    return true;
}
