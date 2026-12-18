// SPDX-License-Identifier: GPL-3.0-or-later
// Bluetooth (3 profiles) and 2.4 GHz through the on-board radio module.
// Protocol notes: docs/wireless.md.
#pragma once

#include "quantum.h"

// Same numbers as the original firmware's keycodes (0x7E08..0x7E0D).
enum zw_keycodes {
    ZW_USB = QK_KB_8,
    ZW_BT1 = QK_KB_9,
    ZW_BT2 = QK_KB_10,
    ZW_BT3 = QK_KB_11,
    ZW_24G = QK_KB_13,
};

// Channel numbers as the module knows them.
#define ZW_CH_USB 0
#define ZW_CH_BT1 1
#define ZW_CH_BT2 2
#define ZW_CH_BT3 3
#define ZW_CH_24G 5

typedef enum {
    ZW_LINK_DOWN,       // radio ready, no host
    ZW_LINK_CONNECTING, // reconnect in progress
    ZW_LINK_PAIRING,    // discoverable
    ZW_LINK_UP,         // module reported a connection
    ZW_LINK_STARTING,   // module initialising
    ZW_LINK_ASLEEP,
    ZW_LINK_NO_RADIO,   // module does not answer
} zw_link_t;

// ---- status, for the screen / RGB code ----
#define ZW_BATTERY_UNKNOWN 0xFF
uint8_t   zw_battery_percent(void);    // 0..100 as reported by the module, or ZW_BATTERY_UNKNOWN
uint16_t  zw_battery_millivolts(void); // 0 if unknown
bool      zw_is_charging(void);        // PA0 low (inferred charger status)
bool      zw_usb_power(void);          // PA9 high (VBUS)
uint8_t   zw_selected_channel(void);   // ZW_CH_USB or the chosen wireless channel
uint8_t   zw_radio_channel(void);      // wireless channel the radio is set to
bool      zw_output_is_wireless(void); // where key reports go right now
zw_link_t zw_link_state(void);
void      zw_request_sleep(bool on);    // Fn+Caps: lights and screen off now on battery; false cancels
bool      zw_battery_lights_idle(void); // on battery and untouched for ZW_LIGHTS_MS: lights off
bool      zw_sleep_requested(void);
uint32_t  zw_deep_seconds(void);        // the idle time before that, in seconds
bool      zw_battery_deep_idle(void);   // on battery and untouched for ZW_DEEP_MS: radio and processor sleep
bool      zw_battery_idle(void);        // on battery and untouched for ZW_SLEEP_MS
bool zw_on_battery(void);    // no USB power, not charging, no USB host
bool      zw_bt_on_battery(void);       // on battery with a Bluetooth host selected (battery savings apply only here)
bool      zw_ready_for_mcu_sleep(void); // idle, and the radio is asleep or absent
void      zw_wake_hint(void);           // the processor just woke from deep sleep on battery: start the radio's wake-up now
// Weak hook: called when something above (except millivolts) may have changed.
void zw_status_changed_kb(void);

// ---- hooks called from the keyboard code ----
void zw_init(void);
void zw_task(void);
bool zw_process_record(uint16_t keycode, keyrecord_t *record); // false = consumed
bool zw_user_chose_wireless(void);
