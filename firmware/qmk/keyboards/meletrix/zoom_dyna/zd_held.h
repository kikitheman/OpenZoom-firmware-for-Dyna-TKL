// SPDX-License-Identifier: GPL-3.0-or-later
// Modifiers that are still held when the keyboard has changed hosts (cable in or out, another Bluetooth host or 2.4 GHz).
#pragma once

// Call when the new host is ready and has been told that nothing is pressed.
void zd_held_mods_again(void);
