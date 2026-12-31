// SPDX-License-Identifier: GPL-3.0-or-later
// What the keyboard's own files for the way to the screen (zd_screen_hid.c, zd_screen_clean.c, zd_screen_rom.c) need from the others.
#include "hal.h"
#include "zd_perkey.h"
#include "zd_audio.h"
#include "zd_btvia.h"
#include "zd_provision.h"
#include "zd_screen_clean.h"
#include "zd_screen_keep.h"
#include "zd_trace.h"
#include "wireless.h"

uint32_t     layer_state;
SerialDriver SD5;
static USART_TypeDef uart5 = {USART_STS_TDC, 0, 0, 0};
extern uint32_t kb_baud;

void sdStart(SerialDriver *d, const SerialConfig *c) {
    d->state = SD_READY;
    d->usart = &uart5;
    kb_baud  = c->speed;
}
void sim_kb_reset(void);
void sdStop(SerialDriver *d) {
    d->state = 0;
    sim_kb_reset();
}
bool zw_usb_power(void) { return true; }
bool zd_perkey_hid(uint8_t *d, uint8_t n) { (void)d; (void)n; return false; }
void zd_layerlight_own(bool now) { (void)now; }
bool zd_audio_hid(uint8_t *d, uint8_t n) { (void)d; (void)n; return false; }
bool zd_prov_host_frame(uint8_t *f, uint16_t n) { (void)f; (void)n; return true; }
void zd_prov_forwarded(const uint8_t *f, uint16_t n) { (void)f; (void)n; }
void zd_prov_wipe(uint8_t *f, uint16_t n) { (void)f; (void)n; }
void zd_keep_note(const uint8_t *f, uint16_t n) { (void)f; (void)n; }
void zd_screen_bright_frame(const uint8_t *f, uint16_t n) { (void)f; (void)n; }
void zd_keep_task(void) {}
void zd_btvia_handle(const uint8_t *r, uint8_t *o) { (void)r; (void)o; }
zd_trace_t zd_trace;
