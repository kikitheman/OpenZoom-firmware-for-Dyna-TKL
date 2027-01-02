// SPDX-License-Identifier: GPL-3.0-or-later
// Clean-room driver for the on-board radio module (AT text commands on USART2).
// Interface between connection management (wireless.c) and the module link.
// Written from docs/protocol-specs.md Part A only. See README.md in this folder.
#pragma once

#include "wireless.h"

// HID report frame types accepted by radio_send(). Values are the report ids of
// the module's frame format (protocol-specs.md A.7).
#define ZW_FRAME_KEYBOARD 0x01
#define ZW_FRAME_CONSUMER 0x02
#define ZW_FRAME_SYSTEM 0x03
#define ZW_FRAME_MOUSE 0x05
#define ZW_FRAME_NKRO 0x06
#define ZW_FRAME_DATA_MAX 14
#define ZW_NKRO_BYTES 13 // bitmap bytes in the module's NKRO report: usages 0x00..0x67

// Open the UART, reset the module, run the start-up script, then select `channel`
// (ZW_CH_BT1..3 or ZW_CH_24G) and ask the module to reconnect. Non-blocking: the
// work is done by radio_task().
void radio_init(uint8_t channel);

// Call often (every main-loop pass). Never blocks for more than a short UART write.
void radio_task(void);

// Switch the module to a wireless channel and reconnect (pair = false) or
// become discoverable (pair = true). Wakes the module if it is asleep.
// Channels other than 1, 2, 3, 5 are ignored.
void radio_select(uint8_t channel, bool pair);

// Queue one HID report. `type` is a ZW_FRAME_* value, `len` at most ZW_FRAME_DATA_MAX,
// and `data` is the report body only (no report id). Never blocks. Wakes the module.
void radio_send(uint8_t type, const uint8_t *data, uint8_t len);

// USB power or charging state changed: tell the module (AT+AUTOIDLE / AT+BATCHARGE).
void radio_power_changed(void);

// Ask for module deep sleep (AT+DISCONN, AT+DEEPSLEEP). Runs once nothing is queued.
void radio_sleep(void);

// Wake the module (reset pulse and full start-up). Cancels a pending sleep request.
void radio_wake(void);

// Free places in the frame queue. A full queue drops the oldest frame, so whoever types in one go (a macro) looks here first.
uint8_t radio_tx_room(void);
// Call before queueing a report of a macro: a macro makes its reports in one go, without coming back to the main loop, and the
// queue drops the oldest when full. The radio is given time to send, or (a few seconds at most) to finish connecting.
void radio_make_room(void);
// true when no frame is queued, no command is in flight, and no start-up is running.
bool radio_tx_idle(void);

uint8_t   radio_channel(void);         // wireless channel currently chosen
zw_link_t radio_link(void);
uint8_t   radio_host_leds(void);       // host lock LEDs, low 5 bits, HID LED order assumed
uint8_t   radio_battery_percent(void); // 0..100 or ZW_BATTERY_UNKNOWN
uint16_t  radio_battery_mv(void);      // 0 if unknown
#ifdef ZD_BATPROBE
// Test build only: sends guess number `which` (0 to 4) for setting the module's reported level. -> false: the module is busy, try again.
enum { ZD_PROBE_NONE, ZD_PROBE_WAIT, ZD_PROBE_OK, ZD_PROBE_ERROR, ZD_PROBE_SILENT };
bool      radio_bat_probe(uint8_t which, uint8_t percent);
uint8_t   radio_bat_probe_state(void);
#endif
uint8_t   radio_battery_module_percent(void); // the module's own figure; radio_battery_percent() is what is shown
uint8_t   radio_battery_reads(void);   // counts up with every answer from the module (battery log: is the level fresh?)
