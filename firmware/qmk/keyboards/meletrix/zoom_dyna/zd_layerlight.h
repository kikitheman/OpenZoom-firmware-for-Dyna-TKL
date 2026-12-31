// SPDX-License-Identifier: GPL-3.0-or-later
// Lighting per layer: layers 1 to 3 can each have their own effect and colour, switched on by the keyboard itself when the
// layer becomes the highest active one (Fn held, a toggled layer...). Works over USB, Bluetooth and 2.4 GHz because the PC is
// not involved. The layer's settings live in EEPROM (zd_layerlight_save, with the other saved settings); applying them never
// writes EEPROM, so switching layers causes no flash wear. Layer 0 is the base: it always has the user's own lighting.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "quantum.h"

#define ZD_LAYERLIGHT_LAYERS 3 // layers 1..3

void zd_layerlight_load(void);
void zd_layerlight_save(void);

// Somebody is about to read, change or save the user's own lighting: it takes the place of the layer's, so that the layer's values are neither
// changed nor saved as the user's. for_app: the layer gets its lighting back a second after the last call, else at the next change of layers.
void zd_layerlight_own(bool for_app);
void zd_layerlight_task(void);

// PC app access (VIA custom value id 8). sub 1..3 = layer: [on, effect, hue, sat, brightness]; sub 0 get -> [number of layers on],
// set -> switch all off. Set values live in RAM until the save command.
bool zd_layerlight_get(uint8_t sub, uint8_t *out);
bool zd_layerlight_set(uint8_t sub, const uint8_t *in);

// For the rule that decides which lighting a layer state gets (also used by the host test): the layer (1..3) whose entry applies, or 0 = base.
uint8_t zd_layerlight_pick(uint8_t highest_layer, const bool *on);
