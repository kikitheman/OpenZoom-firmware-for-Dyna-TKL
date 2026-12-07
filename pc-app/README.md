# OpenZoom PC app (v0.1)

Uploads a still image or GIF to the Zoom TKL Dyna screen over Bluetooth LE
(the screen module's own radio, same path as the phone app). Windows 11.
Protocol: `docs/lcd.md`. Only the image-upload sequence is implemented; the app
never sends OTA, reset or factory commands.

## Run (no command line)
Double-click `run_openzoom.bat` (or `run_openzoom.pyw`). On first run, if bleak/pillow
are missing, a window offers to install them. A prebuilt single-file exe can be built with
`python -m PyInstaller --onefile --windowed --name OpenZoom --collect-submodules bleak --collect-all tkinterdnd2 --paths . run_openzoom.pyw`
(output in `dist/`, not committed).

Developer install: `python -m pip install -r requirements.txt`; run `python -m openzoom_app`.

Close the phone app first. Select a file, choose Fill (crop) / Fit (black bars) /
Stretch, check the animated preview (exactly what is uploaded), then Upload to keyboard.
Cancel stops between writes.

## Look and feel
Theme: ttk `clam` with our own dark/light colours (`theme.py`); follows Windows light/dark via darkdetect;
DPI-aware, pixel-sized fonts. sv-ttk was dropped: its image-based widgets cost 60-170 ms per widget per
resize step (measured ~500 ms per step for this window); now ~17-30 ms per step. While the window is being
resized the notebook is swapped for an empty frame (every Tk widget is a Windows child window) and restored
~120 ms after the last size change; the keyboard drawing and GIF preview are redrawn once after resizing.
Drag-and-drop of an image onto the window uses tkinterdnd2 (optional).

## GIF slot
Only slot 2 is used. A Slot 1 experiment (swapping table ids 3/4 in the blob) wiped slot 2, see the
table ids in `protocol.py`; the code stays in `protocol.build_image_blob(slot=...)` for a future
two-GIF package but is not shown in the UI.

## Keyboard tab (USB cable only)
Native replacement for the web configurator, using the open VIA protocol (HID 0xFF60/0x61, 32-byte
reports) with the OpenZoom firmware as reference. Pages: Keymap (a vector-drawn TKL: click a key,
click a code in the categorised palette; each click is written to the keyboard at once and shown as
"Applied"), Lighting (effect, brightness, speed, hue, saturation, each with a number box; Save keeps
it), Tool (USB polling rate, debounce mode/ms). Key positions come from the firmware's keyboard.json
(matrix + LED positions); key sizes are standard TKL sizes and the knob/screen placement is approximate.
The keyboard is drawn by this app itself (no vendor artwork). Optional: put your own photo at
`pc-app/assets/keyboard_photo.png` (git-ignored) and the keys are drawn as translucent overlays on it;
the overlay uses the same layout, so the photo should be a straight top-down shot cropped to the board.
Layout toggles (Split Space, Split Left/Right Shift, ISO-Enter, Split BSpace) redraw the board so every
matrix cell (e.g. the 3 space switches) can be selected and rebound. Only Split Space is stored in the
keyboard (VIA layout-options bit 0, as in the firmware's via.json; other bits are preserved); the other four
are remembered in the app's settings file only, because the firmware defines no bits for them. The vendor
page's bit order is unknown, so do not expect it to see them. ISO-Enter assumes the ANSI `\` cell (2,13)
is the ISO `#` key; split piece widths are approximate. Knob: Knob Down/Up are the keyboard's dynamic encoder
entries per layer (VIA 0x14/0x15; firmware has ENCODER_MAP_ENABLE), Knob Press is matrix cell (5,10).
No mouse keycodes are offered (mouse keys are disabled in the firmware). Transport is ctypes (`hid_win.py`); hidapi has no wheel for this Python.
Reset keymap sends the QMK `dynamic_keymap_reset`. Bootloader jump and EEPROM reset are never sent.
Verified against the firmware source and a read-only query of a real keyboard; writes are untested
on hardware (see below). The effect list is derived from the firmware's enabled effects.

Owner write tests (one at a time): click a key, click a code, press the key; change brightness and
Save, unplug/replug; set debounce mode/ms and Apply; set USB rate 2000 Hz, replug, check the rate;
Reset keymap.

## Weather tab
Looks up a city (Open-Meteo geocoding + forecast, no key; only the city name goes to the geocoder, the forecast
request carries the resulting coordinates) and sends the screen's weather frame over USB:
screen cmd `0xFE`, payload `00 | icon | current | max | min` (temps = |degC| x 10 big-endian, bit 15 = negative),
wrapped in a Raw-HID 0x1C report that the keyboard firmware forwards to the screen (`zd_screen_hid.c`; no firmware
change needed). Verified: frame bytes equal `tools/winhid.py` framing and the vendor page's payload layout (tests).
Inferred: the icon mapping (copied in behaviour from what the vendor page sends: 1 sunny, 2 partly cloudy, 5 cloudy,
6 rain or clear night, 7 snow or partly cloudy night, 8 thunder). Untested on hardware: that the screen accepts and
draws it. **Dry run is on by default** (shows the bytes only). Owner test: look up your city, untick Dry run, press
Send to keyboard; the screen's weather page should update. Try the icon override 0..8 to learn what each icon looks like.
Auto-refresh sends every 30 minutes while the app is open. CLI dry run: `python -m openzoom_app.weather CITY`.

## Frames and speed
1. Source FPS is taken from the GIF frame durations. If above 60 FPS, frames are dropped
   evenly to 60 first.
2. The keyboard stores at most 9 frames; more are evenly sampled down to 9.
3. So the played rate is not the source FPS; it is set by the GIF speed control.

GIF speed control: slider "Slower" to "Faster" plus an exact-value box, levels 1-40, remembered
between runs in `%APPDATA%\OpenZoom\settings.json` (outside the repo). Level L is sent as device
delay byte `41 - L` (1..40) in the frame table. Level 31 (byte 10) is the slowest the phone app
allows; lower levels go slower than the phone app.

Known: this is the only value the uploader writes there; the phone-app range is bytes 1-10.
Unknown (unmeasured): the byte's unit, and whether lower byte = faster on every firmware. The
preview timing (100 ms x byte) is only an approximation.

## Tests
    python -m pytest

Covers blob building, packet framing, xor, RGB565, frame sampling, crop.

## Layout
- `openzoom_app/protocol.py` pure protocol helpers
- `openzoom_app/imaging.py` image loading, sampling, crop
- `openzoom_app/ble.py` bleak transport + upload flow
- `openzoom_app/gui.py` tkinter GUI
- `openzoom_app/keyboard_tab.py` placeholder for future keyboard settings (not shown in the UI)
