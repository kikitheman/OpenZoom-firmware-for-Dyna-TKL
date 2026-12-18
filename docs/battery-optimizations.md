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
8000 mAh battery. Lights off after 1 min idle on battery (at full set brightness while on). Deep sleep after 15 min. The most
used mode is 2.4 GHz for gaming, so latency on 2.4 GHz comes before battery life: no change may add latency or link drops
there.

## What is implemented (all on battery only; on cable nothing changes)
| Stage | What happens | Where | Level |
|---|---|---|---|
| Idle yield | After 10 s without key or knob input the main loop sleeps 250 us (2.4 GHz) or 1 ms (other modes) per pass; the first key waits for the end of the current sleep. Never on cable | `ZD_IDLE_YIELD`, `ZD_IDLE_FAST_MS`, `ZD_IDLE_SLEEP_US`, `ZD_IDLE_SLEEP_24G_US` | Tested on hardware (first key after idle instant); saving not measured |
| Lights off | After 1 min the RGB supply is switched off; any key, the knob or the cable wakes it | `ZW_LIGHTS_MS` | Tested on hardware |
| Screen off | After 10 min (3 min on Bluetooth) the screen is switched off; a key brings it back | `ZW_SLEEP_MS`, `ZW_BT_SCREEN_MS` | Tested on hardware (1-minute timers) |
| Deep sleep | After 15 min (10 min until 2026-12-18) the radio disconnects and deep-sleeps, then the processor; wake by key, knob or USB power. Until then the radio stays connected | `ZW_DEEP_MS`, `ZD_MCU_SLEEP`, `zd_sleep.c` | Tested on hardware with 1-minute timers; the 10-minute release timers were not re-run |
| Sleep now | Fn+Caps: lights and screen off at once, radio and processor after the deep sleep time | `ZD_SLEEP` | Tested before a later fix; the fix is built |
| Key-wake wait (2026-12-18) | Whenever no key is down and the radio has nothing to send, the processor sleeps (WFE) up to 1 ms per pass, also between key strokes while typing. All columns are low meanwhile, so a key, the knob, USB power or a byte from the radio or screen ends it at once; before, the processor ran at full speed for the first 10 s (3 s on Bluetooth) and a key then waited for the end of a timed sleep. Uses the pin events of the deep sleep. While a key is held the loop runs as before | `ZD_KEY_WAKE_US`, `zd_key_wait()` | Compiles; scan after the wait checked in the electrical model (`tests/scan`). **Not tested on hardware** |
| LED data timer off (2026-12-18) | TMR10 and the DMA loop it paces stop while the LED supply is off. The supply is now also cut on battery when the user has switched the lights off (before: LEDs black but powered until the 1 min timer) | `led_power_off()`, `sleep_task()` | Compiles. **Not tested on hardware** |
| USB off (2026-12-18) | 2 s after the cable left, the USB driver stops and the high-speed transceiver goes to low power (ChibiOS routine `at32_reduce_power_consumption`); it starts afresh when USB power is back, the path already used after a deep sleep | `ZD_USB_OFF_MS`, `usb_off_task()` | Compiles. **Not tested on hardware** |
| Bluetooth-only savings | Earlier idle yield (3 s), slower scan after 30 s, lights dim to 25 % after 20 s, screen off after 3 min | [bluetooth-battery.md](bluetooth-battery.md) | Built, not measured |

The module's own idle time is set to `AT+IDLETIMES=600` and then to one minute more than the deep sleep time (if the module refuses that,
600 stays in force; the unit is taken to be seconds, not confirmed). Waking the radio from deep sleep took 3.1 s
to the link on 2.4 GHz (`wake_link_ms`, two wakes, 2026-12-18). The quick start made since (`quick_script`, `wireless_radio.c`) drops our fixed
waits: it starts at the module's boot line, skips the queries, and takes the connect event at once. Against a simulated module
(`pc-app/tests/test_radio_wake.py`) 1865 ms became 364 ms; **not measured on hardware**. Earlier versions of this page said the radio stayed connected in deep sleep;
the firmware did disconnect it.

## Not done
- Charging status indicator, low-battery warning, 80 % charge limit (no control path found).
- Clock scaling on battery: longer passes at full leakage, and it would change the UART and LED timing.
- LDO extra low power in deep sleep (`VREXLPEN`; datasheet 0.46 instead of 0.90 mA): a failed wake would need a reset on a
  keyboard whose battery cannot be unplugged. To be tried alone, after the changes of 2026-12-18 are proven.
- Radio TX power or connection interval: no known command; not probed. Screen brightness: see [screen-brightness.md](screen-brightness.md) (built, not tested; its effect on battery life is not measured).

## Measurement plan (all open)
1. A meter at the battery lead needs the case open. Without opening: battery percent over time from `winhid.py trace`.
2. Phase table on battery, 10 min each: lights and screen on idle; lights off only; screen off only; both off; deep sleep. The
   differences give the LED, screen and MCU shares. Repeat with idle yield on and off.
3. Overnight test (8 to 10 h) fully charged: compare the percent drop between builds, one change at a time.
4. Counters after each test (`winhid.py trace`): `mcu_sleeps` / `mcu_wakes`, `boots` and `reset_flags` (any unexpected reset must
   stay 0), `dropped_keys`, `wake_link_ms`, `late_wakes`. A rise after a change means the change is rejected.
5. After each change: type fast on Bluetooth and 2.4 GHz for 5 min (no missed or stuck keys), turn the knob both ways, test the
   first key after 1, 3 and 10 min idle.

## Hardware test for the changes of 2026-12-18
1. Cable: type, knob, lights, PC app. Nothing should differ.
2. Unplug, wait 5 s, type fast on 2.4 GHz and on Bluetooth for a few minutes, single taps and rolls; turn the knob slowly and fast
   both ways. No missed, double or stuck keys.
3. Plug the cable back in: the PC sees the keyboard within about a second. Repeat after 1 minute and after a deep sleep.
4. On battery: lights off and on with the key, Fn+Insert with the lights off, then 1 minute idle and a key: colours right, no
   flash of wrong colours.
5. `winhid.py trace`: `boots` unchanged, `dropped_keys` 0. `loops_per_s` on battery is now about 1000 or less at rest: intended.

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

### Update 2026-12-13: clock still stood still after a deep sleep (owner report) - built, not hardware-tested

Report: after a deep sleep the screen showed the time at which the keyboard went to sleep and counted on from there.

What the code shows (V = verified in our code or the ChibiOS source, A = assumption):
- V: the clock is software only. `zd_screen_keep.c` keeps the last host time plus `timer_read32()`; it re-sends that to the
  screen module 0.8 s and 4.8 s after the screen comes back, then every minute, so whatever the keyboard believes overwrites
  the module's own clock. Only the ERTC path (`zd_keep_slept`) adds the sleep time.
- V: every path where that path adds nothing gives exactly the reported symptom: ERTC not started (`ertc_state` b0 = 0), ERTC
  never seen counting, or the keyboard restarting instead of resuming. The old code did not tell these apart and sent the
  frozen time as if it were right.
- V: ChibiOS reset the whole battery powered domain at every start (`hal_lld_battery_powered_domain_init`, AT32F402_405
  `hal_lld.c`), because our LICK choice differed from the board's `AT32_ERTCSEL = NOCLOCK`. So any processor reset during
  or after a sleep threw the ERTC count away, and the clock restarted from the flash copy saved up to 3 minutes before the
  sleep - the time "when it went to sleep".
- V: only the seconds of the day were read, so sleeps over 24 h lost whole days.
- A: which of these happened on the owner's keyboard is not known (no trace from that sleep). The ERTC counting in deep
  sleep is still an assumption from the usual ERTC model, not measured on this board.

Changes:
- `mcuconf.h`: `AT32_ERTCSEL = LICK`, `AT32_LICK_ENABLED = TRUE` (HAL_USE_RTC stays off). ChibiOS now keeps the battery
  powered domain over a reset (checked in the disassembly of `hal_lld_init`: the compare is against 0x200, LICK).
- `zd_sleep.c`: the ERTC is started at 2000-01-01 and read as days plus seconds (multi-year range). An anchor (wall time,
  ERTC count, calibration, check word) is written to ERTC data registers BPR1..BPR5 when the host sets the time, at every
  deep-sleep entry and every 10 minutes awake. At start-up an intact ERTC with a valid anchor is kept, not re-initialised.
- `zd_screen_keep.c`: after a reset without power loss the time is rebuilt from the anchor (`keep_load` b4) before the flash
  copy is considered. A deep sleep that cannot be measured marks the time stale (`ertc_state` b4): it is not sent to the screen
  or saved to flash until the host sends the time again. The time is now kept as seconds since 2000 (`zd_clock_core.h`, unit
  test `tests/clock`), which also removes the 49-day wrap of `timer_read32()`.
- Not changed: the screen module only gets the time from us when the USB host or the keyboard sends it; a Bluetooth sync by
  the PC app goes to the module directly and the keyboard does not see it.

Owner test for this update (battery, deep sleep set to 1 minute in the PC app):
1. Flash, plug the cable, let the PC app sync the time, unplug. Keep typing now and then for 2 minutes (calibration).
2. Leave it alone until the screen goes dark, wait 10 minutes by a watch, press a key. Within about 5 s of the screen coming
   back the clock should show the real time (within a few seconds per 10 minutes). Note what it shows before step 3: the
   PC app syncs the time as soon as the cable is in.
3. Plug the cable and run `winhid.py trace`: `sleep_clock` should show `last_slept_ms` near 600000, `ertc_state` with b0, b1
   and b2 set (7) and b4 clear, `time_fixes` 1 or more. Look at the `run` lines: a new run started at the wake means the
   keyboard reset; then `ertc_state` b3 and `saved_clock` load b4 should be set and the time still right.
4. If the time is still the old one: report the whole trace output. `ertc_state` b4 set means the sleep could not be measured
   (ERTC not running); `ertc_state` 0 means the ERTC did not start at all. `ertc_state` 3 or 7 with `last_slept_ms` near 0
   after a 10-minute sleep would mean the ERTC counts while awake but stops in deep sleep on this chip: that case cannot be
   told apart from a very short sleep in the firmware, so it is only visible here.
5. Repeat once with a sleep across midnight or longer than an hour if possible.
