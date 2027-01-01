# OpenZoom features (Meletrix Zoom TKL Dyna)

OpenZoom is open-source firmware for the Meletrix Zoom TKL Dyna, built on QMK. It is **experimental and unofficial**,
version 1.1, and supports only this keyboard. Flashing can leave the keyboard unusable until you
recover it, so read [flashing.md](flashing.md) first.

**Status labels**
- **Tested on hardware**: used on the owner's keyboard (basic use). Nothing is fully verified yet.
- **Built, not yet hardware-tested**: the code is in the firmware or PC app, but no hardware test is recorded.
- **Not done**: not implemented.

## Screen

The screen is the main feature. OpenZoom drives it with its own driver, and the PC app talks to the
screen module over Bluetooth.

| Feature | What you get | Status |
|---|---|---|
| Page menu | Fn + knob opens a list of every page, a press opens one; as a list or a knob, five kinds of icons | Tested on hardware |
| Looks of the built-in pages | Glass, Calm or Classic, chosen in the app | Tested on hardware |
| Themes with [live 3D objects](screen-scenes.md) | Up to eight, drawn by the screen itself in front of a film or a picture | Speed tested on hardware on the cable; the look on the display and battery not yet |
| [Restart after a crash](screen-restart.md) | The screen starts again by itself; after three crashes in a row it shows the built-in clock | Built, tested in a simulator |
| Themes with [films](screen-films.md) | A film of about half a minute at up to 60 pictures a second behind the clock; themes up to 9.25 MB | Tested on hardware on the cable |
| Upload your own GIF or image | PC app, over the USB cable. Fill, Fit or Stretch, preview before upload | GIF upload tested on hardware; the PC app's upload page not yet recorded |
| Weather | Look up a city on Screen pages > Weather (no API key); the app finds your weather and sends it with one click. Auto-refresh (default every 30 minutes, set in the same row) while the app is open | Tested on hardware |
| Time and date sync | The PC sends its time when the keyboard connects, and the keyboard re-sends it about every minute while the screen is on | Built, not yet hardware-tested |
| Kept across a replug | Weather is saved in keyboard memory. The keyboard holds the time and date and sends both to the screen again when it is on | Built, not yet hardware-tested |
| Battery, connection and layer status | Status block on the screen | Status block seen on hardware; live updates not yet recorded in detail |
| Screen sleep with the keyboard | Screen turns off on battery when idle; any key or knob wakes it | Tested with 1-minute timers; the 10-minute release timer is built, not yet hardware-tested |

**Screen keys** (hold Fn):

| Keys | Action | Status |
|---|---|---|
| Fn+Del | Screen on / off (saved) | Tested on hardware |
| Fn+PgUp / Fn+PgDn | Menu down / up | Tested on hardware (basic) |
| Fn+Enter | Select | Tested on hardware |
| Fn+Esc | Back | Tested on hardware |
| Fn + knob: turn, press, hold, hold on | Menu up / down, select, back, home page | Turning and pressing tested on hardware; holding built |
| Fn+Backspace | Back / exit submenu (same as Fn+Esc; added after the owner got stuck in the System info submenu) | Tested on hardware (owner 2026-12-07) |
| Fn+RShift+Del | Nothing (the original keyboard's per-key display; permanently not implemented by owner decision) | - |

Limits: one theme and one GIF at a time. With the maker's screen firmware there are no themes, no page menu and no brightness control.

## Connectivity

| Mode | How | Status |
|---|---|---|
| USB cable | Plug in; wired HID with N-key rollover, layers and knob | Tested on hardware |
| Bluetooth, 3 hosts | Fn+Z / X / C switches (BT1 to BT3); hold 3 seconds to pair | Tested on hardware (basic) |
| 2.4 GHz, original receiver | Fn+V; after pairing, unplug and replug the receiver (the original firmware behaves the same) | Tested on hardware (basic) |
| Cable-only | Fn+Space | Tested on hardware |
| Pairing | Hold Fn+Z / X / C / V for 3 seconds | Tested on hardware (basic) |
| Hot standby | With the cable in, the last wireless host stays connected, so unplugging switches to wireless almost at once | Tested on hardware |

Keys pressed while the wireless link is down are dropped, not typed later. Reconnect after a long sleep, and
Bluetooth battery reporting to the computer, are not yet tested.

## Typing and latency

- **Faster scan:** about 8,000 scans per second on the cable, up from about 1,700 (counted by the trace tool). Tested on hardware (basic).
- **Eager debounce** is the default, with a 5 ms lock-out after each key change. Games > Speed can switch back to deferred or none. Tested on hardware (basic).
- **8 kHz USB polling** is the default for keyboard endpoints. Your computer or hub must support it; Games > Speed can set 1, 2 or 4 kHz. Tested on hardware (basic).
- The owner finds cable typing snappier than the original firmware. No latency figure has been measured with a test page yet.
- **N-key rollover** works (6+ keys at once). Tested on hardware.

## Lighting (RGB)

| Feature | Status |
|---|---|
| Per-key colours from the PC app, shown on a drawn keyboard | Tested on hardware (per-key colours on all keys, shifts and underglow) |
| Keyboard picture: put your own photo at `pc-app/assets/keyboard_photo.png` and the keys sit over it | Built, not yet hardware-tested |
| Hue, saturation and brightness on the PC app's Key lights page, plus Save | Built, not yet hardware-tested |
| Fn+Up / Fn+Down: RGB brightness | Tested on hardware (basic) |
| Effect change (Fn+]) | Tested on hardware (basic) |
| Hue (Fn+P / Fn+;), saturation (Fn+[ / Fn+'), effect speed (Fn+Left / Fn+Right), on/off (Fn+\) | Built, not yet hardware-tested |
| Battery level on the number row while Fn+Insert is held; overrides lights-off | Tested on hardware (owner 2026-12-07) |
| Per-key page in the PC app switches the keyboard to the per-key effect by itself | Built, not yet hardware-tested |
| Effect Theme picture: the theme on the screen as an animated picture, every LED one pixel, with its snow, bats and other small things moving over the keys (see [lighting.md](lighting.md)) | Tested on hardware over the cable (owner 2026-12-18); on battery and sent over Bluetooth not yet tested |
| Effects Snow, Audio pulse and Audio bars (see [lighting.md](lighting.md)) | Built, not hardware-tested |
| Caps Lock indicator on the Caps key LED | Tested on hardware |
| Link lights: the selected host key blinks green while connecting, and flashes blue while pairing | Partly tested on hardware |
| Settings kept after power cycle | Built, not yet hardware-tested |

## Layouts and keymaps

- **Split Space** (three space switches as separate keys): stored in the keyboard. Tested on hardware.
- **Split Left Shift, Split Right Shift, Split Backspace, ISO-Enter:** PC app options that redraw the board. Kept in the app only. Built, not yet hardware-tested.
- **Remapping:** VIA-compatible. A VIA-style web configurator reads values back; the PC app's Keymap page writes a key change as soon as you click a code. Built, not yet hardware-tested for writes.
- **Knob:** volume by default; the screen's page menu with Fn held. Knob keys per layer are set in the PC app. Built.
- **Media keys** on Fn+F7 to F12 (previous, play/pause, next, mute, volume down, volume up) and display brightness on Fn+F1 / F2. Built, not yet hardware-tested.

## Typing tools (QMK features)

Set in the PC app, stored in the keyboard, working over USB, Bluetooth and 2.4 GHz.

| Feature | What you get | Status |
|---|---|---|
| [SOCD cleaning](socd.md) | Opposite keys (A/D, W/S) never reach a game together; last key, first key or neutral; up to 4 pairs; on/off key | Tested on hardware |
| [Caps Word](caps-word-and-repeat.md) | Capitals for one word, then off by itself | Tested on hardware |
| [Repeat key](caps-word-and-repeat.md) | Repeats the last key | Repeat tested; Alt repeat built, not tested |
| [Macros](macros.md) | 16 macros of typed text, key taps, holds and waits, edited in the app | Tested on hardware |
| [Tap dance](advanced-keys.md) | One key sends different things for tap, hold, double tap, tap then hold (8) | Tested on hardware |
| [Combos](advanced-keys.md) | Two keys together send something else (8) | Tested on hardware |
| [Program profiles](program-profiles.md) | Key replacements that change with the program in front (app watches the active window; keyboard does it on USB, the app types them on the PC over Bluetooth / 2.4 GHz) | Built, not tested |
| [Key overrides](advanced-keys.md) | Modifier + key sends something else, e.g. Shift+Backspace = Delete (8) | Tested on hardware |
| [Game mode](game-mode.md) | Fn+G, or by itself when a game is in front: no Windows key, no combos or tap dance, 2.4 GHz link stays awake, SOCD per game | Fn+G and the Windows key tested on hardware (owner 2026-12-27); the rest built |
| [Smooth steering](smooth-steering.md) | The driving keys work an Xbox controller: the wheel turns gradually, with a precision key, pedals, buttons, settings per game and less steering at high speed; cable only | Controller shows up in Windows; not tested in a game |
| [Switch health](switch-health.md) | Presses and contact bounces per key on a coloured keyboard; a key that types double is filtered by itself | Tested on hardware (owner 2026-12-25; the newer, calmer limits are not) |
| [Auto-correct](autocorrect.md) | Corrects typos at the end of a word; lists for 18 languages and variants from open sources, own words, text shortcuts; off until switched on (Fn+A or the app) | Built; tested on the PC only |
| [Cat mode](cat-mode.md) | A paw on the keys locks the keyboard; both Shift keys unlock it | Tested on hardware (owner 2026-12-24, basic use) |
| [Save what you just typed](macros.md#save-what-you-just-typed) | Fn+M turns the last keys into a macro, Fn+comma plays it; off until switched on | Tested on hardware (owner 2026-12-24, basic use) |
| [Macros with blanks](macros.md#blanks) | A macro stops where you type something yourself, Tab goes on | Built, not tested on hardware |
| [Two jobs on one key](mod-tap.md) | Letter when tapped, Ctrl or a layer when held, timed by how you type | Built, not tested on hardware |
| Earlier keymaps | The app keeps every keymap change on the PC; compare and put back on Backup and history | Built, tested in the app only |
| [Battery log](battery-log.md) | The keyboard records its battery level; the app shows a graph, the time left and the use per day | Tested on hardware (owner 2026-12-25) |
| Settings backup | Everything you set on the keyboard in one file (Backup and history); the app also saves one before a keyboard update and before a restore, in your user folder under `OpenZoom\backups`. Use the cable: over Bluetooth the macros are left out | Tested in the app only |
| Save automatically | Optional setting: everything the save bar lists is written to the keyboard as you edit | Built, tested in the app only |

## PC app (OpenZoom, Windows 11)

- Upload images and GIFs, check the preview, and send weather and time to the screen (see Screen above).
- **Look and menu (version 1.1):** your keyboard, drawn as it is, stays in the middle; Keys, Lights, Screen and Games at the top, everything rare under Preferences, one Save and one Undo, changed keys with *Put back*, and a plain sentence wherever the cable is needed. Tested with a stand-in keyboard only; see [ux-redesign.md](ux-redesign.md).
- **Keybinding from the app:** rebinding a key and the weather icons work on the owner's keyboard (owner 2026-12-07).
- **Auto-connect:** connects when the cable is plugged in and drops when it is pulled. Can be switched off. Built.
- **System monitor:** CPU and GPU temperature, fan speed and network speed are sent to the screen's system info page (Screen pages > System information). CPU temperature and fans need the optional elevated sensor helper (LibreHardwareMonitor, scheduled task `OpenZoom Sensors`, one Windows prompt to install); set up from a standard account (with an administrator's password) the helper runs as the system; without any administrator password the app says so and everything else keeps working. Built; how the screen scales the fan and network values is not verified.
- **Tray (Windows):** notification-area icon, closing the window hides it there, only one copy runs, optional Start with Windows (per-user, starts hidden). The tray basics work on the owner's PC; the tray menu clicks and Start with Windows are not yet tested.
- **Linux:** a hidraw backend exists, written without a Linux machine; **not tested on real Linux** ([linux.md](linux.md)).
- **Settings:** UI scale (75 to 200 %), dark / light / system theme, default GIF speed, weather refresh and units (display only), screen clock sync, system monitor, startup options, resizable window. Built.
- Settings are saved outside the project, in `%APPDATA%\OpenZoom\settings.json`.

## Battery and sleep

| Feature | Status |
|---|---|
| Lights off after 1 minute idle on battery; any key, knob or cable wakes them | Tested on hardware (1-minute timers) |
| Screen, radio and processor deep sleep after 15 minutes idle on battery (1 to 240, set in the app) | Deep sleep tested with 1-minute timers; the release time is built, not yet hardware-tested |
| Sleep now: Fn+Caps (battery only): lights and screen off at once, processor sleeps after about 5 s | Tested on hardware before a later fix; the fix is built, not yet re-tested |
| Bottom light (underglow) own controls Fn+Shift+light keys, 4 modes | Built only, not tested on hardware |
| NKRO on by default, Fn+N toggle with LED feedback | Tested on hardware (owner 2026-12-07) |
| Win lock (Fn+Win) | Tested on hardware (owner 2026-12-07) |
| Win/Mac layout (Fn+Q / Fn+W held 5 s) | Built only, not tested on hardware |
| Factory reset (Fn+Left Shift+R held 5 s) | Built only, not tested on hardware |
| Idle yield: a short pause between scans after 10 seconds idle on battery, so the first key after idle is instant | Tested on hardware |
| Bluetooth wake from sleep | Tested on hardware (basic); the owner says it is similar to the original firmware |
| Charging status, low-battery warning, 80 % charge limit | Not done |
| Battery life | Not measured |

## Entering flash mode (DFU)

LShift+RShift+B (both Shift keys held). Tested on hardware. The DFU button under the PCB and Esc held while plugging in are built, not yet hardware-tested. Fn+RShift+R only restarts the keyboard (it is not a DFU key). See [flashing.md](flashing.md).

## Open source

- Our code is **GPL-3.0-or-later**. Files derived from QMK keep their own GPL headers.
- Based on QMK. The AT32F405 support it needs is an open QMK pull request, not yet merged upstream (see [development.md](development.md)).
- Screen protocol knowledge is credited to the zoom-sync project (MIT) in the [README](../README.md). Third-party list: [THIRD_PARTY.md](../THIRD_PARTY.md).
- Not affiliated with Meletrix. See [keybindings.md](keybindings.md) for every shortcut.
- Every firmware change is documented in [CHANGELOG.md](../CHANGELOG.md).

## Compared with the original firmware

Only points the project documents are listed. Other areas are not compared yet.

| Point | Original firmware | OpenZoom |
|---|---|---|
| Source code | Proprietary, closed | Open, GPL-3.0-or-later |
| Cable typing feel | Baseline | Owner: snappier (not measured) |
| 2.4 GHz latency | Baseline | Owner: same as the original (not measured with a tool) |
| 2.4 GHz pairing | Receiver needs unplug and replug | Same |
| Screen image or GIF from a PC | Phone app | PC app and command-line tool over Bluetooth |
| Wake from deep sleep on battery | Baseline | Owner: similar to the original |
| Weather and time on the screen | Not compared | Built, not yet hardware-tested |

## Known limits

- **Experimental**, tested on one keyboard only. Flashing carries a risk; keep a backup of your own image.
- **Untested on hardware:** the bottom light keys, Win/Mac layout hold, factory reset; the Linux PC app; tray menu clicks and Start with Windows; USB suspend and host wake, reconnect after a long sleep, Bluetooth battery reporting, long-term stability (days), battery life, and all subsystems running together.
- **Not done:** charging status, low-battery warning, 80 % charge limit, Fn+RShift+Del (the original keyboard's per-key screen display) is permanently not implemented (owner decision).
- **Screen:** one theme and one GIF at a time.
- **Settings:** keyboard settings saved from a VIA-style configurator or the PC app may reset after a reflash.
- **USB ID:** the keyboard still uses the original USB ID (5542:C987) until it gets its own ([usb-id.md](usb-id.md)).

Full per-feature test record: [testing.md](testing.md).
