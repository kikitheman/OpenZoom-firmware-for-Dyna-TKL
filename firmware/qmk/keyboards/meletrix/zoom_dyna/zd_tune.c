// SPDX-License-Identifier: GPL-3.0-or-later
// Meletrix web configurator "Tool" page, protocol read from the page's script:
//   set  07 00 04 <sub> <value>    get  08 00 04 <sub>    save  09 00
//   sub 0 USB rate 1..8 (kHz), 1 debounce ms, 2 debounce mode, 4 "onLine RGB"
// OpenZoom addition: sub 5 deep sleep minutes on battery (0 = build default, 1..240)
// "onLine RGB" is not implemented (meaning unknown) and answers "unhandled".
// Debounce applies at once; the USB rate applies at the next enumeration.
// Defaults (latency work): USB 8 kHz for the keyboard endpoints (bInterval 1 = 125 us at high speed), eager debounce 5 ms.
#include "quantum.h"
#include "usb_descriptor.h"
#include "usb_main.h"
#include <hal.h>
#include "zd_tune.h"

#ifdef VIA_ENABLE
#    include "via.h"
#    include "dynamic_keymap.h"
#endif

// Raise this whenever keymap.c changes: VIA keeps its own copy of the keymap in
// flash, which otherwise overrides the new one. The reset happens once per version.
#define ZD_KEYMAP_VERSION 10

// 0x5B: new defaults (eager debounce, 8 kHz USB); settings saved by older firmware (0x5A) are ignored once.
#define TUNE_MAGIC 0x5B
#define TUNE_VALUE_ID 4

typedef struct {
    uint8_t magic, usb_rate, debounce_mode, debounce_ms;
} tune_t;

static tune_t tune = {TUNE_MAGIC, 8, ZD_DEBOUNCE_EAGER, 5};

// Deep sleep minutes live in their own byte of the VIA custom area (offset 5; 0..3 tune_t, 4 keymap version). 0 = build default.
#define DEEP_OFFSET 5
#define DEEP_MAX 240
static uint8_t deep_min;

uint8_t zd_tune_deep_minutes(void) {
    return deep_min;
}

void zd_tune_load(void) {
#ifdef VIA_ENABLE
    tune_t saved;
    via_read_custom_config(&saved, 0, sizeof(saved));
    if (saved.magic == TUNE_MAGIC && saved.usb_rate >= 1 && saved.usb_rate <= 8 && saved.debounce_mode <= ZD_DEBOUNCE_DEFER) {
        tune = saved;
    }
#endif
    zd_debounce_set(tune.debounce_mode, tune.debounce_ms);
#ifdef VIA_ENABLE
    uint8_t d = 0;
    via_read_custom_config(&d, DEEP_OFFSET, 1);
    deep_min = (d >= 1 && d <= DEEP_MAX) ? d : 0;
#endif
}

void zd_tune_keymap_check(void) {
#ifdef VIA_ENABLE
    uint8_t version = 0;
    via_read_custom_config(&version, 4, 1);
    if (version != ZD_KEYMAP_VERSION) {
        dynamic_keymap_reset();
        version = ZD_KEYMAP_VERSION;
        via_update_custom_config(&version, 4, 1);
    }
#endif
}

#ifdef VIA_ENABLE
void via_custom_value_command_kb(uint8_t *data, uint8_t length) {
    // data = [command, channel, value id, sub id, value]
    if (data[1] == id_custom_channel) {
        if (data[0] == id_custom_save) {
            via_update_custom_config(&tune, 0, sizeof(tune));
            via_update_custom_config(&deep_min, DEEP_OFFSET, 1);
            return;
        }
        if (data[2] == TUNE_VALUE_ID) {
            bool     set   = data[0] == id_custom_set_value;
            uint8_t *value = data[3] == 0 ? &tune.usb_rate : data[3] == 1 ? &tune.debounce_ms : data[3] == 2 ? &tune.debounce_mode : data[3] == 5 ? &deep_min : NULL;
            if (value != NULL) {
                if (!set) {
                    data[4] = *value;
                    return;
                }
                uint8_t v  = data[4];
                bool    ok = data[3] == 0 ? (v >= 1 && v <= 8) : data[3] == 2 ? v <= ZD_DEBOUNCE_DEFER : data[3] == 5 ? v <= DEEP_MAX : true;
                if (ok) {
                    *value = v;
                    if (data[3] == 1 || data[3] == 2) zd_debounce_set(tune.debounce_mode, tune.debounce_ms);
                    return;
                }
            }
        }
    }
    data[0] = id_unhandled;
}
#endif

// High-speed USB polls every 2^(bInterval-1) x 125 us, so only 1, 2, 4 and
// 8 kHz exist; other choices round down. At full speed bInterval is in ms.
static uint8_t usb_interval(uint8_t rate) {
    if ((USB_DRIVER.otg->DSTS & DSTS_ENUMSPD_MASK) != DSTS_ENUMSPD_HS_480) return 1;
    if (rate >= 8) return 1; // 8 kHz
    if (rate >= 4) return 2; // 4 kHz
    if (rate >= 2) return 3; // 2 kHz
    return 4;                // 1 kHz
}

// Linked with --wrap=get_usb_descriptor (rules.mk): hand out a RAM copy of the
// configuration descriptor with the chosen interval on the keyboard's interrupt IN endpoints (boot keyboard
// and the shared endpoint that carries NKRO). Raw HID, console and the other endpoints stay at 1 kHz, so the
// host does not poll five interfaces at 8 kHz for nothing.
uint16_t __real_get_usb_descriptor(const uint16_t wValue, const uint16_t wIndex, const uint16_t wLength, const void **const address);

uint16_t __wrap_get_usb_descriptor(const uint16_t wValue, const uint16_t wIndex, const uint16_t wLength, const void **const address) {
    static uint8_t copy[512];
    uint16_t       size = __real_get_usb_descriptor(wValue, wIndex, wLength, address);

    if ((wValue >> 8) != DTYPE_Configuration || size == NO_DESCRIPTOR || size > sizeof(copy)) return size;
    memcpy(copy, *address, size);
    for (uint16_t i = 0; i + 1 < size && copy[i] != 0; i += copy[i]) {
        if (copy[i + 1] == DTYPE_Endpoint && i + 6 < size && (copy[i + 3] & 0x03) == 0x03) {
            uint8_t addr = copy[i + 2];
            bool    kbd  = addr == (0x80 | KEYBOARD_IN_EPNUM) || addr == (0x80 | SHARED_IN_EPNUM);
            copy[i + 6]  = usb_interval(kbd ? tune.usb_rate : 1);
        }
    }
    *address = copy;
    return size;
}
