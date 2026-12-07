# Bluetooth-only battery savings

Status: **built; not measured, not tested on hardware as a set.** No current or battery-life figure exists for these changes. The
expected effects are reasoning from datasheet figures ([battery-optimizations.md](battery-optimizations.md)).

## Scope guard
Every change is behind `zw_bt_on_battery()` (`wireless.c`): no USB power, not charging, USB not active, and a Bluetooth channel
(1 to 3) selected. Wired USB and 2.4 GHz take the same code paths as before. Each stage can be switched off at build time with
`-D<name>=0`; defaults are in `config.h`. Owner limits kept: lights off after 1 min, radio and processor deep sleep after 10 min,
wake behaviour unchanged (any key restores everything; no new sleep state or wake source).

## Changes
| # | Change | Define (default) | Expected effect | Risk to typing feel |
|---|---|---|---|---|
| 1 | Idle yield starts after 3 s of no input instead of 10 s (processor in WFI 1 ms per scan pass) | `ZD_BT_IDLE_FAST_MS` (3000) | CPU awake share drops sooner | First key after 3 s idle waits up to 1 ms (average 0.5 ms), hidden by the Bluetooth connection interval (7.5 ms and up). Continuous typing keeps the full scan rate |
| 2 | After 30 s idle the sleep per pass grows to 3 ms | `ZD_BT_IDLE_SLOW_MS` (30000), `ZD_BT_IDLE_SLOW_US` (3000) | Lower CPU duty during long idle | First key after 30 s idle detected up to 3 ms late (average 1.5 ms), still inside one connection interval. A very fast first knob notch could be sampled coarsely: to check |
| 3 | LEDs (keys and underglow) dim to 25 % after 20 s idle, before the 1 min off | `ZD_BT_DIM_MS` (20000), `ZD_BT_DIM_PERCENT` (25) | Less LED current in the 20 to 60 s window | None for input. Full brightness returns on the next RGB frame (about 16 ms). Battery, Caps Lock and link lights stay at full brightness |
| 4 | Screen blanks after 3 min idle instead of 10 min; processor and radio deep sleep still at 10 min | `ZW_BT_SCREEN_MS` (180000, 0 = 10 min) | Screen module stops drawing for minutes 3 to 10 | None for typing. Uses the same blank and wake path as the 10 min blank (the one with the earlier reset history, solved): test it again at 3 min |

Not done: slowing the radio battery query (60 s) or the lock-LED query (small saving, risk of a stale value); scan below 3 ms,
clock scaling, USB clock gating (risk for typing and wake); Bluetooth connection interval and TX power (no known module command);
radio idle time, which is shared with 2.4 GHz and was left alone.

## Hardware test checklist (all open)
1. On battery with a Bluetooth host: type continuously for 2 min, then fast text. No missed or doubled keys.
2. Stop typing 5 s, press one key: it arrives at once. Repeat after 35 s idle, after 70 s (lights off), after 4 min (screen off).
3. At 25 s idle the lights are visibly dimmed; at 60 s off. The first key restores full brightness without flicker; the battery
   keys (Fn+Insert) and the Caps Lock indicator stay bright while dimmed.
4. At 3 min the screen blanks; a key brings it back within about 2 s with no keyboard reset (`winhid.py trace` boots unchanged).
5. At 10 min radio and processor deep sleep and wake work as before (B3 in [testing.md](testing.md)).
6. After 35 s idle turn the knob fast; count steps against a fresh turn.
7. On 2.4 GHz and cable: lights stay full until 1 min, no dimming, screen blank only at 10 min (unchanged).
8. Battery life: full charge, Bluetooth, typical use, this build against a build without these stages.
