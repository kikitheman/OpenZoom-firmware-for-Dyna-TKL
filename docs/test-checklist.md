# Test checklist: branch screen-smooth-themes-zfpb3g

Nothing here has been tried on a keyboard or on Windows. Tick what works; for a failure note the step, what you saw and the time
(the app's log has the time too: page **Logs and about**).

## Before you start
- [ ] Keep your flash backup at hand and know how to enter flash mode: [flashing.md](flashing.md).
- [ ] Get the builds: GitHub, **Actions > Release > Run workflow**, choose this branch, tag `v1.1.2-test`, leave **publish** off.
      Download `release-files` when it finishes (app, flasher, keyboard and screen firmware).
- [ ] For the battery command (step 5), flash the keyboard file built with `ZD_BATPROBE=yes` in place of the normal one.
      It is the same firmware plus that one command.

## 1. Flash
- [ ] Keyboard: flash with `Flash_OpenZoom.bat`. It ends with **DONE**, with no "syntax error" or "was unexpected" line.
- [ ] Screen: from a copy of this branch, app closed: `python tools/screenwrite.py <the openzoom_screen .bin>`.
- [ ] Start the new app. The keyboard connects, and keys, knob and lights work.

## 2. Screen
- [ ] Open the page menu with two or three different themes: the background follows the theme and the text is easy to read.
- [ ] With a Glass or Calm look on, change layer: the banner matches the look.
- [ ] Open the system pages with a theme that uses small text: no page is missing.
- [ ] A long text at the right edge leaves nothing behind when it gets shorter.
- [ ] Before any weather was ever sent, no "0 degrees" is shown (skip if weather is already set).
- [ ] Quit the app halfway through sending a theme, start it again and send a picture at once: the pages are not damaged.

## 3. Keys and lights
- [ ] Hold a combo or key override and change the advanced keys in the app: no key stays down.
- [ ] Record a long macro, switch to Bluetooth and play it at once: the first letters are there.
- [ ] Hold Shift while switching host (Fn+Z / X / C): the new host sees Shift held, and it ends when you let go.
- [ ] With a program's lighting on, press a lighting key: your own lighting changes and stays after the program closes.
- [ ] Edit lighting without saving, unplug and plug in: the edit is still in the app.
- [ ] SOCD: turn it on, change the mode, save, replug: the setting is kept.

## 4. App over Bluetooth
- [ ] Read the keymap several times, also right after waking the keyboard: every key is in its right place.
- [ ] Walk out of range while it is connected, come back: it connects again without restarting the app.
- [ ] Send a picture; press Cancel while it still says it is preparing: nothing is sent.
- [ ] Pairing: only Left+Right Ctrl and Left+Right Shift held 3 s opens it ([screen-bluetooth.md](screen-bluetooth.md)).

## 5. Battery
- [ ] Fn+Insert shows a level that fits; on battery it never goes up, on the cable never down.
- [ ] Rest the pointer on the tray icon: it shows the keyboard's level.
- [ ] Battery command: cable in, app closed, `python tools/batprobe.py 0 37` (then 1 to 4 in place of 0). On `OK`, switch to
      Bluetooth and see whether the computer shows 37 %. Working number: ____
- [ ] Full discharge when convenient: charge to full, use until it switches off, plug in. The app's Battery page then says
      **Calibrated**.

## 6. Sleep (leave these running)
- [ ] On battery, Bluetooth selected, the computer's Bluetooth **off**: wait 15 minutes. The keyboard is asleep, and a key wakes it.
- [ ] The same after pulling the cable while no computer is in reach.
- [ ] Note the level in the evening and the morning: evening ____ %, morning ____ %.
- [ ] After a long sleep, reconnect on each of Bluetooth 1, 2, 3 and 2.4 GHz.
- [ ] Put the computer to sleep with the cable in, wake it with a key.

## 7. App
- [ ] Turn live data off and on quickly: the screen values keep updating.
- [ ] Change Windows' sound output while audio lights run: they keep moving.
- [ ] Type one city and then another quickly: the page shows the second.
