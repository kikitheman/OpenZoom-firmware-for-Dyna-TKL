# Battery and power management

Status 2026-12-07. The stages below are implemented and tested on hardware (basic use, mostly with 1-minute test timers).
**Battery life has not been measured** and no current figure exists for this keyboard. Tags: **DS** = AT32F405 datasheet
(V2.02, tables 21 to 26), **FW** = our source, **GUESS** = estimate that needs a measurement.

## Hardware facts
- Battery: two Li-ion pouch cells, label 3.7 V / 4000 mAh each (photo). 8000 mAh total if wired in parallel (not confirmed).
  Charger IC unknown ([hardware.md](hardware.md), [investigation-charge-limit.md](investigation-charge-limit.md)).
- The MCU runs at 216 MHz (12 MHz crystal x 72 / 4) [FW]. Datasheet figures (3.3 V, 25 C, typical) [DS]:

| Mode | 216 MHz | 72 MHz | 48 MHz |
|---|---|---|---|
| Run, all peripherals off / on | 30.6 / 57.0 mA | 9.9 / 18.5 mA | 7.3 / 13.1 mA |
| Sleep (WFI), all peripherals off / on | 8.6 / 42.9 mA | 4.0 / 14.6 mA | 3.4 / 10.5 mA |

  Deep sleep 0.90 mA (LDO normal) or 0.46 mA (extra low power LDO, not used). Standby 3.7 uA loses RAM and cannot wake from the
  key matrix, so it is not used. OTGHS should be put in low-power mode before deep sleep (datasheet footnote).
- The radio module, the screen module and the LEDs are on top of the MCU; their currents are unknown. 100 WS2812-type LEDs may
  draw a quiescent current while supplied (GUESS); `led_power_off()` switches the supply (PA1) off.
- The radio module reports the battery level itself (`+BATSTATE`); the MCU does not measure the battery.

## Owner priorities
8000 mAh battery. Lights off after 1 min idle on battery (at full set brightness while on). Deep sleep after 10 min. The most
used mode is 2.4 GHz for gaming, so latency on 2.4 GHz comes before battery life: no change may add latency or link drops
there.

## What is implemented (all on battery only; on cable nothing changes)
| Stage | What happens | Where | Level |
|---|---|---|---|
| Idle yield | After 10 s without key or knob input the main loop sleeps 250 us (2.4 GHz) or 1 ms (other modes) per pass; the first key waits for the end of the current sleep. Never on cable | `ZD_IDLE_YIELD`, `ZD_IDLE_FAST_MS`, `ZD_IDLE_SLEEP_US`, `ZD_IDLE_SLEEP_24G_US` | Tested on hardware (first key after idle instant); saving not measured |
| Lights off | After 1 min the RGB supply is switched off; any key, the knob or the cable wakes it | `ZW_LIGHTS_MS` | Tested on hardware |
| Screen off | After 10 min (3 min on Bluetooth) the screen is switched off; a key brings it back | `ZW_SLEEP_MS`, `ZW_BT_SCREEN_MS` | Tested on hardware (1-minute timers) |
| Deep sleep | After 10 min the processor deep-sleeps; wake by key, knob or USB power. The radio stays connected and idles itself | `ZW_DEEP_MS`, `ZD_MCU_SLEEP`, `zd_sleep.c` | Tested on hardware with 1-minute timers; the 10-minute release timers were not re-run |
| Sleep now | Fn+Caps | `ZD_SLEEP` | Tested before a later fix; the fix is built |
| Bluetooth-only savings | Earlier idle yield (3 s), slower scan after 30 s, lights dim to 25 % after 20 s, screen off after 3 min | [bluetooth-battery.md](bluetooth-battery.md) | Built, not measured |

Radio idle time `AT+IDLETIMES=600` is kept; the module wakes instantly. Radio deep sleep on idle (`ZW_RADIO_DEEPSLEEP 1`) costs
about 1.3 s on the first key and is off.

## Not done
- Charging status indicator, low-battery warning, 80 % charge limit (no control path found).
- Clock scaling on battery, gating the USB clock, LDO extra low power: higher risk for wake and timing, no measurement to
  justify them.
- Screen brightness and radio TX power or connection interval: no known command; not probed.

## Measurement plan (all open)
1. A meter at the battery lead needs the case open. Without opening: battery percent over time from `winhid.py trace`.
2. Phase table on battery, 10 min each: lights and screen on idle; lights off only; screen off only; both off; deep sleep. The
   differences give the LED, screen and MCU shares. Repeat with idle yield on and off.
3. Overnight test (8 to 10 h) fully charged: compare the percent drop between builds, one change at a time.
4. Counters after each test (`winhid.py trace`): `mcu_sleeps` / `mcu_wakes`, `boots` and `reset_flags` (any unexpected reset must
   stay 0), `dropped_keys`, `wake_link_ms`, `late_wakes`. A rise after a change means the change is rejected.
5. After each change: type fast on Bluetooth and 2.4 GHz for 5 min (no missed or stuck keys), turn the knob both ways, test the
   first key after 1, 3 and 10 min idle.

## Screen clock across processor deep sleep (2026-12-08) - tested on hardware (owner 2026-12-08, basic: the time was right after a sleep; accuracy over long sleeps not measured)

Problem: `timer_read32()` stops in processor deep sleep, so the date/time kept by `zd_screen_keep.c` was late by the sleep time.

Design (`ZD_SLEEP_TIME_FIX`, default 1; `zd_sleep.c`, `zd_screen_keep.c`):
- At start-up the ERTC is started from LICK (internal, nominal 40 kHz; a 32.768 kHz crystal is not confirmed on the board). Divider 128 x 312 gives about one tick per second (nominal 998.4 ms). Only the seconds-of-day of the TIME register is read (direct read, DREN), and unwrapped in software, so a sleep is counted correctly up to 24 h. Longer sleeps lose whole days (time of day stays right apart from drift).
- While awake, every 10 s the ERTC tick count is compared with `timer_read32()` and both deltas are accumulated (awake stretches only; halved after 10 min of data). With 60 s or more of data the conversion ratio is used. Before that the nominal 998.4 ms per tick is used.
- Deep-sleep entry and wake each read the ERTC. The slept ticks are converted to ms and `zd_keep_slept()` moves the stored date/time forward. The corrected time reaches the screen when the screen turns on (about 3 s after it starts, existing behaviour).
- Expected accuracy (GUESS): calibrated, a few percent of the sleep time (LICK drift with temperature/voltage, one-tick rounding per sleep); uncalibrated, tens of percent (LICK is not accurate). Any frame from the PC app sets the exact time again.
- Assumptions that need the test below: the ERTC keeps counting in deep sleep; the TIME register direct read works after wake; DIV and DREN behave as in the usual ERTC model (taken from the header names, not tested). If the ERTC does not start, `ertc_state` bit0 stays 0 and the clock behaves as before.
- Trace (`tools/winhid.py trace`, line `sleep_clock`): `last_slept_ms`, `last_slept_ticks`, `ms_per_tick` (calibration, nominal 998.4), `ertc_state` (b0 started, b1 counter advancing, b2 calibrated), `time_fixes`. Cleared at each start.

Owner test (needs the build flashed; battery mode, deep sleep on, short idle time set in the tune page):
1. Let the PC app set the time, keep the keyboard on battery and awake for 2 minutes (calibration), then run `winhid.py trace`: `ertc_state` should be 3 and `ms_per_tick` near 1000 (it may be far off, that is LICK).
2. Leave it idle until it deep-sleeps (screen dark, no PC app connected). Wait a known time, for example 10 minutes (use a watch).
3. Press a key. After the screen comes back, the clock should be about 10 minutes later than before, not the old time. Run `trace`: `last_slept_ms` about 600000, `time_fixes` 1, `ertc_state` 7.
4. Report `last_slept_ms` against the real time, and whether the keyboard woke as fast as before.
