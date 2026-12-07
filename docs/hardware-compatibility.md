# Hardware compatibility

Supported: **only the Meletrix Zoom TKL Dyna**, board silkscreen `WQ301A1UBTG2 V2.0 1725 KB87`, USB ID `5542:C987`
(original firmware and OpenZoom use the same ID).

| Item | Status |
|---|---|
| MCU | Behaves as AT32F405 (USB High Speed, OTGHS, ROM DFU `2E3C:DF11`). The original firmware reports the part name `UB32F402RCT7`. Chip marking not photographed. **Exact silicon revision UNKNOWN** |
| Tested keyboard | One unit (owner's), original firmware V4.0.0 (Jan 8 2026) |
| Other Zoom models, other board revisions | UNKNOWN, untested. Do not flash |
| Radio module | Proprietary firmware, chip UNKNOWN (inferred TI/WCH-type BLE SoC) |
| Screen module | Proprietary firmware, own MCU, UNKNOWN |
| Operating systems | Developed and tested on Windows 11 only; the PC app is Windows-only. Others UNKNOWN |
| Original 2.4 GHz receiver | Works (basic test) |

See [hardware.md](hardware.md) for evidence levels. Never flash an image built for another board or MCU.
