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
| Network up/down, ping | built | 0.1 MB/s units; ping = one TCP connection every 5 s |
| Disk activity / usage | built | read, write speed and usage of C: |
| Connection, battery, charging, Caps | screen | status page, v5 |
| Num / Scroll / Win lock | not built | the keyboard's status frame carries only Caps; needs keyboard firmware |
| Layer name, OS mode | partly | layer number and WIN/MAC; names need a keyboard-side table |
| WPM, keystroke counter, key visualiser | not built | keyboard firmware work |
| On-board quick settings menu (knob) | not built | keyboard firmware work |
| Polling rate 1000 / 4000 / 8000 Hz | not checked | `docs/hardware.md` lists a high-speed USB PHY; not verified; needs QMK USB work |
| 12/24 h, fonts, date, weekday | screen (clock, date) / built (fonts) | themes |
| Week number, world clock | built | week widget; second clock widget with a time zone offset |
| Weather | not built on our screen firmware | the stock frame 0xFE is ignored; PC side exists |
| Pomodoro, stopwatch, countdown | not built | needs keyboard-controlled timers |
| Now playing, album art, progress | not built | needs a Windows media-session source (`winsdk` is not installed) and screen space for art; the string slots and marquee are ready |
| Audio spectrum | not built | `audio.py` exists for RGB; needs a fast frame path |
| Volume pop-up, mic mute | not built | needs keyboard events |
| GIF fps / scaling / static images | screen | animation upload, fit modes; fps override not built |
| Pixel pet / Bongo Cat | not built | needs WPM |
| Modular layouts | built | themes with pages and widgets; no drag-and-drop editor |
| Different fonts, backgrounds, animations per theme | built | 12 presets; backgrounds, blink/pulse/rainbow/typewriter |
| RGB colour sync | not built | |
| Toasts (layer, macro, low battery, chat) | not built | |
| Auto-sleep | screen | display power command; timeout setting not built |
| Pixel shifting | not built | |
| Low-footprint host daemon | partly | the feed uses one HID write a second and psutil; not measured (target under 1 % CPU) |

"GIF upload is broken in the latest firmware" (from the list): this refers to the manufacturer's firmware. On the
OpenZoom screen firmware GIF upload works and was measured on hardware (10 KB/s; the stored animation survives a power cycle).
