# OpenZoom quick start

Short guide to using the keyboard with OpenZoom (Meletrix Zoom TKL Dyna). OpenZoom is experimental and unofficial. Things marked
**[not tested on hardware]** are in the firmware but have not been tried on a real keyboard yet. Full details: [user-guide.md](user-guide.md),
all keys: [keybindings.md](keybindings.md), printable key sheet: [OpenZoom_TKL_Dyna_Key_Manual.pdf](OpenZoom_TKL_Dyna_Key_Manual.pdf).

"Fn" is the key left of Right Ctrl. Hold it while you press the second key.

## Connection modes

| Keys | What it does |
|---|---|
| Fn+Z / Fn+X / Fn+C | Switch to Bluetooth device 1 / 2 / 3. Hold 3 seconds to pair a new device. |
| Fn+V | Switch to the 2.4 GHz receiver. Hold 3 seconds to pair, then unplug and replug the receiver. |
| Fn+Space | Use the USB cable only. |

- The key of the chosen device (Z, X, C or V) flashes green while it connects and fast blue while it pairs.
- Plug in the cable and the keyboard uses USB. Unplug it and it goes back to the last wireless device.
- Let go of all keys before you plug in the cable while on 2.4 GHz, or a key can get stuck ([known limitations](user-guide.md#known-limitations)).

## Layers and special keys

Layer 0 is the normal layout. Holding Fn gives layer 1 (the keys above, lighting, screen and media keys). Holding Fn and Right Shift gives
layer 2 (restart). Every key can be changed in the PC app (Keyboard tab, USB cable) or with VIA-compatible tools.

- Fn+N: N-key rollover on / off (the N key flashes green or red).
- Fn+Win: lock / unlock the Windows key.
- Fn+F7 / F8 / F9: previous / play-pause / next. Fn+F10 / F11 / F12: mute / volume down / volume up.
- Fn+Caps: sleep now (on battery). Fn+RShift+Esc: restart the keyboard.
- Fn+Left Shift+R held 5 seconds: factory reset **[not tested on hardware]**. It clears all saved settings.

## Knob

Turn = volume, press = play / pause. Hold **Ctrl** and turn to move around the screen (pages and menu) without changing the volume.

## Lighting

| Keys | What it does |
|---|---|
| Fn+Up / Fn+Down | Brightness up / down |
| Fn+\ | Lights on / off **[not tested on hardware]** |
| Fn+] | Next effect |
| Fn+Left / Fn+Right, Fn+P / Fn+;, Fn+[ / Fn+' | Effect speed, hue, saturation **[not tested on hardware]** |
| Fn+Shift + the same keys | The 8 lights under the keyboard instead **[not tested on hardware]** |
| Fn+Insert (hold) | Shows the battery on the number row: keys 1 to 0 = 10% to 100%. Red at 20% or less, blue while charging. |

More effects and per-key colours are in the PC app (Keyboard tab, Lighting): [lighting.md](lighting.md).

## Screen

- Fn+Del turns the screen on and off.
- Ctrl + turn the knob (or Fn+PgDn / Fn+PgUp) changes the page: status, picture, then the other pages. [not tested on hardware]
- Fn+F3 / Fn+F4: screen dimmer / brighter (OpenZoom screen firmware only).
- Fn+F5 stopwatch start / pause, Fn+F6 25-minute Pomodoro timer, Fn+Home reset the timer **[not tested on hardware]**.

**Screen menu** **[not tested on hardware]**: press Fn+Enter on a page (not on the picture page). Move with Ctrl + knob or Fn+PgUp / Fn+PgDn, change the
highlighted item with Fn+Enter, leave with Fn+Esc. Items: Brightness (100, 75, 50, 25, 10 %), Layer banner on / off, Battery banner on / off,
Stopwatch, Pet page on / off, Close. The menu closes by itself after 12 seconds. The choices are forgotten when the screen loses power.

**Notifications:** on the notifications page, Fn+Enter opens the newest one. Ctrl + knob (or Fn+PgUp / Fn+PgDn) goes through them one by one,
Fn+Esc goes back (it also goes back by itself after a minute). This needs "App and sender" or "App, sender and message" in the app.

## PC app: Theme tab

The Theme tab changes how the screen looks. Pick a look, choose which pages are on, and what the free places on the main page show.

- **Screen font:** Ubuntu (default), each look's own font, the old pixel letters, or a font file of your own. It is stored in the theme **[not yet seen on the screen]**.
- **Notifications page:** show app names only (default), app and sender, or app, sender and message. You can leave out apps. The texts go to the screen only and are not saved.
- **Brightness:** slider for the screen backlight.

Details: [screen-themes.md](screen-themes.md), [screen-features.md](screen-features.md).

## Update screen firmware button

The screen has its own firmware, separate from the keyboard. Theme tab, **Update screen firmware...** downloads the newest release, checks it, and writes it
to the screen module. The app tells you each step: you take the top half of the keyboard off (this disconnects the screen), put it back on
within 2 minutes, and wait. If the module runs another firmware, the app saves a backup first. Do not unplug the USB cable during the write.
**[tested on hardware: one unit, Windows, release rc.7]** Read [screen-update.md](screen-update.md) first.

## Battery and sleep

- On battery the lights go off after 1 minute without typing. After 10 minutes the screen, radio and processor go to deep sleep. Any key wakes the keyboard.
- Fn+Caps sleeps at once. USB power keeps the keyboard awake.
- Check the level with Fn+Insert. Charging status on the screen and a low-battery warning are not done yet (a low-battery banner exists on the screen **[not tested on hardware]**).
- Wake after a long sleep, battery life and Bluetooth battery reporting to the computer are not yet tested.

## Updating the keyboard firmware

Settings > Update firmware in the PC app, or [flashing.md](flashing.md). Flash mode: hold both Shift keys and press B. Keep a backup of your own firmware first.
