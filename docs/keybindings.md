# Key bindings reference

Source of truth: `firmware/qmk/keyboards/meletrix/zoom_dyna/keymaps/default/keymap.c`, `zd_keys.c`, `zoom_dyna.c`
and `wireless.c`. If this page and the code disagree, the code is right; please open an issue.

Tags: **[HW]** tested on the owner's keyboard (basic use, nothing is fully verified), **[built]** in the firmware and
compiled, but not recorded as tested on hardware. See [testing.md](testing.md).

"Fn" is the key left of Right Ctrl (layer 1, `MO(1)`). "Fn+RShift" means holding Fn and either Right Shift cell: that
also turns on layer 2, which is stacked on layer 1, so every key that layer 2 does not define behaves as on layer 1
(and layer 1 falls back to layer 0). Key names below are the base-layer labels at each position.

## Layer 0 (base)

A standard TKL layout: Esc, F1 to F13, Print Screen, Scroll Lock, the usual blocks. Differences from a plain TKL:

| Keys | Action | Notes |
|---|---|---|
| Space (three switches) | Space | All three send Space; the PC app can rebind them separately (VIA "Split Space") **[HW]** |
| Left Shift (two cells), Right Shift (two cells), Backspace (two cells) | Same key | The second cell of each is the split position; rebindable |
| Caps Lock | Caps Lock | The Caps Lock LED lights white while Caps Lock is on **[HW]** |
| Knob turn | Volume down / up | Encoder map, layer 0 **[built]** |
| Knob press | Play / pause | Matrix cell (5,10) **[built]** |

## Connection and pairing (hold Fn)

| Keys | Action | Notes |
|---|---|---|
| Fn+Z, Fn+X, Fn+C | Bluetooth host 1, 2, 3 | Tap = switch to that host and reconnect. Hold 3 s = start pairing (the pairing starts when the 3 s are up, even if you are still holding). The key flashes fast blue while pairing. **[HW]** basic |
| Fn+V | 2.4 GHz receiver | Tap = switch. Hold 3 s = pair, then unplug and replug the receiver (the original firmware needs this too). **[HW]** basic |
| Fn+Space | USB cable only | Selects the cable, even with no cable plugged in; the last wireless host stays saved. **[HW]** |

Link lights: the key of the selected host (Z, X, C or V) flashes green while the radio is connecting and flashes fast blue
while pairing; once connected it goes back to its normal colour. **[HW]** partly.
Plugging in the cable switches to USB; unplugging switches to the last wireless host **[HW]**.

## Screen menu and knob (hold Fn)

| Keys | Action | Notes |
|---|---|---|
| Fn+Del | Screen on / off | Saved. Fn+RShift+Del does the same (layer 2 does not define Del). **[HW]** |
| Fn + knob turn | Menu up (counter-clockwise) / down (clockwise); no volume change. Rebindable (the knob on layer 1). Was Ctrl + knob from 2026-12-08 to 2026-12-24 | **[HW]** basic |
| Fn + knob press | Select, when you let go | **[HW]** basic |
| Fn + knob, held 0.3 s | Back; held on to 1.2 s: the home page | **[built]** |
| Fn+Backspace or Fn+Esc, held for half a second | Straight to the home page. Needs the new screen firmware; an older one only goes back | **[built]** |
| Fn+Enter | Select | **[HW]** |
| Fn+PgUp | Menu down; held: on and on, from the last page to the first | **[HW]** basic; held too |
| Fn+PgDn | Menu up; held: on and on, from the first page to the last | **[HW]** basic; held too |
| Fn+Esc | Back | **[HW]** |
| Fn+Backspace | Back / leave the submenu (either Backspace cell; same command as Fn+Esc) | **[HW]** (K1) |
| Fn+RShift+Enter | Back | Keymap comment: "to be checked on hardware" **[built]** |

Fn+RShift+Del is intentionally not a separate function (the original keyboard's per-key screen display is not implemented).

## Lighting (hold Fn)

| Keys | Action | Notes |
|---|---|---|
| Fn+Up / Fn+Down | RGB brightness up / down | **[HW]** basic |
| Fn+Right / Fn+Left | RGB effect speed up / down | **[built]** |
| Fn+\ | RGB on / off | **[built]** |
| Fn+] | Next RGB effect | **[built]** (effect changes were tested basic, see R1 in testing.md) |
| Fn+P / Fn+; | Hue up / down | **[built]** |
| Fn+[ / Fn+' | Saturation up / down | **[built]** |
| Fn+Insert | Battery level on the number row while held | Keys 1 to 0 are 10 % each. Red at 20 % or less, green otherwise, blue while charging, white if the level is not known yet. Works with the lights off (only the battery keys light up). Fn+Insert **[HW]** (R3); the lights-off case was not recorded separately. The earlier key for this was Fn+Backspace |

Bottom light (the 8 underglow LEDs, 92 to 99): hold Fn **and a Shift key** while pressing the same lighting keys. The code
accepts either Left or Right Shift (the keymap comment says Left Shift only). Without a Shift key the lighting keys
control the main lights. All **[built]**.

| Keys | Action | Notes |
|---|---|---|
| Fn+Shift+Up / Down | Bottom light brightness + / - | |
| Fn+Shift+Right / Left | Bottom light speed + / - | |
| Fn+Shift+\ | Bottom light on / off | Off = the 8 LEDs black in every mode |
| Fn+Shift+] | Bottom light mode | 0 follow (default: the LEDs show what the main effect or the per-key colours give them), 1 solid, 2 breathing, 3 rainbow, then 0 again |
| Fn+Shift+P / ; | Bottom light hue + / - | Leaves "follow" for "solid" so the change is visible |
| Fn+Shift+[ / ' | Bottom light saturation + / - | Same |

The bottom light settings are saved after about 2 s without typing.

## Battery and sleep

| Keys | Action | Notes |
|---|---|---|
| Fn+Caps | Sleep now | Battery only; any other key cancels or wakes. **[HW]** before a later fix; the fix is **[built]** |

Removed 2026-12-07: the Space+Z / Space+X sleep-time choice while plugging in the cable. Removed at the owner's request after a hardware test (a key held during plug-in is repeated by the computer; that repeat also happens without this function). The times are set in the PC app now: Lights > Brightness and sleep, and Preferences > Battery (deep sleep, 15 minutes by default).

## System and special keys

| Keys | Action | Notes |
|---|---|---|
| Fn+N | NKRO on / off | On by default and after a factory reset. The N key flashes green (now on) or red (now off) for 0.5 s. Saved by QMK. Same as LShift+RShift+N. **[HW]** (K2); whether more than 6 keys arrive over Bluetooth or 2.4 GHz is untested |
| Fn+Win | Windows key lock on / off | QMK `GU_TOGG`, saved. **[HW]** (K3) |
| Fn+G | Game mode on / off | The G key flashes green (on) or red (off) for 0.5 s. Overrides what the PC app chose until another program comes to the front. See [game-mode.md](game-mode.md). **[HW]** basic |
| Fn+A | Auto-correct on / off | A flashes green (on) or red (off). Needs words from the PC app first. An update gives this key only if you had nothing on it. See [autocorrect.md](autocorrect.md). **[built]** |
| Fn+B | Lock the keyboard | Red lights; hold both Shift keys for 1 s to unlock. See [cat-mode.md](cat-mode.md). **[built]** |
| Fn+M | Save what you just typed as macro 15 | Off until switched on in the app (Macros page). M flashes green (saved) or red (off, nothing to save, no room, or your own macro is there). See [macros.md](macros.md). **[HW]** basic |
| Fn+, | Play macro 15 | **[built]** |
| Fn+J | Smooth steering on / off | Cable only; does something once the Xbox controller is switched on in the PC app. Same flash on the J key. See [smooth-steering.md](smooth-steering.md). **[built]** |
| Fn+Q held 5 s | Windows layout | Alt and GUI not swapped. Saved. Released earlier: a plain `q` is typed on release. **[built]** |
| Fn+W held 5 s | Mac layout | Left and Right Alt swapped with GUI. Saved. Released earlier: a plain `w` is typed on release. **[built]** |
| Fn+Left Shift+R held 5 s | Factory reset | The R key flashes red while held; release Left Shift to abort. Clears the whole settings EEPROM (VIA keymap and macros, RGB settings, per-key colours, bottom light, sleep time, saved weather, saved wireless channel and mode, NKRO, Win lock, Win/Mac layout, screen on/off), then restarts. Does **not** clear Bluetooth bonds (kept in the radio module), the 2.4 GHz pairing, anything stored in the screen module (images, GIFs) or the bootloader. Fn+R without Left Shift types a plain `r`. **[built]** |
| Fn+RShift+R | Restart the keyboard | `QK_REBOOT`, does not enter flash mode. **[built]** |
| Fn+RShift+Esc | Restart the keyboard | Same; use it when the keyboard seems stuck on battery. **[built]** |
| Fn+F1 / Fn+F2 | Display brightness down / up (consumer keys sent to the PC, not the keyboard screen) | What happens depends on the computer. **[built]** |
| Fn+F3 / Fn+F4 | Keyboard screen backlight dimmer / brighter, steps of 5 % (100 down to 5); hold to keep going | Only with the OpenZoom screen firmware; before, these keys typed F3 / F4 (they were transparent on the Fn layer). The level is kept and sent again after the screen wakes. **[built]** |
| Fn+F7 / F8 / F9 | Previous track / play-pause / next track | **[built]** |
| Fn+F10 / F11 / F12 | Mute / volume down / volume up | **[built]** |

## Entering flash mode (DFU)

The keyboard then shows as USB `2E3C:DF11`. Steps and recovery: [flashing.md](flashing.md).

| Way in | Notes |
|---|---|
| Left Shift + Right Shift + B | QMK Command. Works only while both Shift keys are physically held. **[HW]** |
| Hold Esc while plugging in the cable | Bootmagic. With a battery connected, unplugging may not restart the board. **[built]** |
| DFU button under the PCB | Hold it, then plug in USB. **[built]** |

Fn+RShift+R used to enter DFU in early builds; it now restarts the keyboard.

## Knob summary

| State | Turn | Press |
|---|---|---|
| Normal (layer 0) | Volume down / up | Play / pause |
| Fn held (layer 1) | Page menu of the screen up / down (no volume change) | Select; held: back, held on: home page |

## Rebinding keys

The PC app's Keymap page and any VIA-compatible tool can rebind keys. A keymap saved in the keyboard replaces
the built-in one, so the table above describes the default keymap only. A firmware update keeps your
keymap and macros when they were saved by v1.0.0 or newer **[built]**; updating from an older version resets them once. Mouse keys are disabled in the firmware.
