# Screen feature roadmap

Status of the keyboard-screen feature wish list against what exists. Levels, as in CLAUDE.md: **built** (code and
tests, compiled for the PC), **screen** (written to the screen and seen working), **not built**.
Nothing from this pass is on the screen yet: the screen firmware must be written (needs the owner's go-ahead) and the
keyboard firmware flashed for the keyboard-side items.

| Wish | Status | Where / limit |
|---|---|---|
| CPU / GPU temperature, colour thresholds | built | value widget `warn`/`crit`; sources: LibreHardwareMonitor, nvidia-smi, Windows sensors |
| CPU / GPU load, RAM, VRAM bars | built | psutil, nvidia-smi |
| Clocks (MHz), power draw | built | CPU clock via psutil; GPU clock and power via nvidia-smi |
| Fan RPM | built (CPU/GPU fan) | pump RPM and coolant temperature need a sensor the PC exposes (LibreHardwareMonitor): slots reserved, not filled |
| Notifications | built; reading the pane tested on the owner's PC (2026-12-15), page not yet seen on the screen | built-in page, designed by the PC (command 0x7B); a PowerShell helper reads the Windows notification pane (`UserNotificationListener`, which Windows allowed to this unpackaged program) every 2 s; texts only if the option asks for them. Fallback: unread badges in window titles. Only what is still in the pane counts: an app that shows no notification (its window is open, or notifications are off) is not seen |
| Network up/down, download speed | built | 0.1 MB/s units; in the Qt app the figure is the internet download speed of the main adapter (the one the default route uses); the ping probe is gone from the Qt app |
| Disk activity / usage | built | read, write speed and usage of C: |
| Connection, battery, charging, Caps | screen | status page, v5 |
| Num / Scroll / Win lock | built | lock widget (`T_LOCK`); status byte 18 carries Num/Caps/Scroll, byte 20 bit 0 the Win lock (keyboard firmware change, not flashed) |
| Layer name, OS mode | built | layer widget with flag 1: text `BASE|GAME|FN` is the list of names; WIN/MAC |
| WPM, keystroke counter | built | status byte 19 (QMK `WPM_ENABLE`), value slot 35; key presses counted since power-up, sent as slot 37 (max 32767, resets at power-up; not a daily count). Key visualiser: not built. Not flashed |
| On-board quick settings menu (knob) | removed | the settings are in the PC app (Screen page); Fn+Enter now only opens notifications |
| Polling rate 1000 / 4000 / 8000 Hz | in the firmware, not measured | `zd_tune.c` sets bInterval for 1/2/4/8 kHz and falls back to 1 kHz unless the link enumerated at High Speed (checked in the code, 2026-12-15); the effect on a real rate has not been measured with a tester. Old note: | `docs/hardware.md` lists a high-speed USB PHY; not verified; needs QMK USB work |
| 12/24 h, fonts, date, weekday | screen (clock, date) / built (fonts) | themes |
| Week number, world clock | built | week widget; second clock widget with a time zone offset |
| Weather | built | built-in weather page (city, temperature, high/low, humidity, wind); the PC fetches from open-meteo every 15 min. The stock frame 0xFE is still ignored |
| Pomodoro, stopwatch, countdown | built | timer runs on the screen (command 0x73), started from the Theme tab or by keys: Fn+F5 stopwatch start/pause, Fn+F6 Pomodoro 25/5, Fn+Home reset (keyboard firmware, not flashed); a banner shows when it ends |
| Now playing, progress, album art | title and small cover seen on the screen (2026-12-15, Tidal, foobar2000); larger cover and running time built | built-in page; source is a PowerShell helper on the Windows media session; the track picture is cut square, shrunk to 154 x 154 in 256 colours of its own and kept in the screen's RAM (command 0x79), so it is sent once per track; the time runs on between the player's reports |
| Audio spectrum | built (not on hardware) | built-in page 7 + command 0x75 + `spectrum.py` (PC audio capture, off by default); numbers and limits: [screen-spectrum.md](screen-spectrum.md) |
| Volume pop-up, mic mute | partly | banners for mute and the media keys pressed on the keyboard (none for volume up/down any more: removed on request; the keyboard does not know the level). Mic mute: no key exists on this keyboard, not built |
| GIF fps / scaling / static images | screen | animation upload, fit modes, speed levels (the PC app sets the frame timing); no separate fps number |
| Pixel pet / Bongo Cat | built | "Typing pet" built-in page: a cat that blinks at rest and alternates paws faster with the WPM (widget `T_PET`); pixel-exact against the host renderer, not seen on the screen |
| Modular layouts | built | themes with pages and widgets; no drag-and-drop editor |
| Different fonts, backgrounds, animations per theme | built | 12 presets; backgrounds, blink/pulse/rainbow/typewriter |
| RGB colour sync | built | Theme tab button sets the keyboard lighting hue and saturation from the theme's accent colour through the Keyboard tab's connection; one-shot, not live |
| Toasts (layer, low battery, PC text) | built | banner over the page (command 0x72 from the PC; layer change and low battery by themselves, options in the Theme tab). Macro banners: a "MACRO n" banner when a macro key from the Macros page is pressed (keyboard firmware, not flashed) |
| Auto-sleep | screen | display power command; the keyboard blanks the screen on its idle timers; no separate timeout setting |
| Pixel shifting | not planned | an OLED burn-in measure; this screen is an LCD (JD9853), so it has no benefit, and shifting every draw would add risk and RAM in a nearly full firmware |
| Low-footprint host daemon | measured | feed collection (sensors, network, disk, window titles) took 0.58 % of one core on the owner's 24-thread PC (2026-12-15); the HID write and the optional media helper are not included |

"GIF upload is broken in the latest firmware" (from the list): this refers to the manufacturer's firmware. On the
OpenZoom screen firmware GIF upload works and was measured on hardware (10 KB/s; the stored animation survives a power cycle).
