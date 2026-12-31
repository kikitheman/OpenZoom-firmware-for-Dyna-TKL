# Testing checklist

Levels: **Implemented** (code exists) / **Compiles** / **Tested on hardware** (works once or basic use) / **Fully verified** (repeated, all cases, long run).
"Untested" = nothing documented. Nothing is Fully verified yet. Last update: 2026-12-07. Every "Tested on hardware" entry is
one owner's keyboard (one unit), basic use. Test IDs (W1, B1, ...) are used in the procedures at the end.

## Wired USB
| ID | Item | Level | Notes |
|---|---|---|---|
| W1 | USB detection, enumeration | Tested on hardware | |
| W2 | Keyboard input, knob | Tested on hardware | owner-tested |
| W3 | Key combinations / NKRO / rollover | Tested on hardware | owner 2026-12-07: N-key rollover works |
| W4 | Layer switching (Fn, Fn+RShift) | Tested on hardware | basic |
| W5 | DFU entry: LShift+RShift+B (Fn+RShift+R entered DFU in early builds, now it only restarts) | Tested on hardware | LShift+RShift+B is the only documented key way; Fn+RShift+R as a restart key is built, not recorded as tested |
| W6 | DFU entry: Esc held at plug-in, DFU button | Implemented | not recorded as tested |
| W7 | Cable plug/unplug mode switch | Tested on hardware | owner-tested; goes wireless on unplug, keys arrive (after the 2026-12-07 radio fix); hot standby (link kept up on cable, build standby1): unplug to wireless almost instant, no receiver replug needed (owner 2026-12-07) |
| W8 | USB suspend / resume, host wake | Untested | |
| W9 | Scan rate on cable | Tested on hardware (measure) | about 1,700 scans/s before the lat1 build; about 8,000 with the fast scanner (W15) (`winhid.py trace`, loops_per_s) |
| W10 | Caps Lock LED (white on Caps key LED, state-based) | Tested on hardware | owner 2026-12-07; second LED under the key not found |
| W11 | VIA configurator and Tool page (web page or PC app) | Implemented | values read back; effect not verified; settings reset after reflash |
| W12 | PC app layout options (Split Space = bit 0 verified by owner 2026-12-07; Split Left Shift, ISO-Enter, Split right Shift, Split BSpace) | Split Space tested on hardware | other four untested by owner (does not use them); to be confirmed by community feedback. Bit order of the four assumed from VIA packing |
| W13 | PC app Weather tab (send weather to the screen) | Tested on hardware | owner 2026-12-07: weather shows on the screen |
| W14 | Release build (build/release/openzoom_tkl_dyna.bin: ZD_RELEASE, debug logs off) | Tested on hardware (basic) | owner 2026-12-07: typing on cable snappier than the original firmware, all connection modes, screen, RGB, PC app work. 2.4 GHz has slightly more latency than cable. 10-min deep sleep not yet tested |
| W15 | Wired latency build lat1 (eager debounce, new matrix scanner, 8 kHz USB polling) | Tested on hardware (basic) | owner 2026-12-07: keyboard acts ok, feels snappier. loops_per_s=8042 (was ~1,700), boots=1, dropped_keys=0 over 313 s. Not yet checked: double presses, ghosting, hot-plug, suspend/resume, latency measured with a test page |

## Bluetooth
| ID | Item | Level | Notes |
|---|---|---|---|
| B1 | Pairing (hold Fn+Z/X/C 3 s, key flashes fast blue) | Tested on hardware | basic; blue flash added 2026-12-07, not separately confirmed for BT |
| B2 | Keyboard input | Tested on hardware | basic |
| B3 | Reconnection after sleep / out of range | Untested | |
| B4 | Host switching Z/X/C | Tested on hardware | basic |
| B5 | Sleep and wake on battery | Tested on hardware | wake "decently fast, similar to the original firmware" (owner 2026-12-07) |
| B6 | Battery reporting to host | Untested | |
| B7 | Keys held back until the link is back (no stored keys typed at wake) | Tested on hardware | owner saw no stuck-key spam after wake; dropped_keys counter 1-2 |
| B8 | Image/GIF upload over BLE to the screen module | Tested on hardware | PC tool and PC app (app: upload of the new GUI not yet recorded) |

## 2.4 GHz (original receiver)
| ID | Item | Level | Notes |
|---|---|---|---|
| G1 | Binding / pairing | Tested on hardware | needs the receiver unplugged and replugged after starting pairing; **same on the original firmware** (owner 2026-12-07), so a receiver quirk |
| G2 | Keyboard input | Tested on hardware | works after unplug; earlier bug (receiver green but no keys) fixed by parsing "+CONN: Connected" |
| G3 | Reconnection after sleep, host switching | Untested | partly seen in use |
| G4 | Latency and stability (gaming) | Tested on hardware (latency) | owner 2026-12-07: latency ok, same as the original firmware; long-run stability not yet |

## LCD (screen module)
| ID | Item | Level | Notes |
|---|---|---|---|
| L1 | Link, power on/off (Fn+Del), menu navigation by knob | Tested on hardware | owner-tested |
| L2 | Screen off on battery, key wake, no reset | Tested on hardware | **fixed 2026-12-07**: UART break-flag interrupt loop ([investigation-sleep-reset.md](investigation-sleep-reset.md)) |
| L3 | Screen off stays off until a key press, then back (not when Fn+Del turned it off) | Tested on hardware | |
| L4 | Time sync | Untested | |
| L5 | Status updates (battery, connection, layer) | Implemented | not recorded in detail |
| L6 | Image upload through the keyboard (USB passthrough) | Tested on hardware (negative) | module ignores uploads over the link; parked ([investigation-usb-upload.md](investigation-usb-upload.md)) |
| L7 | Brightness / dimming | Works on the owner's keyboard (2026-12-15, Fn+F3 / Fn+F4, first steps of 10 %, then 5 % steps) | OpenZoom screen firmware, command 0x77, PWM on PA4; slider in the Theme tab, Fn+F3 / Fn+F4: [screen-brightness.md](screen-brightness.md) |
| L8 | Long-term stability | Untested | |
| L9 | Screen firmware's start: power set-up before the PSRAM, PSRAM read back | Tested on hardware (one module, not the owner's) | 2026-12-28, issue 1: a module that stopped dead with 1.1.0 starts and runs at 96 MHz. Not yet tried on the owner's module |
| L10 | Slow flash reads after a crash | Implemented | on the PC only (`test_start.py`) |

## RGB
| ID | Item | Level | Notes |
|---|---|---|---|
| R1 | Initialization, lighting, effects, brightness, hue/sat | Tested on hardware | basic |
| R2 | Lights off after 1 min idle on battery, back on key press | Tested on hardware | |
| R3 | Battery level keys (Fn+Insert since 2026-12-07; Fn+Backspace before) | Tested on hardware | owner confirmed Fn+Insert 2026-12-07; the lights-off case was not recorded separately |
| R4 | Link lights (selected host flashes green connecting, blue pairing) | Tested on hardware (partly) | blue pairing seen; green seen |
| R5 | Settings persistence | Untested | |
| R6 | Power consumption | Untested | not measured |
| R8 | Per-key colours from the PC app (raw HID 0x2A), per-key page selects the per-key effect itself | Tested on hardware | colours owner-verified 2026-12-07; the automatic effect switch is built |
| R9 | Bottom light keys (Fn+Left Shift + light keys, 4 modes, saved) | Implemented | built only, not tested |
| R10 | N key flash on NKRO change; link-light keys hit the right key after the row 4 label fix | Tested on hardware (N flash) | owner confirmed Fn+N 2026-12-07 |

## Power
| ID | Item | Level | Notes |
|---|---|---|---|
| P1 | Two-stage idle: lights 1 min, screen/radio 10 min | Tested on hardware | with 1-min test timers |
| P2 | MCU deep sleep (after deep-sleep timer), key / cable / knob wake | Tested on hardware | 1-minute timers tested 2026-12-07; wake similar to the original firmware. Release uses 10 min |
| P3 | Fn+Caps sleep now | Tested on hardware | lights out; screen and MCU path fixed 2026-12-07, not re-tested after the fix |
| P4 | Idle yield on battery (1 ms sleep after 10 s no input) | Tested on hardware | first key after idle instant (owner); saving not measured |
| P5 | Charging status, low-battery warning | Untested | |
| P6 | Battery life (8000 mAh: 2 x 4000 mAh cells, label photo) | Untested | |
| P7 | 80% charge limit | Not implemented | under investigation |

## Integration
| ID | Item | Level | Notes |
|---|---|---|---|
| I1 | LCD updates do not disturb key scan | Untested | |
| I2 | RGB does not add latency | Untested | |
| I3 | Radio does not block keys | Untested | |
| I4 | No lost/duplicated keys on mode switch | Untested | |
| I5 | Fault resets keyboard, reset log (`winhid.py trace`) | Tested on hardware | diagnostics in use; radio log (`winhid.py rlog`) added 2026-12-07 |
| I6 | Simultaneous subsystems, long run (days) | Untested | |
| I7 | Independently written screen and radio drivers | Tested on hardware | all basic features work; no latency/battery comparison yet |

## Keys and PC app added 2026-12-07
| ID | Item | Level | Notes |
|---|---|---|---|
| K1 | Fn+Backspace = screen menu back (both Backspace cells) | Tested on hardware | owner 2026-12-07 |
| K2 | Fn+N NKRO toggle (default on, N key flashes green / red) | Tested on hardware | owner 2026-12-07; owner 2026-12-08: NKRO also works over Bluetooth and 2.4 GHz (with the 3 ms / 1 ms frame gaps) |
| K3 | Fn+Win Windows key lock | Tested on hardware | owner 2026-12-07 |
| K4 | Fn+Q / Fn+W held 5 s: Windows / Mac layout | Implemented | built only; the Mac icon on the screen (status byte 15 = 2) is inferred |
| K6 | Fn+Left Shift+R held 5 s: factory reset | Implemented | built only; clears the settings EEPROM, not Bluetooth bonds or screen data |
| K7 | Fn+Caps sleeps at once (lights, screen; processor after the settle time) | Implemented | not re-tested after the fix |
| K8 | Fn+RShift+Del | Not implemented | permanently unmapped (owner decision) |
| K5a | Hold a key, switch mode (Fn+Z/X/C/V, Fn+Space, cable in or out): no key stays stuck or repeats on any host | Implemented | built only |
| A1 | PC app: key rebinding (Keymap page) | Tested on hardware | owner 2026-12-07 |
| A2 | PC app: weather icons 1 to 7 (3 cloud, 4 rain, 5 snow, 6 moon, 7 cloudy moon verified; 1 and 2 not individually verified) | Tested on hardware | owner 2026-12-07; icons 0 and 8 are not offered |
| A3 | PC app: tray icon basics | Tested on hardware | tray menu clicks (Quit, Open), Start with Windows (HKCU Run, `--minimized`) not tested |
| A4 | PC app: system monitor (CPU/GPU temperature, fan, network) and the elevated sensor helper (task `OpenZoom Sensors`, UDP 127.0.0.1:47613) | Implemented | not recorded as tested on the keyboard; screen scaling of fan and network values unverified |
| A5 | PC app on Linux (hidraw backend) | Implemented | never run on a real Linux machine; sysfs lookup unit-tested with fake data |
| A6 | PC app exe from the release zip (v1.0.0-beta.3), started and used | Tested on hardware | owner 2026-12-08: works |
| F1 | Windows flasher (`Flash_OpenZoom.bat` from the v0.1.0-beta.2 release zip): backup, checksum check, flash | Tested on hardware | owner 2026-12-07, worked |
| F2 | Deep sleep time setting (PC app Tool page) | Tested on hardware | owner 2026-12-08 |
| F4 | Timers on the Tool page (lights off, screen off, Bluetooth dim) | Tested on hardware | owner 2026-12-08: the timers work |
| F5 | Settings backup and restore: every setting comes back, a part the keyboard refuses is named, old files still load, damaged files are refused before anything is written, a lost connection leaves no file | Backup: tested on hardware (2026-12-24, all parts read, a second reading was the same). Restore: tested on hardware (2026-12-25) and in simulation (`pc-app/tests/test_backup.py`) | restore on hardware 2026-12-25: a key, the brightness and a game option changed, then restored; a full reading was the same as before |
| F9 | Settings saved by the app before a keyboard update and before a restore | Tested in simulation (`test_qt_update.py`, `test_qt_smart.py`) | not tested on hardware |
| F6 | Enter flash mode button | Tested on hardware | owner 2026-12-08: the keyboard enters DFU from the app (fixed build) |
| F8 | Shorter wireless frame gaps (2.4 GHz 1 ms, Bluetooth 3 ms): fast rolls without dropped or stuck keys | Tested on hardware (basic) | owner 2026-12-08: no doubled letters, NKRO works on both; dropped keys and long-run use not specifically checked |
| F7 | Screen clock restored from flash after total power loss (saved every 3 min; resent about 1 s after the screen returns) | Tested on hardware | owner 2026-12-08, PC app closed: time came back at once. With the PC app's system monitor running it was slow before the fix; that case not retested |
| F3 | Screen clock corrected after processor deep sleep (ERTC on LICK, calibrated) | Reopened | owner 2026-12-08, time right after a sleep; owner 2026-12-13: clock stood still over a deep sleep. Reworked (ERTC kept over resets, anchor in ERTC data registers, multi-day count, stale time not shown): built, not hardware-tested. Test in docs/battery-optimizations.md |
| K5b | Key held on 2.4 GHz while the cable is plugged in | Known limitation | receiver keeps the key down until the cable is unplugged; same on stock firmware; 7 workarounds tried, none worked (see user guide) |

## Game mode, steering, battery log (added 2026-12-23)

| # | Test | Result |
|---|---|---|
| GM1 | Fn+G: green flash, Windows key does nothing, screen shows the lock icon; Fn+G again: red flash, all back | Fn+G and the blocked Windows key: [HW] 2026-12-27 |
| GM2 | App running, a game comes to the front: game mode on by itself; back on the desktop: off | [built] |
| GM3 | 2.4 GHz, game mode on, 5 minutes without a key: the first key arrives at once | [built] |
| GM4 | SOCD "On in this game" and "Off in this game" override the saved setting only while that game is in front | [built] |
| ST1 | Xbox controller switched on in the app: the keyboard reconnects by itself, Windows lists an Xbox 360 controller, typing and the app still work | [HW] owner's keyboard 2026-12-25, checked from the PC: 3.5 s without the keyboard, then the controller, the app link and the screen link are there; typing not tried |
| ST2 | "Try it here": wheel, pedals and buttons move with the keys; the precision key holds half a turn; Full pedal | [built] |
| ST3 | A racing game shows Xbox buttons and steers; no switching between keyboard and controller signs | [built], left out before 1.1: not tested in real use |
| ST4 | A game with its own settings gets them, another one the common ones | [built] |
| ST5 | Less steering at high speed in a game that shares its speed | [built] |
| ST6 | Controller switched off: Windows no longer lists it; also after PC sleep and after a replug | [HW] 2026-12-25: gone after switching off; sleep and replug not tried |
| BL1 | After a day on battery the Battery page shows records; the time left is plausible after a few days | [HW] owner 2026-12-25: works |
| UP1 | Update from v1.0.0 (keyboard, then screen, with the app): own keymap and macros are still there, the new Fn keys are added | [HW] 2026-12-27: every key and macro compared before and after; the screen runs the 1.1 file and kept its radio data |
| LA1 | The three lights above the arrow keys while the app connects (one light to and fro) and saves (from the middle outwards), then a flash and the own colours again; also with the lights switched off | [HW] 2026-12-27; with the lights switched off: [built] |

The logic of all three runs on the PC in `tests/game`, `tests/steer` and `tests/batlog`.

## Switch health, cat mode, macros, Mod-Tap (added 2026-12-23)

| # | Test | Result |
|---|---|---|
| SH1 | Counts per key rise in the app (up to a minute later) and survive a replug after an hour | [HW] owner 2026-12-25: works |
| SH2 | A switch with a bad contact is marked, and stops typing double after the second time | [built] |
| SH3 | Fast typing and gaming feel the same as before | [built] |
| CM1 | A flat hand on the letters locks (red); both Shift keys for 1 s unlock; nothing stays pressed | Tested on hardware, basic (owner 2026-12-24: "seems to work perfectly") |
| CM2 | A day of normal typing and shortcuts never locks it; nor does a game in game mode | [built] |
| CM3 | Fn+B locks with the lights off too, and they are off again after the unlock | [built] |
| MA1 | Type a line, Fn+M (green), Fn+comma types it again, also with Ctrl shortcuts in it | Tested on hardware, basic (owner 2026-12-24: "Fn+M works"); Ctrl shortcuts not reported |
| MA2 | Fn+M after a pause of 6 s, and over a macro made by hand: red, nothing changed | [built] |
| MA3 | A macro with two blanks: Tab goes on, Esc ends it, normal Tab afterwards | [built] |
| MT1 | Caps Lock as "CAPS / Ctrl": taps, Ctrl+C, and fast typing around it | [built] |
| AC1 | Fn+A flashes green, red; an own word is corrected at space and at a full stop, over USB, Bluetooth and 2.4 GHz, also while typing on fast | [built] |
| AC2 | Backspace right after a correction brings the typed word back; the next Backspace deletes normally | [built] |
| AC3 | "brb" becomes a sentence of 100 characters over Bluetooth with no letter lost | [built] |
| AC4 | Nothing is corrected in game mode, with SOCD or steering on, in a chosen program, and in the password field of a browser | [built] |
| AC5 | Accents are right with the owner's own Windows layout | [built] |
| AC6 | Sending lists while typing: no key lost or stuck; words are still there after a replug; a factory reset erases the own words | [built] |
| UP3 | *Get beta releases*: off, 1.1.1 is offered; on, the beta, called so; the app zip lands in Downloads and starts; app 1.1.1 finds nothing to flash in a beta | [built] |
| UP4 | From the beta back to 1.1.1 with the app: the keymap is on its default, the saved settings bring it back | [built] |
| UP2 | Update from the build before: own keymap, macros and settings are still there, Fn+B, Fn+M and Fn+comma work | [built] |

The logic runs on the PC in `tests/smart` (with the real debounce code) and `tests/debounce`.

## Test procedures (what the owner does; record date and result in the Notes column)
- **W3 rollover:** open any key tester page, hold 6+ keys at once, including modifiers; every key must show. Repeat in wireless mode.
- **W8 suspend/resume:** with the cable on, put the PC to sleep, wake it with a key press; the keyboard must wake the PC and type at once.
- **B3/G3 reconnection:** on battery, leave it idle past the deep-sleep time (10 min), press a key; it must reconnect and type within a few seconds without switching modes. Repeat on BT and 2.4 GHz. Move the PC out of range and back (BT).
- **B6 battery reporting:** check the battery level shown by the host OS (Bluetooth device page) against the Fn+Insert key lights.
- **G4 latency:** on 2.4 GHz play a game or a key-latency test page for 30 min; note any missed or stuck keys. Compare to cable.
- **L4/L5:** change the layer and mode, watch the screen status; set the PC time and check the screen clock.
- **R5 persistence:** set an effect and brightness, unplug the battery side/power-cycle by the sleep path, check it comes back.
- **P5 charging/low battery:** plug the cable while the battery is below 100% and check the charging light/indicator; run the battery low (below 20%) and check the red low-battery warning.
- **P6 battery life:** full charge, 2.4 GHz connected, typical use; log the time until empty, once with lights at your normal setting and once with lights off.
- **I1-I4:** type fast while the screen changes (knob menu) and while a GIF plays; compare with the screen off. Switch Z/X/C/V quickly 10 times while typing; look for stuck or doubled keys.
- **I6 long run:** leave connected for 3 days with normal use; check the reset log (`winhid.py trace`) for unexpected resets (boots count).

## Per-LED colours: hardware findings (2026-12-07, owner-verified)
- Per-key colour writes from the PC app work on hardware (per-key effect, raw HID 0x2A).
- LED chain: left shift has two LEDs (65, 66), Z to slash are 67..76, right shift has two LEDs (77, 78), Up is 79, left Ctrl 80, Right arrow 91. keyboard.json and the app map follow this.
- Underglow: 8 LEDs (92..99). Front, next to the arrow keys, left to right: F1=98, F2=93, F3=94. Case corner, from the case edge to the inside: C1=99, C2=92, C3=97, C4=96, C5=95. The app draws them that way with an arrow.
