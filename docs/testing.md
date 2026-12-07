# Testing checklist

Levels: **Implemented** (code exists) / **Compiles** / **Tested on hardware** (works once or basic use) / **Fully verified** (repeated, all cases, long run).
"Untested" = nothing documented. Nothing is Fully verified yet. Last update: 2026-12-07 (build `LAST_KNOWN_WORKING.bin` = radio_fix4:
clean-room screen and radio drivers, see docs/flashing.md). Test IDs (W1, B1, ...) are used in the procedures at the end.

## Wired USB
| ID | Item | Level | Notes |
|---|---|---|---|
| W1 | USB detection, enumeration | Tested on hardware | |
| W2 | Keyboard input, knob | Tested on hardware | owner-tested, clean-room build too |
| W3 | Key combinations / NKRO / rollover | Tested on hardware | owner 2026-12-07: N-key rollover works |
| W4 | Layer switching (Fn, Fn+RShift) | Tested on hardware | basic |
| W5 | DFU entry: LShift+RShift+B, Fn+RShift+R | Tested on hardware | both used many times 2026-12-07 |
| W6 | DFU entry: Esc held at plug-in, DFU button | Implemented | not recorded as tested |
| W7 | Cable plug/unplug mode switch | Tested on hardware | owner-tested; goes wireless on unplug, keys arrive (after the 2026-12-07 radio fix); hot standby (link kept up on cable, build standby1): unplug to wireless almost instant, no receiver replug needed (owner 2026-12-07) |
| W8 | USB suspend / resume, host wake | Untested | |
| W9 | Scan rate on cable | Tested on hardware (measure) | about 1,700 scans/s (`winhid.py trace`, loops_per_s) |
| W10 | Caps Lock LED (white on Caps key LED, state-based) | Tested on hardware | owner 2026-12-07; second LED under the key not found |
| W11 | Web configurator (VIA, Tool page) | Implemented | values read back; effect not verified; settings reset after reflash |
| W12 | PC app layout options (Split Space = bit 0 verified by owner 2026-12-07; Split Left Shift, ISO-Enter, Split right Shift, Split BSpace) | Split Space tested on hardware | other four untested by owner (does not use them); to be confirmed by community feedback. Bit order of the four assumed from VIA packing |

## Bluetooth
| ID | Item | Level | Notes |
|---|---|---|---|
| B1 | Pairing (hold Fn+Z/X/C 3 s, key flashes fast blue) | Tested on hardware | basic; blue flash added 2026-12-07, not separately confirmed for BT |
| B2 | Keyboard input | Tested on hardware | basic |
| B3 | Reconnection after sleep / out of range | Untested | |
| B4 | Host switching Z/X/C | Tested on hardware | basic |
| B5 | Sleep and wake on battery | Tested on hardware | wake "decently fast, similar to stock" (owner 2026-12-07) |
| B6 | Battery reporting to host | Untested | |
| B7 | Keys held back until the link is back (no stored keys typed at wake) | Tested on hardware | owner saw no stuck-key spam after wake; dropped_keys counter 1-2 |
| B8 | Image/GIF upload over BLE to the screen module | Tested on hardware | PC tool and PC app (app: upload of the new GUI not yet recorded) |

## 2.4 GHz (original receiver)
| ID | Item | Level | Notes |
|---|---|---|---|
| G1 | Binding / pairing | Tested on hardware | needs the receiver unplugged and replugged after starting pairing; **same on stock** (owner 2026-12-07), so a receiver quirk |
| G2 | Keyboard input | Tested on hardware | works after unplug; earlier bug (receiver green but no keys) fixed by parsing "+CONN: Connected" |
| G3 | Reconnection after sleep, host switching | Untested | partly seen in use |
| G4 | Latency and stability (gaming) | Tested on hardware (latency) | owner 2026-12-07: latency ok, same as stock; long-run stability not yet |

## LCD (screen module)
| ID | Item | Level | Notes |
|---|---|---|---|
| L1 | Link, power on/off (Fn+Del), menu navigation by knob | Tested on hardware | owner-tested, clean-room driver too |
| L2 | Screen off on battery, key wake, no reset | Tested on hardware | **fixed 2026-12-07**: UART break-flag interrupt loop (docs/investigation-sleep-reset.md) |
| L3 | Screen off stays off until a key press, then back (not when Fn+Del turned it off) | Tested on hardware | |
| L4 | Time sync | Untested | |
| L5 | Status updates (battery, connection, layer) | Implemented | not recorded in detail |
| L6 | Image upload through the keyboard (USB passthrough) | Tested on hardware (negative) | module ignores uploads over the link; parked (docs/investigation-usb-upload.md) |
| L7 | Brightness / dimming | Not implemented | no command known |
| L8 | Long-term stability | Untested | |

## RGB
| ID | Item | Level | Notes |
|---|---|---|---|
| R1 | Initialization, lighting, effects, brightness, hue/sat | Tested on hardware | basic |
| R2 | Lights off after 1 min idle on battery, back on key press | Tested on hardware | |
| R3 | Battery level keys (Fn+Backspace) | Tested on hardware | |
| R4 | Link lights (selected host flashes green connecting, blue pairing) | Tested on hardware (partly) | blue pairing seen; green seen |
| R5 | Settings persistence | Untested | |
| R6 | Power consumption | Untested | not measured |
| R7 | onLine RGB (website) | Not implemented | |

## Power
| ID | Item | Level | Notes |
|---|---|---|---|
| P1 | Two-stage idle: lights 1 min, screen/radio 10 min | Tested on hardware | with 1-min test timers |
| P2 | MCU deep sleep (after deep-sleep timer), key / cable / knob wake | Tested on hardware | 1-minute timers tested 2026-12-07; wake similar to stock. Release uses 10 min |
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
| I7 | Clean-room screen and radio drivers (replace the first-generation ones) | Tested on hardware | all basic features work; no latency/battery comparison yet |

## Test procedures (what the owner does; record date and result in the Notes column)
- **W3 rollover:** open any key tester page, hold 6+ keys at once, including modifiers; every key must show. Repeat in wireless mode.
- **W8 suspend/resume:** with the cable on, put the PC to sleep, wake it with a key press; the keyboard must wake the PC and type at once.
- **B3/G3 reconnection:** on battery, leave it idle past the deep-sleep time (10 min), press a key; it must reconnect and type within a few seconds without switching modes. Repeat on BT and 2.4 GHz. Move the PC out of range and back (BT).
- **B6 battery reporting:** check the battery level shown by the host OS (Bluetooth device page) against the Fn+Backspace key lights.
- **G4 latency:** on 2.4 GHz play a game or a key-latency test page for 30 min; note any missed or stuck keys. Compare to cable.
- **L4/L5:** change the layer and mode, watch the screen status; set the PC time and check the screen clock.
- **R5 persistence:** set an effect and brightness, unplug the battery side/power-cycle by the sleep path, check it comes back.
- **P5 charging/low battery:** plug the cable while the battery is below 100% and check the charging light/indicator; run the battery low (below 20%) and check the red low-battery warning.
- **P6 battery life:** full charge, 2.4 GHz connected, typical use; log the time until empty, once with lights at your normal setting and once with lights off.
- **I1-I4:** type fast while the screen changes (knob menu) and while a GIF plays; compare with the screen off. Switch Z/X/C/V quickly 10 times while typing; look for stuck or doubled keys.
- **I6 long run:** leave connected for 3 days with normal use; check the reset log (`winhid.py trace`) for unexpected resets (boots count).
