# Investigation: new firmware for the screen module's chip (Freqchip FR8008HP)

Date 2026-12-14. Desk research only: nothing was sent to hardware and no vendor tool was run. Tags: **V** verified in a source named below, **I** inferred, **U** unknown. The chip is **I**: the marking on the screen module reads "FR800HP UQS1072429 TAP", which fits the Freqchip FR8008HP (the owner should re-read it under magnification).

## Why this would matter

An open firmware on the screen module could draw its own screens, relay data from its Bluetooth link to the keyboard processor (which would make program profiles work natively over Bluetooth and 2.4 GHz, see [investigation-screen-relay.md](investigation-screen-relay.md)), and remove a proprietary dependency. It would replace the whole product firmware of the module.

## What is known about the chip

| Fact | Tag | Source |
|---|---|---|
| FR8008HP: Arm Cortex-M3 up to 96 MHz, Bluetooth 5.1 LE, 56 KB SRAM, 128 KB ROM (BLE controller and boot code), 16 MB flash + 2 MB PSRAM in the package, QFN40 5x5, 8080 LCD interface, 2 UART, 2 SPI master, SWD | V | Freqchip FR800x specification v0.3.2 ([PDF](https://atta.szlcsc.com/upload/public/pdf/source/20231208/1BCE51BBEAB02CB1F057DAEB0957A227.pdf)); [LCSC listing](https://lcsc.com/product-detail/Microcontrollers-MCU-MPU-SOC_FREQCHIP-FR8008HP_C7293546.html) |
| SWD pins on the FR801xH sibling: PC6 = SWCLK, PC7 = SWDIO; the same pins can serve as the boot UART when a system option is set | V (FR801xH) / I (FR8008HP) | FR801xH SDK documents |
| The ROM has a UART boot loader (functions named app_boot_*), and the vendor download tool talks to it on UART pins PA2 (RX) and PA3 (TX) | V (FR801xH) | [Tuya guide](https://developer.tuya.com/en/docs/iot/burn-and-authorize-FR801xH-series-chip?id=Kasrepep3xrf1) |
| After power-on the boot program tries to talk to the PC tool over the serial port; no boot strap pin is named anywhere | V (Tuya page), I (no strap pin) | same |
| With a USB-to-UART converter the vendor tool can **erase the whole chip and write**; with a J-Link only **write** works (no erase), and it fails if the debug port is reused or the chip is asleep | V (FR801xH) | same |
| The vendor flashing tools are `FR8010H_Download_Tool.exe` (a Windows tool, built with Python), `FR8010H.FLM` (a Keil flash algorithm), an Android OTA app and `trans_key.exe` | V | [GitHub mirror of the FR801xH SDK](https://github.com/zoobab/FR801xH/tree/master/tools) |
| The mirror's own to-do list says: "Openocd support" and "Reverse the Windows serial upload tool and make a python program instead". Nobody has done either publicly | V | [mirror README](https://github.com/zoobab/FR801xH) |
| A third-party download tool "FreqChip_Download" is said to cover FR801x and FR800x and to need the chip model, port and bin file; the FR3000 and FR8000 tools are not interchangeable | U (third-party blog, page unreadable when tried) | search results only |
| The SDK builds with GCC (arm-none-eabi, make) as well as Keil; every example has a `gcc/Makefile` and linker script | V (FR801xH) | the SDK mirror's Dockerfile and examples |
| The BLE controller lives in mask ROM; the host stack ships only as closed binary libraries; the SDK has no licence file | V (FR801xH) | [Gitee SDK](https://gitee.com/freqchip/FR801xH-SDK) lists "no licence declared" |
| An FR800x SDK exists ("fr8000" on Gitee, tags up to about 0.4.15) | I | could not be opened (HTTP 403); not found anywhere else |
| Read-out protection, debug lock, secure boot, what the vendor burned into the 96-bit eFuse | **U** | nothing public; no OpenOCD or pyOCD target for Freqchip exists |

No public reverse engineering of the FR800x family, and no public custom firmware for any module using it, was found.

## Assessment

**Possible in principle, large and risky.** What it takes:

1. **A way in.** Either UART on PA2/PA3 (the ROM boot loader, with a protocol that has to be learned from the vendor tool, which is Python and can be unpacked and read offline) or SWD on PC6/PC7. Both need soldering to pads on the screen module's board. Whether usable pads or test points exist is unknown.
2. **A backup of the stock firmware before anything is written.** If read-out is protected, there is no backup and no way back to the stock screen. This is the main risk. The chip also holds BLE pairing keys, so any dump stays private.
3. **A build toolchain.** The FR801xH SDK builds with GCC but links the closed stack libraries and the SDK has no licence to redistribute. The FR800x SDK was not obtainable from here. Without the vendor SDK there is no way to use the chip's Bluetooth at all; there is no open BLE controller (it is in ROM).
4. **A complete firmware to replace the stock one:** the UART command parser (already documented), the LCD driver (the panel controller is unknown), the 16 MB flash and PSRAM handling for GIF slots, the Bluetooth service the PC app already talks to, and the clock, weather and system-info pages. Nothing of the stock screen UI can be reused.
5. **Recovery.** The ROM boot loader should survive a bad application (it runs before it), but that is inferred; it needs verifying on a spare module first.

## Recommended path

Zero risk first, nothing powered or written:
1. Photograph both sides of the screen module's board and read the chip marking again; look for test pads on PC6, PC7, PA2, PA3, reset and ground.
2. In a browser, download the FR800x SDK, the FreqChip_Download tool and the English datasheet (Gitee `freqchip/fr8000`, freqchip.com); check the programming and protection chapters.
3. Unpack the Python download tool offline and read how the ROM boot protocol works (baud rate, handshake, commands, whether a read command exists). Do not run it against the module.
4. Passive logic analyser on PA2/PA3 and PC6/PC7 at power-up of the stock module.

Then read-only, reversible: SWD attach with a generic Cortex-M3 target at a slow speed, read the ID only, then (only if allowed) dump ROM and the flash window twice and compare hashes. Stop if the dump is empty or protected.

No erase, program, eFuse or OTA command until two matching dumps exist and the recovery path has been tried on a spare module. A spare screen module (if one can be bought) should be the first thing to test on.

## Decision points

- If the chip is read-protected or the tool protocol cannot be learned: stop. The PC-side program remapper stays the wireless answer.
- If a dump works and the SDK is obtainable: a minimal relay firmware (UART commands, BLE write forwarded to the keyboard, clock and basic status screen) is the smallest useful step, much smaller than redrawing the whole UI. It would still replace the stock firmware completely.
