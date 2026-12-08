# Advanced keys: tap dance, combos and key overrides

Three ways to get more out of the same keys. They are set in the PC app (Keyboard page, **Advanced keys** tab), stored in the keyboard, and work over USB, Bluetooth and 2.4 GHz. Each table has 8 rows.

Status: tap dance, combos and key overrides tested on the owner's keyboard (basic use).

## Writing keys in the fields

| You write | Meaning |
|---|---|
| `A`, `ENT`, `F5`, `BSPC` | A normal key, by its QMK name without `KC_` |
| `Ctrl+C`, `Ctrl+Shift+A` | A key with modifiers (Ctrl, Shift, Alt, GUI). `RAlt+F5` uses the right Alt. Left and right cannot be mixed in one entry |
| `Macro 3` | Macro 0 to 15 (see [macros.md](macros.md)) |
| `TD 0` | Tap dance 0 to 7 |
| `0x1234` | A raw keycode in hex |
| (empty) | Not used |

A row that is half filled in is refused with a message that says which row and what is missing.

## Saving

Click **Save to keyboard**, or tick **Save changes to the keyboard automatically** in Settings (see [user-guide.md](user-guide.md)). Reload from keyboard reads what is stored.

## Tap dance

One key sends different things depending on how you press it. Put **Tap dance 0 to 7** (Keymap list, category Extras) on a key, then fill in the row with the same number.

| Field | Sent when |
|---|---|
| Tap | One quick press and release |
| Hold | One press that is held (about 200 ms or longer) |
| Double tap | Two quick presses |
| Tap, then hold | A quick press, then a second press that is held |

Empty fields fall back sensibly: a missing Hold sends the Tap key, a missing Double tap sends the Tap key once, a missing Tap-then-hold sends Hold. Results work best with normal keys and modifier combinations such as `Ctrl+C`.

Example: Tap `A`, Hold `B`, Double tap `C`. Tap gives a, hold gives b, two taps give c.

## Combos

Two keys pressed together within 30 ms send something else.

| Field | |
|---|---|
| Key 1, Key 2 | Two different normal keys |
| Result | What to send (a key, `Ctrl+X`, `Macro 2`, ...) |

Example: `J` and `K` give `ESC`. While a combo is waiting, a lone J or K is delayed by up to 30 ms.

## Key overrides

While a modifier is held, a key sends something else.

| Field | |
|---|---|
| Modifier | `Ctrl`, `Shift`, `Alt` or `GUI`, joined with `+`. `RShift` is the right Shift |
| Key | The key pressed |
| Sends | What it sends instead. The modifier is not sent along with it |

Example: Shift + `BSPC` gives `DEL`.

## Limits

- 8 rows in each table.
- Tap dance and key override results are sent as key presses. Layer keys and other special codes are not meant for these fields.
- The tables are stored in the keyboard's EEPROM next to the macros and SOCD settings.

## How it is stored (for developers)

QMK's own tap dance, combo and key override code does the work. `zd_extras.c` fills their tables at start-up from a 176-byte EEPROM block at 3560, written when the app saves (VIA custom value id 6, `sub = (table << 4) | index`). Table 2 (leader sequences) was removed again and its bytes are kept as reserve. App side: `pc-app/openzoom_app/extras.py` and `extras_tab.py`, tests in `pc-app/tests/test_extras.py` and `test_autosave.py`.
