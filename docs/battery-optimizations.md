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
| Sleep time | Space + Z / X while plugging in USB: 10 or 60 min | `zd_keys.c` | Built, not tested (and see the note in [keybindings.md](keybindings.md)) |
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
