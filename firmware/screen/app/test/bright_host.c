// SPDX-License-Identifier: GPL-3.0-or-later
// PC test for the screen firmware's backlight brightness (bright.h, the same code the firmware runs) against a fake
// register file. It checks the register values the code writes for the PWM block and pin function (which are taken from the
// FR8000 SDK's driver, so this proves the logic, not that the hardware reacts), the command handling, the clamp, and that
// the PWM block is never touched before its clock was enabled. Exit code 0 = all checks passed.
#include <stdint.h>
#include <stdio.h>

static uint32_t reg_addr[64], reg_val[64];
static int      reg_n, pwm_before_clock, pa4_level = -1;
static uint32_t *fake_reg(uint32_t a);
static int clock_on(void) { return (*fake_reg(0x50000010u) & 0x08000000u) != 0; } // the PWM bus clock bit
static uint32_t *fake_reg(uint32_t a) {
    if (a >= 0x50080000u && a < 0x50081000u && !clock_on()) {
        pwm_before_clock++;
    }
    for (int i = 0; i < reg_n; i++) {
        if (reg_addr[i] == a) {
            return &reg_val[i];
        }
    }
    reg_addr[reg_n] = a;
    return &reg_val[reg_n++];
}
#define REG(a) (*fake_reg((uint32_t)(a)))
#define SYS_BASE 0x50000000u
#define GPIO_BASE 0x50060000u
#define PA4 (1u << 4)
static void pa_write(uint32_t mask, int high) {
    (void)mask;
    pa4_level = high;
}
#include "../bright.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL line %d: %s\n", __LINE__, #c); fails++; } } while (0)

static uint32_t mux_pa4(void) { return (REG(SYS_BASE + 0x20) >> 16) & 0xF; }

int main(void) {
    CHECK(bl_level == 100);
    // Before the display is on nothing may touch the PWM block (its clock is off: a bus fault on the real chip).
    bl_off();
    CHECK(pwm_before_clock == 0 && pa4_level == 0 && mux_pa4() == 0);
    bl_on();
    CHECK(pwm_before_clock == 0 && pa4_level == 1 && mux_pa4() == 0); // default 100 %: plain GPIO high as before
    bl_off();
    CHECK(pa4_level == 0);

    const uint8_t q[2] = {0x00, 0xFF};
    CHECK(bl_command(q, 2) == 1 && bl_level == 100); // query: answer, no change

    const uint8_t s50[2] = {0x00, 50};
    bl_on();
    CHECK(bl_command(s50, 2) == 0 && bl_level == 50);
    CHECK(REG(SYS_BASE + 0x10) & 0x08000000u);
    CHECK(pwm_before_clock == 0);
    CHECK(mux_pa4() == 6);
    CHECK(REG(0x50080000u + 0x104 + 8 * 4) == 99);
    CHECK(REG(0x50080000u + 0x10 + 8 * 4) == 0 && REG(0x50080000u + 0x14 + 8 * 4) == 50);
    CHECK((REG(0x50080000u + 0x08) & 0x10) && (REG(0x50080000u + 0xFC) & 0x10) && !(REG(0x50080000u + 0x04) & 0x10));
    CHECK(bl_command(q, 2) == 1 && bl_level == 50);

    // Clamp: 0 and 3 become the minimum, never black.
    const uint8_t s0[2] = {0x00, 0}, s3[2] = {0x00, 3};
    bl_command(s0, 2);
    CHECK(bl_level == BL_MIN && REG(0x50080000u + 0x14 + 8 * 4) == BL_MIN);
    bl_command(s3, 2);
    CHECK(bl_level == BL_MIN);
    // Invalid values and short or wrong frames are ignored.
    const uint8_t s150[2] = {0x00, 150}, sbad[2] = {0x01, 20};
    bl_command(s150, 2);
    bl_command(sbad, 2);
    bl_command(s50, 1);
    CHECK(bl_level == BL_MIN);

    // Power off, then on again (a screen power-on): the level is re-applied, the pin back on PWM.
    bl_command(s50, 2);
    bl_off();
    CHECK(mux_pa4() == 0 && pa4_level == 0 && !(REG(0x50080000u + 0x08) & 0x10));
    bl_command((const uint8_t[]){0x00, 30}, 2); // set while off: remembered, pin stays low
    CHECK(pa4_level == 0 && mux_pa4() == 0 && bl_level == 30);
    bl_on();
    CHECK(mux_pa4() == 6 && REG(0x50080000u + 0x14 + 8 * 4) == 30 && (REG(0x50080000u + 0x08) & 0x10));

    // Back to 100 %: PWM stopped, pin GPIO high.
    bl_command((const uint8_t[]){0x00, 100}, 2);
    CHECK(mux_pa4() == 0 && pa4_level == 1 && !(REG(0x50080000u + 0x08) & 0x10));
    // Every level 5..100 gives a duty equal to the level.
    for (int l = 5; l < 100; l++) {
        bl_command((const uint8_t[]){0x00, (uint8_t)l}, 2);
        CHECK(REG(0x50080000u + 0x14 + 8 * 4) == (uint32_t)l);
    }
    puts(fails ? "bright_host: FAILED" : "bright_host: ok");
    return fails ? 1 : 0;
}
