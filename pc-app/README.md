# OpenZoomTKL Toolbox (the OpenZoom PC app)

Companion app for the Zoom TKL Dyna. Uploads a still image or GIF to the screen over Bluetooth LE
(the screen module's own radio, same path as the phone app), edits keys and lighting over USB (VIA raw HID),
and sends weather, time and system info to the screen. Windows 11 is the supported platform; a Linux backend
exists but is untested on real Linux ([docs/linux.md](../docs/linux.md)).
Protocol: `docs/lcd.md`. Only the image-upload sequence is implemented for the screen's BLE side; the app
never sends OTA, reset or factory commands.

## Pages (sidebar)
Screen (image / GIF upload), Keyboard (Keymap, Lighting with Effects and Per-key colours), Weather
(weather, screen time, system monitor values), Settings (app preferences and the Keyboard section). The window has a sidebar with page titles (redesign 2026-12-07).

## Run (no command line)
Double-click `run_openzoom.bat` (or `run_openzoom.pyw`). On first run, if bleak/pillow
are missing, a window offers to install them. A prebuilt single-file exe can be built with
`python -m PyInstaller --noconfirm --onefile --windowed --name OpenZoomTKLToolbox --icon openzoom_app/assets/openzoom.ico --add-data "openzoom_app/assets;openzoom_app/assets" --collect-submodules bleak --collect-all tkinterdnd2 --collect-submodules psutil --add-data "sensors_helper/bin;sensors_helper" --paths . run_openzoom.pyw`
(output in `dist/`, not committed; build the sensor helper first with `sensors_helper/build.sh`; run the command from `pc-app/`).
`scripts/make_icon.py` redraws the app icon (`openzoom_app/assets/openzoom.ico`).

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

## OpenZoom screen firmware (USB upload, no frame limit)
If the screen runs the OpenZoom screen firmware (it answers the info query with "OZSCR"), Upload to keyboard goes over
USB through the keyboard instead of Bluetooth. It takes every frame left after the 60 FPS cap and plays them at the
source speed. The frames are compressed automatically (`oza.py`, format in `docs/screen-animation-format.md`). The only
limit is the screen's 4.8 MB area. Compression "Auto (fit the screen)" (default) then gives up detail step by step
until the clip fits (colour tolerance, fewer colours, then fewer frames shown longer); "Lossless only" refuses instead.
The log says which step was used. Uploads run at about 4 KB/s, so a full 4.8 MB takes about 20 minutes. Command line:
`python -m openzoom_app.oza FILE [--mode fill|fit|stretch] [--lossless] [--dry-run] [--save OUT.oza]`, and `--delete`
removes the stored animation.

## GIF slot
Only slot 2 is used. A Slot 1 experiment (swapping table ids 3/4 in the blob) wiped slot 2, see
`docs/investigation-gif-slots.md`; the code stays in `protocol.build_image_blob(slot=...)` for a future
two-GIF package but is not shown in the UI.

## Keyboard tab (USB cable only)
Native replacement for the web configurator, using the open VIA protocol (HID 0xFF60/0x61, 32-byte
reports) with the OpenZoom firmware as reference. Pages: Keymap (a vector-drawn TKL: click a key,
click a code in the categorised palette; each click is written to the keyboard at once and shown as
"Applied"), Lighting (effect, brightness, speed, saturation sliders with number boxes, plus an HSV colour
wheel: angle = hue, radius = saturation, drawn with QMK's own HSV->RGB so it matches the LEDs; the Hue 0-255 box
gives exact entry; writes are debounced 120 ms; Save keeps it). The Tool settings (USB polling rate, debounce mode/ms, timers, backup, DFU, update) are on Settings > Keyboard. Key positions come from the firmware's keyboard.json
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
Verified against the firmware source and a read-only query of a real keyboard. Owner-tested on hardware
(2026-12-07): rebinding a key, and per-key colours. Not recorded as tested: Lighting Save, Tool page writes, Reset keymap.
The effect list is derived from the firmware's enabled effects. Stray 0x1C screen reports on the same HID interface
are skipped while waiting for a VIA reply.

The Lighting page has two sub-pages. **Per-key colours** (`perkey_tab.py`, raw HID 0x2A) writes colours to the real LEDs;
if the keyboard is not running the per-key effect, writing colours switches it to that effect automatically
(the "Use per-key effect on keyboard" button does the same by hand).

Owner write tests still open: change brightness and Save, unplug/replug; set debounce mode/ms and Apply;
set USB rate 2000 Hz, replug, check the rate; Reset keymap.

## Theme tab (status page look)

Colours, 12/24-hour clock, seconds, which items show (connection, battery, layer, system, Caps Lock, date, weekday), an own
text, the page after power-up, presets, and fonts: any font installed on the PC (or a font file you pick) becomes a bitmap
font on the screen. The preview shows what the screen will draw; "Send theme to screen" uploads it over the USB cable
(screen firmware v5 or later), "Back to default" removes it. Details: [../docs/screen-themes.md](../docs/screen-themes.md).

## Screen tab (weather, time, system monitor)
Looks up a city (Open-Meteo geocoding + forecast, no key; only the city name goes to the geocoder, the forecast
request carries the resulting coordinates) and sends the screen's weather frame over USB:
screen cmd `0xFE`, payload `00 | icon | current | max | min` (temps = |degC| x 10 big-endian, bit 15 = negative),
wrapped in a Raw-HID 0x1C report that the keyboard firmware forwards to the screen (`zd_screen_hid.c`).
The frame bytes equal `tools/winhid.py` framing and the vendor page's payload layout (tests).
Verified on the owner's keyboard (2026-12-07): the weather shows on the screen, and the icons 3 cloud, 4 rain,
5 snow, 6 clear night (moon), 7 cloudy night (moon and cloud). Icons 1 sunny and 2 partly cloudy follow the vendor
page (not separately recorded). Icon 0 and icon 8 are not offered (8 draws an error symbol). Mapping from the
Open-Meteo weather code: clear 1 (day) / 6 (night), partly cloudy 2 / 7, rain, drizzle, showers and thunderstorm 4
(the screen has no storm icon), snow 5, overcast, fog and unknown 3. The Screen page has an icon override for testing.
Auto-refresh interval, C/F display units and the clock sync (when the keyboard connects, then every N minutes) are in
Settings; the keyboard always gets Celsius. CLI dry run: `python -m openzoom_app.weather CITY`.

## System monitor
Settings > System monitor (on by default, every 3 s): CPU temperature, GPU temperature, fan speed and network speed are sent
as screen command `0xFF` (system info page), payload `00 | CPU | GPU | SSD(0) | fan | net`, each 16-bit big-endian
(`sysinfo.py`). A value that no source can supply is sent as 0 and never invented. Sources: LibreHardwareMonitor /
OpenHardwareMonitor WMI, Windows ACPI thermal zone, `nvidia-smi`, the Windows graphics kernel for GPU temperature and fan,
Linux psutil sensors, and psutil for network speed. How the screen scales the fan and network slots is not verified, and the
frame has not been recorded as tested on the keyboard.
Optional **sensor helper** (`sensors_helper/OpenZoomSensors.cs`, built with `sensors_helper/build.sh` against LibreHardwareMonitorLib
v0.9.6, notices in `sensors_helper/THIRD-PARTY-NOTICES.txt`): "Set up full sensors" in Settings installs it once into
`Program Files\OpenZoom\Sensors` and registers the scheduled task `OpenZoom Sensors` (one UAC prompt). The task runs it elevated,
windowless, and it answers the app over UDP on 127.0.0.1:47613 only. The app itself never runs elevated. If the installed helper
differs from the bundled one, it is not used and the button becomes "Update" (one prompt). Without administrator rights the app
shows a message and only CPU temperature and fan speed are missing. "Remove" uninstalls the task and files.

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

Covers blob building, packet framing, xor, RGB565, frame sampling, crop, VIA, layout, per-key, weather, system info,
sensor helper client, tray, preferences and the Linux hidraw lookup (fake sysfs data).

## Layout
- `openzoom_app/protocol.py` pure protocol helpers
- `openzoom_app/imaging.py` image loading, sampling, crop
- `openzoom_app/ble.py` bleak transport + upload flow
- `openzoom_app/gui.py` tkinter GUI
- `openzoom_app/keyboard_tab.py`, `perkey_tab.py`, `weather_tab.py`, `settings_tab.py` the pages; `via.py` VIA protocol; `perkey.py` per-key client
- `openzoom_app/hid_win.py` / `hid_linux.py` raw-HID transports (`hid.py` picks one); `sysinfo.py`, `hwsensors.py`, `weather.py` data for the screen
- `openzoom_app/tray.py` tray icon, single instance, Start with Windows; `settings.py` preferences

## Settings tab, auto-connect, resizing
Settings (saved in `%APPDATA%\OpenZoom\settings.json`): UI scale 75-200 %, font size, theme dark/light/system (these three
apply after a restart; the tab offers "Restart now"), open on last tab, remember window size/position, auto-connect,
default GIF speed (start-up speed; 0 = last used), weather refresh interval and C/F units (display only; the keyboard
always gets Celsius), Reset to defaults, About (licence GPL-3.0-or-later).
Auto-connect: a background thread checks for the keyboard's raw-HID interface every 2 s; the Keyboard tab connects when
it appears (USB reads are overlapped I/O with a timeout, no thread per exchange) and drops the connection when the cable is pulled. Switch it off in
Settings to use only the Connect / refresh button.
All tabs resize with the window (grid weights; the colour wheel and keyboard drawing re-render once after a resize).

## Always-on use (Windows)
The app puts an icon in the notification area (tray). Closing the window hides it there and the app keeps
sending the clock, weather and system info; click the icon to open it again, right-click for Quit. Only one copy
runs: starting it again brings the first one to the front. Settings > Startup: "Keep running in the tray when the window is closed"
and "Start with Windows (hidden in the tray)" (a per-user `HKCU\...\Run` entry named OpenZoom, no administrator rights; the command
line ends in `--minimized`). Owner-tested: the tray icon basics. Not tested: tray menu clicks and Start with Windows.
The GIF preview is paused while the window is hidden. The icon is our own
artwork (`scripts/make_icon.py` redraws it). Memory is trimmed while the window is hidden.
