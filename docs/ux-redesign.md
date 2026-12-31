# App redesign: audit, new structure, plan

Status: **built (steps 1 to 10), tested with a stand-in keyboard only; not yet tried on the real one.** Its window was replaced by [the keyboard in the middle](ux-keyboard-first.md) and removed in version 1.1; the file names below are history, the list of functions still counts (`tools/ux_coverage.py`). Sections 0 and 1 describe the app before. It covers the Qt app (`pc-app/openzoom_qt/`); the old tkinter app is deprecated and left alone.
Clickable mockup: [ux/prototype.html](ux/prototype.html) (open it in a browser; example data only).

Labels: **[code]** = read in this repository. **[inferred]** = taken from the brief or the hardware, not found in the code.

![Keymap page](images/ux/keymap.png)

## 0. Facts that change the brief

| The brief says | What the code says |
|---|---|
| HID / WebHID / serial bridges | Raw HID over the cable (`openzoom_app/hid_win.py`, `hid_linux.py`), or the same reports through **the screen's own Bluetooth** (`ble_feed.py`, class `ViaOverRadio`). No WebHID or serial in the app [code] |
| Features disabled over BLE / 2.4G | Two links are easily mixed up. **Typing** goes over cable, Bluetooth 1 to 3 or 2.4 GHz. **The app** talks over the cable or the screen's Bluetooth, never over the 2.4 GHz receiver. Warnings must follow the app's link [code] |
| 8K wired, 4K on 2.4G | The cable rate is a setting: 1000, 2000, 4000, 8000 Hz (`via.py`, `USB_RATES`) [code]. A 4K wireless rate is not in the code and cannot be set [inferred] |
| Top grille and bottom ambient zones | 92 key LEDs plus 8 case LEDs: three at the front by the arrows (F1 to F3), five in the case corner (C1 to C5) (`perkey.py`) [code]. No top grille zone was found: not drawn |
| Hot-swappable knob layouts | One knob: press, left, right (`kbd_layout.py`, `KNOB_CELL`, `ENC_CELLS`) [code]. Other modules: [inferred], so the design only shows what the keyboard reports |
| VIA JSON import / export | The app's file is its own format, `openzoom-settings` (`backup.py`). `via.json` only describes the board to VIA. Importing VIA layouts would be a new feature |
| Unsaved keymap states | A key change is written and read back at once (`kbdbridge.assign`). There is nothing unsaved. The useful states are "changed since you opened the app" and "put back" |
| Switching the connection in the app | Not possible: it is done with Fn+Z, X, C, V and Space. The page explains the keys and does not pretend to have a switch |

## 1. Audit

### Where things are today

| Page | File (`openzoom_qt/qml/`) | Bridge | Holds |
|---|---|---|---|
| GIF Upload | `PageGif.qml` | `gifbridge.py` | Picture, fit, compression, speed, upload, log |
| Keyboard, 14 tabs | `PageKeyboard.qml` | `kbdbridge.py` | Connect button, health warning, tab strip |
| - Keymap | `KeymapPanel.qml`, `HistoryCard.qml` | `kbdbridge.py`, `smartbridge.py` | Layers, board shape, codes, two jobs, earlier keymaps, reset |
| - Lighting / Layers / Per Key RGB | `LightingPanel.qml`, `LayerLightPanel.qml`, `PerKeyPanel.qml` | `kbdbridge.py` | Effect; effect per layer; colour per LED |
| - Macros / Advanced keys / SOCD | `MacrosPanel.qml`, `ExtrasPanel.qml`, `SocdPanel.qml` | `kbdbridge.py` | Macros; tap dance, combos, overrides; key pairs |
| - Smart keys / Switch health | `SmartPanel.qml`, `HealthPanel.qml` | `smartbridge.py` | Cat mode, save what you typed, Mod-Tap; wear and use |
| - Games / Battery | `GamesPanel.qml`, `BatteryPanel.qml` | `gamebridge.py` | Game mode, steering; level and history |
| - Program profiles | `ProfilesPanel.qml` | `services.py` | Keys and lights per program |
| - Keyboard settings / Firmware update | `KeyboardSettingsPanel.qml`, `UpdatePanel.qml` | `kbdbridge.py`, `updatebridge.py` | Rate, debounce, sleep, backup, flash mode; both firmwares |
| Screen | `PageScreen.qml` | `backend.py`, `services.py`, `themebridge.py` | Weather, clock, live data, now playing, notifications, timers, brightness |
| Screen Theme | `PageTheme.qml` | `themebridge.py` | Pages shown, look, fonts, layout, files, pairing, screen firmware notice |
| Settings | `PageSettings.qml` | `backend.py` | App look, startup, but also clock, weather and system monitor |

### Misplaced, most confusing first

1. **One screen page is set in up to four places.** The system monitor: Screen Theme has a switch for the screen's own page (`bp_system`), Screen has another for one drawn into the theme (`page_system`); its colours are under Screen Theme, its sending, interval and sensors under Settings. Someone who asks "why is it empty?" has to know all of them.
2. **Fourteen tabs in a strip that scrolls sideways** (`PageKeyboard.qml`, `tabs`). At the normal window size a third of them is out of sight, among them Firmware update and Keyboard settings.
3. **"When does it switch off?" is under Keyboard settings.** Screen off, lights off and Bluetooth dim sit between polling rate and debounce, while screen brightness is at the bottom of the Screen page.
4. **Key lights are split over four tabs**, and a fifth control ("theme's accent colour") is in Screen extras.
5. **Pairing Bluetooth is at the bottom of Screen Theme**, although it decides whether the app reaches the keyboard at all without a cable.
6. **SOCD is apart from Games**, and the Games text has to send people to "the SOCD tab".
7. **Weather and clock settings exist twice**: city and sync on the Screen page (and a second city field, `x_city`), interval and units under Settings.
8. **Firmware update hides in Keyboard**, together with the *screen's* firmware; other pages jump there through a tab title and a page number.

### Problems that are not about layout

| Found | Why it matters |
|---|---|
| **A settings backup leaves out more than it says.** `make_backup` keeps the keymap, knob, board shape, lighting effect and keyboard settings. Macros, SOCD, advanced keys, lights per layer and the game, steering and smart settings are missing. The card names only per-key colours and the screen as missing | Someone can lose macros they believe are saved. **Done** (24 Dec 2026, not yet tried on the real keyboard) |
| **Updating the keyboard makes no backup** (`updatebridge.kbFlash`) | The riskiest button has no safety net. **Done**: the settings are saved to a file first, or nothing is flashed |
| **Five ways of saving.** At once (Keymap, Smart keys); live but lost without Save (Lighting, Layers); own Save button (Macros, Advanced keys, SOCD, Keyboard settings); own autosave, on (Per Key RGB); global autosave, off, for three tabs only | Nobody can tell what is kept |
| **Two texts are out of date.** "weather needs the cable" (`PageSettings.qml`) and "needs the USB cable" for live values (`PageScreen.qml`), although both go over Bluetooth now (`backend.sendWeather`, `ble_feed.py`) | People do not try what works |
| Pages are numbers (`win.page`, `qt_last_page`, limit 0 to 4) and tabs are matched by their title | Any reorder breaks links and about 40 lines in the tests |

## 2. New structure

Five areas, always visible at the left; the open one shows its pages below it. 21 pages, no tab strip. The line "By Athomix" stays under the name.

| Area | Pages |
|---|---|
| Layout & Keys | Keymap, Macros, Advanced keys, Programs, Key lock |
| Display & Lighting | Screen theme, Screen pages, Picture or GIF, Key lights, Brightness and sleep |
| Performance & Connection | Connection, Speed, Games, Battery, Switch health |
| Firmware & Storage | Updates, Backup and history, Recovery |
| App Preferences | Appearance, Startup, Logs and about |

### Migration table

Nothing is dropped. "Touches" names the calls and settings that move along unchanged.

| Now | New place | Why | Touches |
|---|---|---|---|
| Keyboard > Connect card | Connection, and the device line in the menu | It is a state, not a step before every tab | `kbd.connect`, `kbd.info`, `kbd.connected` |
| Keyboard > Keymap | Keymap | - | `kbd.keys`, `kbd.assign`, `kbd.codes`, `kbd.describe`, `kbd.parseCode`, `kbd.isRisky`, `smart.twoJobs`, `smart.holds` |
| - split keys, ISO Enter | Keymap > Board shape | Set once, then never again | `kbd.option`, `kbd.setOption`, `kbd.optionNames` |
| - Earlier keymaps | Backup and history; short list in Keymap > Changes | It is a backup, but wanted right after a mistake | `smart.versions`, `smart.changesBack`, `smart.restoreVersion` |
| - Reset keymap | Backup and history | Away from daily work | `kbd.resetKeymap` |
| Keyboard > Macros | Macros | - | `kbd.macroText`, `kbd.setMacroText`, `kbd.macroSave`, `kbd.macroLoad`, `kbd.macroRefresh` |
| Smart keys > Save what you just typed | Macros | It makes a macro. Off at first | `smart.set` (`retro`, `retro_s`, `retro_slot`) |
| Keyboard > Advanced keys | Advanced keys | - | `kbd.extraRow`, `kbd.setExtra`, `kbd.extrasSave`, `kbd.extrasLoad` |
| Smart keys > Two jobs | Advanced keys (made on Keymap, inspector) | Same kind as tap dance | `smart.set` (`tap`), `smart.tapKeys`, `smart.forgetTaps` |
| Keyboard > Program profiles | Programs | "Keys for this program" | `services.profiles`, `services.setProfileSwitches`, `services.addProgram`, `services.removeProgram`, `services.addRule`, `services.removeRule`, `services.setProgramLight`, `services.detectProgram` |
| Smart keys > Cat mode | Key lock | One idea: stop the keys | `smart.set` (`cat`), `smart.lock`, `smart.readLock` |
| Screen Theme > look, colours, clock, fonts, layout | Screen theme | - | `themeModel.set`, `themeModel.applyPreset`, `themeModel.undoThemeChanges`, `themeModel.setSpot`, `themeModel.setFont`, `themeModel.setFontFile`, `themeModel.setScreenFont`, `themeModel.setScreenFontFile`, `themeModel.setQuality`, `themeModel.setState`, `themeModel.setPlaying`, `themeModel.setPreviewShown`, `themeModel.layoutSelect`, `themeModel.layoutEdit`, `themeModel.layoutReset`, `themeModel.layoutPress`, `themeModel.layoutDrag`, `themeModel.layoutRelease`, `themeModel.send` |
| - theme files, back to default | Screen theme > Theme file (closed) | Rare | `themeModel.saveTheme`, `themeModel.loadTheme`, `themeModel.exportThemeFile`, `themeModel.importThemeFile`, `themeModel.resetDefault` |
| - Pages on the screen, spectrum and monitor colours | Screen pages, inside each page's row | One page, one place | `themeModel.set` (`bp_*`), `themeModel.setSpectrumSet`, `themeModel.setSysSet` |
| - Pair over Bluetooth, use Bluetooth | Connection | It is about reaching the keyboard | `updater.pairBluetooth`, `screen_bluetooth` |
| - Screen firmware notice | Updates | - | `themeModel.checkFirmware`, `screen_update_check` |
| Screen > Weather; Settings > interval, units | Screen pages > Weather | Three places become one row | `backend.lookupWeather`, `backend.savedCity`, `backend.sendWeather`, `services.setWeatherAuto`, `weather_interval_min`, `weather_units` |
| Screen > Time; Settings > Screen time | Screen pages > Clock from this PC | Same setting twice today | `backend.syncTime`, `time_autosync`, `time_interval_min`, `time_via_bluetooth` |
| Settings > System monitor, sensors; Screen > "Add a system monitor page" | Screen pages > System monitor | Its data belongs to its page. The two kinds become one choice in the row: off, the screen's own, in the theme | `page_system`, `bp_system`, `sysinfo_enabled`, `sysinfo_interval_s`, `backend.sensorsSetup`, `backend.sensorsRemove` |
| Screen > Live data, Now playing, Notifications | Screen pages, each in its own row | - | `live_feed`, `x_*`, `np_*`, `toast_*`, `themeModel.setNowSet`, `themeModel.setNotificationShow` |
| Screen extras > timers | Screen pages > Timer and Pomodoro | - | `themeModel.timer`, `themeModel.countdown` |
| Screen extras > banner | Screen pages > Show a message | - | `themeModel.banner` |
| Screen extras > accent colour to lights | Key lights > Follow | It changes the lights | `themeModel.syncLighting` |
| Screen > brightness | Brightness and sleep | - | `themeModel.setBrightness`, `themeModel.readBrightness` |
| GIF Upload; Settings > default speed | Picture or GIF | - | `gifModel.load`, `gifModel.upload`, `gifModel.cancel`, `gifModel.delayAt`, `default_gif_speed` |
| GIF Upload > Log | Picture or GIF > Details, and Logs and about | Only for trouble | `gifModel.logText` |
| Keyboard > Lighting | Key lights > Whole keyboard | One drawing, three scopes | `kbd.setRgb`, `kbd.rgbValue`, `kbd.hexColour`, `kbd.saveLighting`, `kbd.setAudio` |
| Keyboard > Per Key RGB | Key lights > Single keys | - | `kbd.perkeyKeys`, `kbd.perkeyUnderglow`, `kbd.perkeyColour`, `kbd.perkeyAssign`, `kbd.perkeyAssignHsv`, `kbd.perkeySave`, `kbd.perkeyRead`, `kbd.perkeyUseEffect`, `kbd.perkeyAttach` |
| Keyboard > Layers | Key lights > Per layer | - | `kbd.layerLight`, `kbd.setLayerLight`, `kbd.readLayerLight`, `kbd.saveSettings` |
| Keyboard settings > lights off, screen off, dim | Brightness and sleep | "When does it go dark?" | `kbd.toolState`, `kbd.toolApply` |
| Keyboard settings > rate, debounce | Speed | - | `kbd.toolApply`, `kbd.usbRates`, `kbd.debounceModes` |
| Keyboard settings > deep sleep, weak ports | Battery | Both are about the battery | `kbd.toolApply`, `kbd.setChargeWeak` |
| Keyboard > Games | Games | - | `games.state`, `games.setSwitches`, `games.setOption`, `games.options`, `games.add`, `games.remove`, `games.setEntry`, `games.steering`, `games.setTarget`, `games.setOwnSettings`, `games.setSteer`, `games.setTesting` |
| Keyboard > SOCD | Games > Key pairs | Games already depends on it | `kbd.socdState`, `kbd.socdEdit`, `kbd.socdApply` |
| Keyboard > Battery | Battery | - | `battery.summary`, `battery.points`, `battery.refresh` |
| Keyboard > Switch health | Switch health | - | `smart.keys`, `smart.overview`, `smart.newSwitch`, `smart.warningSeen`, `smart.refresh`, `smart.state` |
| Keyboard > Firmware update | Updates | - | `updater.kbCheck`, `updater.kbDownload`, `updater.kbFlash`, `updater.kbCancel`, `updater.scCheck`, `updater.scDownload`, `updater.scWrite`, `updater.scCancelAsk`, `updater.scCancelWrite`; since 1.1.2 `updater.appCheck`, `updater.appDownload`, `updater.appShow`, `beta_releases`, `themeModel.forgetFirmware` |
| - restore original screen firmware, backup folder | Recovery | A way back, not an update | `updater.scRestorePickFile`, `updater.scRestoreSetPath`, `updater.scRestoreAsk`, `updater.openBackupFolder` |
| Keyboard settings > flash mode, How to flash | Recovery | Risky and rare | `kbd.enterDfu` |
| Keyboard settings > backup | Backup and history | - | `kbd.backupExport`, `kbd.backupRestore` |
| Settings > Appearance, animations | Appearance | - | `backend.set`, `font_size`, `ui_scale`, `theme`, `accent`, `ui_font`, `animations`, `shell.restart` |
| Settings > Startup, autosave | Startup | - | `start_last_tab`, `remember_window`, `auto_connect`, `close_to_tray`, `start_with_windows`, `auto_save` |
| Settings > About, reset | Logs and about | - | `backend.version`, `backend.resetSettings` |

## 3. Screen by screen

Every page: title and one sentence, then rows with the name left and the control right, thin lines between them. At most one filled button per page. "Closed" = folded until opened.

| Page | First | Second | Closed or guarded |
|---|---|---|---|
| Keymap | Pick a key, pick what it does | Layer, search, hold action, changes | Board shape; custom code (system codes ask first) |
| Macros | Edit one macro | Save what you just typed | List of step words |
| Advanced keys | The three tables | Mod-Tap: what each key learned | Forget what it learned (hold) |
| Programs | Rules of the chosen program | Lights for it | Also over Bluetooth and 2.4 GHz |
| Key lock | Cat mode level | Lock now (cable) | - |
| Screen theme | Preset and preview, Send | Colours, clock, fonts | Layout numbers; theme files; back to default (hold) |
| Screen pages | Switch pages on and off | Open a row for its settings | Sensor set-up (asks Windows for permission) |
| Picture or GIF | Choose, Upload | Fit, compression, speed | Log |
| Key lights | Scope, then effect or colour | Follow theme or sound | Clear all |
| Brightness and sleep | The two brightness sliders | Off times | - |
| Connection | What the two links are now | Fn keys, pairing | - |
| Speed | Polling rate | Debounce | - |
| Games | Your games | Game mode, key pairs | Steering curves; controller test |
| Battery | Level, time left | History | Deep sleep; weak ports (Hall Effect board only) |
| Switch health | Worn keys on the drawing | Most used, never used | Start all counts again (hold) |
| Updates | Check, then Hold to update | Screen firmware | Shown only when the checks pass |
| Backup and history | Save everything to a file | Restore, earlier keymaps | Reset keymap (hold) |
| Recovery | "The keyboard does not answer": what to do | How to flash | Flash mode (hold); original screen firmware |
| Appearance / Startup / Logs and about | The rows | - | Reset the app's settings (hold) |

![Screen pages](images/ux/pages.png)

**Links.** The same facts on every page, from one place (`Reach`, section 5):

| Works over | Cable | Screen's Bluetooth | Not reached |
|---|---|---|---|
| Keymap, knob, lights, per-key colours, SOCD, advanced keys, keyboard settings | yes | yes | shown, not editable |
| Theme, screen pages, weather, clock, live data | yes | yes, after pairing | kept in the app |
| Battery history | yes | yes, read in parts | last known, with its age |
| Macros, switch counts, Lock now | yes | no: the keyboard refuses it (`zd_btvia_core.h`) | no |
| Picture or GIF (OpenZoom screen) | yes | no (`gifbridge._usb_upload`) | no |
| Steering, updates, flash mode | yes | no | no |

A line in the page says what is missing and what to do ("Plug in the USB cable to update."). The control stays in place, greyed, so nobody searches for it. No pop-ups.

![Connection page](images/ux/connection.png)

**Update, step by step:** cable in > right board and checksum > *a complete backup is saved* > how it can go wrong and what then > Hold to update > progress > "The keyboard is back, your settings are the same" or the way to Recovery. The third and the last check are new; `tools/kbflash.py` already does both and is the pattern.

![Updates page](images/ux/updates.png)

## 4. The keyboard drawing

One component for Keymap, Key lights and Switch health. Today each page draws its own (`KeymapPanel.qml`, `PerKeyPanel.qml`, `HealthPanel.qml`). Positions keep coming from `kbd_layout.build`, so ANSI, ISO Enter and the split keys stay right.

**Key states**, each with a shape and not only a colour:

| State | Looks like | From |
|---|---|---|
| Normal / pointer over it | thin line / darker line | - |
| Chosen | 2 px accent line, light fill | page |
| Same as the layer below | faded, shows what is used | code 0x0001 |
| Changed since you opened the app | small dot, top right | new: compare with the keymap read at connect |
| Being written | label dimmed until read back | `kbd.assign` |
| Written | short green line | `kbd.keyWritten` |
| Not accepted | red dashed line, old label stays | `kbd.keyWriteFailed` |
| Worn / getting worn | red line with "!" / dashed with "?" | `smart.keys` |
| Not reached | whole drawing faded, still readable | `kbd.connected` |

**Choosing.** Click = one key. On Key lights, also drag a box and Shift or Ctrl to add, as now. Arrow keys move, Enter opens, Esc clears, Tab leaves the drawing. The choice stays when the layer changes, so one key can be compared across layers.

**Layers.** Buttons "Base, Fn, Layer 2, Layer 3", as many as `kbd.layerCount` reports; a dot marks layers with changes.

**Knob.** Press, left and right are three targets, as in `ENC_CELLS`. With Ctrl held the firmware turns the screen menu; the inspector says so. **Screen.** Shows what the last preview showed; a click opens Screen pages. If the keyboard reports no knob codes, those targets are not drawn. Place and size of both are approximate, as `kbd_layout.py` already notes.

**Changes and putting back.** "2 changes since you opened the app" opens a list, *Caps Lock: now Ctrl*, each with **Put back**, then **Put all back** and **Earlier keymaps**. Putting back is a normal write (`kbd.assign`); all of them together use the existing `keymaphistory.restore`. There is no draft mode: it would make a safe, instant thing slower.

**Conflicts worth telling**, once, below the drawing: no key left that reaches a layer; the same key in two combos; a SOCD pair whose key is not on the base layer; a macro key whose macro is empty. All can be worked out in the app from data it already has.

![Changes, dark](images/ux/keymapdiff.png)

## 5. Building it

### Parts

```
Main.qml                    window: menu, notices, pages (each loaded when first opened), save bar
  AreaMenu.qml              areas and pages, one colour per area (Theme.areas) on a tone of the accent (Theme.side)
  DeviceLine.qml            name, link, battery, bottom left
  Page.qml                  title, sentence, notice line, content
    Section / SetRow        a titled part, one row of it; SettingRow and ThemeRow: rows tied to a setting
    Fold                    closed parts
    RowButton               the small Settings button on a line that opens
    KeyboardView.qml        the one drawing of the keyboard
    ScreenFlow.qml          writing the screen's firmware, for Updates and Recovery
    ProgramPicker.qml       shared by Programs and Games
  SaveBar.qml               appears only when something is not kept yet
uxbridge.py                 nav: go("updates"), page names, old names as aliases
                            reach: link "usb" | "ble" | "none"; why.macros = "" when it works, else what to do
                            sync: waiting (list of what is not kept yet), save(), undo()
```

`HoldButton`, `MorphButton`, `Dropdown`, `Segmented`, `Toggle`, `SpinField`, `Skeleton` and the bridges stay.

### Saving: one rule

**What you change works at once. If the keyboard would forget it, a bar at the bottom says so.**

| Kind | Shown as | Uses |
|---|---|---|
| Kept at once (keymap, smart, games) | nothing; the key flashes. `kbd.changes`, `kbd.putAllBack`: what is different since the app opened. `kbd.hints`: "no key opens the Fn layer" | `kbd.assign` |
| Live, but not kept (effect, lights per layer) | in the bar | `kbd.saveLighting`, `kbd.saveSettings` |
| Only in the app (macros, advanced keys, SOCD, speed, sleep times; drafts with `kbd.socdEdit`, `kbd.toolEdit`) | in the bar | `kbd.macroSave`, `kbd.extrasSave`, `kbd.socdApply`, `kbd.toolApply` |

One **Save to keyboard**, one **Undo**. "Save changes by itself" then covers all of them and the separate per-key switch follows it. Undo for live lighting needs the values read at connect, which the app must start to keep. Limit: if the lights were changed with the Fn keys, the app does not know.

### Colours and sizes (`Theme.qml`)

| Token | Light | Dark | Replaces |
|---|---|---|---|
| canvas | `#f2f3f2` | `#161a1b` | `bg`, `side` |
| surface | `#fafbfa` | `#1c2122` | `panel`, `btnFill` |
| sunken | `#e7eae8` | `#262c2d` | `soft`, `trough` |
| line | `#d9ddda` | `#30383a` | `border`, `btnEdge` |
| ink / muted | `#20272a` / `#5a6569` | `#e3e8e6` / `#99a5a7` | `fg`, `dim` |
| accent / wash | `#43636d` / `#dde6e7` | `#93b4bc` / `#263539` | `accent`, `btnHi` |
| ok / warn / bad | `#3f6b4f` / `#8a5a12` / `#a13b34` | `#8fbb9d` / `#d8ae6b` / `#e08a82` | `good`, `bad` |

- Every text colour above has a contrast of at least 4.7:1 on all three backgrounds it is used on (calculated).
- The accent stays the user's choice, in light and dark. Only the *default* changes from orange; whoever picked a colour keeps it.
- Spacing 4, 8, 16, 24, 32. Corners 6 (10 for the drawing). Text 13, 14, title 24; two weights. All through `Theme.fs()`.
- One moving thing at a time, 150 ms, off with "Smooth animations". Flat: no gradients, no shadows, no glow.

### The Glass style

`backend.glass` (setting `style`: flat or glass) works with light and dark. The names in `Theme.qml` stay the same and become see-through.

- **Background:** `backdrop.py` draws a soft picture from the accent colour. Its brightness is limited, so that every text keeps a contrast of 4.5 : 1 (`tests/test_glass.py`).
- **`Sheet`** is the see-through sheet with a bright edge below a group (`Section` puts one there by itself). The picture has no detail, so no blur is needed.
- **`Raised` / `GlassPane`** is for what floats over the page (lists, questions, save bar): the page below, blurred by Qt's `MultiEffect`. It works with Direct3D, OpenGL (Linux), Vulkan and Metal;
  without a graphics card it becomes a plain surface. Tried with Direct3D 11 and OpenGL 4.6 on Windows; not yet on a Linux PC.
- Measured on one PC: nothing is drawn while nothing moves, 240 pictures a second while scrolling.

![Glass, dark](images/ux/glass-dark.jpg)
![Glass, light](images/ux/glass-light.jpg)

### Motion

Everything goes through `Theme.d(ms)`, so *Smooth animations* off means no motion at all. The mark in the menu and the areas move together in 190 ms; a page fades in over 170 ms while it comes 14 pixels
from the side where it lies in the menu, the old one is gone after 70 ms. Nothing waits for an animation: a click counts at once, also in the middle of one.

### What is left

- Try every page that writes to the keyboard on the real one: [qt-hardware-test.md](qt-hardware-test.md).
- Lights changed with the Fn keys are not known to the app: Undo goes back to what it read when it connected.
- The 21 pages are not translated; all texts are English.

## 6. Check that nothing got lost

`python tools/ux_coverage.py` lists every bridge call and every app setting used in the QML files and looks for each in this document. It must report nothing missing.
