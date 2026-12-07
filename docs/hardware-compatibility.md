# Hardware compatibility

Supported: **only the Meletrix Zoom TKL Dyna**, board silkscreen `WQ301A1UBTG2 V2.0 1725 KB87`, USB ID `5542:C987`
(the original firmware and OpenZoom use the same ID).

| Item | Status |
|---|---|
| MCU | Behaves as AT32F405 (USB High Speed, OTGHS, ROM DFU `2E3C:DF11`). Chip marking not photographed; **exact silicon revision UNKNOWN** |
| Tested keyboard | One unit (the owner's) |
| Other Zoom models and other board revisions | UNKNOWN, untested. Do not flash |
| Radio module | Proprietary firmware, chip UNKNOWN (a TI- or WCH-style BLE SoC is an inference) |
| Screen module | Proprietary firmware, own MCU, UNKNOWN |
| Operating systems | Developed and tested on Windows 11 only. The PC app has a Linux backend that has never been run on a real Linux machine; macOS is not supported. The keyboard itself is a standard USB or Bluetooth HID device on other systems, untested |
| Original 2.4 GHz receiver | Works (basic test) |

See [hardware.md](hardware.md) for evidence levels. Never flash an image built for another board or MCU. If you have a
different Zoom model or board revision, open an issue with photos instead of flashing.
