# Changelog

All notable changes to OpenZoom, the open-source firmware for the Meletrix Zoom TKL Dyna.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The project is
Current release: **v1.1.0**. Earlier: v1.0.0, v1.0.0-rc.9, v1.0.0-rc.8, v1.0.0-rc.7, v1.0.0-rc.6, v1.0.0-rc.5, v1.0.0-rc.3, v1.0.0-rc.2, v1.0.0-rc.1, v1.0.0-beta.3, v0.1.0-beta.2 and v0.1.0-beta.1.

Test status tags (from [docs/testing.md](docs/testing.md)):
- **[HW]** tested on the owner's keyboard (basic use; nothing is fully verified yet)
- **[built]** compiles and is in the image, but not recorded as tested on hardware

## Unreleased

### Removed
- **App:** the old tkinter window (`python -m openzoom_app`, `run_openzoom.bat`), which no release shipped. Start the app from source with `python -m openzoom_qt`.

### Changed
- **Keyboard:** the battery level is steadier (never up on battery, never down on the cable), comes from the voltage and a usual Li-ion curve, and can be calibrated to your battery by one full discharge; the app's Battery page says when it is. [built; not tried on a keyboard]
- **Keyboard:** the battery curve starts as a usual Li-ion one and now adjusts to your battery with every longer use without the cable, not only after a full discharge. The app says *Usual curve*, *Adjusting* or *Calibrated*. [built; tested with simulated discharges only]
- **App (Windows):** resting the pointer on the tray icon shows the keyboard's own battery level. [built; not tried on Windows]
- **Screen:** the page menu's background takes the colours of the screen theme, muted. [built; seen only as pictures made on the PC]
- **Screen:** the banners (layer, battery low, timer, messages from the PC) have the style of the Glass and Calm pages when one of those looks is on. [built; seen only as pictures made on the PC]

### Fixed
- **Keyboard:** a program on the PC can no longer slip the Bluetooth pairing command past the key chord inside another screen command. [built; not tried on a keyboard]
- **Screen:** if the Bluetooth key store fails, the app gets an answer and the screen can sleep again. [built]
- **Screen:** an open page menu is drawn again when the app changes the pages. [built]
- **Keyboard and app:** a lighting key pressed while a program's lighting is on changes and saves your own lighting, not the program's. [built]
- **Keyboard:** a long macro waits for a radio link that is still connecting instead of losing its first keys. [built]
- **Keyboard:** Ctrl, Shift, Alt and Windows held while the cable or host changes are given to the new host. [built]
- **App:** lighting and keyboard settings that are not saved yet stay when the keyboard reconnects.
- **App:** the sensor helper also runs on battery, a failed reinstall leaves the old one working, and it works from a standard Windows account (an administrator's password once, at set-up). [built; run on a Windows build machine, not on battery]
- **Keyboard:** on battery with no computer in reach the keyboard goes to sleep again instead of draining the battery. [built; not tried on a keyboard]
- **Keyboard:** changing advanced keys in the app while a combo is held no longer leaves a key down; the battery log reads right at the start of a new part; no 0 degrees on the screen when no weather was ever sent. [built; not tried on a keyboard]
- **Screen:** a broken-off theme upload followed by a picture no longer leaves a damaged theme in use; system pages with a small font no longer vanish; the battery symbol shows "charging" and "low" only when true. [built; not tried on a keyboard]
- **App, Bluetooth:** one late answer no longer mixes up all later ones, a failed connection is closed so the next try works, and pairing survives a lost answer. [not tried on a keyboard]
- **App:** live data comes back after switching it off and on quickly; the audio lights follow a new output device; an edit made during an automatic save is kept; Cancel works before a Bluetooth picture upload; the weather page shows the city typed last; graphics card values appear on laptops that report no power.
- **App:** before flashing a keyboard that is already in flash mode, the app always asks which board it is.
- **App:** choosing another picture while one is being prepared no longer mixes into the upload; a Bluetooth command held up by a theme upload is dropped, not run late.
- **Keyboard:** resetting what Mod-Tap learned stays after unplugging, and what it learns is kept also with switch health counting off; battery calibration no longer drifts, or learns from two discharges run together. [built; not tried on a keyboard]
- **Flasher (Windows):** the window no longer breaks off with a syntax error after flashing. [not run on Windows]

## v1.1.2-beta.1 (beta, for testing)

A beta: new things, tried little. Apps up to 1.1.1 do not install it by themselves (*This release has no Windows flasher zip with a checksum file*); that is on purpose. Get this app from the release page, then switch on *Get beta releases* under Preferences > Updates.
**Going back to 1.1.1 or older puts the keymap on its default.** Update with the app: it saves your settings first, and *Backup and history* restores them.


### Keyboard
- **Fixed (keyboard):** long text macros could lose letters over Bluetooth or 2.4 GHz. **[built]**
- **Fixed:** Shift on any key but the two Shift keys (Caps Lock remapped to Shift, a Mod-Tap key) let go by itself after a moment while it was held. **[built]**
- **Fixed:** the SOCD key, and *On in this game*, did nothing on a keyboard where the key pairs were never set up in the app: it was on, with no keys to work on. They now start with A/D and W/S, last key wins, and stay off until you switch them on. **[built]**
- **Fixed:** keys of a key pair and steering keys did not wake a dark screen and did not cancel *Sleep now*. **[built]**
- **Fixed:** pulling the cable or choosing another host in the middle of an auto-correction typed the rest of it on the other device. **[built]**
- **Fixed:** changing or saving the key lights while a layer with its own lighting was active (the light keys on Fn, for example) could store that layer's lighting as yours. **[built]**
- **Fixed:** a key held down while SOCD cleaning came on (by its key, the app or a game) could stay pressed on the PC. **[built]**
- **Auto-correct**, off until you switch it on: typos are corrected when the word ends, on every computer. Fn+A switches it, Backspace right after a correction takes it back. It rests in game mode, while steering, with SOCD cleaning, and after shortcuts and arrows. See [docs/autocorrect.md](docs/autocorrect.md). Not on the Hall Effect board. **[built]**

### PC app
- **Get beta releases** (Preferences > Updates, off by default): off, the app takes only finished releases for the keyboard, the screen, the app and the themes; on, also those marked as pre-release on GitHub. Until now everybody got those. **[built]**
- **The app downloads its own new version** from GitHub into your Downloads folder and checks it (Updates > App). You unzip and start it. **[built]**
- **Keys > Auto-correct:** word lists for many languages from LibreOffice and codespell, downloaded when you add them, or from your own file; own words, text shortcuts and words to leave alone, with import and export; 32 keyboard layouts; programs where it rests, and password fields where Windows says so. Words go to the keyboard over the cable only and never into the log. **[built]**
- **Themes are a separate download:** *Download* on the Theme page gets them from GitHub. They stay when you update the app. **[built]**
- **Fixed:** saving to the keyboard failed until the app was started again, after the keyboard had connected anew by itself (for example when the Xbox controller was switched on or off, or after the PC slept). The app now opens the keyboard again and sends the setting once more. **[built]**
- **Fixed:** settings of the app were lost or not kept when another program had the settings file open at that moment (Windows). **[built]**
- **Fixed:** one lost answer left the pages Game mode, Steering, Smart keys and Auto-correct without their settings until the next connection, and a change that the keyboard did not take stayed on the page as if it had. **[built]**
- **Fixed:** the key pairs page could show the pairs as on after the SOCD key had switched them off on the keyboard. It now asks the keyboard when it opens, and it says when a key is in two pairs (only the first one works). **[built]**
- **Fixed:** changes that were not saved yet to key pairs, macros and advanced keys were lost when the keyboard connected again. **[built]**
- **Fixed:** *Try again* after a refused key could send another key again. It now sends the one that was refused, and the page turns to its layer. **[built]**
- **Fixed:** a colour that was taken up again moved by one step each time; a number field left empty shows its number again; rows of words show where the keyboard focus is. **[built]**
- **Fixed:** on a slow PC the first page you opened could come seconds late, behind the pages the app prepares by itself. **[built]**
- **Fixed:** an answer of the keyboard that came late could be taken for the answer to the next question. **[built]**
- **Fixed:** one lost answer could make the pages say that this firmware has no macros or key pairs. **[built]**
- **Fixed:** *Refresh and send by itself* for the weather is remembered when the app is closed. **[built]**
- **Fixed:** switching beta releases off during a look-up still offered the beta that was found. **[built]**
- **Fixed:** a damaged file with your auto-correct words was replaced by an empty one. It is now kept next to it as words-old.json. **[built]**
- **Fixed:** the weather on the screen kept the old city for up to 15 minutes after another was chosen, and waited as long after a failed look-up. **[built]**
- **Fixed:** the lighting of a program did not come back after the keyboard had connected anew, and lights per layer could stop being sent. **[built]**
- **Fixed:** a settings file with impossible lighting values stopped in the middle of restoring. It is refused before anything is written. **[built]**
- **A detailed log:** openzoom.log now holds every command to the keyboard with its answer and time, every job and its errors, settings changes and pages. Left out, so that the log can be shared: typed and macro texts, keys held down, key press counts, screen data, radio addresses, programs in use, file paths and names you gave. Up to 10 MB in two files. **[built]**
- **Smaller:** the app folder is about 110 MB instead of 200, the download about 52 MB instead of 84: parts of Qt and Python libraries that the app never uses are left out.

### Screen
- **Fixed:** on some screen modules version 1.1.0 stopped soon after its first page. The power set-up now comes before the extra memory is started, and that memory is checked before it is used. **[built]**
- **After a crash the screen reads its flash the slow, safe way** until the next normal start: on some modules the fast way passes its test and goes wrong later. **[built]**
- **Fixed:** a banner could vanish at once, or stay for weeks, when it came up just as the screen had run for 49.7 days. **[built]**
- **Fixed:** the pause after several wrong pairing or sign-in attempts over Bluetooth could begin again by itself weeks after it had ended. **[built]**

## v1.1.0 (Release 1.1)

A new app window built around your keyboard, a new look and menu on the screen, films and live 3D as themes, and much faster uploads.

**Coming from the vendor's firmware?** Follow [From the original firmware to OpenZoom](https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL/blob/main/docs/install-from-stock.md).
**Coming from 1.0?** Update the app first, then the keyboard, then the screen. Your keymap, macros and settings stay. This one time the screen is dark for about four minutes and the app asks you to take the top half of the keyboard off and put it back on. After that, updates show their progress on the screen.

### PC app
- **A new window:** your keyboard, drawn as it is, stays in the middle. Click its keys, see its lights, and set everything below it. Light or dark, Flat or Glass. The old window is gone.
- **One Save and one Undo** for everything, a list of changed keys with *Put back*, and earlier keymaps you can go back to.
- **All rare pages in one menu**, Preferences: connection, battery, switch health, updates, backup and recovery, and below them the app's own.
- **The screen update asks for the top half of the keyboard in a large box with a countdown** when it has to come off. It was a small line that was easy to miss.
- **The three lights above the arrow keys move on the keyboard as they do in the app** while it connects and saves (needs the keyboard firmware 1.1) **[HW]**.
- **Fixed:** a second screen update from the maker's firmware no longer stops at "Checking 0x80000".
- **Themes in the app download:** the seven example themes and seven of the cat Piri Piri, in the theme list as *Included: …*.
- **A log file** for problems: Preferences > Logs and about, *Open log*. Never what you type, and no notification texts.
- **A complete settings backup** in one file; the app also makes one by itself before every keyboard update.

### Screen
- **Page menu:** Fn + knob opens a list of all pages; press the knob to open one. Two layouts, five kinds of icons. Hold Fn+PgUp or Fn+PgDn to scroll through it; after the last page comes the first again (needs the new keyboard firmware for holding) **[HW]**.
- **New looks for the built-in pages:** Glass, Calm or Classic.
- **Films as theme backgrounds**, about half a minute at up to 60 pictures a second, and themes up to 9.25 MB (it was 2).
- **Live parts in themes:** figures, signs and lights that come and go by themselves over a film, with the time, a notification, Caps Lock or the weather.
- **Live 3D objects in themes:** the screen itself draws up to eight of them in front of a film or a picture. They turn, swing, work as clock hands, and react to the same things.
- **Seven example themes** to download with the release, `OpenZoom-themes-v1.1.0.zip`: *Black Hole Film*, and *Night Drive*, *Planet of Signs*, *Lantern*, *Stone*, *Sword* and *Weather Vane* with live 3D objects. Import them under Screen > Theme > Theme file.
- **It helps itself:** after a crash the screen starts again; after three in a row it shows the built-in clock instead of the theme.
- **A new clock**, milled from metal, as the first page while you have no theme: silver with the look Glass, gunmetal with Calm. In the app it is the first entry of the theme list, *Milled (built in)*, with the choice of metal. **[HW]**
- **Smoother:** 60 pictures a second on the cable, 47 on battery; heavy themes draw about twice as fast.
- **Uploads are much faster**, and an update of the screen sends only what is new.

### Keyboard
- **Game mode** with Fn+G (by itself in games only if you switch that on), SOCD per game, and **smooth steering** with your keys as an Xbox controller (steering is **not tested in real use**: nobody has driven in a game with it yet).
- **Battery log** with a graph and the time left. **Switch health** shows worn switches and filters keys that type double.
- **Cat mode**, two jobs on one key (**not tested in real use**: not tried with fast typing), macros with blanks, and *Save what you just typed*.
- **Changed:** the screen is worked with Fn + knob. Ctrl + knob is Ctrl + volume again.

### Guides
- **A guide to every feature**, page by page, with all defaults: [docs/feature-guide.md](docs/feature-guide.md), also as a PDF to print. The key sheet is up to date again.

### Fixed
- A firmware update no longer wipes your keymap, macros and settings.
- The connection to the app could stop during an upload until the keyboard was plugged in again.
- The theme stood still for a moment some seconds after a Bluetooth connection.
- The knob needed two clicks for one step.

### Please know
- Tested on one keyboard with Windows 11. What was tried on the keyboard and what was not is marked in the detailed list below ([HW] or [built]).
- **Not tested in real use:** smooth steering in a game, and keys with two jobs during fast typing. Both are off until you set them up.
- The app is not code-signed, so Windows may warn.

## Detailed changes in v1.1.0

- **Uploads:** the app sends two pieces ahead and the keyboard answers once for each; every report is scrambled. Needs the new keyboard and screen firmware; with older ones the app uses the way it knew. Details: [docs/screen-transfer-speed.md](docs/screen-transfer-speed.md). A theme of 6.7 MB takes 113 s, 60 KB/s (1.0: about 10 KB/s). **[HW]** Typing works meanwhile. When a screen refuses, the app goes on the older way. **[HW]** With the newest screen firmware it sends 64 pieces ahead, so erasing no longer stops the line: 8 MB in 105 s, 136 before **[HW]**.
- **The first screen update from 1.0 or from the original firmware takes about half as long**, the full backup before it too **[calculated; the faster writing itself: HW]**.
- **Fixed:** a theme from before 1.1 came back on the screen when an upload was stopped. **[built]**
- **Fixed:** some data is damaged on the USB cable far more often than other data, and after three tries Windows sent nothing more until the keyboard was plugged in again. Scrambling the data avoids that (760,000 of the worst reports and a 7.7 MB theme without a stop **[HW]**), and if it happens all the same the app restarts the keyboard by itself, waits until it has gone and come back, and goes on (**[built]**).
- **Screen updates send only what is new;** what the screen has already is copied there. Everything is still checked before it is installed. 21 s for a small change (was 69). **[HW]**
- **Fixed:** two messages about the Bluetooth link ("BLE ON", "BLE LINK OK") stopped the theme for a moment. They are gone; the app shows the state of the link. **[HW]** (a film kept moving while the PC connected)
- **Updating from 1.0:** the app keeps a copy of the part of the screen that holds its radio data before it writes the bigger firmware. The whole update from 1.0 was done on the keyboard: every key and macro was still there. **[HW]**
- **Fixed:** at the start the app sometimes said "The keyboard did not answer" and connected a few seconds later: it took an answer to the live screen data for the one it was waiting for. **[HW]** (6 of 6 starts connect at once; before, 5 of 8 failed first)
- **Switch health is calmer:** a key needs at least 3 doubles and 1 in 500 presses to be watched, 5 and 1 in 100 to be called worn. The filter of a key goes away again after 1,000 clean presses. **[built]**
- **Fixed:** a click of the knob on the screen could be lost while the keyboard was sending much to it, as during an upload. Up to 8 clicks now wait for up to half a second. Needs the new keyboard firmware. **[HW]** (knob and typing during a theme upload)
- **The Lights page is easier on the graphics card:** at most 57 redraws a second (before up to 86, measured off screen), and none while nothing moves.
- **Fixed in the new window:** the arrow keys jumped between the rows of the keyboard; Enter did not press a button; a slow second click on a list opened it again.
- **Game mode** (Fn+G, or by itself while the PC app runs and a game is in front): the Windows key does nothing, combos pause, tap dance keys send their single-tap key at once, and the 2.4 GHz link stays awake. Each part can be switched off. Fn+G and the blocked Windows key **[HW]**, the rest **[built]**
- **SOCD per game:** on, off or the saved setting. Off for Counter-Strike 2 by default. **[built]**
- **Smooth steering** for racing games (Fn+J or per game, cable only): the keyboard can show up as an Xbox controller too, and your driving keys work it. The wheel turns gradually with an adjustable gentle start, a precision key holds a smaller angle, slides are caught at their own speed, pedals press gradually, and other keys become controller buttons. Settings can differ per game. In games that share their speed, the app can reduce steering at high speed. Off until you switch it on. The controller shows up in Windows **[HW]**; **the steering itself is not tested in a game**.
- **Battery log:** the keyboard records its battery level; the new Battery page shows a graph, the time left and the use per day of the last times on battery. **[HW]**
- The new window draws every light effect as the keyboard shows it: rainbow chevron, reactive, snow and the two audio effects too. Tested in the app only.
- The screen in the app moves by itself, 20 pictures a second as on the keyboard (it was 2), and pauses while the window is minimised or in the tray. *Play the movement* switches it off. Tested in the app only.
- **Themes up to 9.25 MB** instead of 2 MB. The storage of the screen is divided anew: a theme or GIF already on the screen stays until you send a new one. The maker's own pictures are no longer shown. The new storage runs on the owner's keyboard; themes of 3.7 and 6.7 MB were sent. **[HW]**
- **Films as theme backgrounds:** a theme can play a film of about half a minute, up to 60 pictures a second, with the clock, the text, snow and stars live on top. `tools/film/make_film.py` makes one from pictures; see [docs/screen-films.md](docs/screen-films.md). **[HW]** on the cable and on battery (there by eye).
- **Live parts over a film:** up to 96 pictures in a theme that fall, fade, flicker or light up when the time, the notifications, Caps Lock, the connection, the battery or the weather changes. **[HW]** for three themes: 6.3 to 6.6 ms a picture, none of 624 late. The parts for the weather and the battery are only tested on the PC; see [docs/screen-parts.md](docs/screen-parts.md).
- **Live 3D objects:** up to eight in a theme, with 208 faces together, over a film or a still picture. The preview in the app draws them too. **[HW]** for the speed on the cable only: 4.3 to 6.8 ms a picture over a still picture, 5.5 to 10.7 ms over the moving films of six example themes; one picture may take 16.6 ms. A single late picture when a film starts over (20 ms) comes from the film packer and is fixed there (*Night Drive*: 0 of 720 late, before 6 of 402). Four large objects over a heavy film, or a film that changes the whole display all the time, are too much. *Night Drive* looks right on the display and stays smooth on battery, by eye. `tools/scenes/make_live3d.py` and `make_film3d.py` make examples; see [docs/screen-scenes.md](docs/screen-scenes.md).
- **The screen starts again after a crash.** Before, it stayed frozen until its power was cut. It remembers where and why it crashed, for command `0x78`. An endless loop is not covered. **[built]**; crashed on purpose in a simulator, see [docs/screen-restart.md](docs/screen-restart.md).
- **The clock Milled:** the first page while no theme is stored and the look is Glass (silver) or Calm (gunmetal); Classic keeps the plain clock. The ring round the number of notifications lights up when one arrives. **[HW]** (basic use)
- **Heavy themes draw about twice as fast** (Black Hole 33 to 15 ms a step, Cataclysm 68 to 30), with the same picture. **[HW]**
- **The screen refreshes 60 times a second on the cable** (47 on battery, as before). **[HW]**
- **Screen keys:** hold Fn+Backspace (or Fn+Esc) for half a second to go straight to the home page. Needs both new firmwares. **[built]**
- **Changed: Fn + knob works the whole screen**, Ctrl + knob no longer does: turn = move, press = select, hold = back, hold on = the home page. Ctrl + knob is Ctrl + volume again. A saved keymap gets the new knob keys by itself, unless you had put something else than the volume there. **[built]**
- **Page menu on the keyboard's screen:** Fn + knob opens a list of every page and chooses in it, a press of the knob (or Fn+Enter) opens the page. As a List or as a Knob, with five kinds of icons: Screen > Pages > Look and page menu in the app; the screen remembers it. **[HW]**
- **Looks for the screen's ten built-in pages:** Glass (your status page out of focus behind clear panels), Calm (near black, one colour) or Classic (as before). Screen > Pages > Look and page menu; the preview shows the same pixels as the screen will. Older screen firmware keeps Classic. The uploading page and the empty picture page follow the look too (not seen during a real upload yet). On the keyboard; a page takes 0.05 to 0.18 s to come up there. **[built]**
- **Fixed:** a theme's own page with PC values was called "Theme page 1" in the app and "Theme page 2" in the screen's page menu. It is now *System information* (*System info* on the screen), like the screen's own one. **[built]**
- **Fixed:** the page menu stood still after a press of the knob over the notifications page: the press started reading the notifications behind the menu, and every click after it turned those. An open menu has all keys first now. **[HW]**
- **Screen updates show their progress on the screen:** *Uploading firmware* with a percentage and a bar, then *Installing firmware*. The screen keeps working from the old version until the new one has arrived and is checked. The first update to such a version still goes the older way, with a dark screen. **[HW]**
- **Fixed:** after a restart the screen switched its fast drawing off, and then the page menu did not open. Its clock was behind after the work at the start, so a normal transfer looked stuck. **[HW]**
- **Fixed:** the knob needed two clicks for one step, in the screen's menu and for the volume. It gives two signal steps for each click, and QMK expects four. Needs the new keyboard firmware **[HW]**
- **Fixed:** with the look Glass or Calm the System information page could stay in the old style, because the theme brought its own copy. The screen's own page takes its place now, unless you gave the page your own colours. Send the theme once more. **[built]**
- **Switch health:** the keyboard counts presses and contact bounces per key (never what you typed), and the app shows the worn switches on a coloured keyboard. A key that types double once is filtered by itself from then on, with no delay on the press; clean presses of such a key no longer count as bounces. The most used and never used keys come with it. **[HW]**
- **Cat mode:** a paw on the keys locks the keyboard until you hold both Shift keys for a second. Off until you switch it on; Fn+B locks by hand. **[HW]**
- **Save what you just typed:** Fn+M turns the last keys into a macro, Fn+comma plays it. Off until you switch it on in the app. **[HW]**
- **Macros with blanks:** a macro can stop where you type something yourself; Tab goes on. **[built]**
- **Two jobs on one key (Mod-Tap):** set on the Keymap page; the keyboard learns how long your taps and holds last. **Not tested in real use.**
- **Earlier keymaps:** the app keeps every change to the keys and can put an earlier keymap back. Tested in the app only.
- **Complete settings backup:** the file now also holds the macros, SOCD, advanced keys, lights per layer, per-key colours, game mode, steering and smart keys. The app says so when something could not be saved (over Bluetooth: the macros). Older files still work, older app versions cannot read the new ones. Tested in the app only.
- **A backup by itself:** the app saves your keyboard settings before a keyboard firmware update (no file, no update) and before a restore. Tested in the app only.
- **The app works new:** one drawing of the keyboard for keys, lights and switch health, one **Save to keyboard** and one **Undo** for everything, a list of changed keys with *Put back*, and a plain sentence where something needs the cable. Your settings stay. Tested with a stand-in keyboard only.
- Key colours no longer save themselves; they follow the common setting *Save changes by itself*, which is off at first.
- **A second style, Glass** (Preferences > Appearance > Style): see-through rounded sheets over a soft picture in your accent colour, real blur under lists, questions and the save bar; for light and dark. Flat stays the default.
- A second click on a dropdown list closes it; links use a readable shade of the accent colour.
- **Screen updates without opening the keyboard:** the screen restarts into its update mode by itself. The top half only has to come off when the app asks: the first time (original firmware, or v1.0.0 and older) and when the screen hangs. Restart and reading **[HW]**, a whole update this way not yet tried.
- **Faster screen:** animated themes no longer lose steps (seen on a heavy theme) **[HW]**; the first picture comes sooner and the page key works at once **[built]**.
- Short transitions (about 0.2 s) between pages and settings. *Smooth animations* (Appearance) turns them off.
- The app's menu names its author: By Athomix.
- **The app has a new window:** your keyboard, drawn as it is, stays in the middle; you choose keys on it, its lights and new legends show on it, and the settings lie below. All pages, light and dark, flat and glass. On Windows 11 its title bar has the colour of the window. The three lamps of the drawn keyboard show when the app connects (a light runs to and fro) and saves (from the middle outwards, then a flash). The window before it is gone.
- **Fixed:** a firmware update no longer wipes your keymap, macros and settings, when they were saved by v1.0.0 or newer. **[HW]** (1.0 to 1.1)
- The macro memory is 100 bytes smaller.

## v1.0.0 (Release 1.0, 2026-12-18)

The first full release: a new PC app, animated themes up to 2 MB, and lower power use. This list covers everything new since v1.0.0-rc.9.

**Coming from the vendor's firmware?** Follow [From the original firmware to OpenZoom](https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL/blob/main/docs/install-from-stock.md).
**Already on OpenZoom?** Update the app, the keyboard firmware and the screen firmware together, then send your theme again.

### New PC app
- **Rebuilt from the ground up** and drawn by the graphics card. Five pages: GIF Upload, Keyboard, Screen, Screen Theme and Settings.
- Everything from the old app is in it: keymap, layers, knob, macros, advanced keys, SOCD, lighting, per-key colours, program profiles, backup, firmware updates, tray icon.
- New dark look with bordered buttons, a light theme, an accent colour of your choice, font size and UI scale. The pages follow the window size.
- **Per Key RGB:** drag a box anywhere on the card to select keys, including the lights under the keyboard.
- GIF preview at the clip's real speed, and animated WebP files.
- Live data, weather and the audio spectrum start by themselves again after a restart.
- It is now a folder instead of a single file: unzip all of it.

### Screen themes
- **Full screen backup:** before the app first replaces the original screen firmware it saves the whole 16 MB module. **[built]**
- **Restore original screen firmware** button in the app: you pick the backup file, and the newest one in the backup folder is filled in. **[built]**
- The screen firmware area can be up to 11.25 MB (was 192 KB); needs the keyboard firmware of the same change. **[built]**
- The app shows where that backup is kept when the screen firmware is written. **[built]**
- **Now playing page:** a Colour theme dropdown with eight colour sets. **[built]**
- **Outlined digits:** the screen firmware can draw a dark edge around a theme's clock. Themes have to ask for it; the built-in designs do not.
- The notification count shown on a theme now reads "Alerts" (it was "NEW").
- The clock size settings ("Clock size", "Large clock") now also apply to imported themes.
- **Up to 2 MB per theme** instead of 256 KB, with full-colour backgrounds and moving pictures of up to 64 frames.
- **23 new designs, 26 in all:**
  - *Space:* Black Hole, Lone Black Hole, Shattered World, Cataclysm, Event Horizon, Planetfall, Shepherd Moon, Orbit
  - *Landscapes:* Sequoia, Big Sur Night, Northern, Mesa Dusk, Winter Cabin, Deep Sea, Koi Pond
  - *Cities and travel:* Rain Street, Hover City, Night Train
  - *Desk and retro:* Ventura, Terminal window, Retro Desk, Pixel Arcade
  - *And:* Piri Piri, a cat with falling hearts
  - City night, Sakura and Synthwave stay, now with moving pictures. The other older picture designs were removed.
- **Better colours in the 3D themes:** Cataclysm, Black Hole, Lone Black Hole, Shattered World and Shepherd Moon are closer to their original pictures, with less grain, at the same size. Send the theme again to see it.
- **Things move behind the clock:** stars, snow, embers, ships, trains and planets pass behind the digits.
- **Share themes:** export a finished theme to one `.ozt` file, and import themes from others. Files are checked and never run any code.
- **Make your own:** a new tool, `tools/make_theme.py`, turns a background and a folder of rendered pictures into a theme. Guide: [Making complex animated themes](https://github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL/blob/main/docs/make-complex-themes.md).
- Font lists show every font in its own letters, and the list of presets is in alphabetical order.
- Colour sets and single colours for the system monitor page.
- "Show items" switches you set now hold for every design.

### Screen pages and live data
- **Notification banners** (off by default): a new notification appears for a few seconds over whatever page is shown.
- Notifications show app, sender and message by default. Change it on the Screen Theme page.
- The system monitor page shows the **download speed**. It replaces the ping, and nothing is pinged any more.
- The on-screen quick settings menu is gone; the app's Screen page has those settings.

### Screen firmware
- **Fast animations:** the screen reads its storage about six times faster. Most themes run at 20 steps a second, Cataclysm at about 17 (it was 4).
- **Bluetooth link between the app and the screen:** without the cable, the app still sends the time, weather, live data, now playing with its cover, notifications, themes and key settings. Pair once over the cable: Screen Theme, **Pair over Bluetooth**. The link is encrypted with a key made on your PC.
- The radio data the Bluetooth link needs belongs to the maker of the screen module and is not in the download. The app takes it from your own screen, or from its backup, when it updates the screen.
- A part of a theme that was not stored correctly is written again, instead of cancelling the upload.
- The animation continues where it stopped when the display wakes up.
- Only the parts of the picture that changed are drawn, and a clock tick redraws only the digits that changed. This also stops the clock from flashing over moving backgrounds.
- The processor rests between events and runs at 16 MHz while the display is off.

### Keyboard firmware
- **Quicker after a break (2.4 GHz and Bluetooth):** on battery the radio now stays connected for 15 minutes after the last key (it was 10), also after Fn+Caps, so the first key is sent at once. Only then do the radio and the processor go to deep sleep.
- **Faster connection after deep sleep:** the keyboard no longer waits fixed times while the radio starts. On 2.4 GHz that took 3.1 seconds before.
- A deep sleep time you saved in the app still counts. To get the 15 minutes, set it under Keyboard settings, **Deep sleep after (min)**.
- **New lighting effect, Theme picture:** the keys show the theme that is on the screen, every key one pixel, with its snow, rain, bats and ships moving over them. Choose it once on the Keyboard page; the lights then change with every theme you send. The keyboard stores it, so it goes on without the PC.
- **Lower power use on battery:** the processor sleeps between key strokes and wakes at the press, the USB part switches off without a cable, and the lights' power is cut when you switch them off.
- The screen can be updated from the app with every build.
- The Snow effect uses your colour.
- No more "VOLUME UP" and "VOLUME DOWN" banners on the screen.

### Fixed
- **Theme uploads no longer fail** because of a lost packet or a failed write. The app repeats what is needed and writes problems to `screen.log`.
- SOCD: the second key of pair 4 was overwritten when saving.
- Keyboard settings and per-program lighting did not accept some values.
- The degree sign on the screen.

### Safety
- Theme files from others are checked more strictly, in the app and on the screen.
- The helper for hardware sensors checks its own libraries before it loads them.
- Groundwork for signed releases. This release is **not signed yet**; downloads are checked by SHA-256.

### Please know
- **Bluetooth to the screen needs a known screen version.** The app recognises the radio data of one version of the vendor's screen firmware so far. With another version, or without a backup of it, that link stays off; everything else works. Typing over Bluetooth and 2.4 GHz is not affected.
- **The fast mode tests itself at every start** and stays at the old speed if the test fails. It has run on one screen so far.
- **Not yet tested on a keyboard:** the longer radio time and the faster connection after deep sleep (tested against a simulated radio only), the new colours of the 3D themes, the Theme picture effect on battery and with themes sent over Bluetooth, replacing the vendor's screen firmware from the app, the screen firmware without the radio data, and the new battery savings over a longer time.
- **Files replaced on 2026-12-18:** the first upload of this release had a slow screen firmware without the Bluetooth link, the second one lacked the Theme picture effect, and the third one connected slowly after deep sleep. If you installed one of them, update the app, the keyboard and the screen again.
- Tested on one keyboard with Windows 11. The app is not code-signed, so Windows may warn.

## Detailed changes in v1.0.0

- **Screen module Bluetooth beacon image** **[built]**: `firmware/screen/ble_beacon/` (new, standalone, not the screen firmware, never written to a module): starts the ROM Bluetooth controller with our own start-up code (PMU and efuse-trim set-up, header, hooks, memory, `rwip_init`, HCI) and advertises a non-connectable beacon "OpenZoom-test" for about 60 s, with a stage-by-stage report (status words) on the screen and UART, watchdog and stage marker. The first build deliberately writes no vendor RF table (owner decision pending). Start-up facts and risks in `docs/screen-bluetooth.md` section 8.3. Not run on hardware.
- **Screen module PSRAM frame-buffer demo image** **[built]**: `firmware/screen/psram_fb/` (new, standalone, not the screen firmware): brings the PSRAM up as the passed `psram_test` does, keeps one 320x172 RGB565 frame buffer in it, draws a lit spinning planet with an orbiting moon with the CPU, and sends the frame to the display by DMA that reads the PSRAM window (7 blocks of at most 4000 words). The screen shows fps, draw and flush times and a PASS/FAIL line for the DMA-from-PSRAM test (checksum before and after each checked flush, pixel read-back, DMA timeouts and errors, CPU reads of the PSRAM while the DMA runs). Compiled with -Werror and the scene drawing looked at on the PC; **not run on any module**. Description and risks: `docs/screen-psram.md` section 7.
- **Screen module double-buffer PSRAM demo image** **[built]**: `firmware/screen/psram_fb2/` (new, standalone, not the screen firmware; `psram_fb` is unchanged): two 320x172 frame buffers in the PSRAM, the CPU draws one while the DMA flushes the other (checked per block, per-block timeouts, watchdog and CPU fallback kept), and the picture is built row by row in RAM and burst-copied (no single-pixel PSRAM stores; the drawing is byte-identical to `psram_fb`'s over 600 frames on the PC, about 30 % cheaper by an estimate). The screen shows fps, draw, flush and wait times, the hidden overlap, buffer index, frames shown and a PASS/FAIL line for both buffers. Estimated 40 to 45 fps against the measured 20.5 of `psram_fb`; **not run on any module**, all speed figures are estimates. Description, estimates and risks: `docs/screen-psram.md` section 8 (the old sections 8 to 10 are now 9 to 11).
- **Screen module 3D demo image (profile, software triangle renderer, black hole)** **[built]**: `firmware/screen/psram_3d/` (new, standalone, not the screen firmware; `psram_fb` and `psram_fb2` are unchanged; two images, code from flash and code copied to RAM): a profile stage and per-phase timers that measure on the module where `psram_fb2`'s 32 ms go (flash instruction fetch, PSRAM burst writes with and without the display DMA, the pieces of the planet picture), a scan-line triangle renderer with a one-row Z-buffer in RAM (lit, spinning torus and icosphere), and a black hole with a tilted accretion disk from a lens map computed at start-up by integrating light paths in fixed point; same safety as `psram_fb2`. Pictures checked on the PC; all speed figures are model estimates; not run on hardware. See `docs/screen-psram.md` section 9.
- **Screen module 3D demo, fast variants (96 MHz, DMA row copy, incremental edges, lighter HUD, block-read hole)** **[built]**: `firmware/screen/psram_3d_fast/` (new, standalone; `psram_3d` unchanged): nine RAM-code images, each with one option or all of them; PC model calibrated on the owner's 2026-12-17 measurement; estimates only, memory-to-memory DMA and 96 MHz with the PSRAM never run on hardware; see `docs/screen-psram.md` section 10 (later sections renumbered 11 to 13).
- **Bluetooth radio words from your own module** **[built]**: the screen module's Bluetooth radio needs a few register words that the module maker put in its own firmware. They are not in this repository or in the releases. When the screen firmware is written, the app takes them from the module's own firmware (the one it saves as a backup) and puts them into the image in memory; they go back onto the same module and are never shown or sent anywhere. Unit-tested on made-up data and checked on the owner's module dump; not yet run through a real update on hardware. The radio itself is a research build for now (a local test image connected, echoed and sent notifications on the owner's module; nothing of it is in the normal screen firmware yet).
- **Volume up/down banners removed** **[built]**: the keyboard firmware no longer sends the "VOLUME UP" / "VOLUME DOWN" banner to the OpenZoom screen firmware (the screen firmware itself never had one: it only draws what it is sent). Mute and media-key banners remain. Needs a keyboard firmware flash to take effect.
- **Ten new picture designs** **[built]**: Deep Sea, Orbit, Mesa Dusk, Rain Street, Koi Pond, Pixel Arcade, Winter Cabin, Hover City, Retro Desk and Night Train, all with pixel-art moving things (submarine, rocket, hawks, cars, koi, light balls, deer, airship, winged coffee cups, steam train). Ventura and Terminal window get sprites too. Each is its own file `pc-app/openzoom_app/design_*.py`. Checked in the preview only; not yet seen on the screen.
- **Screen firmware: moving things pass behind the clock's letters** **[built]**: see-through text is drawn over the layers (backdrop, dots, pictures), not hidden behind a rectangle. `tests/test_designs.py` compares all 18 designs with the C renderer, fresh and step by step.
- **Screen firmware: spiral-fall sprites and colour cycling** **[built]**: a sprite path that spirals into the centre of its box (a ship falling into a black hole) and a page-level palette rotation that makes a pre-rendered picture swirl with no extra RAM. This is the way to show 3D scenes: render them on the PC, the screen only rotates the palette. Needs a new screen image written (not done). The theme code's 9 KB RAM window is nearly full (about 60 bytes free after this) although the chip has 56 KB (see docs/screen-ram-clock.md: the window is conservative, not a limit); stack use of the new code was measured per function (largest frame 152 bytes) but the total stack on the real screen is not tested.
- **Notification banner option** **[built]**: Screen page, "Show a new notification as a banner on the screen, whichever page it is on" (`x_notif_banner`, off by default; both the Qt and the classic app). A new notification arriving on the PC is sent as a banner (sender and message, 26 characters, 5 seconds) over whatever page the screen shows; notifications already there when it is switched on are not announced. The screen does not show banners over its animation page.

- **Screen firmware: moving pictures** **[built]**: a new theme widget (25) moves small own pictures (up to 32 x 32, 15 colours, up to 8 frames) along a path: light cycles with fading light walls, turning petals, shooting stars, a plane, birds. Dots and pictures are drawn in layers so they never cut holes in each other. The app (`screentheme.py`, `designkit.sprite`) and the firmware (`theme.h`) draw it the same, checked pixel for pixel by `tests/test_sprites.py` against the C renderer. Needs a new screen image written (not done yet; nothing on the screen module changed). Synthwave (blue and orange light cycles), Sakura, City night, Northern, Big Sur Night and Sequoia use it.

- **Screen Theme: eight picture designs, all with moving objects** **[built]**: the five new macOS-inspired designs below, plus City night, Sakura and Synthwave kept from the old set (the other nine old ones are gone). Each design has layered moving dots: petals falling in three depths, fireflies, rising specks, twinkling stars, code rain, drifting lights. Dots are 1 to 4 pixel squares, the most the screen firmware draws today. The five new designs: Sequoia (misty forest dawn), Ventura (navy with flowing ribbons), Big Sur Night (layered hills, stars and a moon), Northern (aurora over pines) and Terminal window (a dark window with the three coloured dots). Quiet colours, soft depth, frosted bars. They use Windows fonts (Segoe UI) drawn on the PC. The plain option presets (Classic, Minimal, Neon ...) are unchanged. Checked with the design checker in 9 option combinations; not yet seen on the physical screen.

- **Notifications show app, sender and message by default** **[built]**: new installs (and anyone who never chose) get the full text, so Fn+Enter reads notifications out of the box. The text goes to the keyboard screen over USB only. A choice you saved earlier is kept; change it in Screen Theme or Screen > Notifications.

- **Screen Theme: colour sets for the system monitor page** **[built]**: a Colour set dropdown (Classic, Ocean, Fire, Purple, Mint, Terminal, Amber, Mono, or Custom when you change a single colour) fills the seven colours at once, like the spectrum page's sets.

- **Qt interface: Screen Theme follows the window size** **[built]**: two equal columns that grow and shrink with the window (one column below 900 px, preview first), and the preview picture fills its card instead of stopping at 640 px.

- **Screen Theme: colours of the system monitor page** **[built]**: a new card with the background, row names, numbers, normal / getting high / too high colours and the empty part of the bars (options `sys_*`). The defaults are the old look; they apply to the system page of a PC theme sent to the screen (the firmware's own built-in page keeps its fixed colours).

- **Qt interface: System monitor and hardware sensors in one card (Settings)** **[built]**: the duplicate System monitor card on the Screen page is gone; the one in Settings now holds the switch, the interval, the live readout and the Full hardware sensors set-up and remove buttons.
- **Qt interface: Live PC data shows the internet download speed, no ping** **[built]**: the Ping target field is gone and nothing is pinged. The network figure (and the new "Download speed" choice for the free places of the status page, which replaces "Ping"; a saved "Ping" shows the download speed) is the download speed of the adapter the internet goes through.
- **Qt interface: Screen Theme layout** **[built]**: settings are on the left, the Preview stays on the right and follows the scroll; the "Show" card is called "Show items on main screen"; Send theme to screen is next to the Preset dropdown.
- **Qt interface: Per Key RGB shows the underglow LEDs as in the classic app** **[built]**: F1-F3 under the arrow keys, C1-C5 bottom left with the case-edge-to-inside arrow.

- **Keyboard firmware: the screen update is in every build by default** **[built]**: `ZD_SCREEN_ROM` and `ZD_SCREEN_ROM_RESTORE` now default to yes, so a plain `make meletrix/zoom_dyna:default ZD_RELEASE=yes` can update the screen from the PC app. Pass `=no` to leave it out. The keyboard still talks to the module only after the app arms it.

- **Screen firmware: the on-screen quick settings menu is gone** **[built]**: Fn+Enter and the knob no longer open a menu of brightness, banners, stopwatch and pet page (it also got in the way of reading notifications). The PC app's Screen page sets all of those. Needs a screen firmware update to take effect.

- **[built]** GPU-drawn Qt Quick interface (`pc-app/openzoom_qt`, `requirements-qt.txt`) ported from the tkinter app: all pages, keyboard
  editors, program profiles, firmware update flows, tray and background services. Tested with fakes only; see docs/gpu-ui.md.
- **[built]** Firmware: the Snow effect now uses the hue and saturation of the colour setting (it was fixed pale ice-blue, so the colour could not be
  changed); low saturation still gives white flakes. Needs a keyboard firmware flash to take effect. Compiled only, not run on the keyboard.

## v1.0.0-rc.9 (release candidate, 2026-12-16)

New in this release: lighting per layer (keyboard firmware, needs a keyboard flash), a new screen firmware (needs a screen write), the new app look, smooth motion, a much faster app start, a safer screen write, and a preview of a GPU-drawn interface (not part of the release files). Layer lighting, the new screen features and the animations are **[built]**, not yet tested on the owner's hardware, except that the keyboard firmware was flashed and typed correctly.

### Changed (app speed)
- **Start-up and page switching [measured on the owner's PC, not on other machines]:** the window is ready in about 0.8 s (was about 4.6 s). The Theme and Settings pages are built the first time they are opened (a "Loading..." note shows for a moment; the first visit takes about 1.3 s and 2.3 s, later visits about 0.4 s). The keyboard is read on a background thread, one request at a time: the app no longer freezes for several seconds when the keyboard connects (the longest freeze in 8 s after start was 25 ms; it was about 6 s). Text fields and slider troughs are flat fills instead of stretched pictures (each stretched picture cost 5 to 15 ms to draw, and the Theme page has dozens). The HID transport now serialises requests so that two threads can never mix up their answers.

### Added (motion)
- **Smooth animations, switch in Settings ("Smooth animations"):** the side-menu pill glides between pages (the leading edge moves first), the tab strips inside the Keyboard page (Keymap / Lighting / Macros / Advanced keys, Effects / Per-key colours, and the Advanced keys tables) glide the same way, "Upload to keyboard" and "Send theme to screen" turn into their own progress bar and back into a button that says how it went, "Reset keymap" and "Reset to defaults" are hold-to-confirm buttons (hold about a second; let go early and it drains back), the weather and system-monitor cards show shimmering placeholders while they load, and the key code search field unrolls from a magnifier icon. **[built; shown by tests with a fake display, not yet looked at on the owner's screen]**

### Added
- **Screen firmware (new build, needs a screen write) [built; not yet tested on the screen]:** three more built-in pages, switched on in the Theme tab: **Calendar** (today's date as a card: day, month, year, weekday, week number; not a month grid), **Layers** (the active layer is lit) and **Connections** (USB, Bluetooth 1 to 3, 2.4 GHz; the active one is lit). New widget options: a connection or layer widget with `dec` 1 to 5 (or 1 to 8) is an indicator of one link or layer; a date widget with flags 4, 8 or 16 shows only the day, the month or the year. The page mask of command 0x74 is now 10 bits wide (pages 7 to 9 come in an extra byte, so an older screen firmware ignores them).
- **Backlight fade** [built; not yet tested on the screen]: the light fades in at start and on wake and fades out before the display goes off (about 240 ms, through the hardware PWM; not while a theme is being written).
- **Lighting per layer** (keyboard firmware + app, Keyboard > Lighting > Layers) [compiles; app side tested with a fake keyboard; **not yet flashed or tried on the keyboard**]: layers 1 to 3 can each have an effect, hue, saturation and brightness. The keyboard itself switches to it when that layer becomes the highest one in use and back to your normal lighting when you leave it, so it works over Bluetooth and 2.4 GHz too. Switching writes nothing to flash; the settings are kept by the Save button (20 bytes of EEPROM; the macro space is 20 bytes smaller). Limit: a lighting change made with the keyboard's own keys while a layer's lighting is showing is lost when you leave that layer.
- **Program profiles can set the lighting** [built; tested with a fake keyboard]: per program, an effect, hue, saturation and brightness. They are set while the program is in front and the keyboard's own lighting comes back when it leaves or the app quits. Never saved to the keyboard's memory. USB only.
- **Notice about a newer screen firmware** (Theme tab): once a day, if switched on, the app looks at GitHub and compares the newest release's screen firmware (by checksum) with the one it installed. Only a notice. "Check now" button; a checkbox switches it off.
- **Theme tab layout editor** [tested with the preview; screen not needed]: pick a part of the shown page (list or click in the preview), drag it, change its size or colour, hide it. No theme file to write.
- **New look of the app** (chosen by you from option sheets): graphite surfaces, glass cards, filled switches instead of tick boxes, rounded gradient buttons, a side menu with a filled pill, segmented tabs, gradient sliders and progress bars, soft filled drop-downs, a dot and text for the connection status, big page titles with an accent mark. **Settings > Appearance:** choose the accent colour (7 presets or any colour) and the typeface (any font installed on the PC); both apply after a restart. Controls themselves are unchanged. Checked with screenshots and the window-resize speed on Windows only (not on Linux or Mac); some very wide typefaces cut off text in narrow places.
- **Open backup folder** button after a screen update that saved the module's old firmware.

## v1.0.0-rc.8 (release candidate, 2026-12-16)

PC app update; the keyboard firmware and the screen firmware are the same as in rc.7 (rebuilt from the same sources).
- **Update screen firmware...** window: four steps with marks, a percentage, the elapsed time, and the result stays in the window instead of a pop-up. It tells you to **remove the top half of the keyboard** so the screen is disconnected, and to put it back on when asked.
- Reading the module's firmware takes 30 to 40 seconds (it took several minutes): no 10 ms wait before every keyboard command.
- Only the blocks that differ are written, and "already has this firmware" no longer claims a restart.
- Tested on hardware with rc.7 files (see docs/screen-update.md).

## v1.0.0-rc.7 (release candidate, 2026-12-15)

First release with the screen firmware as a release file and the **Update screen firmware...** button (Theme tab); the screen update was tested on hardware only up to the "already has this firmware" skip. Keyboard firmware and screen firmware of this release belong together. rc.6 had the same files but an older app wording.

### Added
- **Update screen firmware... button** (Theme tab) **[tested on hardware with release rc.7: real update, skip when identical; see docs/screen-update.md]**: fetches `openzoom_screen_<tag>.bin` from the newest GitHub release, checks checksum, size and tag, walks you through taking the top half of the keyboard off and on (the screen is disconnected meanwhile), writes only the blocks that differ, saves the module's own firmware first if it is not OpenZoom, writes and reads back every block. The release workflow now builds the screen firmware and the keyboard firmware with the screen update. See docs/screen-update.md.
- **One font for the whole screen** **[built; not yet on the screen]**: every page (built-in pages, menu, banners, notifications, now playing, the designs) draws in the Ubuntu font, as smooth letters in the firmware (a 55 KB set, "Ubuntu derivative OpenZoom", Ubuntu Font Licence 1.0). The Theme tab has a **Screen font** choice: Ubuntu, each look's own font, the old pixel letters, or any font file; it travels inside the theme. New widget type "rows of text" for the notification pages.
- **Notifications pages restyled** **[built; not yet on the screen]**: they follow your look (colours, gradient, font) and show the text in the smooth letters, with the sizes measured in pixels.
- **Notifications can be read one by one on the screen** **[HW]** (opening them with Fn+Enter): on the notifications page Fn+Enter opens the newest, Ctrl + knob or Fn+PgUp / Fn+PgDn go through them, Fn+Esc goes back (by itself after a minute). Up to 18 pages, long messages over several; a new message does not move the one being read. Needs "App and sender" or "App, sender and message" in the app. Screen command 0x7C, kept in the screen's newly tested RAM.
- **Main page designs: date in the top row, value next to the battery, text size** **[built]**: Small, Medium (new default) or Large text, smaller by itself in a row that would not fit, and a larger clock (letters up to 96 pixels) when the row below it is empty.
- **Fixed: theme and animation uploads were slow and stopped** ("The screen stopped answering") **[HW]** (109 KB theme in 11 s with the spectrum running): the audio spectrum kept sending during an upload. An upload now has priority: live values, cover, weather, brightness and the spectrum stop before their next message and go on afterwards.
- **Eleven picture designs for the main page** **[built]**: Dusk hills, Graphite, Glass, Aurora, Synthwave, Paper, Cockpit, City night, Mono, Sakura and Deep sea, first in the Theme tab's presets. Each is a painted 320 x 172 background (256 colours, dithered, about 100 KB as a theme) with its own layout and a slimmer battery symbol; clock format, shown items and free places still follow the settings. New designs: `pc-app/openzoom_app/designs.py`, checked by `tools/design_preview.py`.
- **Moving dots in the background** **[built]**: falling petals or snow, rising bubbles, twinkling stars, drifting sparks and rain, drawn by the screen behind the text; "Motion" next to the preset switches them off.
- **Test for the screen RAM not in use** **[HW]**: `python -m openzoom_app.oza --self-test rest` tests the last 16 KB of the chip's 56 KB, `rest-kept` checks later that nothing else wrote there. On request only.
- **Values on the main page** **[built]**: Theme tab, "Show": three free places (top middle, below the clock, bottom middle) can each show the weather temperature, feels like, high or low, humidity, notifications, CPU or GPU temperature and load, memory, ping or typing speed. The app says when a value has no room. The built-in font and fonts made by the app have a degree sign. A theme with values on its first page keeps the system monitor page (needs the new screen firmware).
- **Notifications from the Windows notification pane** **[built]**: the notifications page counts what is in the pane (WhatsApp, Slack, Outlook and every other app) instead of only unread numbers in window titles, which stay as the fallback. Theme tab, "Notifications page": show app names only (default), app and sender, or app, sender and message, and a list of apps to leave out. The texts are read only if the option asks for them, go to the screen only and are not saved. The PC designs the page (command `0x7B`); needs the new screen firmware and PC app.
- **Now playing colours** **[built]**: artist, song name, elapsed time, time left, time bar, its empty part and the background, one by one or as a ready-made set.
- **All punctuation in the screen's built-in font** **[built]**: `? , ! ' " & ( ) @ #` and the other 16 were blank before. The now playing cover is 154 x 154 (was 156) to make room for the second page in the screen's RAM, so screen firmware and PC app must be updated together.
- **"Pages on the screen" card** **[built]** at the top of the Theme tab: every built-in page on or off in one place, the audio spectrum included (the ticks were in "Screen extras" before). The preview lists only the pages that are on.
- **Options for the now playing page** **[built]**: Theme tab, "Now playing page": cover, artist, elapsed time, time left and progress line on or off, time size, colours, and the song name on rows (large letters if it fits two, small ones on up to four) or scrolling. New defaults: small elapsed time, no time left, no scrolling. The PC designs the page and the screen keeps it (command `0x7A`). Needs the new screen firmware and PC app. The preview lists the built-in pages by name.
- **Now playing page** **[HW]**: cover 156 x 156 instead of 64 x 64, kept by the screen and sent once per track; artist and title on two rows; elapsed time, time left and the line move every second (Windows only reports the position at start, pause and seek, so the app counts on from there). Needs the new screen firmware and PC app.
- **Screen CPU at 96 MHz by itself** **[HW]**: 1.5 s after the start, after a RAM, speed and flash self-test; 48 MHz if the test fails, while flash is written and while the display is off.
- **Spectrum bar colours** **[HW]**: six colour sets or three own colours (low, middle, top) in the "Audio spectrum" card. Picking a theme preset no longer resets the page, data and spectrum choices.
- **Fixed: now playing stayed off** **[HW]** (Tidal and foobar2000) for settings saved by an earlier development build; a playing player is preferred over a paused one; the helper process ends with the app and is restarted if it stops. The screen no longer redraws its page every 30 s.
- **Weather icon on the weather page** **[HW]**: a 96 x 96 icon of the current condition (12 icons, day and night) at the top right instead of the written condition; high and low moved to the bottom rows. Icons by Faraz Ahmad, CC BY 4.0 (THIRD_PARTY.md). Needs the new screen firmware and PC app.
- **Screen brightness keys** **[HW]**: Fn+F3 / Fn+F4 move in steps of 5 % and repeat while held.
- **Audio spectrum and audio lighting need no extra package on Windows** **[built]**: the app captures what the PC plays through Windows' own WASAPI loopback (`wasapi.py`). Tested on the owner's PC with a test tone (384 kHz output).
- **Fixed: the Theme page did not scroll** **[built]**, so "Screen extras" (with "Now playing"), "Audio spectrum" and "Screen brightness" could not be reached. "Now playing" is now on by default.
- **Fixed: now playing** **[built]**: the cover picture was never read (Windows helper error), titles with non-English letters became question marks; they are now spelled in letters the screen has. Seen on the screen with Tidal.
- **Screen self-test for more RAM and a 96 MHz CPU** **[built]**: on request only (`python -m openzoom_app.oza --self-test run`), the screen tests 25 KB of RAM it does not use yet, then tries 96 MHz and keeps it until the next start if the measured speed and a flash checksum are right, else goes back to 48 MHz. Not yet run on the module: [docs/screen-ram-clock.md](docs/screen-ram-clock.md).
- **Faster screen drawing and a faster link** **[built]**: the OpenZoom screen firmware sends pixels over all four data lines (quad SPI, as the stock firmware does), fills solid areas by DMA, and receives the keyboard's bytes by interrupt into a ring, so nothing is lost while it draws. The PC app keeps the keyboard-to-screen link at 921600 baud while the audio spectrum runs and for album art. New screen command 0x78 switches each part off until the next start and reports page-draw times (`python -m openzoom_app.oza --display-mode N`, `--draw-times`). Not yet run on the module; details and what to check: [docs/screen-speed.md](docs/screen-speed.md).
- **Brightness slider can read the screen** **[built]**: a "Read from screen" button in the brightness card asks the screen for its level (command 0x77 query) and moves the slider, so a change made with the Fn keys or the screen menu shows in the app.
- **Quick settings menu, album art, lighting colour from the theme** **[built]**: Fn+Enter opens a menu on the screen (brightness, banners, stopwatch, pet page); the now-playing page draws the track's picture (64 x 64); a Theme-tab button sets the keyboard lighting colour from the theme's accent colour. Also: the app's "Reset to defaults" now sends the default brightness to the screen, the new Fn keys have names in the keymap list, and the redraw table in the screen firmware uses 192 bytes less RAM. Not yet seen on hardware.
- **Audio spectrum page** **[built]**: a seventh built-in screen page with 16 bars, fed by new screen command 0x75 (one byte a band, one keyboard report per frame, no answer); the screen raises bars at once, lets them fall by itself and redraws only the bars that changed (about 52 bytes of its nearly full RAM). PC side `spectrum.py`: captures what the PC plays (`pyaudiowpatch`, `soundcard` or `sounddevice`), log-spaced bands with numpy's FFT or a small pure Python FFT, 20 frames a second on one worker thread, only while the "Audio spectrum" card's checkbox is ticked (off by default; nothing listens otherwise). Pixel-for-pixel against the host renderer; the capture and the screen path are not tested on hardware. Numbers and limits: [docs/screen-spectrum.md](docs/screen-spectrum.md).
- **Typing pet, timer keys, volume banners, keystroke counter** **[built]**: a "Typing pet" screen page (a cat that types faster with your WPM; sixth built-in page); keyboard keys Fn+F5 stopwatch, Fn+F6 Pomodoro, Fn+Home reset timer; banners for volume, mute and media keys; a key-press counter (since power-up) on the pet page. Sent only to the OpenZoom screen firmware. Not yet seen on hardware. Feed CPU use measured at 0.58 % of one core.
- **Built-in screen pages** **[built]**: besides the system monitor, the screen firmware now has weather, notification
  counts, now playing and a timer page after the theme's own pages, for every theme; the Theme tab's "Screen extras" card
  switches them on or off and feeds them (weather from open-meteo, unread badges from chat and mail window titles, the
  Windows media session). Banners (layer change, low battery, text from the PC) and a screen-side stopwatch, countdown and
  Pomodoro timer. New widgets: timer, lock key, layer names, m:ss values. Keyboard firmware sends WPM and the Win lock.
  Commands 0x72 to 0x74; see [docs/screen-themes.md](docs/screen-themes.md). Pixel-for-pixel against the host renderer;
  not yet on the screen or the keyboard.
- **Screen brightness** **[built]**: the OpenZoom screen firmware dims the backlight with hardware PWM on PA4 (command 0x77, 5 to 100 %, default 100); PC app: slider and 25/50/75/100 presets in the Theme tab, saved and sent when the app starts; keyboard: Fn+F3 / Fn+F4 dim and brighten in steps of 10 % (Fn+F3 and Fn+F4 used to type F3 and F4). Not yet seen on the module; what is verified and what is guessed: [docs/screen-brightness.md](docs/screen-brightness.md).
- **Screen themes with different fonts, backgrounds and animations** **[built]**: seven new presets (Ocean, Neon, Sunset,
  Arcade, Terminal, Blueprint, Pop) with gradient, grid, scan-line, checker, dot and stripe backgrounds, transparent text,
  blink / pulse / rainbow / typewriter animations and fonts from the PC's installed fonts. Pixel-for-pixel against the
  screen's own drawing code; not yet on the screen. See [docs/screen-themes.md](docs/screen-themes.md).
- **Theme pages and live PC values** **[built]**: themes can have several pages; the PC sends CPU/GPU temperature and
  load, RAM, VRAM, fans, network, ping and disk to the screen (frames 0x70/0x71); value, bar, string, week-number and
  world-clock widgets; a system monitor page. Roadmap of the whole wish list: [docs/screen-features.md](docs/screen-features.md).
- The live PC values start with the app (Theme tab, "Send live values", on by default), wait while any upload runs, and
  GPU usage comes from the Windows GPU engine counters, so AMD and Intel cards work, not only NVIDIA. **[built]**
- Themes: dithered gradients (no visible bands) and smoother fonts. **[built]**
- Screen firmware: a status query during animation playback no longer restarts the animation. **[built]**
- **[built]** Screen themes (screen firmware v5, PC app Theme page): the status page is drawn from a theme with colours, layout, 12/24-hour clock, date, own text and fonts made from any font installed on the PC; presets; live preview; upload over USB ([docs/screen-themes.md](docs/screen-themes.md)). The PC preview matches the firmware's drawing code pixel for pixel in tests; not yet run on the screen.
- **[built]** Playback timing: `python -m openzoom_app.oza --stats` shows how long the screen takes per animation frame. First reading on the owner's screen: a 175-frame camera clip took 57 ms on average (worst 103 ms) against 40-50 ms asked for, which is why it lagged; v5 sends fewer display commands per frame.
- **[built]** Faster animation uploads (screen firmware v5, keyboard, PC app): the app sends USB reports back to back and passes the next piece to the keyboard while the screen still writes the last one; keyboard and screen switch their link to 921600 baud during an upload (command 0x64, back to 115200 after 3 s without upload traffic; an older keyboard or screen stays at 115200); the screen erases 64 KB blocks instead of 4 KB sectors. The animation area ends at 0xFB0000 now (4.44 MB) to leave room for themes. Tested on the PC (including the firmware's upload code); not yet on the keyboard.
- **[built]** OpenZoom screen firmware v4: compressed animations with no frame limit (only the 4.8 MB storage area), uploaded over USB through the keyboard. Format OZA1 ([docs/screen-animation-format.md](docs/screen-animation-format.md)): shared palette, key frame, per-frame change lists. The PC app's GIF page uses it automatically when the screen runs the OpenZoom screen firmware (all frames at the source speed); with the stock screen firmware it uploads over Bluetooth as before. Command line: `python -m openzoom_app.oza FILE` (`--dry-run`, `--save`, `--delete`, `--lossless`). A clip that does not fit is not refused: by default (Compression "Auto") the app gives up detail step by step until it fits (colour tolerance, fewer colours, then fewer frames shown longer); "Lossless only" keeps the old behaviour. Tested on the PC, including the firmware's own decoder; [HW] on the owner's keyboard: a 90-frame test clip uploaded in 36 s and plays smoothly.
- **[built]** OpenZoom screen firmware v4: battery icon, CAPS badge (the keyboard now sends the host lock LEDs in status byte 18, which the stock screen firmware does not read), picture page (Ctrl+knob or Fn+PgUp/PgDn).
- The screen boot-loader tests below are research code and are now built only with `ZD_SCREEN_ROM=yes` (rules.mk); normal and release builds leave them out.
- Test: `python tools/winhid.py screen romwrite` (build with `ZD_SCREEN_ROM=yes`): through the boot loader, checks that the 4 KB block at 0x70000 of the screen module's flash is blank, erases it, writes 512 bytes, reads them back and erases the block again. The keyboard refuses erase and write outside 0x70000 to 0x80000, an area that is blank on the stock module. The module's flash is write-protected; `--unprotect` lifts that in the volatile form (lost at power-off) for the test and puts it back. Tested on the owner's keyboard: passed. Also `screen romstatus` (flash ID and status register, read only) and `screen romclear`.
- Test: `python tools/winhid.py screen romrestore --image BACKUP.bin` (build with `ZD_SCREEN_ROM=yes ZD_SCREEN_ROM_RESTORE=yes`) rewrites the screen module's firmware area (0x0 to 0x26000) from a backup, block 0 last, every block read back. Tested on the owner's keyboard with the identical stock image: all 38 blocks rewritten and verified in 77 s, module started normally.
- Test: `python tools/winhid.py screen romverify --compare BACKUP.bin` has the screen module compute MD5 hashes of its own flash (64 KB pieces) and compares them with a backup: the whole 16 MB checked in 206 s instead of a read-out of over half an hour. Tested on the owner's keyboard: identical.
- Screen module test images, own code: `firmware/screen/hello/` printed once on the keyboard link (tested); `firmware/screen/v1/` turns the backlight on, initialises the display and draws red, green and blue bars (tested on the owner's keyboard: bars visible). `firmware/screen/app/` is the start of the OpenZoom screen firmware: a status page (connection, battery, time, layer, Windows or Mac) driven by the keyboard's frames, own font (tested on the owner's keyboard: page and time shown correctly). Research only; the stock screen firmware is restored with `screen romrestore` from a backup.
- Test (screen module recovery research): `python tools/winhid.py screen rom` arms the keyboard to answer the screen module's ROM boot loader when the module powers up (reconnect its cable), read one block of its flash (up to 256 bytes) and leave the boot loader again. Read only: the keyboard code can send only the read-enable, read and leave commands. Read of 128 bytes at 0x0 tested on the owner's keyboard: matches the backup.
- Test: `python tools/winhid.py screen rombackup <start> <end> --out F` keeps the boot-loader session open and reads a whole flash range in 256-byte blocks (read only), a backup route that does not need the module's Bluetooth. Tested on the owner's keyboard: 0x0 to 0x30000 in 47 s, identical to the Bluetooth backup.
- Test: `python tools/winhid.py screen rompin <PA4|PA11|PC15> [ms]` arms the read test and pulls one of the screen's control pins low for a moment, to find out whether the keyboard can restart the module without touching its cable. Built, not hardware-tested.
- Diagnostic: `python tools/winhid.py screen boot` shows the first raw bytes the screen module sends after start-up, to check whether its boot loader handshake reaches the keyboard (docs/investigation-screen-firmware.md).
- **[built]** [Program profiles](docs/program-profiles.md): the PC app detects the program in front (Windows) and sends per-program key replacements to the keyboard (RAM only, up to 24 keys, base layer). Settings > Program profiles. VIA custom value id 7.
- **[built]** Firmware: RGB effect **Snow** (white and ice-blue flakes fall down the keys and fade; no per-key RAM), and two audio-reactive effects, **Audio pulse** (all keys with the sound level) and **Audio bars** (columns rise from the bottom). Built, not hardware-tested. See [docs/lighting.md](docs/lighting.md).
- **[built]** PC app: **Send system audio level** checkbox on the Lighting page (Raw HID report 0x2B). Needs the optional `sounddevice` package; without it the app runs and the checkbox says why it is off. Not hardware-tested.
- The new effects add about 0.85 KB to the image: 74,120 bytes before, 74,972 bytes after (measured on this branch, `make meletrix/zoom_dyna:default`, of 256 KB flash).

- **[built]** Program profiles also work over Bluetooth and 2.4 GHz: without a USB connection the app types the replacements on the PC with a keyboard hook (Windows; `hostremap.py`). Live-tested with injected keys on the PC only.

### Fixed
- Screen firmware: a banner or album-art frame that arrived while the screen was drawing was drawn into the middle of the other picture; frames now wait until the draw is done. **[built]**
- The effect dropdown on the Lighting tab turned into a text box after the keyboard connected; it is pick-only again.
- **[built]** Firmware: the screen clock could stand still over a deep sleep (it came back showing the time the keyboard went to sleep). Causes found in the code: ChibiOS reset the ERTC, the clock that counts the sleep, at every processor start, so a reset during or after a sleep lost the count and the clock restarted from the copy saved before the sleep; only the seconds of the day were counted (sleeps over 24 h lost days); and a sleep that could not be measured still sent the old time to the screen as if it were right. Now the ERTC and a time anchor in its battery-powered registers survive a processor reset, the count includes days, and a time that is known to be wrong is not sent to the screen or saved until the PC app sends the real time. Built, not hardware-tested; which cause the owner hit is not known yet. Owner test and trace fields in [docs/battery-optimizations.md](docs/battery-optimizations.md). Date arithmetic is unit tested (`tests/clock`).

### Fixed
- The RGB audio effect on Windows used a loopback call the stock `sounddevice` does not have; it now uses the spectrum module's capture back ends (pyaudiowpatch, soundcard or Stereo Mix). Not tried with real audio yet.

### Changed
- Screen firmware RAM: start-up code, the font, the upload page and other cold code now run from flash, which frees 1520 bytes of RAM (12 free before, 1532 now). The flash routines stay in RAM (checked on the disassembly). **[built]**, not yet run on the module.

## v1.0.0-rc.5 (release candidate, 2026-12-08)

New typing tools in the firmware and the PC app. Flash the new firmware and use the new app together. Tested on the owner's keyboard (basic use) unless marked [built].

### Added
- **[HW]** Firmware: **SOCD cleaning** for games: 4 key pairs, last key wins, first key wins or neutral, an on/off key, set in the PC app under Settings. Pauses while Caps Word is on. See [docs/socd.md](docs/socd.md).
- **[HW]** Firmware: **Caps Word**, **Repeat key** and **Alt repeat key**; key codes in the Keymap list under Extras. Alt repeat is **[built]**. See [docs/caps-word-and-repeat.md](docs/caps-word-and-repeat.md).
- **[HW]** Firmware and PC app: **Advanced keys** tab on the Keyboard page: 8 **tap dances** (tap, hold, double tap, tap then hold), 8 **combos** (two keys together) and 8 **key overrides** (for example Shift+Backspace = Delete). Stored in the keyboard and run by QMK's own engines. Key codes Tap dance 0 to 7 are in the Keymap list (Extras). See [docs/advanced-keys.md](docs/advanced-keys.md).
- **[HW]** PC app: **Macros** tab on the Keyboard page: 16 macros of typed text, key taps, holds and waits, and the Macro 0 to 15 key codes. See [docs/macros.md](docs/macros.md).
- **[built]** PC app: setting **Save changes to the keyboard automatically** (Settings > Defaults, off by default) for Advanced keys, Macros and SOCD. Tested in the app with a fake keyboard only.
- Docs: new pages for SOCD, Caps Word and Repeat, Advanced keys and Macros; feature table in [docs/features.md](docs/features.md); a printable key manual, [docs/OpenZoom_TKL_Dyna_Key_Manual.pdf](docs/OpenZoom_TKL_Dyna_Key_Manual.pdf), also attached to this release.

### Changed
- The firmware is about 7 KB larger than rc.3 (about 76 KB of 256 KB flash).

### Fixed
- Letters in a SOCD pair (A, D, W, S) came out lowercase under Caps Word; SOCD now stands aside while Caps Word is on.

### Not included
- Mouse keys and a leader key were tried and left out (mouse keys changed the USB descriptors; the leader key was unreliable and little used).

## v1.0.0-rc.3 (release candidate, 2026-12-08)

Firmware and the PC app change in this release. Flash the new firmware to get Ctrl + knob.

### Changed
- **[HW]** Firmware: the screen menu is now moved with **Ctrl + knob** instead of Fn + knob (easier on the hand). Ctrl + knob no longer sends Ctrl+volume. Without Ctrl the knob is volume, also on the Fn layer.

## v1.0.0-rc.2 (release candidate, 2026-12-08)

The firmware source is unchanged since rc.1 (the release is now built by GitHub Actions, so the image is a different build of the same code). The PC app has new features.

### Added
- **[HW]** PC app: **Update firmware** button (Settings > Keyboard). Finds the newest GitHub release (pre-releases included), downloads its flasher zip, checks the SHA-256 of the zip and of the image, asks twice, enters flash mode and flashes with the bundled dfu-util. Windows only. Flashing the rc.1 release from the app worked on the owner's keyboard.
- **[built]** PC app: custom key code box in the keymap. Type a hex code (for example `0x0004`) and apply it to the selected key. QMK system codes (bootloader, reboot, clear EEPROM range) ask for confirmation first.
- **[built]** PC app and `tools/winhid.py` also recognise the USB ID `1209:CA75` (requested from pid.codes) besides `5542:C987`. The firmware still uses the stock ID until the request is approved.
- Release builds now come from GitHub Actions (`release.yml`): firmware, Windows app zip and flasher zip are built from the tagged source, released as a draft, and published after the owner checks them. Signing with SignPath is prepared and starts once the project is approved (see [docs/code-signing.md](docs/code-signing.md)).

### Changed
- PC app: the keyboard's own settings (USB rate, debounce, deep sleep, lights-off, screen-off and Bluetooth dim times, settings backup and restore, Enter flash mode, Update firmware, How to flash) moved from Keyboard > Tool to **Settings > Keyboard**. Same behaviour and texts. They stay greyed out until the keyboard is connected.
- PC app: the Settings page scrolls and switches to one column in narrow windows; help texts and buttons wrap.
- Flasher zip: now includes `libwinpthread-1.dll`, which dfu-util needs.

### Notes
- **[HW]** The firmware built by CI (Linux gcc, 69,416 bytes) was flashed and works on the owner's keyboard. It is a different binary from the Windows-toolchain build (hashes differ), so release notes list the hashes of the files actually published.
- The Windows app is not signed yet; SmartScreen may warn.

## v1.0.0-rc.1 (release candidate, 2026-12-08)

Firmware and the PC app change together in this release. Flash the new firmware, then use the new app (the app's new Tool-page timers and Enter DFU button need it).

### Added
- Three more idle timers in the PC app (Tool page): lights off (5 s steps, default 60 s), screen off (minutes, 0 = default: 3 on Bluetooth, 10 otherwise) and Bluetooth dim time (seconds, default 20). New EEPROM block (8 bytes) below the settings block; the VIA macro buffer now ends at 3751. **[HW]** works (owner 2026-12-08).
- Settings backup and restore in the PC app: keymap, knob, layout options, lighting and Tool settings as one JSON file. Per-key colours and the screen are not included. **[built]**, covered by unit tests, not tested on hardware.
- "Enter flash mode (DFU)" button in the PC app (asks first; firmware starts the bootloader 300 ms after the command) and a "How to flash" link. **[HW]** works (owner 2026-12-08).
- The screen clock is saved to flash every 3 minutes and used as the starting time after all power is removed (screen unplugged and battery disconnected). It is the time of the last save, so it is behind by the outage until the PC app syncs. **[HW]** works (owner 2026-12-08, all power removed; with the PC app closed the time returned at once), not tested on hardware.
- GitHub Actions job that builds the firmware on every change (pinned QMK commit) and prints the SHA-256. The hash is reported, not enforced: compiler versions change the bytes. Issue templates (bug report asks for board revision, firmware version, connection mode).
- The PC app sets the screen clock over the screen's own Bluetooth link when the USB cable is not connected (Settings > Screen time, on by default; the phone app must be closed). Format seen from the phone app and confirmed on hardware: the frame sets the time. Weather still needs the cable (no Bluetooth weather command seen). PC app version is now 1.0.0-beta. **[HW]** time frame sent from a script (owner 2026-12-08); the app's automatic fallback is **[built]**, not tested.
- Wireless key frame gap lowered: 2.4 GHz 2 ms to 1 ms, Bluetooth 5 ms to 3 ms (`HID_GAP_24G_MS`, `HID_GAP_BT_MS`). Faster when several keys are typed together. **[HW]** basic test (owner 2026-12-08: no doubled letters, NKRO works on both); long-run use not checked; revert with `-DHID_GAP_24G_MS=2 -DHID_GAP_BT_MS=5`.
- Charger IC marking recorded in the hardware notes (`4056 NKG476000 2550`, TP4056-class assumed, not verified).

### Changed
- The PC app is now called **OpenZoomTKL Toolbox** (`OpenZoomTKLToolbox.exe`, release zip `OpenZoomTKLToolbox-<version>-windows.zip`). Settings stay in `%APPDATA%\OpenZoom`, so they carry over. Sidebar pages are now GIF Upload, Keyboard, Screen (weather, time, system monitor) and Settings. App version string is `1.0.0-rc.1`.
- Restoring a settings backup now lists what actually changed (keys, brightness, effect, each Tool setting).
- After the screen comes back (cable or power change), the clock is re-sent about 1 s later and again 4 s after. The PC app's system monitor frames no longer keep that from happening (it could take minutes before). **[HW]** owner 2026-12-08.

### Notes
- Settings saved by older firmware are kept. The VIA macro buffer is 8 bytes shorter (ends at 3751), which only matters if you use many macros.
- Weather still needs the USB cable; there is no Bluetooth weather command.
- Not tested on hardware in this release: settings backup and restore on the keyboard, reconnect after long sleep, battery life.

## v1.0.0-beta.3 (pre-release, 2026-12-08)

### Added
- Deep sleep time is a setting: PC app, Keyboard tab, Tool page, "Deep sleep after N minutes" (1 to 240, default 10, saved in the keyboard). The screen goes off at the same time when that is shorter than the normal screen-off time. **[HW]** set and saved from the app (owner 2026-12-08); the 10-minute default is not separately tested.
- The screen clock catches up after processor deep sleep: the ERTC runs from the internal low-speed oscillator, is calibrated against the main timer while the keyboard is awake, and the time spent asleep is added to the screen clock. Counters in `winhid.py trace`. **[HW]** owner 2026-12-08: the screen time was right after a sleep; accuracy over long sleeps is not measured.

## 2026-12-07, later changes (Unreleased, 0.1.0-dev)

### Changed
- Connection mode changes now clear all keys on both outputs: `clear_all_keys()` on every switch (mode keys, cable in or out), an all-keys-up report (keyboard, NKRO, media, system, mouse) to the new output, and again when that output becomes usable (wireless link up, USB configured), so no host keeps a key it thinks is still down. A key held while the cable is plugged in (or while booting on the cable) is dropped at the first USB connection, so the computer does not repeat it; it works again once released and pressed anew. **[built]**, not tested on hardware.

### Removed
- Removed 2026-12-07: the Space+Z / Space+X sleep-time choice while plugging in the cable. Removed at the owner's request after a hardware test (a key held during plug-in is repeated by the computer; that repeat also happens without this function). Deep sleep after 10 minutes is the only setting now.

### Added
- Fn+Backspace = screen menu back / exit submenu (both Backspace cells). **[HW]**
- Fn+Insert = battery level on the number row while held; it overrides the lights setting (lights switch on only while held). **[HW]**
- Extra keys (`zd_keys.c`): Fn+N NKRO toggle with green/red flash (NKRO on by default) **[HW]**; Fn+Win Windows key lock **[HW]**; Fn+Q / Fn+W held 5 s Windows / Mac layout, Fn+Shift + light keys bottom light (4 modes), Fn+Left Shift+R held 5 s factory reset. The last four are **[built]**.
- 16 bytes of settings EEPROM for the bottom light and sleep time; the VIA macro buffer shrank by 16 bytes. Keymap version is now 10 (VIA keymap resets once). **[built]**
- Bluetooth-only battery savings (earlier idle yield, LED dim after 20 s, screen blank after 3 min). **[built]**, not measured.
- PC app: sidebar redesign; system monitor (CPU/GPU temperature, fan, network) and the optional elevated sensor helper (LibreHardwareMonitor, scheduled task `OpenZoom Sensors`, UDP 127.0.0.1:47613, windowless, Update button when outdated, message when administrator rights are missing); tray icon, close to tray, single instance, Start with Windows (`--minimized`); overlapped USB reads; app icon (`scripts/make_icon.py`); Linux hidraw backend (never run on real Linux). **[built]**; tray basics confirmed on the owner's PC.
- PC app: per-key colours page switches the keyboard to the per-key effect by itself. **[built]**

### Changed
- Fn+RShift+R now restarts the keyboard instead of entering DFU. DFU entry by keys is LShift+RShift+B only (Esc at plug-in bootmagic and the DFU button remain). **[built]**
- Fn+RShift+Del is permanently unmapped (owner decision).
- PC app weather icons follow what the screen draws (verified by the owner): 1 sunny, 2 partly cloudy, 3 cloud, 4 rain (also thunderstorm), 5 snow, 6 clear night, 7 cloudy night; icons 0 and 8 are not offered. **[HW]**
- The screen keep-alive pulse is off (`ZD_SCREEN_KEEPALIVE_MS 0`) since the UART break-flag fix. **[HW]**
- Test-build DFU fallback (`DFU_FALLBACK_MS`) removed from `config.h`.

### Fixed
- LED matrix labels of the bottom letter row (Z to slash on columns 2 to 11, right Shift 12 and 13): the N flash and the BT host key flashes hit the wrong keys. **[built]**
- PC app: stray 0x1C screen reports no longer break VIA commands; narrow Settings cards no longer squeeze spin boxes.

## 2026-12-07 (Unreleased, 0.1.0-dev)

### Added
- Two-stage battery idle: lights turn off after 1 minute, screen and radio sleep and the processor deep-sleeps after 10 minutes. Wake by key, knob or cable. **[HW]** with 1-minute test timers; the 10-minute release timers are **[built]**.
- Hot standby: while the cable is in, the last wireless host stays connected, so unplugging switches to wireless almost at once. **[HW]**
- Screen driver and radio driver rewritten from the protocol notes ([docs/protocol-specs.md](docs/protocol-specs.md)). **[HW]**
- Caps Lock indicator on the Caps key LED (white, state-based). **[HW]**
- Pairing shows a fast blue flash on the selected host key. **[HW]** for Bluetooth pairing; the blue flash is not separately confirmed on Bluetooth.
- Link lights: the selected host key blinks green while connecting and stays green when connected. **[HW]** partly.
- RGB keys on the Fn layer: Fn+Up/Down brightness, Fn+Left/Right effect speed, effect, hue and saturation keys. **[HW]** for RGB effects and brightness (basic); the speed and hue keys are **[built]**.
- Per-LED colour effect and a per-key colour page in the PC app. **[built]**
- USB keyboard endpoints poll at 8 kHz by default. **[HW]** as part of the lat1 build.
- Eager debounce option (set from the web configurator Tool page). **[HW]** basic, lat1 build.
- Release build script and a release image without debug logs. **[HW]** basic.
- Debug logs (radio and screen logs) behind a build flag, `ZD_DIAG`. **[built]**
- Weather and time: the PC app's Weather tab sends the weather to the screen. **[HW]** weather; automatic lookup and one-click send **[built]**.
- Time and date sync from the PC to the screen. **[built]**
- Weather and time are remembered and sent again to the screen after a restart. **[built]**
- PC app: Keyboard tab with a keymap editor (drawn keyboard, click a key, click a code), Lighting page with a colour wheel, and a Tool page for USB polling rate and debounce. Reading settings works; writing changes is **[built]**, not yet recorded as tested.
- PC app: layout options Split Space, Split Left Shift, Split Right Shift, Split Backspace and ISO-Enter. Split Space is stored in the keyboard and **[HW]**; the other four are kept in the app only and **[built]**.
- PC app: knob keys (knob down and up per layer). **[built]**
- PC app: Settings tab (UI scale, theme, auto-connect, default GIF speed, weather units), auto-connect to the keyboard, and a resizable window. **[built]**
- PC app: GIF speed control (1 to 40) and a frame-by-frame preview before upload. **[HW]** GIF upload works.

### Changed
- Fn+Up and Fn+Down now send RGB brightness keys instead of the previous keys. **[HW]** basic.
- The default debounce is eager with 5 ms, per the latest commit (the Tool page can change it). **[HW]** basic on the lat1 build.
- Faster key matrix scan, on by default. **[HW]** lat1 build: about 8,000 scans per second on the cable, up from about 1,700.
- Debug logs are off in the release build. **[HW]** basic.
- Keys pressed before the wireless link is up are dropped, not stored and typed later. **[HW]**
- The web configurator still uses the keyboard's original USB ID until the project gets its own. **[built]**

### Fixed
- Screen off no longer hangs the keyboard: a break or framing error on the screen line no longer traps the main loop. **[HW]**
- Radio line break and error interrupts are cleared at start-up, so a break cannot hang the radio link. **[HW]**
- Receiver shows green but sends no keys: the radio's "+CONN: Connected" reply is now read correctly. **[HW]**
- While pairing, the keyboard no longer polls the radio for its connection state. **[HW]** (pairing and reconnection basic).
- Fn+Caps (sleep now) on battery: the screen and processor sleep path was corrected. The fix is **[built]** and was not retested after the change.

## 2026-12-06 (Unreleased, 0.1.0-dev)

### Added
- Wired USB keyboard: HID keys, N-key rollover, layers, knob, and the VIA keymap in flash. **[HW]**
- Cable plug and unplug switch between USB and the last wireless host. **[HW]**
- Bluetooth with three host profiles (BT1, BT2, BT3). Tap Fn+Z/X/C to switch, hold 3 seconds to pair. **[HW]** basic.
- 2.4 GHz with the original receiver: Fn+V switches, hold 3 seconds to pair. Pairing needs the receiver unplugged and plugged in again, which the original firmware also needs. **[HW]** basic.
- Screen: Fn+Del turns it on and off, the knob moves through the screen menu, and Fn+Esc goes back. **[HW]**
- Screen blanks on battery and wakes at once on a key press. **[HW]**
- Battery level on the number row while Fn+Backspace is held. **[HW]**
- Fn+Caps sleep now, on battery only. **[HW]** before the later fix, not retested.
- Idle yield on battery: after 10 seconds without input the processor pauses briefly between scans. **[HW]**
- Reset log, scan rate and counters, read with `tools/winhid.py trace`. **[HW]**
- Radio and screen AT log, read with `tools/winhid.py rlog`. **[built]**
- Bluetooth GIF and image upload to the screen, with a command-line tool and the first PC app (v0.1). **[HW]**
- DFU entry by LShift+RShift+B and Fn+RShift+R (Fn+RShift+R only restarts since 2026-12-07). **[HW]**. Entry by holding Esc while plugging in, and by the DFU button, is **[built]**.
- Restore-from-backup round trip tested with the original image. **[HW]**
- Documentation: architecture, hardware, flashing and recovery, testing checklist, and contributing guide.

### Changed
- Keyboard name is now OpenZoom TKL Dyna; Bluetooth names are OpenZoom TKL BT1 to BT3. **[built]**
- Wireless and screen run in their own modules; the main processor talks to them over serial links.
