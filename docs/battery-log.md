# Battery log

The keyboard writes down its battery level, and the app's page **Battery** shows it. Status: built, not tested on hardware.

- **Graph:** the level over 7 to 90 days, with the times on the cable shaded.
- **Time left:** the present level divided by your average use on battery in the last 14 days. It needs at least 3 % and 3 hours of use on battery before it says anything.
- **Last times on battery:** use per day for each one. Change a setting, use the keyboard for some days, and compare.

The app takes over new records when it connects and every 10 minutes, and keeps them in `battery-log.json` next to its settings. The keyboard holds at least 765 records by itself, so the app does not have to run all the time.

Good to know:
- The level is worked out from the battery's voltage. It is not exact, and it can jump a little after charging.
- Nothing is recorded until the clock is set. The app does that when it connects.

## For developers

`zd_batlog.c`, storage in `zd_batlog_core.h`: 8 KB of flash (0x08039000 to 0x0803AFFF), 8 bytes per record. A record is written when the cable, charging or link changes, when the level changed by 1 % (at most every 5 minutes), and otherwise every hour; never within 400 ms of a key press. Settings report id 12, read only. PC test: `tests/batlog`.
