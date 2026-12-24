# Qt interface: real-hardware test checklist

The Qt Quick interface (`pc-app/openzoom_qt`, see [gpu-ui.md](gpu-ui.md)) has so far been tested **only with fake keyboard/screen links
and offscreen renders**. This list is for the owner's Meletrix Zoom TKL Dyna and screen. Work top to bottom: the tiers go from
harmless to risky. Stop at the first tier you are not comfortable with. Status tags as in [testing.md](testing.md): everything here
starts as **[built]**; an item becomes **[HW]** only after you tick pass, with the date.

Mark each item `[x] pass` or `[x] fail` and write what you saw in the Notes line.

## 0. Prerequisites and starting it

- Windows PC, keyboard on its USB cable, screen module attached (top half on).
- From source: in `pc-app`, `pip install -r requirements-qt.txt`, then `python -m openzoom_qt`.
  Packaged: run `OpenZoomQt.exe` from the build folder (no install; about 186 MB folder).
- Close the classic app first (both would fight over the keyboard's USB link).
- Have a recovery path ready before Tier 3: the release zip with the flasher (`Flash_OpenZoom.bat`, [flashing.md](flashing.md)),
  a settings backup file, and for the screen the notes in [screen-update.md](screen-update.md).
- **Back to the classic app:** close the Qt window (tray icon > Quit, or the window close button if close-to-tray is off), then
  double-click `run_openzoom.bat` in `pc-app`. Nothing the Qt app stores blocks the classic one: both read the same settings.

## Tier 0: look only (no keyboard needed, unplug it or leave it unconnected)

1. [ ] **Start.** Window opens in about a second, no error text in the console. Expected: menu with five areas, the first one open. [ ] pass / [ ] fail. Notes: ______
2. [ ] **Pages.** Open every area and every page (21). Expected: no blank pages, no crash; a page that needs the keyboard
   says so in one line at the top. [ ] pass / [ ] fail. Notes: ______
3. [ ] **Smoothness and scaling.** Resize the window; try Windows display scaling 125 % / 150 % if you use it. Expected: nothing
   cut off, no stutter. (gpu-ui.md lists this as not yet checked.) [ ] pass / [ ] fail. Notes: ______
4. [ ] **Appearance.** Change the accent colour and light/dark/system: applies at once. Change "Size of everything": a "Restart the app"
   button appears; restart; the size is applied. Do **not** press "Reset to defaults" (Logs and about) yet. [ ] pass / [ ] fail. Notes: ______
5. [ ] **Tray.** Close the window: app goes to the tray; tray icon reopens it; starting a second copy shows the first one instead.
   [ ] pass / [ ] fail. Notes: ______

## Tier 1: read only, keyboard connected (nothing is written)

6. [ ] **Connect.** Connection page, press "Connect". Expected: green dot bottom left, "This app uses" shows the link and the firmware,
   button turns to "Connected". Unplug the cable and press again: "Not found", no crash. Re-plug, connect again. [ ] pass / [ ] fail. Notes: ______
7. [ ] **Auto connect.** Restart the app with the keyboard plugged in: it connects without a click (if the setting is on). [ ] pass / [ ] fail. Notes: ______
8. [ ] **Keymap shown.** Keymap page: the drawing matches your layout; the layer buttons list the real layer count; click a key
   and the panel beside it describes it; compare 3 keys with what you know. Switch layers. Do **not** click a code in the list yet.
   [ ] pass / [ ] fail. Notes: ______
9. [ ] **Key lights > Per layer:** shows the lighting per layer stored in the keyboard. Change nothing. [ ] pass / [ ] fail. Notes: ______
10. [ ] **Other pages show data:** Key lights, Macros, Advanced keys, Games, Speed, Brightness and sleep, Battery, Switch health. Change nothing. [ ] pass / [ ] fail. Notes: ______
11. [ ] **Typing still works** with the app open and connected (no lag, no stuck keys). [ ] pass / [ ] fail. Notes: ______
12. [ ] **Screen pages, read only:** the row Weather opens and shows the city; "Clock from this PC > Set" is fine to try only after Tier 2 starts. [ ] pass / [ ] fail. Notes: ______

## Tier 2: reversible writes (each can be undone; know the way back first)

13. [ ] **Lighting, not saved.** Key lights: change Effect, Brightness, Hue. Expected: the keyboard lights change at once and the bar at
    the bottom names what is not saved. Press **Undo**: the old lighting returns. [ ] pass / [ ] fail. Notes: ______
14. [ ] **Lighting saved.** Set it back to your usual look, press **Save to keyboard**. Expected: message ok, the bar goes away; after unplug/re-plug
    it stays. Undo: change it again and save. [ ] pass / [ ] fail. Notes: ______
15. [ ] **Keymap edit and undo.** Pick a harmless key on a spare layer (not layer 0 if you can avoid it), click a code, note
    the old value first. Expected: the key label changes and the key types the new code. Undo: **Put back** in the panel beside the drawing. Never use
    "Write it anyway" (QMK system codes can restart or erase settings). [ ] pass / [ ] fail. Notes: ______
16. [ ] **Per-key colours.** Key lights > Single keys: set one key colour; it shows on the keyboard; set it back. [ ] pass / [ ] fail. Notes: ______
17. [ ] **Screen pages:** Clock from this PC > Set, and Weather > Send. Expected: screen shows the time / weather
    within a few seconds. Needs internet for the city lookup. [ ] pass / [ ] fail. Notes: ______
18. [ ] **Theme preview and send.** Screen theme: change a colour or preset; the preview image updates; "Send theme to screen" (the
    button turns into a progress bar). Expected: the screen shows the new look. Undo: "Back to default". [ ] pass / [ ] fail. Notes: ______
19. [ ] **Screen brightness** (Brightness and sleep): move the Screen slider, then "Read". Expected: the screen dims
    and the read value matches. Needs the OpenZoom screen firmware. Undo: slide back (or Fn+F3 / Fn+F4). [ ] pass / [ ] fail. Notes: ______
20. [ ] **GIF upload.** Picture or GIF: "Choose a file...", the preview animates, pick fit mode and compression, press "Upload to keyboard"
    (button becomes a progress bar; "Cancel" stops it). Expected: the picture shows on the screen, Details lists the steps.
    On the OpenZoom screen firmware it goes over USB; on the stock one over Bluetooth. Undo: upload another picture, or Screen theme > Theme file > Back to default.
    [ ] pass / [ ] fail. Notes: ______
21. [ ] **Live feed / system monitor** (Screen pages): switch on, values appear on the screen about
    once a second; switch off. Typing must stay smooth. [ ] pass / [ ] fail. Notes: ______
22. [ ] **Times and speed** (Brightness and sleep, Speed): change one time (for example lights off), Save to keyboard, check it
    works, set it back and save. Avoid changing debounce mode unless you can type to test it. [ ] pass / [ ] fail. Notes: ______

## Tier 3: risky flows (can leave the keyboard or screen unusable if interrupted)

**Only do these on purpose, on the USB cable, with a charged PC, nothing else touching the keyboard, and a known way back
(release flasher zip, settings backup, DFU access).** Never unplug, close the app or sleep the PC during a write. If anything looks
wrong, stop and read [flashing.md](flashing.md) before trying again. These use hold-to-confirm buttons: keep the button held
until the fill completes.

23. [ ] **Save settings backup (do this first).** Backup and history > "Save...". Expected: a file is written;
    keep it somewhere safe. It holds everything you set on the keyboard (not the screen, the battery log or switch health).
    [ ] pass / [ ] fail. Notes: ______
24. [ ] **Restore settings.** "Choose..." pick that file, hold "Restore". Expected: values come back, keyboard
    keeps working. Best tested after a harmless change (item 14 or 22) so you can see it revert. [ ] pass / [ ] fail. Notes: ______
25. [ ] **Reset keymap to firmware defaults** (Backup and history, hold button). Wipes your keymap edits: only after item 23. Restore with item 24. [ ] pass / [ ] fail. Notes: ______
26. [ ] **Flash mode** (Recovery, hold). Expected: keyboard stops typing and appears as device 2E3C:DF11; re-plug the cable to
    return to normal (or flash). Do this only to confirm you can get in and out. [ ] pass / [ ] fail. Notes: ______
27. [ ] **Keyboard firmware update** (Updates, first part). "Check for a new version", "Download and check" (shows file name
    and SHA-256; compare with the release page), then hold "Hold to update to <tag>". Expected: a settings file is saved, the update runs, the keyboard comes
    back with the new version. Failure mode: keyboard stays in DFU; recover with `Flash_OpenZoom.bat` from the release zip.
    [ ] pass / [ ] fail. Notes: ______
28. [ ] **Screen firmware write** (Updates, second part; [screen-update.md](screen-update.md)). Needs a keyboard firmware that supports it
    (the page says so; update the keyboard first). "Check for a new version", "Download and check", then follow exactly what the
    page shows: (1) keep the keyboard on its USB cable and close other programs that use the screen; (2) hold "Hold to write
    <tag>"; the screen restarts by itself; (3) only if the page asks, take the top half off and put it back on within 2 minutes.
    Wait until it says Done. Watch the numbered steps and the percentage; reading takes 30 to 40 s. A copy of a non-OpenZoom
    firmware is saved first ("Open backup folder"): **keep that file, never publish it.** Expected end: screen restarts with the
    new firmware. If it fails halfway the screen stays dark but the boot ROM survives: repeat the whole procedure. "Cancel the write"
    exists but a half-finished write is the risky state; do not use it casually. Closing the app asks for confirmation during a
    write: answer no. [ ] pass / [ ] fail. Notes: ______
29. [ ] **Logs and about > Reset to defaults** (hold) resets the app's own settings only. [ ] pass / [ ] fail. Notes: ______

## What to send back

- For each item: number, pass/fail, one line of what you saw. Screenshots of any red message help.
- **Error text:** red notices on a panel (select and copy the text, or screenshot). **Logs and about**
  holds the upload steps and errors; copy it all.
- **Console output:** start from a terminal with `python -m openzoom_qt` and copy everything printed (it also names the graphics
  API and first-frame time). For the exe, run it from a terminal to see the same.
- Windows version, display scaling, Python or exe, firmware version of the keyboard (Connection page) and whether the
  screen runs OpenZoom or the stock firmware.
- Item 28: also the file list in the `OpenZoom\backups` folder (names and sizes only, not the files).
- If the keyboard stopped responding: say which item you were on and what the lights and screen did, before re-plugging.
