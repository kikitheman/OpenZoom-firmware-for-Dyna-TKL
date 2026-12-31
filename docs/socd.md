# SOCD cleaning

For games. When you hold two opposite keys together (A and D, W and S), the keyboard decides what the PC sees, so the game never gets both at once.

Status: tested on the owner's keyboard (basic use).

## Setting it up

PC app, **Settings** page, SOCD cleaning panel (below the Keyboard section):

1. Tick **SOCD cleaning on**.
2. Choose a mode.
3. Choose up to 4 pairs of keys, or click **Use A/D and W/S**.
4. Click **Apply and save**, or tick the auto-save setting and it saves a moment after each change.

A key in the Keymap list (category OpenZoom, **SOCD on/off**) switches it on and off from the keyboard. This is saved. If you never set up any pairs, it works on A/D and W/S, last key wins.

## A different choice per game

The app calls them **key pairs** (page Games). [Game mode](game-mode.md) can switch SOCD on or off while a certain game is in front, without changing the saved setting. It uses the key pairs set here.
Counter-Strike 2 removes players from official matches for this kind of help, so OpenZoom switches it off there unless you decide otherwise.

## Modes

| Mode | Holding A, then D, while both are down | Holding D, then A |
|---|---|---|
| Last key wins | D | A |
| First key wins | A | D |
| Neutral | nothing | nothing |

In every mode, letting go of the winning key brings back the other key if it is still held.

## Notes

- It works on basic keys only (letters, digits, punctuation), up to 4 pairs.
- It pauses while **Caps Word** is on, so capitals work for all letters.
- It runs in the keyboard, so it works over USB, Bluetooth and 2.4 GHz, with any game or program.

## How it is stored (for developers)

16 bytes of EEPROM at 3736: `'S'`, version, mode, enabled, 4 key pairs, checksum (13 bytes, version 2; version 1 was a byte short and its checksum overwrote pair 4's second key). Decision logic is in `zd_socd_core.h` with a PC unit test in `tests/socd/test_socd.c`. App side: `pc-app/openzoom_app/socd_tab.py`.
