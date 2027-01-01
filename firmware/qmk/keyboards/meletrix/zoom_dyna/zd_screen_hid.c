// SPDX-License-Identifier: GPL-3.0-or-later
// Raw HID <-> screen passthrough, compatible with the stock framing that
// zoom-sync (https://github.com/ozboar/zoom-sync, MIT) speaks. NOT tested on hardware.
//
// Host report: [0]=0x1C [1]=type 2/3 (bit 7: more fragments) [2..3]=offset LE
//              [5]=length [6..7]=CRC-16/CCITT-FALSE LE [8..31]=A5 frame bytes
// Type 7 (OpenZoom, docs/screen-transfer-speed.md): as type 2, with the data scrambled, [4] is the seed (zd_scramble.h).
// Type 6: as type 7, but only the last piece of a frame is answered, and only a whole, undamaged frame goes on. An older firmware answers every
// piece of it with "refused": that is how the PC app finds out.
#include <string.h>
#include "quantum.h"
#include "raw_hid.h"
#include "via.h"
#include "zd_screen.h"
#include "zd_screen_keep.h"
#include "zd_trace.h"
#include "zd_perkey.h"
#include "zd_audio.h"
#include "zd_screen_rom.h"
#include "zd_scramble.h"
#include "zd_provision.h"
#include "zd_layerlight.h"

#define HID_ID 0x1C
#define HID_LEN 32
#define HID_DATA 8
#define HID_CHUNK (HID_LEN - HID_DATA)
#define REPLY_WINDOW_MS 3000 // the screen may erase a 64 KB block (up to about 2 s) before it answers

// zoom-sync only accepts 0x1C replies, but stock answers uploads (0xFC) with a
// 0xBA report. When 1, send the stock report and then a 0x1C copy as well.
#ifndef ZD_SCREEN_UPLOAD_REPLY_1C
#    define ZD_SCREEN_UPLOAD_REPLY_1C 1
#endif

static uint8_t  tx[ZD_SCREEN_MAX_FRAME];
static uint8_t  host_type;
static uint16_t quiet_have; // type 6: bytes of the frame so far; QUIET_LOST: a piece is missing
#define QUIET_LOST 0xFFFFu
static bool     window_open;
static uint32_t window_timer;

static uint16_t crc16(const uint8_t *data, uint8_t len) {
    uint16_t crc = 0xFFFF;
    while (len--) {
        crc ^= (uint16_t)(*data++) << 8;
        for (uint8_t i = 0; i < 8; i++) {
            crc = (crc & 0x8000) ? (crc << 1) ^ 0x1021 : crc << 1;
        }
    }
    return crc;
}

static void send_report(uint8_t *report) {
    report[6]    = 0;
    report[7]    = 0;
    uint16_t crc = crc16(report, HID_LEN);
    report[6]    = crc & 0xFF;
    report[7]    = crc >> 8;
    raw_hid_send(report, HID_LEN);
}

// Returns true if the fragment was accepted.
static bool host_fragment(const uint8_t *data) {
    uint8_t  type   = data[1] & 0x7F;
    bool     more   = data[1] & 0x80;
    uint16_t offset = data[2] | ((uint16_t)data[3] << 8);
    uint8_t  len    = data[5];
    bool     quiet  = type == 6;

    host_type = type > 3 ? 2 : type;
    if (type < 2 || type == 4 || type == 5 || type > 7 || len == 0 || len > HID_CHUNK || offset + len > sizeof(tx)) {
        quiet_have = QUIET_LOST;
        return false;
    }
    if (quiet && offset != 0 && offset != quiet_have) { // nobody was told about the piece that is missing: the last one is refused
        quiet_have = QUIET_LOST;
        return false;
    }
    if (type > 3) {
        zd_unscramble(&tx[offset], &data[HID_DATA], len, data[4], offset);
    } else {
        memcpy(&tx[offset], &data[HID_DATA], len);
    }
    quiet_have = !quiet ? QUIET_LOST : more ? (uint16_t)(offset + len) : offset; // the last piece alone may come again when the queue was full

    if (!more) {
        uint16_t total = offset + len;
        if (tx[0] != 0xA5) {
            return false;
        }
        // Type 3: the host may leave out the trailing checksum.
        uint16_t payload_len = ((uint16_t)tx[2] << 8) | tx[3];
        if (quiet && (payload_len + 5u != total || zd_screen_checksum(&tx[1], total - 2) != tx[total - 1])) {
            quiet_have = QUIET_LOST;
            return false;
        }
        if (type == 3 && payload_len <= ZD_SCREEN_MAX_PAYLOAD && payload_len + 3 < total) {
            tx[payload_len + 4] = zd_screen_checksum(&tx[1], payload_len + 3);
            total               = payload_len + 5;
        }
        if (payload_len + 5u < total) {
            total = payload_len + 5; // one frame a transfer: the screen would read what follows it as another
        }
        if (!zd_prov_host_frame(tx, total)) { // key provisioning: keyboard-only frames and the physical-presence window (zd_provision.c)
            zd_prov_wipe(tx, total);
            tx[0] = 0;
            return false;
        }
        zd_screen_link_host_frame(tx, total);
        if (!zd_screen_send_raw(tx, total)) {
            return false;
        }
        zd_prov_forwarded(tx, total);
        zd_keep_note(tx, total);
        zd_prov_wipe(tx, total); // a provisioning frame carries the key: nothing of it stays in this buffer
        tx[0]      = 0;
        quiet_have = QUIET_LOST;
    }
    window_open  = true;
    window_timer = timer_read32();
    return true;
}

// VIA owns raw_hid_receive; this hook claims only the 0x1C report ID,
// which VIA does not use.
bool via_command_kb(uint8_t *data, uint8_t length) {
    if (data[0] == ZD_PERKEY_HID_ID || (data[0] >= id_custom_set_value && data[0] <= id_custom_save && data[1] == id_qmk_rgb_matrix_channel)) zd_layerlight_own(true); // before anything reads or saves the lighting
    if (data[0] == ZD_PERKEY_HID_ID && zd_perkey_hid(data, length)) return true; // per-LED colours (zd_perkey.c)
    if (data[0] == ZD_AUDIO_HID_ID && zd_audio_hid(data, length)) return true;   // audio level for the RGB effects (zd_audio.c)
    if (data[0] == ZD_SCREEN_ROM_HID_ID && zd_screen_rom_hid(data, length)) return true; // screen boot-loader read test (zd_screen_rom.c)
    // Diagnostic (tools/winhid.py screen): 1D -> pin levels and receive counters.
    if (length == HID_LEN && data[0] == 0x1F) { // first raw bytes after start (boot handshake probe)
        uint8_t r[HID_LEN] = {0x1F, zd_screen_diag.boot_raw_len, zd_screen_diag.boot_first_ms & 0xFF,
                              zd_screen_diag.boot_first_ms >> 8, zd_screen_diag.boot_pins};
        memcpy(&r[5], zd_screen_diag.boot_raw, sizeof(zd_screen_diag.boot_raw));
        raw_hid_send(r, HID_LEN);
        return true;
    }
    if (length == HID_LEN && data[0] == 0x1E) { // last frame heard from the screen
        uint8_t r[HID_LEN] = {0x1E, zd_screen_diag.last_len};
        memcpy(&r[2], zd_screen_diag.last, sizeof(zd_screen_diag.last));
        raw_hid_send(r, HID_LEN);
        return true;
    }
#if ZD_DIAG // debug logs; a release build (ZD_DIAG 0) leaves these to VIA, which answers "unhandled"
    if (length == HID_LEN && data[0] == 0x21) { // screen link event log, data[1] = byte offset
        uint8_t r[HID_LEN] = {0x21, data[1]};
        for (uint8_t i = 0; i < HID_LEN - 2; i++) {
            uint16_t at = data[1] + i;
            r[2 + i]    = at < sizeof(zd_flog) ? ((const uint8_t *)&zd_flog)[at] : 0;
        }
        raw_hid_send(r, HID_LEN);
        return true;
    }
    if (length == HID_LEN && data[0] == 0x22) { // PC samples
        uint8_t r[HID_LEN] = {0x22};
        memcpy(&r[1], (const void *)zd_pcs_saved, 28);
        raw_hid_send(r, HID_LEN);
        return true;
    }
    if (length == HID_LEN && data[0] == 0x23) { // UART/NVIC state at the hang
        uint8_t r[HID_LEN] = {0x23};
        memcpy(&r[1], (const void *)zd_pcs_saved_x, 28);
        raw_hid_send(r, HID_LEN);
        return true;
    }
    if (length == HID_LEN && data[0] == 0x24) { // radio AT log, data[1..2] = byte offset (LE)
        uint8_t  r[HID_LEN] = {0x24, data[1], data[2]};
        uint16_t off        = data[1] | ((uint16_t)data[2] << 8);
        for (uint8_t i = 0; i < HID_LEN - 3; i++) {
            uint16_t at = off + i;
            r[3 + i]    = at < sizeof(zd_rlog) ? ((const uint8_t *)&zd_rlog)[at] : 0;
        }
        raw_hid_send(r, HID_LEN);
        return true;
    }
#endif // ZD_DIAG
    if (length == HID_LEN && data[0] == 0x20) { // reset log, data[1] = byte offset
        uint8_t r[HID_LEN] = {0x20, data[1]};
        for (uint8_t i = 0; i < HID_LEN - 2; i++) {
            uint16_t at = data[1] + i;
            r[2 + i]    = at < sizeof(zd_trace) ? ((const uint8_t *)&zd_trace)[at] : 0;
        }
        raw_hid_send(r, HID_LEN);
        return true;
    }
    if (length == HID_LEN && data[0] == 0x1D) {
        uint8_t r[HID_LEN] = {0x1D, zd_screen_diag.pb4_high, zd_screen_diag.pb6_high, zd_screen_diag.swapped,
                              zd_screen_diag.rx_bytes & 0xFF, zd_screen_diag.rx_bytes >> 8,
                              zd_screen_diag.frames & 0xFF, zd_screen_diag.frames >> 8,
                              zd_screen_diag.late_wakes, zd_screen_diag.stuck_shift_fixes, zd_screen_diag.state,
                              zd_screen_diag.combo, zd_screen_diag.reset_flags, zd_screen_diag.good_combos, zd_screen_diag.good_swaps, zd_screen_diag.edges4, zd_screen_diag.edges6, zd_screen_diag.edges_swapped4, zd_screen_diag.edges_swapped6,
                              zd_screen_diag.tog_presses, zd_screen_diag.last_kb_key,
                              zd_screen_diag.off_calls, zd_screen_diag.blank_count, zd_screen_diag.vbus_edges,
                              timer_read32() / 1000 & 0xFF, timer_read32() / 256000 & 0xFF, zd_screen_diag.keepalives};
        raw_hid_send(r, HID_LEN);
        return true;
    }
    if (length != HID_LEN || data[0] != HID_ID) {
        return false;
    }
    uint8_t check[HID_LEN];
    memcpy(check, data, HID_LEN);
    check[6] = 0;
    check[7] = 0;
    if (crc16(check, HID_LEN) != (data[6] | ((uint16_t)data[7] << 8))) {
        return true; // stock stays silent on a bad CRC
    }
    // ACK: type byte keeps its top two bits, low bits = 1 for success.
    uint8_t ack[HID_LEN] = {HID_ID};
    ack[1]               = (data[1] & 0xC0) | (host_fragment(data) ? 1 : 0);
    if (data[1] != (6 | 0x80)) { // QUIET, and more follows
        send_report(ack);
    }
    return true;
}

static void forward_as_1c(const uint8_t *frame, uint16_t len) {
    uint16_t offset = 0;
    while (offset < len) {
        uint16_t left               = len - offset;
        uint8_t  chunk              = left > HID_CHUNK ? HID_CHUNK : left;
        uint8_t  report[HID_LEN]    = {HID_ID};
        report[1]                   = host_type | (left > HID_CHUNK ? 0x80 : 0);
        report[2]                   = offset & 0xFF;
        report[3]                   = offset >> 8;
        report[5]                   = chunk;
        memcpy(&report[HID_DATA], &frame[offset], chunk);
        send_report(report);
        offset += chunk;
    }
}

void zd_screen_hid_reply(const uint8_t *frame, uint16_t len) {
    uint8_t cmd = frame[1];
    zd_screen_bright_frame(frame, len); // learns whether the screen runs the OpenZoom firmware (zd_screen_keep.c)
    if (cmd == 0x31) {
        return; // poll replies are for the keyboard only
    }
    if (window_open && timer_elapsed32(window_timer) >= REPLY_WINDOW_MS) {
        window_open = false;
    }
    if (cmd == 0xFC) {
        // Stock form: [0]=0xBA [1]=frame length [2..]=frame (at most 30 bytes).
        uint8_t report[HID_LEN] = {0xBA};
        uint8_t n               = len > HID_LEN - 2 ? HID_LEN - 2 : len;
        report[1]               = n;
        memcpy(&report[2], frame, n);
        raw_hid_send(report, HID_LEN);
        if (!ZD_SCREEN_UPLOAD_REPLY_1C) {
            return;
        }
    }
    if (window_open) {
        forward_as_1c(frame, len);
    }
}
