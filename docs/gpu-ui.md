# GPU-drawn interface (preview)

Status: **preview, [built] and checked with tests on Qt's software renderer; the D3D11 window opens and draws on the owner's PC.
Nothing here replaces the tkinter app yet.** Start it with `python -m openzoom_qt` (needs `pip install -r pc-app/requirements-qt.txt`).

## Why a new toolkit

tkinter draws on the CPU, one native widget at a time. Measured on the owner's PC (see CHANGELOG, "app speed"): the window was ready
after 4.6 s, a page of 280 widgets took 1.3 s to show for the first time, and stretched pictures cost 5-15 ms per widget. Lazy pages and
background reads fixed the freezes (window ready in 0.8 s), but the cost per widget stays, and smooth motion (pills that stretch,
buttons that turn into bars) has to be redrawn by hand on canvases.

Qt Quick (QML) draws the whole window as a scene graph on the GPU (Direct3D 11 on Windows; the preview prints the API it got:
`first frame after ~550 ms; graphics API: Direct3D11`). Animations run on the render thread, gradients, rounded corners and opacity cost
nothing per frame, and controls are described declaratively.

## Choice: PySide6 + Qt Quick (QML)

| Option | GPU | Look and motion | Size | Licence | Verdict |
|---|---|---|---|---|---|
| **PySide6 / Qt Quick** | yes (D3D11, Vulkan, Metal, OpenGL) | full control, built-in animation system, shaders | about 60-90 MB bundled | LGPL-3 (fits GPL-3 project) | **chosen** |
| Dear PyGui | yes (immediate mode) | game-tool look, little layout, no accessibility | about 15 MB | MIT | too limited for these pages |
| Flet (Flutter) | yes (Skia/Impeller) | good, but a separate Flutter runtime and a web-style event layer | about 100 MB | Apache-2 | larger, Python is a thin client |
| Slint | yes | good, Python binding is beta | small | GPL-3 or commercial | binding too young |

## What exists now (`pc-app/openzoom_qt/`)

- `backend.py`: the only bridge to the existing code. It reuses `openzoom_app.settings`, `theme.ACCENTS`, `hid`, `hid_guard` and `via`
  unchanged. USB work runs on a thread and comes back as signals.
- `qml/Theme.qml`: colours, accent (live from the same setting as the tkinter app) and the "Smooth animations" switch.
- Controls: `SideMenu` (gliding pill), `Segmented` (gliding tabs), `Toggle` (squash), `MorphButton` (button to progress bar),
  `HoldButton`, `Skeleton` (shimmer, wipe-in), `SearchField` (unrolls), `GradSlider`, `Card`. They are the controls from the motion previews.
- Pages (all checked with fake keyboard/screen links in tests and offscreen renders, none on the real hardware yet):
  - **Settings**: complete (every app setting, validated by the same code as the tkinter app; typeface list; reset).
  - **Screen**: weather lookup, icon choice, send, clock sync, automatic weather refresh, live system monitor (sent to the keyboard).
  - **Theme**: look, colours, background and animation, clock, show, spots, screen font, live preview (image provider), send and back
    to default; pages on the screen, live PC data feed, notifications and now playing options, spectrum colours, timers, banners,
    accent-colour lighting, screen brightness. Not ported: own font files, the click-to-move layout editor, save/load theme file.
  - **GIF upload**: file dialog, animated preview, fit mode, compression, USB upload to the OpenZoom screen firmware, Bluetooth
    fallback to the stock firmware, cancel.
  - **Keyboard** (tabs): connection, keymap, lighting, lighting per layer, macros, advanced keys, SOCD, per-key colours, program
    profiles, keyboard settings (backup, restore, flash mode), firmware update (keyboard from GitHub, screen module with the same
    confirmations and safeguards as the classic dialog).
  - **Shell**: tray icon, close to tray, single instance, remembered window size, restart, background services (auto connect, clock).
  - Also: own font files (clock, text, whole screen), save/load theme file, layout editor (click and drag on the preview), full
    sensors setup (one Windows administrator prompt), light/dark/system theme (applies at once), UI scale (applies after restart),
    keyboard focus rings and screen-reader names on the main controls, and a quit confirmation while the screen firmware is written.
  - Not ported: the "Font size" setting (the Qt interface uses UI scale instead); Windows notification toasts (the classic app has none).
- Background jobs (auto connect, unplug check, program profiles, clock, weather, system monitor, brightness) keep away while an upload,
  a theme/screen write or a firmware flash runs, and auto connect backs off after failed attempts. Settings are written atomically.
- Everything above was tested with fake keyboard/screen links and offscreen renders only. **Nothing from the Qt interface has been run
  against the real keyboard or screen yet.**
- `tests/test_qt_preview.py`: loads the window offscreen, opens each page, checks the pill position and the backend and the services, theme extras and update bridge (22 tests with `tests/test_qt_update.py`).

## Packaged build (checked 2026-12-16)

Since v1.0.0 this is the release app: `tools/OpenZoomToolbox.spec`, built by `tools/make_pcapp_package.sh` and the release workflow.

`pc-app/openzoom_qt_app.py` is the entry point. A PyInstaller folder build (Python, Qt and every package inside; no install needed on the
PC) was made with `--windowed --exclude-module tkinter`, the unused Qt modules excluded, and `openzoom_qt/qml` added as data. Result: a
**186 MB** folder, `OpenZoomQt.exe` starts and draws its first frame in **0.45-0.5 s** (1.2 s the first time after a build) on Direct3D 11.
The first build crashed because `openzoom_app/theme.py` imported tkinter; that import is now optional.
Where the size is: Qt DLLs and plugins about 145 MB, of which the software OpenGL fallback (20 MB), translations (9 MB) and the
unused Quick Controls styles (Material, Universal, Fluent, ...) can still be cut; not done yet.

Bundle data the Qt build needs (all added with `--add-data`/the spec `datas`): `openzoom_qt/qml` -> `openzoom_qt/qml`, `openzoom_app/assets` ->
`openzoom_app/assets`, and `sensors_helper/bin` -> `sensors_helper` (the optional full-sensors helper; without it Settings says "the sensor
helper is missing from this build").

## Not yet checked

- Frame rate and smoothness on the owner's screen (only the first frame and the API were observed).
- Scaling at 125-200 % Windows display scaling, light mode, and the typeface setting in QML.
- Packaging: trimming the folder, a clean-PC run, antivirus behaviour, and the release workflow / flasher zip.

## Migration plan (each step ships on its own, the tkinter app stays the default until the last one)

1. Done: Settings, Screen (without monitor), Theme (core), GIF upload.
2. Keyboard connection layer as a `QObject` model (replaces `keyboard_tab.py` state): keymap, layers, lighting, macros, SOCD, per-layer
   lighting. The keymap view and per-key colour wheel become QML canvases. About 6 days.
3. Theme page and screen preview: the preview renderer is PIL code today; keep it in Python and show its image through an image provider. About 3 days.
4. GIF upload, screen firmware update dialog, tray, notifications: the non-UI parts (`oza`, `screenflash`, `tray`) are reused as they are. About 3 days.
5. Packaging, light theme, scaling, accessibility pass, then make it the default and keep tkinter as `--classic` for one release. About 3 days.

Total: about three weeks of focused work. The risk is not Qt itself but the keymap and per-key editors, which are the most custom drawing.
