# PC app: optimisation and QA pass

Scope: the Qt Quick app (`pc-app/openzoom_qt/`), the `openzoom_app` modules it uses, and `pc-app/tests/`. The old
tkinter app was not touched beyond running its existing tests. Nothing here changes the theme file format (`.ozt`)
or any HID / Bluetooth protocol.

## How it was tested

- **Whole test suite**, file by file, before the first change (baseline) and after the last one, offscreen
  (`QT_QPA_PLATFORM=offscreen`). Before: 59 files, all passed. After: 60 files (one new), all passed, same counts
  except `test_designs.py` (71 -> 74, the new Shepherd theme added meanwhile). The whole suite also passes in one
  process (`pytest tests/`).
- **The whole app, offscreen**, through a driver kept outside the repo: `main()` with every device, radio and
  network call stubbed (raw HID path lookup, transports, the screen radio, weather, update check, tray, audio,
  spectrum), settings in a temporary `%APPDATA%`, themes folder in a temporary home. It opens every page, measures the
  first frame, idle CPU and memory, and CPU with the window hidden while the preview plays. Each run was done on
  the current tree and on a "before" tree (the last commit plus the uncommitted files as they were before this
  pass). In these app runs no HID or Bluetooth traffic reached any device. The test suite runs are another matter.
  Until the fix below (`test_qt_shell.py` / `conftest.py`), every run of the suite, the baseline included, could
  send live-feed and brightness frames to the plugged-in keyboard. This was found only late in this pass.
- **New tests** in `pc-app/tests/test_app_qa.py` (18) cover the fixes in rendering, the feed, the theme bridge, the
  controls, the brightness slider, the hidden preview, the per-key retry and the keymap layer. The first QML control
  tests were checked to fail against the old QML.

## Bugs found and fixed

| Where | Bug | Fix |
| --- | --- | --- |
| `Toggle.qml`, `Segmented.qml`, `SpinField.qml`, `GradSlider.qml`, `ThemeRow.qml`, `ExtrasPanel.qml` | The controls set their own value on click/edit, which broke the owner's binding: after that the control no longer followed the setting (a refused change stayed shown, a change made elsewhere, e.g. an undo or an imported theme, was not shown). | The controls only emit the change; the owner sets the value. Text fields re-sync when the value changes. |
| `PageTheme.qml` | Two switches were bound to `backend.get(...)` once and never updated. | `SettingRow`, which follows the setting. |
| `PageScreen.qml` | The Level slider sent the brightness it had *before* the drag. | It sends the dragged value. |
| `PageSettings.qml` | Default GIF speed spin box was limited to 10 while the levels go to 40. | Limit from `gifModel.speedLevels`. |
| `LabeledSlider.qml` | The number beside the slider did not move while dragging. | Shows the dragged value. |
| `themebridge.py` | A banner, timer or countdown sent before the live feed was switched on created the feeder with an empty data collector; switching the live feed on later reused it, so the screen got no system monitor and no extra sources. | One-shot frames go through a plain sender; only the live feed creates the feeder. |
| `screenfeed.py` | The "strings" (track, notification lines) were meant to be repeated every 5 s, but the timer was reset with every value frame, so they were never repeated; and they were marked as sent before the send, so a failed send was not retried. | Repeat every 5 s, mark only after a successful send. |
| `kbdbridge.py` | A failed per-key colour write dropped the LEDs it carried (an unused `failed()` existed): those keys kept their old colours on the keyboard. | The LEDs stay pending and go with the next write or the save. |
| `KeymapPanel.qml` | With layer 3 chosen, a keyboard with fewer layers left the panel on a layer that does not exist (empty keys). | Back to layer 0 when the layer count drops below it. |
| `services.py` | `stop()` ran twice on quit (menu and `aboutToQuit`), restoring the keyboard twice. | Runs once. |
| tests: `test_qt_shell.py`, `conftest.py` | The shell tests' window started the real live feed 1.5 s after it was made: `live_feed` is on by default and `_autostart` was not stubbed there. The feed, its notification and media readers, and its brightness frames then ran for the rest of the pytest process. They used the real raw-HID path, so with the keyboard plugged in, running the suite sent live-feed frames to it. The tkinter Theme tab tests likewise left the screen brightness retries running (4 x 15 s), and those found the real keyboard again after the test. | The shell fixture stubs `_autostart` and shuts the theme bridge down. `conftest.py` now replaces `hid.find_raw_path` / `hid_win.find_raw_path` (and `ble_feed.fallback`) for the whole session, not per test, so a thread a test leaves behind cannot find the keyboard either. Tests that want a keyboard keep setting their own fake. |
| tests: `test_qt_preview.py`, `test_qt_shell.py` | The window fixture left its system monitor timer running. Later tests in the same process kept getting monitor reports: tk's update loop also delivers Qt's timer messages on Windows. Once a test's stubs were undone, those reports went through the real `send_report`. | The fixtures stop the services timers and the keyboard worker. See below. |

### `test_screenflash_dialog.py::test_the_transport_is_closed_after_an_error_and_the_window_close_asks`

It passes alone (18 of 18 runs, also 6 in parallel) and fails when `test_qt_preview.py` runs before it in the same
pytest process: `closed == [1, 1]` instead of `[1]`. Traced: the second close came from the thread `oz-qt-monitor`
(`services._mon_work -> weather.send_report`). The monitor timer of the Qt window fixture in `test_qt_preview.py`
was never stopped. While the dialog test pumped tk events, Windows delivered that Qt timer too. The monitor then
opened and closed the dialog test's fake transport. The fixture fix above removes it (`test_qt_preview.py` +
`test_screenflash_dialog.py` in one process: 23 passed). In a run of the whole suite in one process, the leaked live
feed of `test_qt_shell.py` (previous row) also kept opening and closing the dialog test's fake transport. That also
failed `test_the_window_shows_steps_and_keeps_the_result` (the 50 % step was never shown in time). Both leaks are
fixed.
Nothing was wrong in the dialog itself.

## Optimisations (measured before/after; anything that did not measurably help was dropped)

| What | Before | After |
| --- | --- | --- |
| `screentheme.to_image` (RGB565 -> image, 320x172) | 10 ms | 1.15 ms (byte tables; bit-identical for all 65536 values) |
| Background fill, gradients | 23.8 ms | 0.8-0.95 ms (per-row/per-column tables; identical to the per-pixel result) |
| Background fill, picture | 9.2 ms | 1.0 ms |
| Preview refresh, Classic | 16 ms | 7.7 ms |
| Preview refresh, Sequoia / Big Sur Night | 29 / 48 ms | 11.7 / 11.1 ms |
| Preview refresh: settings file | rewritten on every refresh (~2 ms) | written only when the options changed |
| "My:" (imported) theme: reading the `.ozt` | parsed for every `get()` (60 per refresh) | read once, re-read when the file changes (size/mtime); deleted file is noticed |
| Live feed with no keyboard connected | read every sensor once a second (3.5 ms CPU/s) | waits until the keyboard or the screen radio is reachable; banners are still consumed |
| Theme preview playing, window hidden to the tray | 7.6-8.6 % CPU | 0.2-0.4 % (the preview plays only while its page is visible and the window is not hidden or minimised; same for the GIF page) |
| Theme preview playing, visible | ~8 % CPU | ~3 % (faster render) |
| Whole app idle, no keyboard (20 s) | 1.25-1.33 % CPU | 0.39-0.47 % |
| Memory after start (RSS) | 123-127 MB | 120-121 MB |
| First frame after process start | 850 ms | 810-830 ms (no real change) |

Checked and left alone: `settings.get` parses the file per call (0.05 ms, not worth a cache); startup is dominated
by Qt/QML loading.

## What could not be tested without hardware

- Real USB HID and Bluetooth transfers (live feed, per-key writes, firmware/screen updates, time sync, weather):
  only their app-side logic was tested, with fakes. The feed's "reachable" check (`usb_sender.ready`) needs a
  plugged-in keyboard or a paired screen to be seen working.
- Real GPU rendering: runs were offscreen (software). Tray icon and Windows startup entry were stubbed.
- Sensor sources that are not on this machine (e.g. `nvidia-smi`).

## Open points (not changed)

- At quit, QML prints many `Cannot call method ... of null` messages while the context objects go away (also before
  this pass; deleting the window before the engine did not change it). Harmless.
- The per-key panel rebuilds its whole repeater on every colour change; noticeable only on slow machines.
