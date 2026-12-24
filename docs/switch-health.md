# Switch health

The keyboard counts how often each key is pressed and how often its contact bounces, and the app's page **Switch health** shows it on a coloured keyboard. Status: built, not tested on hardware.

- **Fine / Getting worn / Worn.** Worn means the contact broke while the key was down, at least twice: the key would type double. Clean or replace that switch. "Getting worn" is a first guess (a long bounce in a quarter of the last presses, or one double) and may change.
- **It helps itself.** A key that typed double once gets a filter: its release is reported 15 to 25 ms later, so a short break no longer ends the press. A press is never delayed. The app tells you on the Keyboard page.
- **Most used and never used keys** come from the same counts. Keys you never use are good places for macros.
- Put a new switch in? Click the key, then hold **New switch in this key**.

Good to know:
- Only one set of numbers per key is kept, never what you typed or in which order. The keyboard gives out new numbers once a minute, so a program cannot follow your typing with them. They cannot be read over Bluetooth.
- With debounce mode "None" nothing is judged or filtered: bounces and presses look the same there.
- A finger cannot press a key twice within 20 ms. If you ever see a key filtered that is fine, switch "Filter a key by itself" off.
- The counts are written to flash at most once an hour and before a firmware update from the app. Pulling the cable with an empty battery can lose the last hour.

## For developers

`zd_health.c`, logic in `zd_health_core.h`, called from `zd_debounce.c`. 8 bytes per key. 4 KB of flash (0x0803B000 to 0x0803BFFF) hold the last copies in turn, with a checksum, together with what Mod-Tap learned. Settings report id 13 (`zd_smart.h`). PC test: `tests/smart`.
