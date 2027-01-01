// SPDX-License-Identifier: GPL-3.0-or-later
// PC test of what the keyboard remembers for the screen (zd_screen_keep.c): the clock alone is saved too, and after the next start that
// must not show as weather of 0 degrees; weather that did come is sent again.
// Run from here: gcc -Wall -Iinc -I$K -DWEAR_LEVELING_LOGICAL_SIZE=4096 -o t test_keep.c && ./t    with K=../../firmware/qmk/keyboards/meletrix/zoom_dyna
#include <assert.h>
#include <stdio.h>
#include "zd_screen_keep.c"

uint8_t         fake_eeprom[4096];
zd_trace_t      zd_trace;
static uint32_t now_ms = 1000;
static int      clocks, weathers;
static uint8_t  sent[WEATHER_LEN];
uint32_t timer_read32(void) { return now_ms; }
uint32_t zd_cyc(void) { return 0; }
void zd_stall_since(uint8_t cause, uint32_t t0) { (void)cause, (void)t0; }
bool zd_screen_is_on(void) { return true; }
bool zd_screen_user_off(void) { return false; }
bool zd_ertc_boot_wall(uint32_t *s) { (void)s; return false; }
void zd_ertc_anchor(uint32_t s) { (void)s; }
bool zd_screen_send(uint8_t cmd, const uint8_t *p, uint16_t n) {
    clocks += cmd == CMD_DATETIME;
    if (cmd == CMD_WEATHER && n == WEATHER_LEN) weathers++, memcpy(sent, p, n);
    return true;
}
static void run(uint32_t ms) {
    for (uint32_t i = 0; i < ms; i += 10) now_ms += 10, zd_keep_task();
}
static void restart(void) { // RAM is empty again, the EEPROM is not
    loaded = weather_ok = time_ok = time_stale = was_on = weather_dirty = false;
    memset(weather, 0, sizeof weather);
    last_host_ms = clocks = weathers = 0;
}

int main(void) {
    const uint8_t clock[] = {0xA5, 0x38, 0, 10, 0, 1, 2026 >> 8, 2026 & 255, 12, 25, 14, 5, 0, 5, 0};
    const uint8_t sunny[] = {0xA5, 0xFE, 0, 8, 0, 3, 0, 21, 0, 25, 0, 12, 0};
    zd_keep_note(clock, sizeof clock);
    run(600000);
    assert(clocks && !weathers);
    restart();
    run(20000);
    printf("only the clock was known: after a restart clock %d, weather %d\n", clocks, weathers);
    assert(clocks && !weathers);
    zd_keep_note(sunny, sizeof sunny);
    run(20000);
    restart();
    run(20000);
    assert(weathers && !memcmp(sent, sunny + 4, WEATHER_LEN));
    puts("keep: ok");
    return 0;
}
