# Macros

A macro is a short list of steps the keyboard plays back when you press a key. The keyboard stores 16 macros (Macro 0 to 15) and plays them itself, so they work over USB, Bluetooth and 2.4 GHz.

Status: tested on hardware by the owner (basic use).

## Using a macro

1. Open the PC app, page **Macros**.
2. Pick a slot (Macro 0 to 15) and write the steps, one per line.
3. Click **Save macros to keyboard**.
4. Keymap page: put **Macro n** (key list, category Macros) on a key.

The label under the editor shows how many bytes of the shared macro space are used.

## Syntax

One step per line. Blank lines are ignored. A line starting with `#` is a note and is not sent to the keyboard.

| Step | Meaning | Example |
|---|---|---|
| `type TEXT` | Types the text as written. Capitals and symbols that need Shift are handled for you. Everything after `type ` is typed, including spaces. | `type Hello, world!` |
| `tap KEY` | Presses and releases one key. | `tap ENT` |
| `down KEY` | Presses a key and keeps holding it. | `down LSFT` |
| `up KEY` | Lets go of a key held with `down`. | `up LSFT` |
| `wait MS` | Pauses for a number of milliseconds, 0 to 65535. | `wait 250` |
| `blank` | Stops here so you can type something yourself. Tab goes on, Esc ends the macro. | `blank` |

Step names are not case sensitive (`TAP ent` works). Key names are not case sensitive either, and are written like QMK basic keys without the `KC_` prefix. A number such as `0x28` also works (4 to 255).

### Rules

- `type` only accepts plain keyboard characters (letters, digits, punctuation, space). For anything else use `tap`, for example `tap TAB` or `tap ENT`.
- If you hold a key with `down`, let it go with `up` in the same macro. A held modifier left down stays pressed.
- Keep `wait` short. The keyboard does nothing else while a macro is waiting.
- The app reports the line number of a mistake and does not save until it is fixed.

### Blanks

While a macro waits at a `blank`, the Tab key blinks white. Type what belongs there and press Tab (it is not sent to the PC), or Esc to stop. After a minute without a key the macro ends by itself. Status: built, not tested on hardware.

```
type Dear 
blank
type , thank you for your message about 
blank
type .
```

## Save what you just typed

**Off until you switch it on:** app, page **Macros**. While it is off the keyboard remembers no keys, and Fn+M only flashes red.

Typed something you will need again? Press **Fn+M** right after it: the last keys (up to 64) become macro 15, and **Fn+comma** types it. The M key flashes green when it worked. It flashes red when there was nothing to save, no room, or the place holds a macro you made yourself. Status: tested on hardware by the owner (basic use, 2026-12-24).

- The keys are forgotten after 5 seconds without typing (1 to 30 s) and are kept in the keyboard's memory only. No program can read them.
- Nothing is saved until you press Fn+M. **Do not press it right after a password:** macros can be read by programs on the PC.
- The switch and both settings are on the **Macros** page. Pauses between keys are not kept.

### Common key names

| Group | Names |
|---|---|
| Letters and digits | `A` to `Z`, `1` to `0` |
| Editing | `ENT`, `ESC`, `SPC`, `TAB`, `BSPC`, `DEL` |
| Modifiers | `LCTL`, `LSFT`, `LALT`, `LGUI`, `RCTL`, `RSFT`, `RALT`, `RGUI` |
| Movement | `UP`, `DOWN`, `LEFT`, `RGHT`, `HOME`, `END`, `PGUP`, `PGDN` |
| Function keys | `F1` to `F24` |
| Other | `CAPS`, `PSCR`, `VOLU`, `VOLD`, `MUTE`, `MPLY` |

The full list is the QMK basic keycode list.

## Examples

Sign-off text:

```
type Kind regards,
tap ENT
type Thomas
```

Select all and copy:

```
down LCTL
tap A
tap C
up LCTL
```

Open the Windows Run box and start Notepad:

```
down LGUI
tap R
up LGUI
wait 300
type notepad
tap ENT
```

## Limits

- 16 macros share one buffer in the keyboard's EEPROM. The label in the editor shows what is used.
- Saving writes the whole buffer. Macros made on another computer or with another tool are shown by the editor in the same format.
- A macro is sent as typed key presses. It cannot run programs or send characters outside the plain keyboard set.

## How it is stored (for developers)

The macros use QMK's VIA macro buffer. Plain bytes are typed as characters. `0x01 0x01 KEY` taps, `0x01 0x02 KEY` presses, `0x01 0x03 KEY` releases, `0x01 0x04 DIGITS |` waits, `0x01 0x05` is a blank (OpenZoom only; `zd_retro.c` plays all macros). Macros are separated by a zero byte and the buffer must end with a zero byte. The app code is `pc-app/openzoom_app/macros.py`, tested in `pc-app/tests/test_macros.py`.
