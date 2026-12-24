// SPDX-License-Identifier: GPL-3.0-or-later
// The Xbox controller's USB side, see zd_xpad.h and zd_xpad_core.h. QMK has no such controller, so this adds an endpoint of its
// own behind QMK's: usbStart is linked with --wrap (rules.mk) to get between QMK's USB callbacks and the driver.
#include <string.h>
#include "quantum.h"
#include "usb_main.h"
#include "usb_descriptor.h"
#include "usb_endpoints.h"
#include "zd_steer.h"
#include "zd_xpad.h"

// QMK numbers its endpoints 1, 2, 3 ... in one row, each with one direction: the next number is free.
#define XPAD_EP (USB_ENDPOINT_IN_COUNT + USB_ENDPOINT_OUT_COUNT + 1)
_Static_assert(XPAD_EP <= USB_MAX_ENDPOINTS, "no USB endpoint left for the controller");
_Static_assert(XPAD_EP > (int)KEYBOARD_IN_EPNUM && XPAD_EP > (int)RAW_IN_EPNUM && XPAD_EP > (int)RAW_OUT_EPNUM && XPAD_EP > (int)SHARED_IN_EPNUM, "endpoint in use");

static const USBConfig *qmk;     // QMK's callbacks
static volatile bool    shown;   // the controller is part of the present connection
static uint32_t         again_at; // connect anew at this time, 0 = no

static USBInEndpointState      in_state;
static USBOutEndpointState     out_state;
static uint8_t _Alignas(4)     tx[ZD_XPAD_REPORT], rx[ZD_XPAD_EPSIZE], os_id[ZD_XPAD_OS_ID];
static const USBEndpointConfig endpoint = {
    .ep_mode       = USB_EP_MODE_TYPE_INTR,
    .in_maxsize    = ZD_XPAD_EPSIZE,
    .out_maxsize   = ZD_XPAD_EPSIZE,
    .in_state      = &in_state,
    .out_state     = &out_state,
    .in_multiplier = 1,
};
static zd_pad_t sent;
static bool     must_send; // a fresh connection: the PC does not know the state yet

static void event(USBDriver *usbp, usbevent_t e) {
    if (e == USB_EVENT_RESET) shown = zd_steer_wanted(); // decided once per connection, before the PC reads anything
    if (e == USB_EVENT_WAKEUP) must_send = true;         // a report under way at the start of the pause is lost
    qmk->event_cb(usbp, e);
    if (e == USB_EVENT_CONFIGURED && shown) {
        osalSysLockFromISR();
        usbInitEndpointI(usbp, XPAD_EP, &endpoint);
        must_send = true;
        osalSysUnlockFromISR();
    }
}

static bool request(USBDriver *usbp) {
    const uint8_t *q = usbp->setup;
    // Windows asks the device (0xC0) or the interface (0xC1) for "extended compat ID", index 4
    if (shown && (q[0] & 0xFE) == 0xC0 && q[1] == ZD_XPAD_VENDOR && q[4] == 4) {
        zd_xpad_os_id(os_id, TOTAL_INTERFACES);
        usbSetupTransfer(usbp, os_id, sizeof os_id, NULL);
        return true;
    }
    return qmk->requests_hook_cb(usbp);
}

void __real_usbStart(USBDriver *usbp, const USBConfig *config);
void __wrap_usbStart(USBDriver *usbp, const USBConfig *config) {
    static USBConfig mine;
    if (config != &mine) {
        qmk                   = config;
        mine                  = *config;
        mine.event_cb         = event;
        mine.requests_hook_cb = request;
    }
    __real_usbStart(usbp, &mine);
}

uint16_t zd_xpad_descriptor(uint16_t value, uint16_t size, const void **address, uint8_t *copy, uint16_t room, uint8_t interval) {
    if (!shown) return size;
    if (value == ((DTYPE_String << 8) | 0xEE)) {
        zd_xpad_os_string(copy);
        *address = copy;
        return ZD_XPAD_OS_STRING;
    }
    if (size == NO_DESCRIPTOR) return size;
    if ((value >> 8) == DTYPE_Device) {
        // Windows remembers per product and version whether there is an OS string. With the controller it is another version.
        memcpy(copy, *address, size);
        copy[13] |= 0x01; // high byte of the version
        *address = copy;
    } else if ((value >> 8) == DTYPE_Configuration && size + ZD_XPAD_DESC <= room) {
        return zd_xpad_add(copy, size, XPAD_EP, interval);
    }
    return size;
}

bool zd_xpad_ready(void) {
    return shown && USB_DRIVER.state == USB_ACTIVE;
}

void zd_xpad_refresh(void) {
    if (zd_steer_wanted() != shown && USB_DRIVER.state == USB_ACTIVE) again_at = timer_read32() + 400; // the answer to the app first
}

void zd_xpad_task(const zd_pad_t *pad) {
    if (again_at && (int32_t)(timer_read32() - again_at) >= 0) {
        again_at = 0;
        if (zd_steer_wanted() != shown && USB_DRIVER.state == USB_ACTIVE) restart_usb_driver(&USB_DRIVER);
        return;
    }
    osalSysLock();
    if (zd_xpad_ready() && USB_DRIVER.epc[XPAD_EP] == &endpoint) {
        if (!usbGetReceiveStatusI(&USB_DRIVER, XPAD_EP)) usbStartReceiveI(&USB_DRIVER, XPAD_EP, rx, sizeof rx); // lights, rumble: ignored
        // The newest state goes out as soon as the PC fetched the last one, so keys never wait for it.
        if ((must_send || memcmp(&sent, pad, sizeof sent) != 0) && !usbGetTransmitStatusI(&USB_DRIVER, XPAD_EP)) {
            sent      = *pad;
            must_send = false;
            zd_xpad_report(tx, pad);
            usbStartTransmitI(&USB_DRIVER, XPAD_EP, tx, sizeof tx);
        }
    }
    osalSysUnlock();
}
