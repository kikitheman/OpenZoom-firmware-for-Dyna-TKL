# OpenZoom: open-source firmware for the Meletrix Zoom TKL Dyna

QMK-based firmware for the Meletrix Zoom TKL Dyna (MCU Artery AT32F405, USB ID `5542:C987`). Goal: keep the
features of the stock firmware (USB, Bluetooth, 2.4 GHz with the original receiver, screen, RGB, battery
sleep) with open code. **Experimental and unofficial.** Only this one keyboard is supported
([compatibility](docs/hardware-compatibility.md)).

**Flashing can leave the keyboard unusable until recovered.** Keep your own flash backup and know where the
DFU button is (under the PCB). See [flashing and recovery](docs/flashing.md).

## Status
Levels: **Implemented** (code exists), **Compiles**, **Tested on hardware** (owner, basic use), **Fully verified**
(repeated, all cases, long run). **Nothing is fully verified yet.** Per-feature list with IDs: [docs/testing.md](docs/testing.md).

| Feature | Level |
|---|---|
| USB typing, knob, NKRO, layers | Tested on hardware |
| DFU entry (Shift+Shift+B, Fn+RShift+R) | Tested on hardware |
| Cable plug / unplug switches USB and wireless | Tested on hardware |
| Bluetooth (3 hosts, pairing, battery sleep/wake) | Tested on hardware (basic) |
| 2.4 GHz with the original receiver | Tested on hardware (basic); latency and stability not measured |
| Screen: on/off, menu, status, GIF upload over BLE | Tested on hardware (clean-room screen driver) |
| RGB (WS2812 on PB8), Caps Lock LED | Tested on hardware (basic); power use not measured |
| Battery: lights off at 1 min, deep sleep at 10 min, idle yield | Tested on hardware; battery life not measured |
| Web configurator (VIA, Tool page) | Implemented; values read back, effect not verified |
| Charging status, low-battery warning, 80 % charge limit | Not done (charger unknown) |
| USB suspend/resume host wake, reconnect after long sleep, long-term stability | Untested |

Known limits: the 2.4 GHz receiver must be unplugged and replugged to pair (same on stock); the screen and radio
modules keep their own proprietary firmware; the screen cannot be drawn on pixel by pixel (see [docs/lcd.md](docs/lcd.md)).

## Quick start
1. **Build** (Windows, QMK MSYS): [docs/development.md](docs/development.md). Needs QMK with AT32F405 support
   ([qmk/qmk_firmware#25215](https://github.com/qmk/qmk_firmware/pull/25215), unmerged, commit `12c465554b23b20440a55d2932abe67720e6f4fc`).
2. **Flash** with `dfu-util` at `0x08000000` after entering DFU (`2E3C:DF11`): [docs/flashing.md](docs/flashing.md).
3. **Recovery:** the DFU ROM bootloader cannot be overwritten; restore a backup of your own flash. Never publish the stock firmware.
4. **PC app** (screen image/GIF upload over BLE, keyboard settings over VIA): [pc-app/README.md](pc-app/README.md).

## Documentation
[Architecture](docs/architecture.md) · [Hardware](docs/hardware.md) · [Compatibility](docs/hardware-compatibility.md) ·
[Screen](docs/lcd.md) · [Wireless](docs/wireless.md) · [Protocol specs](docs/protocol-specs.md) · [Flashing](docs/flashing.md) ·
[Development](docs/development.md) · [Battery](docs/battery-optimizations.md) · [Performance](docs/performance.md) ·
[USB ID](docs/usb-id.md) · [Testing](docs/testing.md) · [To do](docs/todo-features.md) · [Contributing](CONTRIBUTING.md)

## License and credits
Our own code is GPL-3.0-or-later ([LICENSE](LICENSE)). Files derived from QMK keep their GPL-2.0-or-later headers. Third-party list: [THIRD_PARTY.md](THIRD_PARTY.md).
Screen protocol knowledge comes from [zoom-sync](https://github.com/ozboar/zoom-sync) (MIT) by Ossian Mapes
and contributors. The original Meletrix firmware is proprietary. It is not included here and must not be contributed (no images, dumps or disassembly).
