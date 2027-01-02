# Bug hunt: OpenZoom firmware and PC app

Checked: branch `screen-smooth-themes-zfpb3g` at `9650d0a` (1.1.2-beta.1). No source code was changed. No keyboard was connected, so nothing was flashed or written.

**Status words.** *Reproduced*: run on a PC against the real code with a fake keyboard or fake radio module. *Confirmed by code*: traced by reading, not run. *Suspected*: plausible, part of the chain is not proven. Nothing here was seen on the real keyboard.

Paths: `FW` = `firmware/qmk/keyboards/meletrix/zoom_dyna`, `APP` = `pc-app`.

**Fixes (2026-12-31).** The text below describes the bugs as found, at `9650d0a`. All are fixed except B15, which needs your signing key; see the table.

| ID | Fix | Test |
|---|---|---|
| B1 | old radio times are moved up each pass | `tests/radio` (fails on the old driver) |
| B2 | the app sends the replacement table, empty or not, on every connect | `test_bughunt.py` |
| B3 | your lighting is kept on disk while a program's is on; Save stores yours, not the program's | `test_bughunt.py` |
| B4 | the last byte guards a macro write | `test_bughunt.py` |
| B5 | a damaged settings file is kept as `settings.damaged.json` | `test_bughunt.py` |
| B6 | layer lights still waiting are written before the save | `test_bughunt.py` |
| B7 | a held combo is let go before the table changes | `tests/extras` |
| B8 | after a reconnect the same keyboard is opened; with two, never the other | `test_bughunt.py` (the choice only) |
| B9 | settings values are checked before anything is written | `test_bughunt.py` |
| B10 | the keyboard notes damaged blocks and the app names them | `tests/extras`, `test_bughunt.py` |
| B11 | no Windows key from SOCD or replacements while game mode blocks it | `tests/socd`, `tests/extras` |
| B12 | the lighting is read back after saving | `test_bughunt.py` |
| B13 | old download folders are removed; with a keyboard already in flash mode and none seen, the app asks again | `test_qt_update.py` (the question) |
| B14 | a release Windows refuses is tried again | `test_bughunt.py` (not on real Windows) |
| B15 | **not fixed**: run `python tools/sign_release.py keygen` on your PC (docs/signing.md) | |
| B16 | the key counter waits only for a time just ahead | none |

Fixed since: a lighting key **on the keyboard** pressed while a program's lighting is on saved the program's colour. The app now hands the keyboard your own values, which the key brings back before it acts (`zd_proglight.c`, `tests/proglight/`). Needs the new keyboard firmware and app; not tried on the real keyboard.

The carried-over items near the end were not changed.

## Summary

| ID | Severity | Where | Status | Title |
|---|---|---|---|---|
| B1 | High | Firmware | Reproduced | Wireless stops working after about 25 days without a wireless key press |
| B2 | Medium | Both | Reproduced | Per-program key replacements stay on the keyboard after the app dies |
| B3 | Medium | Both | Reproduced (restart), Confirmed by code (save) | A program's lighting can replace your own lighting for good |
| B4 | Medium | App | Reproduced | An interrupted macro save leaves mixed macros that still play |
| B5 | Medium | App | Reproduced | A damaged settings file is overwritten, losing all app settings |
| B6 | Low | App | Reproduced | "Saved on the keyboard" while a layer light was still waiting to be sent |
| B7 | Low | Firmware | Confirmed by code | Changing advanced keys from the app while a combo is held can leave a key stuck |
| B8 | Low | App | Confirmed by code | With two identical keyboards, a resent write can reach the other one |
| B9 | Low | App | Confirmed by code | A backup with a wrong value type restores only partly |
| B10 | Low | Firmware | Confirmed by code | Power loss during Save silently resets a settings block |
| B11 | Low | Firmware | Confirmed by code | SOCD pairs and replacements can produce the Windows key in game mode |
| B12 | Low | App | Confirmed by code | "Lighting saved" can follow a failed lighting write |
| B13 | Low | App | Confirmed by code | Updater leaves download folders; no board check for a keyboard already in DFU |
| B14 | Low | App | Suspected | A key replaced on the PC can stay down after the lock screen |
| B15 | Low | Both | Confirmed by code | Downloads are checked for damage, not for who made them (known design) |
| B16 | Low | Firmware | Confirmed by code | The screen's key counter can freeze after 25 idle days |

No Critical bug was found. No bug was traced to upstream QMK.

## High

### B1. Wireless stops working after about 25 days without a wireless key press
- **Where:** `FW/wireless_radio.c:282` (`reached`), `:469` (`cmd_start_next`, `last_hid_ms`), `:698` (`tx_pump`, `next_tx_ms`), `:935` and `:1011` (`last_conn_req_ms`), `:941` (`bat_due`).
- **Root cause:** `reached(now, t)` is `(int32_t)(now - t) >= 0`. A time more than 2^31 ms (24.8 days) old reads as *in the future*. `last_hid_ms` only changes when a key frame is sent by radio, so on the cable it goes stale. Every module command waits for it, including the ones that would reconnect.
- **Trigger:** the keyboard stays powered and running (for example on the cable, PC on) for more than 24.8 days without sending a key by radio. Then switch to BT or 2.4 GHz.
- **Expected:** it connects. **Actual:** no command and no key is sent to the module. It recovers by itself only around day 49.7, or after a reset.
- **Reproduced:** `tests/radio/` builds the real `wireless_radio.c`. Day 24: 20 of 20 key frames sent. Day 26 to 40: 0 of 20, 0 commands.
- **Not proven:** that the keyboard's millisecond timer really runs that long without a reset in your use (deep sleep on battery may differ).
- **Smallest fix:** at the top of `radio_task`, keep old times from ageing past 60 s:
  ```c
  if ((uint32_t)(now - g.last_hid_ms) > 60000u) g.last_hid_ms = now - 60000u;
  if ((uint32_t)(now - g.last_conn_req_ms) > 60000u) g.last_conn_req_ms = now - 60000u;
  if ((int32_t)(now - g.next_tx_ms) > 60000 || (int32_t)(g.next_tx_ms - now) > 60000) g.next_tx_ms = now;
  ```
  Tried on a scratch copy: 20 of 20 key frames on every day up to 40. Do the same for `bat_due`.
- **Regression test:** `tests/radio/test_radio.c`.

## Medium

### B2. Per-program key replacements stay on the keyboard after the app dies
- **Where:** `APP/openzoom_app/appprofiles.py:210` (`if prof is None and self.applied is None: return False`); the firmware's `FW/zd_appmap.c` has no time limit.
- **Trigger:** focus a program with replacements, then end the app from Task Manager (or it crashes). Start it again with another program in front.
- **Expected:** the replacements are gone. **Actual:** they stay until a profiled program is focused and left, or the keyboard is unplugged. They also follow the keyboard to another PC if you switch to wireless while the cable stays in, or use a KVM.
- **Reproduced:** 4 replacements before the kill, still 4 after the restart.
- **Fix:** send an empty table once on every connect (`applied = object()` as "unknown"). Better also: the firmware drops the table if the app is silent for some seconds.
- **Test:** kill and restart the `Engine` against `FakeVia`; expect an empty table on the first tick.

### B3. A program's lighting can replace your own lighting for good
- **Where:** `APP/openzoom_app/appprofiles.py:161-182` (`sync_light` keeps your lighting only in memory); `APP/openzoom_qt/kbdbridge.py:475` (`saveLighting` saves whatever is in the keyboard now).
- **Trigger A:** a profile's lighting is on, the app is killed, restarted and the program is focused again. **Trigger B:** press Save on the lighting page, or a lighting key on the keyboard, while a profile's lighting is on.
- **Expected:** your lighting returns. **Actual:** the profile's colour is taken as yours (A), or written to the keyboard's memory (B).
- **Reproduced (A):** your hue 10, after restart and leaving the program 200.
- **Fix:** keep `light_saved` in the settings file until restored; restore the own lighting before any `rgb_save`, then put the profile's back.
- **Test:** as above, expect hue 10; and `saveLighting` during a profile stores hue 10.

### B4. An interrupted macro save leaves mixed macros that still play
- **Where:** `APP/openzoom_app/via.py:247-255` (`macro_write`).
- **Trigger:** unplug, sleep or a transport error between two 28-byte writes. It can also be hit by playing a macro during a save.
- **Expected:** old or new macros, or none. **Actual:** the first block is new and the rest old, and the last byte is still 0, so the keyboard types the mixture. A mixture of commands could run something you did not write.
- **Reproduced:** 28 characters of the new text followed by 12 of the old.
- **Fix:** VIA's own convention: write a non-zero last byte first, then the blocks, then 0 last. The firmware already refuses to play while the last byte is not 0.
- **Test:** fail after one block; expect `buffer[-1] != 0`.

### B5. A damaged settings file is overwritten, losing all app settings
- **Where:** `APP/openzoom_app/settings.py:33` (`except Exception: return {}`) with `update()` at `:65`.
- **Trigger:** `settings.json` is cut short or not valid JSON (power loss, sync program, hand edit). Then any change in the app, including remembering the last page.
- **Expected:** the damaged file is kept and you are told. **Actual:** it is replaced by a file with one key; profiles and preferences are gone.
- **Reproduced:** `{'last_page': 'keys'}` is all that is left.
- **Fix:** on a parse error, rename to `settings.damaged.json` before returning `{}`, and log it. `autocorrect.py:387` already protects its file this way.
- **Test:** write half a file, call `update`, expect the copy to exist.

## Low

### B6. "Saved on the keyboard" while a layer light was still waiting to be sent
- **Where:** `APP/openzoom_qt/kbdbridge.py:549-561`; queue at `_ll_next` / `_ll_flush`.
- **Trigger:** change two layer lights quickly and press Save before the first write ends.
- **Actual:** the save runs before the second write. The app shows both as saved; the keyboard kept one. **Reproduced.**
- **Fix:** run Save only after the light queue is empty. **Test:** see `pc-app/tests/test_bughunt.py`.

### B7. Changing advanced keys while a combo is held can leave a key stuck
- **Where:** `FW/zd_extras.c:75` (`combos_build` overwrites `cmb[]`, which holds each combo's running state), called from `rebuild()` at `:137`.
- **Trigger:** hold a combo, and the app writes any advanced-key entry at that moment.
- **Actual:** the combo loses `active`, so its release is never sent. Narrow timing; not run.
- **Fix:** release active combos before rebuilding (`clear_keyboard()` is enough). **Test:** host test: press combo, set an entry, release, expect an empty report.

### B8. Two identical keyboards: a resent write can reach the other one
- **Where:** `APP/openzoom_app/hid_win.py:66` (`find_raw_path` takes the first match), used again at `:175` and `:204` after a reconnect.
- **Trigger:** two Dyna keyboards plugged in; the one in use drops off the bus during a save.
- **Fix:** remember the device path or serial and reopen only that one; warn when there are two.
- **Test:** a fake path list with two entries in changed order.

### B9. A backup with a wrong value type restores only partly
- **Where:** `APP/openzoom_app/backup.py:176` (`loads` does not check the values in `tool`), crash at `:259` (`t["lights_s"] // st`).
- **Trigger:** import a backup edited to `"lights_s": "x"`.
- **Actual:** keys and lighting are written, then a `TypeError`. **Fix:** check every number in `loads`, before anything is written. **Test:** `loads` must reject it.

### B10. Power loss during Save silently resets a settings block
- **Where:** single-copy blocks with a checksum, for example `FW/zd_socd.c:46-64`; also extras, smart, layer light, per-key colours.
- **Actual:** on next start the checksum fails and the block is back to defaults, with no message.
- **Fix:** report "a settings block was reset" to the app; two copies only if it happens in practice.
- **Test:** corrupt one byte, expect the flag.

### B11. SOCD pairs and replacements can produce the Windows key in game mode
- **Where:** `FW/zd_socd.c:147` (`valid_key` allows up to right GUI); `FW/zoom_dyna.c:456` runs SOCD before `zd_game_process` at `:487`.
- **Trigger:** put GUI in an SOCD pair or as a replacement target, then turn game mode on. Contrived.
- **Fix:** refuse GUI in `valid_key`. **Test:** `valid_key(KC_LGUI)` is false.

### B12. "Lighting saved" can follow a failed lighting write
- **Where:** `APP/openzoom_qt/kbdbridge.py:475-486`: `rgb_kept = now` uses the app's values, not what the keyboard holds.
- **Trigger:** a colour write fails just before Save. **Fix:** read the lighting back after saving. **Test:** fail `rgb_set` once, then save.

### B13. Updater: leftover folders, and no board check for a keyboard already in DFU
- **Where:** `APP/openzoom_qt/updatebridge.py:172` and `:522` (`mkdtemp`, never removed); `kbFlash` at `:199`.
- **Actual:** each download stays in the temp folder. A device already in DFU is a generic Artery chip, so the app cannot tell which board it is; the Hall Effect check only knows the last connected keyboard.
- **Fix:** delete the folder after use; ask the user to confirm the board when starting from DFU.

### B14. A key replaced on the PC can stay down after the lock screen (Suspected)
- **Where:** `APP/openzoom_app/hostremap.py:100-113`.
- **Trigger:** hold a key replaced with a modifier and lock Windows; the release happens on the secure desktop and the hook never sees it.
- **Fix:** release everything held on session lock. Needs a Windows test.

### B15. Downloads are checked for damage, not for who made them
- **Where:** `APP/openzoom_app/release_key.py:4` (`MODULUS = ""`).
- The checksum comes from the same release as the file. Anyone who can publish a release can ship firmware. This is a documented choice; signing would close it.

### B16. The screen's key counter can freeze after 25 idle days
- **Where:** `FW/zd_screen_keep.c:213` (`(int32_t)(now - count_at) < 0`), `count_at` set only at `:218`. The same pattern as B1.
- **Trigger:** the screen stays on, a count was sent, then no counted key for more than 24.8 days of running time.
- **Actual:** new counts are not sent until about day 49.7. **Fix:** compare `(uint32_t)(now - last_sent) < COUNT_EVERY_MS`. **Test:** host test with a shifted timer.

## Second pass

Each pattern was searched for again, mainly in the files with few or no findings.

| Pattern | Looked at | Result |
|---|---|---|
| Old 32-bit times read as future (B1) | every `(int32_t)(now - t)` in the keyboard and screen sources | one more: B16. The other times are set again before use or guarded by a flag |
| Temporary state not undone after the app dies (B2, B3) | game mode, auto-correct pause, lamps, theme light | pause and lamps expire by themselves; game mode is turned off at the next start |
| Multi-step write with no commit mark (B4) | theme light, auto-correct, screen upload, backup restore, key map history | the first three have a commit or checksum; a restore cut off in the middle leaves a partial key map (same as B9, run it again to finish) |
| "Done" shown though the write may have failed (B6, B12) | settings bridge (`smartbridge.py:108` reads back on failure) | no further case found |

The Windows-only and QML files still could not be run, so this pass is by reading.

## Carried over from earlier work (looked at afterwards)
| Item | Now | Checked by |
|---|---|---|
| A long macro typed while the radio link is not up loses its oldest key frames | **Fixed.** A macro waits up to 3 s for a link that is starting or connecting. A host that does not answer is not waited for longer. | `tests/radio/` (fake module) |
| Unsaved key-light or setting drafts are replaced on reconnect | **Fixed** for key lights, layer lights, single-key colours and keyboard settings. They are written to the keyboard again if it went back to what it had saved; a value changed on the keyboard meanwhile wins. Drafts are not kept after the app is closed. | `test_bughunt.py` |
| A key held while the cable or host changes is not sent again | **Fixed for Ctrl, Shift, Alt and Windows keys only** (`zd_held.c`). Other keys stay released until pressed again, on purpose: they would type or repeat on the new host by themselves. Mod-tap keys are not covered. | `tests/held/`, release build |
| Sensor helper task uses Windows defaults; a failed library check on reinstall stops sensors | **Fixed in the sources**: runs on battery, no time limit; a failed check leaves the old installation; set up from a standard account (with an administrator's password) it runs as the system and that account can start it. The exe in `sensors_helper/bin` is built from these sources on Windows, and releases build it again. | `sensors-helper` workflow on a Windows runner (install, task settings, reply, changed library refused, uninstall, and a standard account starting it). **Not tried on a laptop on battery; the prompt typed from a standard account was not tried by hand** |
| Apps 1.1.0 and 1.1.1 count pre-releases when looking for updates | **No change possible** in released apps. Beta files have their own names, so those apps find nothing to install from a beta; while a beta is the newest release they report that instead of offering the last stable one. | read (`release.yml`, `make_release_package.sh`, v1.1.1 sources) |
| "SOCD fails most of the time" | The owner reports that key pairs work; what failed before was saving the mode and switching them on or off. Every mode, on and off, is now saved, kept over a keyboard restart and shown again in the app. The old cause was not pinned down, and this was not tried on the real keyboard. | `tests/socd/test_socd_keys.c`, `test_bughunt.py` |

## Later pass: screen menu, Bluetooth pairing, the tests

All fixed. Found by reading the code and with tests on the PC; none was tried on a keyboard.

- **Pairing command without the key chord (defence in depth).** `zd_prov_core.h` `zd_prov_gate` looked at the first frame of a transfer only, while `zd_screen_hid.c` passed on all of it, and the screen reads a stream of frames. A program on the PC could put a presence frame (0x69) behind a harmless one, or inside one cut short, and pair its own key or remove the owner's. Now a transfer is one whole frame, and one with a presence frame inside is dropped. Such a program could probably also replace the screen's firmware over the cable (not checked), so this closes the easier way only.
- **Key store failure.** `ble_radio.h` `ble_pair_task` left the command waiting for ever: the app got no reply and the screen did not sleep.
- **Stale page menu.** `menu.h` `mn_task`: an open menu kept the old page list after the app changed the pages.
- **Crash when the tests ended** (exit 139 with every test passed, any file that opens the app window): Python's last garbage collection met PySide objects already gone. `pc-app/tests/conftest.py` leaves that collection out. The real app was not seen to do it.
- **Test that failed once** (`test_qt_smart.py::test_smart_tabs`): 20 runs on a loaded machine, no failure. Not explained, not changed.

## Full pass over all code (2027-01-01)

Started at `b8be3f2`. No keyboard was connected: nothing below was tried on real hardware. "Test" means a new test that fails on the old code and passes now.

| ID | Severity | Where (line in the fixed code) | Trigger | Fix | Checked by |
|---|---|---|---|---|---|
| C1 | High/Medium | `FW/wireless_radio.c:699` | On battery with no host in reach, or after the cable is pulled, messages that could never be sent kept the radio module and the processor awake: the battery drained | such messages no longer count as work | test `tests/radio` |
| C2 | Medium | `firmware/screen/app/oza_upload.h:182` | A theme upload is given up, then a picture or firmware upload starts within 15 s: the screen went on using the half erased theme | the erased theme is remembered as gone | test `test/upload_host.c` |
| C3 | Medium | `APP/openzoom_app/ble_link.py:331`, `ble_feed.py:230` | Over Bluetooth, one keyboard answer later than 3 s put every later answer off by one: for example a shifted keymap | late answers are matched and dropped | test |
| C4 | Medium | `APP/openzoom_app/ble_feed.py:112` | A failed Bluetooth handshake left the connection open; the screen takes only one, so the next try could not get in | it is closed | test |
| C5 | Medium | `flasher/Flash_OpenZoom.bat:108` | The text of an error message had a bare `)` inside a block. By the rules of `cmd` that ends the block and stops the whole file with a syntax error when it reaches it, right after the flash was written: no "DONE", no advice after a failure | no bracket in that text | test that looks for such brackets; **not run on Windows** |
| C6 | Low/Medium | `FW/zd_extras.c:153`, `:221` | Changing one table of the advanced keys while a combo or override is held: a key stays down (B7 was fixed in part only) | everything held is let go first | test `tests/extras` |
| C7 | Low/Medium | `FW/zd_batlog_core.h:67` | Right after the battery log begins a new sector, all records were read one sector too late | start of the log counted rightly | test `tests/batlog` |
| C8 | Low/Medium | `firmware/screen/app/theme.h:3120` | A theme with a 12 px font on the last widget: a system page vanished (one widget read behind the end) | loop ends at the last widget | test, theme fuzzer |
| C9 | Low/Medium | `APP/openzoom_app/screenfeed.py:368` | Live data switched off and on within a moment stayed off | a new run does not see the old stop | test |
| C10 | Low/Medium | `APP/openzoom_app/audio.py:93` | Audio lights stood still after Windows changed the output device | the capture is opened again | test (fake device) |
| C11 | Low/Medium | `APP/openzoom_app/extras_tab.py:122` (old window) | The advanced keys could not be read; one edit then wrote 24 empty rows | nothing is saved before it was read | test |
| C12 | Low, safety | `APP/openzoom_qt/updatebridge.py:218`; `APP/openzoom_app/settings_tab.py:630` (old window) | A board already in flash mode could be flashed without the question which board it is (Hall Effect or stock) | asked every time; the old window also refuses a connected Hall Effect board | test (new window); read (old one) |
| C13 | Low, developer tool | `tools/winhid.py:293` | Any problem in the screen's write test or restore before something was written: endless recursion in place of the message, and the screen stayed in its boot loader | it leaves the boot loader and says why | read |
| C14 | Low, test tool | `tools/batprobe.py:28` | Always said "nothing sent": it read the byte next to the answer | the right byte | test |
| C15 | Low | `tools/film/pack.c:209` | A film of flat colours only: division by zero | no shapes are made then | test |
| C16 | Low | `tools/setup_windows.ps1:37` | The packages of the app's window (PySide6) were not installed | they are | read |
| C17 | Low | `FW/zd_screen_keep.c:260` | After a restart the screen showed 0 degrees though no weather was ever received | nothing is shown | test `tests/keep` |
| C18 | Low | `theme.h:575`, `parts.h:112`, `APP/openzoom_app/parts.py` | Shrunk text at the right edge left a rest; the battery part showed "charging" or "low" in the wrong states | as named | tests |
| C19 | Low | `firmware/screen/app/screen.ld` | The plain build without Bluetooth did not link | theme code that may be slow stays in flash | build |
| C20 | Low | `screen.c:1954` | Uploads over Bluetooth ran at the slow clock; a clock step after 24.8 days | fixed | build and read only |
| C21 | Low | `APP/openzoom_app/ble_feed.py:89` | Two first uses at the same moment made two Bluetooth loops | lock | test |
| C22 | Low | `APP/openzoom_app/sysinfo.py:383`, `:465` | Huge network speed for a moment when the main adapter changes; no graphics values at all when the card reports no power | both handled | tests |
| C23 | Low | `APP/openzoom_qt/kbdbridge.py:1211`, `:1490` | An edit made while an automatic save was running was lost | it is saved after that one | test |
| C24 | Low | `APP/openzoom_app/ble_provision.py:295` | One lost answer at the end of pairing left the PC with the old key | asked again | test |
| C25 | Low | `APP/openzoom_qt/gifbridge.py:255` | Cancel while the picture was prepared was ignored by the Bluetooth upload after it | it counts | test |
| C26 | Low | `APP/openzoom_qt/backend.py:232` | Two city searches at once: the slower, older one could win on the page | only the last city counts | test |

**Found, not changed**
- B15 (release signing): needs the owner's key.
- Old tkinter window (not in the releases, left alone on purpose): Cancel during the USB check of a GIF does not stop the Bluetooth upload; a program added under Programs first takes the lights shown before; clearing the city during a search leaves the grey placeholder; loading a theme file does not refresh the "Also show" lists; a macro recorded on the keyboard while the Macros page is open can be overwritten by Save.

**How deeply**
- Read line by line: all keyboard firmware (stock and Hall Effect board; not `board.h` and `keyboard.json` in detail), the released screen firmware (not its art tables), all Python of both app windows except part of `screentheme.py` (lines 1850 to 2424), `designkit`, `designs`, `design_*`, `looks`, `scene_view`, `motion`, `themeimg` and `aclayouts`, the sensor helper, the large QML pages, the flasher, the workflows, build and release scripts, `winhid`, `kbflash`, `screenwrite`, `batprobe` and the Bluetooth tools.
- Skimmed: small QML parts (every name they use was checked against the Python side), `perf.h`, `probe.h`, `ble_beacon`, `hardware/he-pcb/scripts`.
- Not reached: the test images `ble_test`, `hello`, `v1`, `psram_*`, parts of `live3d`; the renderers that made the theme art (`tools/render_*`, `tools/scenes`, `tools/blackhole`, `tools/make_model.py`, guide and manual makers); the board design.
- Run with sanitizers and random input, no errors: themes, parts, scenes, and the settings channels for advanced keys, program names, game mode, steering, SOCD, layer and program lights. The other settings channels (auto-correct, theme lights, smart keys, battery log, lamps) were read only.
- Not run: `tests/he_test/run.py` and `tests/zoom_dyna_he/run.py`, which need a netlist made by KiCad.

### Follow-up (2027-01-02)
Fixed the two rare cases found above, both with a test: a picture chosen while another is being packed could mix into the upload
(`gifbridge.py`, the upload now keeps the picture it started with); a Bluetooth command still waiting behind a long theme upload
when its caller gave up ran later anyway (`ble_feed.py` `Radio._wait` drops it and says "busy").

Looked at what the pass above had not, and found no further bug:
- Random input under sanitizers: auto-correct (damaged word lists with a right checksum, random packets), theme lights and lamps
  (`tests/fuzz/`). The smart-key and battery-log channels: fuzzed below.
- App drawing code: 1500 random setups over all 26 theme designs, and 250 over the screen's own pages with odd text; `screentheme.py`
  lines 1850 to 2424 and `themeimg.py` read. `designkit`, `designs`, `design_*`, `looks`, `scene_view` were run, not read line by line.
- Screen test images (`ble_test`, `hello`, `v1`, `psram_*`, `ble_beacon`): they build; not read. Developer scripts: a static check
  (pyflakes) only. The board design and the theme-art renderers' output were not reviewed.

### Smart keys and battery log (2027-01-02)
`FW` = `firmware/qmk/keyboards/meletrix/zoom_dyna`. Not tried on a keyboard.

| ID | Severity | Where | Trigger | Fix | Checked by |
|---|---|---|---|---|---|
| D1 | Medium | `FW/zd_taphold.c` `zd_taphold_forget` | Reset what Mod-Tap learned, then unplug: it all came back (only RAM was cleared) | written to flash at the next quiet moment | `tests/fuzz/fuzz_smart.c`, fails on the old code |
| D2 | Medium | `FW/zd_health.c` `zd_health_task` | Switch health counting off: what Mod-Tap learned was lost at every unplug (only the health counter caused a save) | Mod-Tap changes count too | same |
| D3 | Medium | `FW/zd_batcal_core.h` `zd_bc_learn` | "Empty" was judged by the shown level, which comes from the learned curve itself: the empty point could creep up with each discharge | judged by the module's own figure (new log flag) or 3.45 V | `tests/batlog` |
| D4 | Low/Medium | same | A charge the log did not see (clock not set yet) joined two discharges into one | a rise of 0.3 V ends the discharge | `tests/batlog` |
| D5 | Low | same | A record half written as the power went counted as "cable, battery full": the next partial discharge could calibrate | such a record is skipped | `tests/batlog` |

Also run: random keys, app packets, restarts and power cuts for switch health, Mod-Tap, macros after the fact and cat mode together
(`fuzz_smart.c`, 600 000 steps) and for the battery log (`fuzz_batlog.c`, 96 000 records, 702 writes cut off), under sanitizers; the
app's battery summary and key health with random data. No memory error.

## Phase 1: map

### Commands (32-byte raw HID reports)
| Command | Bytes | Range / check | Keyboard code | App code |
|---|---|---|---|---|
| VIA standard (keymap, encoder, buffer, macros, lighting) | `[id, ...]`, buffers: offset hi, lo, length up to 28 | QMK checks | QMK `via.c` | `via.py` |
| Custom set / get / save | `[0x07/0x08/0x09, channel 0, value id, sub, payload]`; unknown answers `data[0]=0xFF` | per value id | `zd_tune.c` and the module of each id | `via.py` |
| id 4 settings | sub 0 USB rate 1..8, 1 debounce ms 0..255, 2 debounce mode, 5 deep sleep, 6 lights, 7 screen, 8 dim, 9 DFU (magic `0xD5`) | range checked | `zd_tune.c` | `via.py` |
| ids 5, 6, 8 to 15 | SOCD; extras `(type<<4 | index)`; layer light; theme light (begin, data, commit); game; steering; battery log; smart; lamps; auto-correct | see module | `zd_socd.c`, `zd_extras.c`, `zd_autocorrect.c`, ... | `via.py`, `autocorrect.py` |
| id 7 replacements | sub 0 clear, 1..24 `[row, col, keycode lo, hi]` | keycode not checked; position checked | `zd_appmap.c` | `appprofiles.py` |
| Per-key colours `0x2A` | info, write, read, save | index and count | `zd_perkey.c` | `perkey` code in the app |
| Audio `0x2B`, screen boot-loader test `0x2C` | | | `zd_audio.c`, `zd_screen_rom.c` | app |
| Screen pass-through `0x1C` | `[1]` type, `0x80` = more; `[2..3]` offset; `[4]` seed; `[5]` length up to 24; `[6..7]` CRC; `[8..31]` | screen checks CRC and bounds | `zd_screen_hid.c`, `firmware/screen/app/screen.c` | `oza.py`, `screenflash.py` |
| Diagnostics `0x1D`-`0x20`, `0x21`-`0x24` (diagnostic builds) | byte offset | bounded | `zd_screen_hid.c` | tools |
| Bluetooth VIA relay (screen command `0x7D`) | one 32-byte report behind an authenticated link | allow-list: no macros, DFU or reset | `zd_btvia_core.h` | `ble` code in the app |

### Persistent storage
EEPROM (4096 bytes, wear-levelled): QMK settings, keymap and macros up to 3439; smart 3440 (auto-correct settings at +10); steering 3504; layer light 3540; extras 3560; SOCD 3736; timers 3752; settings 3760; per-key colours 3776; weather 4080. Internal flash sectors: auto-correct 72..103, theme light 104..113, battery log 114..117, health 118..119, wear levelling from 120. Screen: upload area `0x200000`..`0xFF0000`. PC: `settings.json`, auto-correct lists, key map history, battery log, backups.

### Shared state, threads and timers
- Firmware: one main loop runs keys, radio, screen link and HID; USB and UART interrupts feed queues. No watchdog in release builds. State machines: radio (phases, link, command queue, frame queue), screen link, upload and update, game, steering, auto-correct, cat lock, lamps.
- App: Qt window thread, one worker thread for keyboard jobs, per-program engine, keyboard hook thread, screen and monitor feeds, Bluetooth link.

### Assumptions that do not hold (mismatches)
1. The app assumes it will be alive to undo temporary changes; the keyboard keeps them (B2, B3).
2. The app assumes a save includes everything shown; queued writes may not have arrived (B6, B12).
3. The app assumes macro writes complete; the keyboard plays whatever is there (B4).
4. The radio code assumes its time stamps are recent (B1).
5. Replies: only partly identified by content. Checked: a late or foreign reply is rejected by command and position (`via.py:82-95`), so this holds.

## Phase 2: combined scenarios

Outcome: **bug** = one of the above; **holds (run)** = tested; **holds (read)** = traced in code; **not checked**.

| # | Scenario | Outcome |
|---|---|---|
| 1 | 30 days on the cable, then pull it and type on 2.4 GHz | bug B1 (run) |
| 2 | Same, then switch BT1/2/3 to get it back | bug B1: commands are blocked too (run) |
| 3 | App killed while a profile is active, then KVM to another PC | bug B2 |
| 4 | Profile light on, PC crashes, reboot, program auto-starts | bug B3 |
| 5 | Profile light on, user presses a lighting key on the keyboard | bug B3 |
| 6 | PC sleeps during a macro save | bug B4 |
| 7 | Macro key pressed while the app is saving macros | bug B4 |
| 8 | Power cut during app start-up writes, damaged settings file | bug B5 |
| 9 | Drag two layer light sliders, press Save, unplug | bug B6 |
| 10 | Hold a combo, app restores a backup | bug B7 |
| 11 | Two keyboards, hub reset during a save | bug B8 |
| 12 | Edited backup imported over Bluetooth | bug B9 (USB and Bluetooth alike) |
| 13 | Unplug during Save of SOCD pairs | bug B10 |
| 14 | Game mode on with a GUI pair, rapid left/right | bug B11 |
| 15 | Lock Windows while holding a replaced key on wireless | B14 (suspected) |
| 16 | Late VIA reply while the system monitor streams to the screen | holds (read) |
| 17 | Random upload and update packets with a cancel in between | holds (run, 300,000 packets) |
| 18 | Damaged animation file, shown on the screen | holds (run, 100,000 inputs) |
| 19 | Damaged auto-correct block with a good CRC, then typing | holds (run, weak coverage: only 6 corrections) |
| 20 | Theme zip with `../` paths, update zip with `../` paths | holds (read) |
| 21 | Auto-correct list with XML entity expansion | holds (read) |
| 22 | Tap dance changed by the app while held | holds (read) |
| 23 | App crashes while auto-correct is paused for a program | holds (read): pause ends after 60 s |
| 24 | App crashes in game mode, restarts | holds (read): restart sends "off"; stays on while the app is dead |
| 25 | Profile changes while a PC-replaced key is held | holds (read): release uses what was pressed |
| 26 | Macros typed, then logs sent to someone | holds (read): macro, auto-correct and screen data are redacted |
| 27 | Sleep and wake with a key held, then host change | modifiers sent again since (see Carried over) |
| 28 | Long macro while the radio is still reconnecting | fixed since (see Carried over) |
| 29 | Screen upload, cable pulled half way, plug in again | not checked on the screen side beyond packet fuzzing |
| 30 | DST change while the screen shows a clock and the PC sleeps | not checked |
| 31 | 300% DPI on a second monitor with non-ASCII user folder | not checked |

## Phase 3: what was run and what was only read

**Run**
- `tests/radio/`: real radio driver with a fake module (address and undefined-behaviour sanitizers).
- A script against a fake keyboard: B2, B3 (restart), B4, B5, B6 (now `pc-app/tests/test_bughunt.py`).
- `bughunt/fuzz_upload.c`, `fuzz_oza.c`, `fuzz_autocorrect.c` with sanitizers: no errors.
- Release build with `-Wextra -Wshadow`: one warning in this project (`FW/zoom_dyna.c:158`, a comparison that is always false; harmless).
- `cppcheck` on the keyboard sources: one report at `zd_screen_keep.c:170` (the length test should come before the read; no overrun with the fixed texts used).
- `pyflakes` on the app: no real error.
- App tests before this hunt: 940 passed, 105 skipped.

**Only read:** B7 to B15, the protocol map, and the "holds (read)" rows.

## Manual test checklist (real keyboard)
1. B1: leave it on the cable for 25 days or more, then switch to 2.4 GHz. (Or a test build with a shifted timer: ask first, it must be flashed.)
2. B2: end the app in Task Manager with a replacement active; type.
3. B3: with a profile light on, press Save, unplug, replug.
4. B4: unplug during a macro save; play macro 0.
5. B7: hold a combo and save advanced keys.
6. B14: hold a replaced modifier, Win+L, unlock, type.
7. Sleep, hibernate and USB wake with a key held.
8. BIOS and boot menu typing; KVM switch with a modifier held.
9. Battery: low level, charging, sleep and reconnect on all four hosts.
10. 20 quick plug/unplug cycles while the app is open.
11. Fast typing during a theme upload over USB.
12. SOCD on your own setup: note which keys, mode and connection fail.

## Not checked, and why
- Real hardware: none connected. Timing, USB suspend, radio module behaviour and power loss cannot be faked well.
- The radio module's own firmware and the 2.4 GHz receiver: closed.
- Screen firmware: the Bluetooth stack itself (ROM) was not reviewed. Menus, pairing and key storage were looked at later (below).
- Windows-only code (keyboard hook, tray, Bluetooth, DPI, sensor helper) could not run here.
- QML layout, high DPI, several monitors, non-English paths, comma decimals.
- Keyboard packet handlers for the settings channels were read, not fuzzed (most were fuzzed later, see Full pass).
- Lightly read at that time only (read in full later): `zd_sleep`, `zd_provision`, `zd_xpad`, `zd_batlog`, `zd_steer`, `zd_trace`, `themebridge`, `screenflash`, `weather`, `sysinfo`, `smartbridge`.

## The five fixes to do first (done)
1. **B1** radio time stamps. Small change, and the keyboard is unusable on wireless without it.
2. **B4** macro save order. A few lines; stops mixed macros.
3. **B2** clear replacements on connect.
4. **B3** keep and restore your own lighting.
5. **B5** keep a copy of a damaged settings file.
