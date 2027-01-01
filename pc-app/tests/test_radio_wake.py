"""Waking the radio from its deep sleep (wireless_radio.c itself, built on the PC) against a simulated radio module."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

KB = Path(__file__).resolve().parents[2] / "firmware/qmk/keyboards/meletrix/zoom_dyna"

HAL = r'''
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
typedef struct { int speed; } SerialConfig;
typedef struct { uint32_t CTRL1, CTRL2, CTRL3; } usart_t;
typedef struct { usart_t *usart; } SerialDriver;
extern SerialDriver SD2;
#define USART_CTRL2_BFIEN 1u
#define USART_CTRL3_ERRIEN 1u
#define USART_CTRL1_PERRIEN 1u
#define TIME_MS2I(x) (x)
#define TIME_IMMEDIATE 0
#define GPIOA 0
#define PAL_MODE_MUX(x) 0
#define PAL_AT32_PULL_PULLUP 0
#define palSetPadMode(a, b, c)
#define __get_PRIMASK() 0u
#define __set_PRIMASK(x) (void)(x)
#define __disable_irq()
#define C14 14
static inline void sdStart(SerialDriver *d, const SerialConfig *c) {}
size_t sdWriteTimeout(SerialDriver *d, const uint8_t *p, size_t n, int t);
size_t sdReadTimeout(SerialDriver *d, uint8_t *p, size_t n, int t);
void gpio_write_pin_high(int p);
void gpio_write_pin_low(int p);
static inline void gpio_set_pin_output(int p) {}
uint32_t timer_read32(void);
static inline void wait_us(unsigned us) {}
#ifndef timer_elapsed32
#define timer_elapsed32(t) (timer_read32() - (t))
#endif
'''

TRACE = r'''
#pragma once
#include <stdint.h>
typedef struct { uint8_t dropped_keys; struct { uint16_t wake_link_ms; } run[1]; } zd_trace_t;
extern zd_trace_t zd_trace;
static inline void zd_rlog_add(uint8_t d, const char *t) {}
'''

# The simulated module: it boots `boot` ms after the reset pin goes up, answers every command after 3 ms, and finds its receiver
# `find` ms after AT+CONN. `mute` hides the connect event; `deaf` ignores the first commands after the boot.
SIM = r'''
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <hal.h>
#include "wireless_radio.h"
#include "zd_trace.h"
zd_trace_t zd_trace;
static usart_t us; SerialDriver SD2 = {&us};
static uint32_t now = 1000;
static int boot = 120, find = 150, mute, refuse, dead_boots, banner = 1;
static uint32_t up_at, conn_at; static int running, sent_conn, linked, resets, asleep;
static char out[8192]; static uint32_t out_at[8192]; static int on, op;
static uint32_t first_key; static char log_[16384];
uint32_t timer_read32(void) { return now; }
static void say(const char *s, uint32_t at) { for (; *s; s++) { out[on] = *s; out_at[on++] = at; } out[on] = '\n'; out_at[on++] = at; }
void gpio_write_pin_low(int p) { running = 0; linked = 0; sent_conn = 0; on = op = 0; asleep = 0; }
void gpio_write_pin_high(int p) { if (!running && !up_at) { resets++; up_at = now + boot; } }
size_t sdReadTimeout(SerialDriver *d, uint8_t *p, size_t n, int t) {
    size_t k = 0; while (k < n && op < on && out_at[op] <= now) p[k++] = out[op++]; return k; }
size_t sdWriteTimeout(SerialDriver *d, const uint8_t *p, size_t n, int t) {
    if (!running || asleep) return n;
    char b[64]; size_t m = n < 63 ? n : 63; memcpy(b, p, m); b[m] = 0;
    if (!strncmp(b, "HID=", 4) || !strncmp(b, "AT+HID=", 7)) { if (linked && !first_key) first_key = now; return n; }
    b[strcspn(b, "\r\n")] = 0; strcat(log_, b); strcat(log_, ";");
    if (!strcmp(b, "AT+RESET")) return n;
    if (!strcmp(b, "AT+DEEPSLEEP")) { asleep = 1; linked = 0; return n; }
    if (!strcmp(b, "AT+CONN?")) { say(linked ? "+CONN: Connected" : "+CONN: Disconnect", now + 3); say("OK", now + 3); return n; }
    if (!strcmp(b, "AT+VERSION?")) { say("+VERSION:1", now + 3); return n; }
    if (!strcmp(b, "AT+BATSTATE?")) { say("+BATSTATE:0,80,0,3900", now + 3); say("OK", now + 3); return n; }
    if (!strcmp(b, "AT+LEDPAGE?")) { say("+LEDPAGE:00", now + 3); return n; }
    if (!strcmp(b, "AT+DISCONN")) linked = 0;
    if (refuse && !strncmp(b, "AT+IDLETIMES=", 13) && strcmp(b, "AT+IDLETIMES=600")) { say("ERROR1", now + 3); return n; }
    say("OK", now + 3);
    if (!strcmp(b, "AT+CONN=3")) { sent_conn = 1; conn_at = now + find; }
    return n; }
bool zw_usb_power(void) { return false; }
bool zw_is_charging(void) { return false; }
uint32_t zw_deep_seconds(void) { return 900; }
void zw_status_changed_kb(void) {}
static void step(void) {
    now++;
    if (up_at && now >= up_at) { up_at = 0; if (dead_boots) dead_boots--; else { running = 1; if (banner) say("System is up", now); } }
    if (running && sent_conn && !linked && now >= conn_at) { linked = 1; sent_conn = 0; if (!mute) say("+EVENT:0004", now); }
    radio_task(); }
static void run(int ms) { while (ms-- > 0) step(); }
static int until(zw_link_t w, int most) { int t = 0; while (radio_link() != w && t < most) { step(); t++; } return t; }
int main(int c, char **v) {
    int ch = atoi(v[1]); boot = atoi(v[2]); find = atoi(v[3]); mute = atoi(v[4]); refuse = atoi(v[5]); banner = atoi(v[6]);
    gpio_write_pin_low(C14); radio_init(ch);
    printf("first_link=%d\n", until(ZW_LINK_UP, 20000)); run(8000);
    printf("idle_set=%d up_after=%d\n", strstr(log_, "AT+IDLETIMES=960") != 0, radio_link() == ZW_LINK_UP);
    radio_sleep(); until(ZW_LINK_ASLEEP, 5000); printf("asleep=%d\n", radio_link() == ZW_LINK_ASLEEP && asleep);
    run(60000); log_[0] = 0; first_key = 0; resets = 0; dead_boots = atoi(v[7]);
    uint32_t t0 = now; uint8_t key[7] = {0, 4};
    radio_wake(); radio_send(ZW_FRAME_KEYBOARD, key, 7);
    printf("wake=%d trace=", until(ZW_LINK_UP, 40000)); run(20); printf("%d key=%d resets=%d\n", zd_trace.run[0].wake_link_ms, first_key ? (int)(first_key - t0) : -1, resets);
    run(8000); printf("still_up=%d dropped=%d\nlog=%s\n", radio_link() == ZW_LINK_UP, zd_trace.dropped_keys, log_);
}
'''


@pytest.fixture(scope="module")
def sim(tmp_path_factory):
    cc = shutil.which("gcc")
    if not cc:
        pytest.skip("no C compiler")
    d = tmp_path_factory.mktemp("radio")
    (d / "hal.h").write_text(HAL)
    (d / "quantum.h").write_text('#include <hal.h>\nenum { QK_KB_8 = 8, QK_KB_9, QK_KB_10, QK_KB_11, QK_KB_13 = 13 };\ntypedef struct { int x; } keyrecord_t; typedef struct { int x; } report_keyboard_t;\n')
    (d / "zd_trace.h").write_text(TRACE)
    (d / "zd_game.h").write_text("#pragma once\nstatic inline int zd_game_awake(void) { return 0; }\n")
    (d / "zd_batlog.h").write_text("#pragma once\nstatic inline uint8_t zd_batlog_level(uint8_t p, uint16_t mv, bool on) { (void)mv, (void)on; return p; }\n")
    (d / "sim.c").write_text(SIM)
    for f in ("wireless_radio.c", "wireless_radio.h", "wireless.h"):
        shutil.copy(KB / f, d / f)
    exe = d / "sim.exe"
    subprocess.run([cc, "-O1", "-I", str(d), "-o", str(exe), str(d / "sim.c"), str(d / "wireless_radio.c")], check=True)

    def go(ch=5, boot=120, find=150, mute=0, refuse=0, banner=1, dead=0):
        o = subprocess.run([str(exe), *map(str, (ch, boot, find, mute, refuse, banner, dead))], capture_output=True, text=True, timeout=60, check=True).stdout
        r = {k: int(x) for k, x in re.findall(r"(\w+)=(-?\d+)\b", o.split("log=")[0])}
        r["log"] = o.split("log=")[1].strip().split(";")[:-1]
        return r
    return go


def test_wake_adds_almost_nothing_to_the_module_itself(sim):
    r = sim()
    assert r["asleep"] and r["still_up"] and r["dropped"] == 0
    assert r["wake"] < 70 + 120 + 150 + 80      # reset pulse + module boot + finding the receiver + our commands
    assert 0 <= r["key"] - r["wake"] < 10       # the key that woke it is sent at once
    assert abs(r["trace"] - r["wake"]) <= 2


def test_missed_connect_event_costs_little(sim):
    assert sim(mute=1)["wake"] < sim()["wake"] + 600


def test_module_without_a_boot_line_and_slow_module(sim):
    assert sim(banner=0)["wake"] < 70 + 250 + 150 + 80
    assert sim(boot=600)["wake"] < 70 + 600 + 150 + 200


def test_failed_start_falls_back_to_the_full_script(sim):
    r = sim(dead=1)
    assert r["resets"] == 2 and r["still_up"] and "AT+VERSION?" in r["log"]


def test_bluetooth_wake_sets_its_name_and_settings(sim):
    r = sim(ch=2)
    names = [c for c in r["log"] if c.startswith("AT+NAME=")]
    assert len(names) == 1 and names[0].endswith("BT2") and "AT+KEYBOARD=2" in r["log"]
    assert {"AT+AUTOIDLE=ENABLE", "AT+IDLETIMES=600", "AT+EVENT=00FF", "AT+MODULETYPE=09"} <= set(r["log"])


def test_longer_idle_time_is_sent_and_may_be_refused(sim):
    assert sim()["idle_set"] == 1
    r = sim(refuse=1)
    assert r["up_after"] and r["still_up"] and r["resets"] == 1
