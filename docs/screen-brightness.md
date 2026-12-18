# Screen brightness

Status: **works on hardware (owner report, 2026-12-18, one module).** The owner reports that brightness works, also with the keyboard in wireless mode; the individual checks listed below were not reported one by one.
Written 2026-12-15 (owner request: brightness is mandatory for the final release).

## Question

Can the keyboard screen's backlight be made dimmer, and how?

## Verified

| Fact | How it was verified |
|---|---|
| The stock firmware drives the backlight pin PA4 as plain GPIO: high = on, low = off, "no PWM". It never touches the PWM block. | Our private decompile of the 16 MB backup (`screen-analysis-16m/FINDINGS16.md` pin table, tagged VERIFIED; a search of the decompile and the constants list for the PWM block base 0x50080000 found nothing) |
| The register earlier taken for "brightness" in the stock firmware is the radio's transmit power (function renamed `rf_tx_power_set`, SDK library match), which is why it never dimmed the screen | Same analysis (a guess for the name, strong; the missing dimming is what the owner saw) |
| Our own screen firmware turns the backlight on with `PA4` high and the owner sees the picture | docs/investigation-screen-firmware.md (v1 and later, tested on the owner's keyboard) |
| PA4 and PA11/PC15 pulled low for 200 ms to 2 s (keyboard side) showed no visible change | docs/investigation-screen-firmware.md (those are the keyboard's pins to the module, not PA4 of the module's own chip; the keyboard cannot dim the screen) |
| No dimming command exists in the keyboard-to-screen command set we know (0x31, 0x32, 0x35, 0x38, 0x39, the OpenZoom 0x60 to 0x64, 0x70, 0x71) | docs/protocol-specs.md, private command list |
| The FR8000 SDK's pin table lists PWM4 as function 6 of PA4, and the SDK has a PWM block (base 0x50080000, 12 channels, per-channel prescale, period, rising and falling edge) with its bus clock bit in the system register at +0x10 (bit 27, right after the GPIO bit 26 that our firmware already sets) | Read from the SDK's `driver_system.h`, `driver_pwm.h`, `driver_pwm.c` (no licence: facts only, no code copied). The register layout is consistent with what our firmware already uses (pin mux nibbles at +0x20, clock bits at +0x04 and +0x10) |

## Inferred (not verified on this module)

- PA4 on the module's chip can output PWM4 when its pin function is set to 6. Basis: the SDK pin table; the chip is the FR8008HP of the same family. Nobody has set PA4 to function 6 on the module.
- The PWM clock is the system clock divided by (prescale + 1) and the period counts in those clocks (as the SDK's `pwm_init` programs it). The SDK source for the clock is not in the package (library only), so the real frequency is unknown. The code uses prescale 15 and period 99: at 48 MHz that is 30 kHz, at 8 MHz 5 kHz. Both are far above visible flicker.
- The backlight really follows the PA4 level quickly (an LED driver or a transistor: a SOT-23 part marked `34K` sits near the flex connector, role unknown). If it is a charge-pump LED driver with an enable pin, PWM on the enable pin normally dims it (many LED drivers specify exactly this); if its input has a slow filter or a soft start, the dimming may be weaker, or show a different curve than the percent value.
- The JD9853 may have its own brightness registers (0x51 write display brightness, 0x53 control, 0x55 CABC) as common display controllers do. Whether the module wires the backlight to the controller's LEDPWM output is not known; the stock firmware never writes them (the stock start-up table is the reference init, and the backlight is switched by PA4), so on this module they probably do nothing visible. Not used, and a CABC setting could alter picture colours, so it is left out on purpose.

## Unknown

- Whether PWM on PA4 dims the backlight on this module (needs the owner's eyes).
- The visible curve: the duty is linear in the percent, so 50 % may look brighter than half. A gamma curve can be added once the real response is seen.
- Whether very low duty (5 %) is flicker-free to a camera; to the eye it is not at 5 kHz or more.
- Whether PWM changes the module's power draw usefully.

## Options considered

| Option | Verdict |
|---|---|
| JD9853 DBV (0x51) | Not chosen: no evidence the backlight is wired to the controller; stock never uses it |
| Software PWM from a timer interrupt | Not chosen: the firmware polls the UART and draws with long loops and uses SysTick only as a polled 1 ms counter (`tick_poll` reads COUNTFLAG, no interrupt, no vector table work), so a software PWM would flicker during long draws or need new interrupt code that can disturb the keyboard link |
| **Hardware PWM, channel 4 on PA4** | **Chosen.** The block runs on its own, independent of the main loop; nothing to flicker during draws. At 100 % the pin is returned to plain GPIO high, exactly the behaviour verified so far, so a failure of PWM can only affect levels below 100 % |

## What was built

Screen firmware, `firmware/screen/app/bright.h` (shared by `screen.c` and the PC test `test/bright_host.c`):

- Command `0x77`, payload `00 level`. Level 5 to 100 percent; 0 to 4 are raised to 5 (never black; use the power command `0x32` for off). 101 to 254 are ignored. Default 100 at every start.
- `00 FF` is a query: the screen answers with the usual reply frame (`A5 77 00 06 FE status value(4) sum`), status 0, value = the percent. A set is fire and forget (no answer), like `0x70` and `0x71`. A screen without the command does not answer the query (the PC app reads that as "old firmware").
- Applied at once, and applied again whenever the display is switched on (`lcd_power`). While the display is off the pin is low and the level is only remembered.
- Level 100: PA4 is plain GPIO high. Below 100: PWM block clock on, channel 4 prescale 15, period 99, high from count 0 to count `level`, PA4 pin function 6. The PWM registers are never touched before the block's clock was enabled (a bus fault on the Cortex-M3).
- The code runs in place from flash (like the theme code) because the RAM is nearly full.

Keyboard (`zd_screen_keep.c`):

- Keys Fn+F3 (dimmer) and Fn+F4 (brighter), steps of 5 percent (100 to 5); held down they repeat after 0.35 s, every 80 ms. Dimming with steps of 10 worked on the owner's module (2026-12-15); the 5 percent steps were confirmed later the same day. On the first use after the screen came back the keyboard sends the info query `0xFB` and only sends `0x77` if the answer says `OZSCR`: the notes in docs/protocol-specs.md warn against sending unknown command bytes to the stock screen firmware, which this respects.
- The level is kept in RAM and sent again about 1 s after the screen comes back, and once more 4 s later (as for the clock). A level the PC app sent is remembered the same way. Nothing is sent until a level was chosen.

PC app: `oza.set_brightness` / `get_brightness`, setting `screen_brightness` (default 100), the "Screen brightness" card in the Theme tab (slider and 25/50/75/100 presets), sent when the app starts (retrying a few times while the keyboard is missing) and again after a failed live-feed send recovers. The keyboard's keys change the level behind the app's back: the slider shows what the app last set.

## Tests

- `firmware/screen/app/test/bright_host.c` (built and run by `pc-app/tests/test_screenbright.py`): the register writes of the real `bright.h` against a fake register file, clamp, query, ignore rules, on/off/re-apply, and the clock-before-register rule. This proves the logic, not the hardware.
- PC app tests with the existing USB/keyboard fake.
- The keyboard firmware builds with no new warnings. The key logic is not unit tested (it is tied to QMK).

## Checks for the owner (hardware)

1. Flash the new screen firmware, then in the Theme tab press 50 %: does the backlight dim? Then 25 %, 100 %. If nothing changes at all, PA4 PWM does not reach the backlight on this module.
2. Fn+F3 several times, then Fn+F4. Check the screen comes back at the same level after Fn+Del off/on and after unplugging and re-plugging the screen cable.
3. Look for flicker at 5 % with a phone camera.
4. If 100 % no longer lights the screen after being dimmed, report it: the pin is meant to return to plain GPIO there.
5. Report how the steps look (linear duty); the curve can be changed in `bl_apply`.
