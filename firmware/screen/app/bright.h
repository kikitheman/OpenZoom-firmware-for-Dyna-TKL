// SPDX-License-Identifier: GPL-3.0-or-later
// Backlight brightness for the screen firmware (command 0x77), shared by screen.c and the PC test (test/bright_host.c).
//
// How: the backlight enable pin PA4 can be switched to the FR8000 PWM block (channel 4, pin function 6 in the FR8000 SDK's
// pin table). Duty cycle = brightness. At 100 % the pin goes back to plain GPIO high, exactly what the firmware always did,
// so the verified behaviour is unchanged unless the user asks for less. NOT verified on the module: whether PWM on PA4
// reaches the backlight, and whether the backlight driver (a "34K" SOT-23 part is next to the flex) follows a PWM signal.
// See docs/screen-brightness.md.
//
// Before including, define: REG(a), SYS_BASE, GPIO_BASE, PA4, and a function pa_write(mask, high).
// Provided here: bl_level (percent, 100 default), bl_set(level), bl_on(), bl_off(), bl_clamp(level).
#include <stdint.h>

// RAM is nearly full, so this code runs in place from flash like the theme code (not time critical).
#ifdef __arm__
#define BL_CODE __attribute__((section(".xip.text")))
#else
#define BL_CODE
#endif

#define PWM_BASE 0x50080000UL
#define PWM_CH 4                      // PA4 function 6 = PWM4
#define PWM_BIT (1u << PWM_CH)
#define BL_MIN 5                      // percent: the screen never goes fully black through this command
#ifndef BL_PRESCALE
#define BL_PRESCALE 15                // PWM clock = system clock / (BL_PRESCALE + 1) as the SDK's pwm_init uses it (assumption)
#endif
#define BL_PERIOD 99                  // 100 steps, 1 % each
#define PA4_MUX_SHIFT 16              // port A mux register at SYS_BASE + 0x20, 4 bits per pin
#define PA4_FUNC_PWM 6u

static uint8_t bl_level = 100;        // percent, BL_MIN..100
static uint8_t bl_lit;                // the backlight is on (the display is powered)

BL_CODE static uint8_t bl_clamp(uint32_t level) {
    return (uint8_t)(level < BL_MIN ? BL_MIN : level > 100 ? 100 : level);
}

BL_CODE static void bl_pin(uint32_t func) {   // pin function of PA4: 0 = GPIO, 6 = PWM4
    REG(SYS_BASE + 0x20) = (REG(SYS_BASE + 0x20) & ~(0xFu << PA4_MUX_SHIFT)) | (func << PA4_MUX_SHIFT);
}

static uint8_t bl_pwm_up;             // the PWM block has been clocked and used: only then are its registers touched

BL_CODE static void bl_pwm_stop(void) {
    if (!bl_pwm_up) {
        return; // never touch the block before its clock was enabled (a bus fault on the Cortex-M3)
    }
    REG(PWM_BASE + 0x08) &= ~PWM_BIT;  // channel enable off
    REG(PWM_BASE + 0xFC) &= ~PWM_BIT;  // counter off
}

// Applies bl_level to the pin. Call after any change and after the display was switched on.
BL_CODE static void bl_apply(void) {
    if (!bl_lit) {
        bl_pwm_stop();
        bl_pin(0);
        pa_write(PA4, 0);
    } else if (bl_level >= 100) {
        bl_pwm_stop();
        bl_pin(0);
        pa_write(PA4, 1);
    } else {
        REG(SYS_BASE + 0x10) |= 0x08000000u; // PWM block bus clock (bit 27, next to the GPIO clock bit 26)
        bl_pwm_up = 1;
        REG(PWM_BASE + 0x04) &= ~PWM_BIT;    // output pad enabled (0 = enabled, as the SDK's pwm_init)
        REG(PWM_BASE + 0xE8) &= ~PWM_BIT;    // normal (not DAC) mode
        REG(PWM_BASE + 0xE4) &= ~PWM_BIT;    // as the SDK's pwm_update: sync off, write, sync on
        REG(PWM_BASE + 0x100 + 8 * PWM_CH) = BL_PRESCALE;
        REG(PWM_BASE + 0x104 + 8 * PWM_CH) = BL_PERIOD;
        REG(PWM_BASE + 0x10 + 8 * PWM_CH) = 0;                          // high from count 0
        REG(PWM_BASE + 0x14 + 8 * PWM_CH) = bl_level % (BL_PERIOD + 1); // to count bl_level
        REG(PWM_BASE + 0xE4) |= PWM_BIT;
        REG(PWM_BASE + 0xFC) |= PWM_BIT;
        REG(PWM_BASE + 0x08) |= PWM_BIT;
        bl_pin(PA4_FUNC_PWM);
    }
}

BL_CODE static void bl_on(void) { bl_lit = 1; bl_apply(); }
BL_CODE static void bl_off(void) { bl_lit = 0; bl_apply(); }
BL_CODE static void bl_set(uint32_t level) { bl_level = bl_clamp(level); bl_apply(); }

// Command 0x77, payload `00 level` (n bytes in p): level 0..100 sets the brightness (below BL_MIN is raised to BL_MIN);
// 0xFF only asks. Returns 1 if the caller must answer with the current level (a query), else 0 (set: no answer).
BL_CODE static int bl_command(const uint8_t *p, uint16_t n) {
    if (n < 2 || p[0] != 0x00) {
        return 0;
    }
    if (p[1] == 0xFF) {
        return 1;
    }
    if (p[1] <= 100) {
        bl_set(p[1]);
    }
    return 0; // values 101..254 are ignored
}
