# OpenZoom: open-source firmware for the Meletrix Zoom TKL Dyna

QMK-based firmware for the Meletrix Zoom TKL Dyna (MCU Artery AT32F405, USB ID `5542:C987`), plus a Python PC app for the
screen, lighting and keymap. Goal: the features of the original firmware (USB, Bluetooth, 2.4 GHz with the original receiver,
screen, RGB, battery sleep) with open code.

> **No warranty. Provided as is.** This project comes without any warranty, express or implied, and you use it at your own risk.
> If something goes wrong, follow the recovery procedure in [docs/flashing.md](docs/flashing.md) and flash the stock firmware
> from the vendor (your own backup or the vendor's official download). Full text: [DISCLAIMER.md](DISCLAIMER.md).

**Experimental and unofficial.** Not affiliated with or endorsed by Meletrix. Only this one keyboard is supported
([compatibility](docs/hardware-compatibility.md)).

**Flashing can leave the keyboard unusable until it is recovered. Use at your own risk.** Back up your own flash first and
know where the DFU button is (under the PCB). See [flashing and recovery](docs/flashing.md). **No original (stock) firmware is
distributed here**, and none must be contributed.

## Status
Levels: **Implemented** (code exists), **Compiles**, **Tested on hardware** (one owner's keyboard, basic use), **Fully verified**
(repeated, all cases, long run). **Nothing is fully verified yet.** Per-feature list with IDs: [docs/testing.md](docs/testing.md).

| Feature | Level |
|---|---|
| USB typing, knob, NKRO, layers | Tested on hardware |
| DFU entry (Left Shift + Right Shift + B) | Tested on hardware |
| Cable plug / unplug switches USB and wireless, hot standby | Tested on hardware |
| Bluetooth (3 hosts, pairing, battery sleep and wake) | Tested on hardware (basic) |
| 2.4 GHz with the original receiver | Tested on hardware (basic); latency about as original, stability not measured |
| Screen: on/off, menu, status, time and weather, GIF upload over Bluetooth LE | Tested on hardware |
| RGB (WS2812 on PB8), Caps Lock LED, per-key colours from the PC app | Tested on hardware (basic); power use not measured |
| Faster scan (about 8,000 scans/s), eager debounce, 8 kHz USB polling | Tested on hardware (basic); no test-page latency figure |
| Battery: lights off at 1 min, deep sleep at 15 min, idle yield | Tested on hardware (1-minute timers); battery life not measured |
| Bottom light keys, Win/Mac layout, factory reset | Compiles, not tested on hardware |
| PC app (Windows): screen upload, keymap, lighting, weather, system monitor, tray | Tested on hardware (basic); see [pc-app/README.md](pc-app/README.md) |
| Charging status, low-battery warning, 80 % charge limit | Not done (charger unknown) |
| USB suspend and host wake, reconnect after long sleep, long-term stability | Untested |

Known limits: the 2.4 GHz receiver must be unplugged and replugged to pair (the original firmware behaves the same); the
screen and radio modules keep their own proprietary firmware; the screen cannot be drawn on pixel by pixel
([docs/lcd.md](docs/lcd.md)).

## Quick start
**Just want to use it?** [From the original firmware to OpenZoom](docs/install-from-stock.md), step by step with the released files.
**Own animated themes:** [Making complex animated themes](docs/make-complex-themes.md).

To build it yourself:
1. **Build** (Windows, QMK MSYS): [docs/development.md](docs/development.md). Needs QMK with AT32F405 support
   ([qmk/qmk_firmware#25215](https://github.com/qmk/qmk_firmware/pull/25215), unmerged, commit `12c465554b23b20440a55d2932abe67720e6f4fc`).
2. **Back up your flash, then flash** with `dfu-util` at `0x08000000` after entering DFU (`2E3C:DF11`):
   [docs/flashing.md](docs/flashing.md).
3. **Recovery:** the ROM bootloader cannot be overwritten; restore your own backup. Never publish the original firmware.
4. **Keys:** [printable key manual (PDF)](docs/OpenZoom_TKL_Dyna_Key_Manual.pdf), also attached to the release, and
   [docs/keybindings.md](docs/keybindings.md). Fn+Z/X/C = Bluetooth 1 to 3, Fn+V = 2.4 GHz, Fn+Space = USB.
5. **PC app** (screen image and GIF upload over Bluetooth, keymap and lighting over VIA, weather, system monitor, tray icon and
   sensor helper): [pc-app/README.md](pc-app/README.md).

## Documentation
[Install from stock](docs/install-from-stock.md) · [User guide](docs/user-guide.md) · [Make themes](docs/make-complex-themes.md) · [Key manual (PDF)](docs/OpenZoom_TKL_Dyna_Key_Manual.pdf) · [Features](docs/features.md) · [Key bindings](docs/keybindings.md) ·
[Architecture](docs/architecture.md) · [Hardware](docs/hardware.md) · [Compatibility](docs/hardware-compatibility.md) ·
[Screen](docs/lcd.md) · [Wireless](docs/wireless.md) · [Protocols](docs/protocol-specs.md) · [Flashing](docs/flashing.md) ·
[Development](docs/development.md) · [Battery](docs/battery-optimizations.md) · [Bluetooth battery](docs/bluetooth-battery.md) ·
[Latency](docs/latency.md) · [USB ID](docs/usb-id.md) · [Linux](docs/linux.md) · [Testing](docs/testing.md) ·
[To do](docs/todo-features.md) · [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [Third party](THIRD_PARTY.md)

## License and credits
Thanks to [ozwaldorf](https://github.com/ozwaldorf), for [zoom-sync](https://github.com/ozboar/zoom-sync) and its Zoom TKL Dyna screen
work, and to [Mark Hooijberg (MHooijberg)](https://github.com/MHooijberg), for the open firmware research in
[Zoom75-Wireless-Firmware](https://github.com/MHooijberg/Zoom75-Wireless-Firmware). Their earlier work helped lay the
foundations of this project.

Our own code is GPL-3.0-or-later ([LICENSE](LICENSE)). Files derived from QMK keep their GPL-2.0-or-later headers; adapted
ChibiOS-Contrib files keep their Apache-2.0 notices. Third-party list: [THIRD_PARTY.md](THIRD_PARTY.md).
Screen protocol knowledge comes from [zoom-sync](https://github.com/ozboar/zoom-sync) (MIT) by Ossian Mapes. The original
Meletrix firmware is proprietary. It is not included here and must not be contributed (no images, dumps, disassembly or
reverse-engineered code).
