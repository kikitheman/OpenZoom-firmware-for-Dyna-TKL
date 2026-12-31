// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of the radio driver against a pretended module: the keyboard stays on the cable for weeks, then types over radio (BUGS.md B1).
// Run from here: gcc -Wall -Iinc -I$K -DRADIO_NAME_BASE='"T"' -o t test_radio.c && ./t    with K=../../firmware/qmk/keyboards/meletrix/zoom_dyna
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "hal.h"
#include "wireless_radio.c"
#include "zd_trace.h"

zd_trace_t          zd_trace;
bool                zd_game_awake(void) { return false; }
void                zd_rlog_add(uint8_t dir, const char *text) { (void)dir, (void)text; }
static usart_t      usart;
SerialDriver        SD2 = {&usart};
static uint32_t     now_ms = 1000;
uint32_t            timer_read32(void) { return now_ms; }
static char         rx[256];
static size_t       rx_n, rx_at;
static long         frames, commands;
size_t fake_write(const uint8_t *p, size_t n) {
    if (n > 2 && p[n - 1] == '\n' && p[0] == 'A' && memcmp(p, "AT+HID", 6)) {
        commands++;
        const char *r = !memcmp(p, "AT+VERSION?", 11) ? "+VERSION:1\r\n" : !memcmp(p, "AT+CONN?", 8) ? "+CONN: Connected\r\n" : !memcmp(p, "AT+BATSTATE", 11) ? "+BATSTATE:0,80,0,3900\r\nOK\r\n" : "OK\r\n";
        rx_n = strlen(r);
        memcpy(rx, r, rx_n);
        rx_at = 0;
    } else {
        frames++;
    }
    return n;
}
size_t fake_read(uint8_t *p, size_t n) {
    size_t k = rx_n - rx_at < n ? rx_n - rx_at : n;
    memcpy(p, rx + rx_at, k);
    rx_at += k;
    return k;
}
static bool usb = true;
bool        zw_usb_power(void) { return usb; }
bool        zw_is_charging(void) { return false; }
uint32_t    zw_deep_seconds(void) { return 600; }
void        zw_status_changed_kb(void) {}

static void run(uint32_t ms) {
    for (uint32_t i = 0; i < ms; i++) {
        now_ms++;
        radio_task();
    }
}
static void type_keys(int n) {
    uint8_t d[7] = {0};
    for (int i = 0; i < n; i++) {
        d[1] = i & 1 ? 0 : 4;
        radio_send(ZW_FRAME_KEYBOARD, d, sizeof d);
        run(40);
    }
}

int main(void) {
    for (int days = 1; days <= 41; days += (days == 1 ? 23 : 2)) {
        // fresh power-on
        initialised = false; // as after a power cycle
        now_ms = 1000, rx_n = rx_at = 0;
        radio_init(ZW_CH_24G);
        run(10000);
        type_keys(10); // used over 2.4 GHz once after power-on
        // cable in, keys go over USB for `days` days: nothing is sent to the module. The radio task keeps running.
        for (int h = 0; h < days * 24; h++) {
            now_ms += 3600000u - 5000u;
            run(5000);
        }
        usb = false; // cable pulled
        radio_power_changed();
        frames = commands = 0;
        radio_select(ZW_CH_BT1, false);
        run(8000);
        type_keys(20);
        printf("after %2d days on USB: link=%d key frames sent=%ld of 20, commands sent=%ld\n", days, (int)radio_link(), frames, commands);
        assert(radio_link() == ZW_LINK_UP && frames == 20);
        usb = true;
    }
    puts("radio: ok");
    return 0;
}
