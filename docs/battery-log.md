# Battery log

The keyboard writes down its battery level, and the app's page **Battery** shows it. Status: tested on hardware (2026-12-25).

- **Graph:** the level over 7 to 90 days, with the times on the cable shaded.
- **Time left:** the present level divided by your average use on battery in the last 14 days. It needs at least 3 % and 3 hours of use on battery before it says anything.
- **Last times on battery:** use per day for each one. Change a setting, use the keyboard for some days, and compare.

The app takes over new records when it connects and every 10 minutes, and keeps them in `battery-log.json` next to its settings. The keyboard holds at least 765 records by itself, so the app does not have to run all the time.

Good to know:
- The level is worked out from the battery's voltage. It is not exact. See "The level meter" below.
- Nothing is recorded until the clock is set. The app does that when it connects.

## The level meter

The radio module reports a percentage and the voltage (`zd_batcal_core.h`).

- **Steady:** on battery the level shown never rises, on the cable it never falls, and it moves 1 % at a time (one reading a minute). It is taken as read when the keyboard starts, when the cable comes out, and on battery when it is 15 % or more above what is shown.
- **The starting curve:** on battery the percentage comes from the voltage and a published curve of a usual Li-ion cell ([circuits-diy.com](https://www.circuits-diy.com/tools/lipo-voltage-to-charge-percentage-estimator)): 3.27 V = 0 %, 3.69 = 10, 3.73 = 20, 3.77 = 30, 3.80 = 40, 3.84 = 50, 3.87 = 60, 3.95 = 70, 4.02 = 80, 4.11 = 90, 4.20 = 100. It is an estimate for a cell at rest; yours may differ.
- **It adjusts as you use it:** after each time without the cable, the keyboard moves the curve toward what your battery did. That needs at least 3 hours awake and 20 % of the battery used; the more it covered, the more the curve moves, at most half the way. Such a part discharge never takes a point more than 0.2 V from the usual curve. The app's Battery page says *Adjusting*.
- **A full discharge** replaces the curve with your battery's own, and the page says *Calibrated*. To do one: charge until full, unplug, and use the keyboard the same way throughout (same lights, same connection) until it is empty. Do not plug the cable in on the way.
- **Limits:** the charge used is measured as time awake, so uneven use makes the curve less exact. A part discharge places its own ends with the curve as it is (a start at full is known), so it corrects the shape between them more than the ends. "Empty" means the module's own figure read 5 % or less, or the voltage 3.45 V or less.
- The app must have set the clock once, or nothing is recorded. A factory reset forgets the curve; it is then worked out again from what the log still holds.
- On the cable the module's own figure is shown.
- **On the computer:** the app's Battery page and its tray icon (rest the pointer on it) show the keyboard's level, read every 10 minutes. The figure in the system's Bluetooth settings comes from the radio module's own battery service; no command is known to set it.

## For developers

`zd_batlog.c`, storage in `zd_batlog_core.h`: 8 KB of flash (0x08039000 to 0x0803AFFF), 8 bytes per record. A record is written when the cable, charging or link changes, when the level changed by 1 % (at most every 5 minutes), and otherwise every hour; never within 400 ms of a key press. Settings report id 12, read only. PC test: `tests/batlog`.
