# Battery optimisation options (wireless, on battery)

Research only (2026-12-07). Nothing built, flashed or measured. **No battery capacity or current is known for this keyboard**
(hardware.md: charger, capacity UNK; the label photo is still open). Tags: **DS** = AT32F405 datasheet V2.02 (Table 21-26),
**FW** = our source, **STOCK** = behaviour of the original firmware as observed, **GUESS** = my estimate, needs measurement.

## 1. What the facts say

- **The processor never sleeps while awake.** QMK's main loop spins; `CORTEX_ENABLE_WFI_IDLE` is on but the main thread never yields. [FW]
  SYSCLK = 12 MHz HEXT x 72 / 4 = **216 MHz** (board `mcuconf.h`). Matrix scan also busy-waits: `MATRIX_IO_DELAY` 30 us x 16 columns is
  about 0.5 ms per scan (GUESS from QMK's `matrix_common.c`).
- **Datasheet (3.3 V, 25 C, GPIO analog, typ):** [DS]

| Mode | 216 MHz | 72 MHz | 48 MHz |
|---|---|---|---|
| Run, all peripherals off / on | 30.6 / 57.0 mA | 9.9 / 18.5 mA | 7.3 / 13.1 mA |
| Sleep (WFI), all peripherals off / on | 8.6 / 42.9 mA | 4.0 / 14.6 mA | 3.4 / 10.5 mA |

  Deep sleep 0.90 mA (LDO normal) or **0.46 mA (LDO extra low power)**; Standby 3.7 uA (loses RAM, wake only by WKUP pin/ERTC/NRST, so not usable with key-matrix wake).
  Deep sleep wake under 1 ms. Footnote in the datasheet: **OTGHS must be put in low-power mode before entering Deepsleep** (errata).
  Peripheral costs scale with clock: OTGHS about 16.6 uA/MHz (3.6 mA at 216 MHz), DMA 3.8, USART 2.4, TMR10 about 2.3 each. [DS]
  Our MCU is therefore, awake on battery, roughly **30-45 mA continuously** (GUESS: run mode plus our peripherals). The radio module, screen
  module and LEDs come on top (all unknown, see section 4).
- Phases on battery today [FW]: 0-10 min lights, screen, radio on; 10-15 min lights and screen off (screen keep-alive pulse every 6 s, MCU still spinning);
  15 min+ radio deep sleep and MCU deep sleep (small).
- **Radio module:** the only known power-related AT commands are `AT+AUTOIDLE`, `AT+IDLETIMES`, `AT+DISCONN`, `AT+DEEPSLEEP`, `AT+RSSI?`. No TX power or
  connection-interval command is known (protocol-specs.md A.4; I found none in hardware.md either). Do not probe for others.
- **Screen module:** known commands only on/off/deep-off/status/nav. No brightness command known. Stock sends deep-off (`00 04`) instead of off when connection
  mode == 2 (STOCK, untested by us). [investigation-screen-off.md]
- **LEDs (GUESS, strongest unknown):** 100 WS2812-type LEDs, 20 mA per colour at full level (typical datasheet value for WS2812B-class parts), plus a quiescent
  current per LED (about 1 mA on classic WS2812B, GUESS) as long as PA1 supplies them. Default is `val 16`, `max_brightness 50`. Powered-but-dark LEDs could cost more than the MCU's idle current. `led_power_off()` already removes both.

## 2. Ranking (saving per risk and effort)

| # | Option | Expected saving | Latency / reliability risk | Effort | Needs HW measurement |
|---|---|---|---|---|---|
| 1 | **Idle yield: CPU sleeps between scans on battery** (new; covers your idea 3 and a form of 5) | MCU awake current from about 35 mA to about 10-15 mA (GUESS from DS sleep vs run, depends on scan duty). Applies 24 h in phases 0-15 min and during use. | Low: 1 ms scan while typing (same as USB 1 kHz), 3 ms after 3 s idle: adds under 3 ms to the first key; BT/2.4 G link interval is larger anyway. Check knob at 3 ms | Very small (patch 0001) | Yes, to confirm, plus knob and fast typing test |
| 2 | **Lights off sooner on battery + battery brightness cap** (your 1) | Potentially the largest: whole LED current (GUESS tens of mA, up to ~100+ mA if quiescent is 1 mA/LED) for the 1-10 min window. Brightness cap saves only the lit part | None for typing (lights return on key, as now). Cost: user sees dark keys after a short idle | Small | Yes (LED current is unknown) |
| 3 | **Radio idle time shorter** (`AT+IDLETIMES`, your 7) e.g. 600 -> 120 s | Unknown (what "idle" saves in the module is not known). Free if idle really lowers the module current | Low: 60 s was owner-tested, instant wake; stock handles `0x40/0x80` idle events with an `AT` before the next HID frame (wake under 100 ms). Untested with BT hosts that dislike long intervals | Very small (one define) | Yes |
| 4 | **Selectable idle profile** 10 min / 1 h as stock, plus earlier stage 2 (your 2) | Earlier deep sleep saves what the MCU and screen module draw in the awake phases. Longer profile costs more | First key after deep sleep lags about 1.3 s (radio reboot), tested | Small (Tool page / VIA value or key) | Via 1-3 |
| 5 | **Shorter 10 -> 15 min window / fewer keep-alive pulses** (your 4) | Small: pulses are brief. Real win is leaving the phase early | The screen flicker is the user-visible cost. Keep-alive removal is unsafe (resets) | Tiny to change gap; E3 timer test (9 s, 12 s) in investigation-screen-off.md | Only for E3 |
| 6 | **Deep sleep polish**: LDO extra low power (`PWC_CTRL_VRSEL`, bit semantics to be checked in the RM) and OTGHS low-power per errata | 0.9 -> 0.46 mA deep sleep (DS) plus avoiding a possible OTGHS leak. Only matters for multi-day idle | Wake source risk: this is the path that was hard to get working. Wake time similar | Small, but test all three wakes again | Yes (meter, nA range) |
| 7 | **Clock scaling on battery** (216 -> about 72 MHz) (your 5) | After option 1 only the awake fraction counts; DS saves 20-35 mA only while running | Medium-high: ChibiOS tick, USART baud (230400), WS2812 TMR10 timing and USB all derive from the clocks; needs re-init each switch | High | Yes |
| 8 | **Gate OTGHS clock on battery** (part of 5) | about 3.6 mA at 216 MHz (DS: 16.6 uA/MHz, GUESS it applies in sleep) | Medium: USB must restart on cable plug (`restart_usb_driver` exists for deep sleep) | Medium | Yes |
| 9 | **USB polling rate** (your 3) | None on battery: USB is not the output; the rate only applies on cable | None | - | No. Not worth doing |
| 10 | **Screen brightness** (your 6) | Unknown, possibly large (backlight) | - | Not possible: no known command. Do not probe | - |
| 11 | **Radio TX power / connection interval** (your 7) | Possibly meaningful for BLE | - | Not possible: no known command | - |
| 12 | **Screen off sooner than lights** | Possibly large if the backlight is the biggest load (GUESS) | Pulses flicker the dark screen every 6 s on battery | Small, but UX trade-off | Yes: A/B with Fn+Del |
| 13 | **Charge tricks** (your 8) | - | Nothing documented (charger IC UNK). Skip | - | - |

Ordering note: 2 may beat 1 in real life if the LED current is as large as guessed. The first measurement (section 5) decides it.

## 3. Designs for the top three

### 3.1 Idle yield (option 1) (implemented, `ZD_IDLE_YIELD` in `config.h`)
- `zoom_dyna.c`, end of `housekeeping_task_kb`: when `!zw_usb_power() && USB_DRIVER.state != USB_ACTIVE`, call `wait_ms(1)` (or `ZD_IDLE_SLOW_MS` = 3 after
  `ZD_IDLE_FAST_MS` = 3 s without input). QMK's `wait_ms` is `chThdSleepMilliseconds`, so the ChibiOS idle thread runs WFI.
- `config.h`: `ZD_IDLE_YIELD 1`, `ZD_IDLE_FAST_MS`, `ZD_IDLE_SLOW_MS`.
- Optional follow-up: `#define MATRIX_IO_DELAY 10` (about 0.5 ms -> 0.2 ms busy-wait per scan); only after ghosting test on cable and battery.
- Keep scan at 1 ms on 2.4 GHz while the user is typing (done: fast window). Open check: encoder reading at 3 ms (fast knob turns).
- Not applied on cable, so USB behaviour is unchanged. Rollback: `ZD_IDLE_YIELD 0`.

### 3.2 Lights off sooner on battery (option 2)
- `config.h`: new `ZW_LIGHTS_MS` (e.g. 2 min, 0 = same as `ZW_SLEEP_MS`) and `ZD_BATT_VAL_MAX` (e.g. 60 percent of the set value).
- `zoom_dyna.c` `sleep_task`: split `want`. Lights (`rgb_matrix_set_suspend_state`, `led_power_off`) follow `!vbus && last_input_activity_elapsed() > ZW_LIGHTS_MS` (same
  non-USB checks as `zw_battery_idle`); screen and radio stay on `ZW_SLEEP_MS`. Wake: the existing code path (`led_power_on` at once). Keep `screen_wake_at` logic for the screen only.
- Brightness cap: in `rgb_matrix_indicators_advanced_kb` (or the `hsv_to_rgb` override at the top of `zoom_dyna.c`, which already limits value), scale value by the cap when `!zw_usb_power()`.
  Battery indicator keys (Fn+Backspace) must stay visible, so exempt `batt_show`.
- Not written yet.

### 3.3 Shorter radio idle (option 3)
- `config.h`: `ZW_IDLE_TIMES "120"` (units seconds as in the stock setting x 60; "600" = 10 min is the stock default, "3600" the long profile). `wireless_radio.c` already sends `AT+IDLETIMES=` and `AT+AUTOIDLE=ENABLE` on battery.
- Test: leave connected 3 min, press key, check wake time and `zd_trace.wake_link_ms`. If hosts drop the link, go back to 600.
- Link to option 4: make the value a Tool-page setting (10 min / 1 h as stock) later.

## 4. Open unknowns that decide the ranking
- Current of each block: LEDs on/dark, screen module on/off, radio idle/deep sleep, keyboard total in each phase. Nothing is measured.
- Battery capacity (label photo). Charger IC.
- Whether the screen module's "off" turns its backlight off (assumed).
- Whether `AT+IDLETIMES` lowers the module's current at all.

## 5. Measurement plan
1. **USB power meter in series is not possible on battery.** Use one of: a USB meter on the charge input while the keyboard is powered by cable but with
   the radio in wireless mode (battery charging disturbs the reading); or a bench supply or ammeter at the battery lead (owner must open the case; not done before).
   Without opening: battery percent over time (below).
2. **Phase table** (each 10 min on battery, battery percent from the radio, read at start/end; single point resolution is coarse, so repeat overnight):
   a) lights on, screen on, idle; b) `led_power` off only (Fn lights off); c) screen off (Fn+Del) with pulses; d) both off; e) deep sleep.
   Differences give the LED, screen and MCU shares. Do it with and without `ZD_IDLE_YIELD`.
3. **Overnight test (8-10 h), fully charged:** idle on battery, compare percent drop: baseline build vs each option, one change at a time.
4. **Counters** (`zd_trace`, read after the test): `mcu_sleeps`/`mcu_wakes` (deep sleep reached and left), `scr_off`, `scr_keep` (pulse count),
   `boots` and `reset_flags` (any unexpected reset while idle: must stay 0), `dropped_keys`, `wake_link_ms` (wake lag after idle),
   `late_wakes`. Any rise in resets or `dropped_keys` after a change means the change is rejected.
5. **Typing check after each change:** type fast on BT and 2.4 G for 5 min, no missed or stuck keys; knob in both directions quickly; first key after 1, 3 and 10 min idle.

## 6. Questions for the owner
1. Battery label (voltage, mAh)? And do you accept opening the case for an in-line current measurement?
2. How long should lights stay on when idle on battery (suggest 1-2 min), and is dimmer lights on battery acceptable?
3. Is the 1.3 s first-key lag after deep sleep acceptable at an earlier stage 2 (e.g. 5 min instead of 15)?
4. May I plan one test of stock's deep-off (`00 04`) to see if it removes the need for keep-alive pulses (untested, small risk)?
5. Which wireless mode do you use most (BT or 2.4 G)? 2.4 G latency is more sensitive to scan rate.

Sources: AT32F405/402 datasheet V2.02 (Artery), tables 21-26, Table 34 wake times.

## Owner decisions (2026-12-06)
- Battery: 8000 mAh (two cells).
- Lights: off after 1 minute idle on battery; while on, full brightness as set (no battery cap).
- Deep sleep (radio + MCU): 10 minutes.
- Most used mode: 2.4 GHz, for gaming. Performance on 2.4 GHz comes before battery life: no change may add latency or link drops there. Radio idle time stays 600; idle yield only after a long quiet period (never while typing).

## Idle yield applied (2026-12-07)
Battery only, after 10 s without key/knob input the main loop sleeps 1 ms per pass (ZD_IDLE_YIELD, ZD_IDLE_FAST_MS 10000). Never on cable. Tested on hardware: first key press after idle is instant. Battery saving not yet measured.

## Battery label (owner photo, 2026-12-07)
Two identical Li-ion pouch cells with their own protection boards and 2-pin connectors. Label (read from the photo, upside down, partly hard to read): nominal 3.7 V, rated capacity 4000 mAh, rated energy 14.8 Wh, charge limit voltage 4.2 V, standard GB 31241-2022. Two cells = 8000 mAh / 29.6 Wh if wired in parallel (not visible in the photo; to confirm). A black daughter board with a flat flex cable sits between the cells (screen or USB side; not identified from the photo).
