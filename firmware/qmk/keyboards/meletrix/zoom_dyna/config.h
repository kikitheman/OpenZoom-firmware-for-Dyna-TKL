// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

// Pins in use: PA1 LED power, PB8 LED data, PB6/PB4 screen, PA2/PA3 radio,
// PC14 radio reset, PA0 charger status, PA9 USB power. SPI1/SPI2 untouched.

// Settings live in internal flash: 2 KB sectors 120-123, 0x0803C000-0x0803DFFF.
// Must stay above the linker script's code limit (ld/). Erased in the stock
// backup; the stock data in sectors 125-127 is not touched.
#define WEAR_LEVELING_EFL_FLASH_SIZE (256 * 1024)
#define WEAR_LEVELING_EFL_FIRST_SECTOR 120
#define WEAR_LEVELING_BACKING_SIZE 8192
#define WEAR_LEVELING_LOGICAL_SIZE 4096

// DFU_FALLBACK_MS (test safety net, see zoom_dyna.c) removed 2026-12-07: with the PC off or starting it
// jumped to the bootloader after 10 s, which looked like a dead keyboard.

// Screen module on USART5 (see zd_screen.c).
#define UART_DRIVER SD5
#define UART_TX_PIN B6
#define UART_TX_PAL_MODE 8
#define UART_RX_PIN B4
#define UART_RX_PAL_MODE 10

// RGB: 100 WS2812-type LEDs on PB8 = TMR10_CH1 (AF3), DMA on timer overflow.
// Pin, timer, DMA stream and bit timing match the stock V4.0.0 firmware.
#define WS2812_PWM_DRIVER PWMD10
#define WS2812_PWM_CHANNEL 1
#define WS2812_PWM_PAL_MODE 3
#define WS2812_PWM_DMA_STREAM AT32_DMA1_STREAM2
#define WS2812_PWM_DMA_CHANNEL 2
#define WS2812_PWM_DMAMUX_ID AT32_DMAMUX_TMR10_OVERFLOW
#define WS2812_T0H 290
#define WS2812_T1H 670

// Switched LED supply, high = on.
#define LED_POWER_PIN A1

// Wireless. Without this QMK stays in a loop while USB is suspended, which is
// also what an unplugged cable looks like, so nothing would run on battery.
// wireless.c takes over USB remote wakeup.
#define NO_USB_STARTUP_CHECK
// Processor deep sleep on battery. Off: after the idle time lights, screen and radio sleep, but the
// processor keeps scanning keys, so a key press always wakes everything. Costs battery. 1 = old behaviour.
#ifndef ZD_MCU_SLEEP
#    define ZD_MCU_SLEEP 1
#endif
#ifndef ZW_SLEEP_MS
#    define ZW_SLEEP_MS (10UL * 60UL * 1000UL)
#endif
// Second stage on battery: radio deep sleep and processor sleep after this much idle time (0 = never).
#ifndef ZW_DEEP_MS
#    define ZW_DEEP_MS (15UL * 60UL * 1000UL) // until then the radio stays connected, so the first key is sent at once
#endif
// On battery the lights go off after this much idle time. The screen stays on until the deep sleep above
// (a dark screen needs a keep-alive flicker, see docs/investigation-sleep-reset.md).
#define ZW_LIGHTS_MS (1UL * 60UL * 1000UL)

// Web configurator Tool page settings (zd_tune.c), stored in the VIA custom area.
#define VIA_EEPROM_CUSTOM_CONFIG_SIZE 8 // 0..3 tool settings, 4 keymap version

// Command (both Shifts + key: B bootloader, N NKRO, ...) only with both Shift keys
// physically held. A Shift stuck in software after a reset turned typing "b" into a
// jump to DFU, which looked like a hang (2026-12-06).
#ifndef __ASSEMBLER__
extern unsigned char zd_shifts_held(void);
#endif
#define IS_COMMAND() (get_mods() == MOD_MASK_SHIFT && zd_shifts_held())


// Staggered start-up (kept, owner 2026-12-06): lights 0 s, radio 1 s, screen 2 s. Fewer stuck starts after unplug/plug.
#define ZD_STAGGER_START

// Screen-off keep-alive (2026-12-07): without it the keyboard is reset from outside ~10-15 s after the
// screen is switched off. Only a power-on command keeps it alive (poll only and repeating off do not).
// Even a 0 ms pulse lights the screen briefly. Cause unknown, see docs/lcd.md.
#ifndef ZD_SCREEN_KEEPALIVE_MS
#    define ZD_SCREEN_KEEPALIVE_MS 0 // not needed since the UART break-flag fix (2026-12-07)
#endif
#define ZD_SCREEN_KEEPALIVE_PULSE_MS 0

// Battery idle yield (docs/battery-optimizations.md, option 1; owner limits 2026-12-07): on battery only,
// after ZD_IDLE_FAST_MS without any key or knob input the main loop sleeps 1 ms per pass (processor in WFI
// between scans) instead of spinning at full speed. Never on cable. 0 = old busy loop.
#ifndef ZD_IDLE_YIELD
#    define ZD_IDLE_YIELD 1
#endif
#ifndef ZD_IDLE_FAST_MS
#    define ZD_IDLE_FAST_MS 10000
#endif
// Length of that sleep per pass, in microseconds (ChibiOS runs tickless at 100 kHz, so 250 us is real). The first key after
// the idle time waits for the end of the current sleep: 1000 us = about 0.5 ms on average, 250 us = about 0.13 ms.
// Shorter sleeps keep the processor awake a larger share of the time (battery). On 2.4 GHz the radio latency matters
// most (owner priority), on Bluetooth the connection interval (7.5 ms and up) hides it, so Bluetooth keeps 1 ms. 0 = no sleep.
#ifndef ZD_IDLE_SLEEP_US
#    define ZD_IDLE_SLEEP_US 1000
#endif
#ifndef ZD_IDLE_SLEEP_24G_US
#    define ZD_IDLE_SLEEP_24G_US 250
#endif

// Key-wake wait (docs/battery-optimizations.md): on battery, whenever no key is down and the radio has nothing to do, the
// processor sleeps between scans right away, not only after ZD_IDLE_FAST_MS. All columns are held low meanwhile, so a key
// press (or the knob, USB power, a byte from the radio or the screen) ends the sleep within microseconds: the time below
// is only the longest gap between housekeeping passes, not a delay for keys. While a key is held the loop runs as before.
// 0 = off (only the timed sleeps above). Not verified on hardware.
#ifndef ZD_KEY_WAKE_US
#    define ZD_KEY_WAKE_US 1000
#endif
// On battery: put the USB peripheral and its transceiver into low power this long after the cable left. Started afresh when
// USB power comes back, as after a deep sleep. 0 = leave it running. Not verified on hardware.
#ifndef ZD_USB_OFF_MS
#    define ZD_USB_OFF_MS 2000
#endif

// Bluetooth-only battery savings (docs/bluetooth-battery.md). Active only on battery with a Bluetooth host selected
// (zw_bt_on_battery); wired USB and 2.4 GHz never see them. All stages start from "no key or knob input for N ms" and
// end at the first input, so typing is not slowed. 0 turns a stage off.
// Stage 1: processor sleeps ZD_IDLE_SLEEP_US between scans after this idle time (2.4 GHz and cable keep ZD_IDLE_FAST_MS).
#ifndef ZD_BT_IDLE_FAST_MS
#    define ZD_BT_IDLE_FAST_MS 3000
#endif
// Stage 2: after this idle time the sleep per pass grows to ZD_BT_IDLE_SLOW_US (first key waits up to that long, well
// inside one Bluetooth connection interval).
#ifndef ZD_BT_IDLE_SLOW_MS
#    define ZD_BT_IDLE_SLOW_MS 30000
#endif
#ifndef ZD_BT_IDLE_SLOW_US
#    define ZD_BT_IDLE_SLOW_US 3000
#endif
// Lights dim to ZD_BT_DIM_PERCENT after this idle time, before they go off at ZW_LIGHTS_MS.
#ifndef ZD_BT_DIM_MS
#    define ZD_BT_DIM_MS 20000
#endif
#ifndef ZD_BT_DIM_PERCENT
#    define ZD_BT_DIM_PERCENT 25
#endif
// Screen off (same path as the 10 min blank, lights already off) after this idle time instead of ZW_SLEEP_MS.
// Processor and radio deep sleep still wait for ZW_DEEP_MS. 0 = same as ZW_SLEEP_MS.
#ifndef ZW_BT_SCREEN_MS
#    define ZW_BT_SCREEN_MS (3UL * 60UL * 1000UL)
#endif

// Debug logs (radio AT log, screen link log, PC sampler for ZD_WDT builds; zd_trace.h). 1 = built, as before.
// A release build sets 0 with "make ... ZD_RELEASE=yes" (rules.mk). The reset log (winhid.py trace) stays in both.
#ifndef ZD_DIAG
#    define ZD_DIAG 1
#endif

// Wear-levelled EEPROM (4096 bytes), top down: weather 16 bytes (zd_screen_keep.c, 4080..4095), per-LED colours
// 304 bytes (zd_perkey.c, 3776..4079), then the VIA macro buffer ends at 3775. Macro space shrank by 304 bytes.
#define ZD_PERKEY_EEPROM_ADDR 3776 // = 4096 - 16 - 304
// 16 bytes below that: bottom light and sleep-time settings (zd_keys.c); the VIA macro buffer now ends at 3759.
#define ZD_SETTINGS_EEPROM_ADDR 3760 // = 3776 - 16
// 8 bytes below that: idle timers set from the PC app (zd_tune.c); the VIA macro buffer now ends at 3751.
#define ZD_TIMERS_EEPROM_ADDR 3752 // = 3760 - 8
// 16 bytes below that: SOCD settings (zd_socd.c); the VIA macro buffer now ends at 3735.
#define ZD_SOCD_EEPROM_ADDR 3736 // = 3752 - 16
// 176 bytes below that: tap dance, combos and key overrides (zd_extras.c); the VIA macro buffer now ends at 3559.
#define ZD_EXTRAS_EEPROM_ADDR 3560 // = 3736 - 176
// 20 bytes below that: lighting per layer (zd_layerlight.c); the VIA macro buffer now ends at 3539.
#define ZD_LAYERLIGHT_EEPROM_ADDR 3540 // = 3560 - 20
// 36 bytes below that: smooth steering (zd_steer.c); the VIA macro buffer now ends at 3503.
#define ZD_STEER_EEPROM_ADDR 3504 // = 3540 - 36
#define ZD_SMART_EEPROM_ADDR 3440 // = 3504 - 64
#define ZD_SMART_EEPROM_BYTES 64 // also in it: auto-correct from byte 10, the battery curve from byte 20
#define DYNAMIC_KEYMAP_EEPROM_MAX_ADDR 3439 // literal: QMK data parser cannot evaluate expressions
#define COMBO_TERM 30

// The knob gives two steps of its signal for each click, and rests with both pins high or both low (the original firmware counts the same way).
// With QMK's usual 4 only every second click counted.
#define ENCODER_RESOLUTION 2
#define ENCODER_DEFAULT_POS 0x3

// Mod-Tap and Layer-Tap keys: the times come from zd_taphold.c (200 ms with learning off, as in plain QMK).
#define TAPPING_TERM 200
#define TAPPING_TERM_PER_KEY
#define PERMISSIVE_HOLD_PER_KEY
#define FLOW_TAP_TERM 100
