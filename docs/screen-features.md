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
| Notification counts | built (partly) | built-in page; counts the unread badges in chat/mail window titles. It cannot read the text of Windows toasts without a Windows permission an unpackaged program cannot get |
| Network up/down, ping | built | 0.1 MB/s units; ping = one TCP connection every 5 s |
| Disk activity / usage | built | read, write speed and usage of C: |
| Connection, battery, charging, Caps | screen | status page, v5 |
| Num / Scroll / Win lock | built | lock widget (`T_LOCK`); status byte 18 carries Num/Caps/Scroll, byte 20 bit 0 the Win lock (keyboard firmware change, not flashed) |
| Layer name, OS mode | built | layer widget with flag 1: text `BASE|GAME|FN` is the list of names; WIN/MAC |
| WPM | built | status byte 19 (QMK `WPM_ENABLE`), value slot 35; not flashed. Keystroke counter and key visualiser: not built |
| On-board quick settings menu (knob) | not built | keyboard firmware work |
| Polling rate 1000 / 4000 / 8000 Hz | not checked | `docs/hardware.md` lists a high-speed USB PHY; not verified; needs QMK USB work |
| 12/24 h, fonts, date, weekday | screen (clock, date) / built (fonts) | themes |
| Week number, world clock | built | week widget; second clock widget with a time zone offset |
| Weather | built | built-in weather page (city, temperature, high/low, humidity, wind); the PC fetches from open-meteo every 15 min. The stock frame 0xFE is still ignored |
| Pomodoro, stopwatch, countdown | built | timer runs on the screen (command 0x73), started from the Theme tab; a banner shows when it ends. Keyboard keys to start it: not built |
| Now playing, progress | built (unproven with a real player) | built-in page; source is a PowerShell helper on the Windows media session. Album art: not built |
| Audio spectrum | not built | `audio.py` exists for RGB; needs a fast frame path |
| Volume pop-up, mic mute | not built | needs keyboard events |
| GIF fps / scaling / static images | screen | animation upload, fit modes; fps override not built |
| Pixel pet / Bongo Cat | not built | needs WPM |
| Modular layouts | built | themes with pages and widgets; no drag-and-drop editor |
| Different fonts, backgrounds, animations per theme | built | 12 presets; backgrounds, blink/pulse/rainbow/typewriter |
| RGB colour sync | not built | |
| Toasts (layer, low battery, PC text) | built | banner over the page (command 0x72 from the PC; layer change and low battery by themselves, options in the Theme tab). Macro toasts: not built |
| Auto-sleep | screen | display power command; timeout setting not built |
| Pixel shifting | not built | |
| Low-footprint host daemon | partly | the feed uses one HID write a second and psutil; not measured (target under 1 % CPU) |

"GIF upload is broken in the latest firmware" (from the list): this refers to the manufacturer's firmware. On the
OpenZoom screen firmware GIF upload works and was measured on hardware (10 KB/s; the stored animation survives a power cycle).
