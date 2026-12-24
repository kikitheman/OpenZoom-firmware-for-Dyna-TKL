# GPU-drawn interface

Status: **this is the app of the releases.** Start it from source with `python -m openzoom_qt` (needs `pip install -r pc-app/requirements-qt.txt`).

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

The window is `qml/bench/Bench.qml`, with the drawn keyboard in the middle: [ux-keyboard-first.md](ux-keyboard-first.md). Pages, saving and the bridges below are described in
[ux-redesign.md](ux-redesign.md).

- **Bridges** (Python, one per subject): `backend.py` (app settings, weather, clock), `kbdbridge.py` (everything on the keyboard), `themebridge.py`, `gifbridge.py`,
  `gamebridge.py`, `smartbridge.py`, `updatebridge.py`, `services.py` (background work), `shell.py` (tray, single instance). `keynames.py`: readable key names.
- **`uxbridge.py`**, what the window itself needs: `nav` (pages by name, old names still work), `reach` (what works over the present link, and why not), `sync` (what the
  keyboard would forget; one save, one undo).
- **`qml/bench/`**: the window, one file per page (`KeysBench.qml` ...), and its small parts. Colours and sizes only in `Ui.qml`.
- **`qml/`**: **deprecated**, the window before it (`python -m openzoom_qt --old`): no new functions there, it will be removed. A few parts are still shared. `Main.qml` is its window. `AreaMenu`, `DeviceLine`, `SaveBar`, `KeyboardView` (the one drawing), one file per page (`KeymapPage.qml` ...), and small parts:
  `Page`, `Section`, `SetRow`, `Fold`, `Bar`, `Toggle`, `Dropdown`, `Segmented`, `MorphButton`, `HoldButton` ... Colours and sizes only in `Theme.qml`. A new file needs a line in `qmldir`.
- Background jobs keep away while an upload, a theme or screen write or a firmware flash runs; auto connect backs off after failed attempts.
- **Tests** use a stand-in keyboard (`tests/fakevia.py`), never a real one. `tests/test_qt_ux.py` opens every page and checks menu, links, saving, undo and putting back.
  `OZ_SHOTS=<folder> OZ_LOOKS=light,dark,narrow,off,ble` saves pictures of all pages. `python tools/ux_coverage.py` checks that no function got lost.
- Real-hardware checks: [qt-hardware-test.md](qt-hardware-test.md).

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
