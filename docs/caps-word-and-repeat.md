# Caps Word and Repeat key

Two key codes in the PC app's Keymap list, category **Extras**. Put them on any key.

Status: Caps Word and Repeat key tested on the owner's keyboard (basic use). Alt repeat key is built, not yet tested.

## Caps Word

Types in capitals until the word is finished, then turns itself off.

- Press the Caps Word key, then type: `hello` comes out as `HELLO`.
- Letters, digits, `_`, `-` and Backspace keep it on, so `my_var-2` comes out as `MY_VAR-2`.
- Anything else (Space, Enter, Tab, ...) turns it off. So does 5 seconds without typing.
- Press the key again to turn it off early.
- It does not change the Caps Lock light.
- SOCD cleaning pauses while Caps Word is on.

## Repeat key and Alt repeat key

- **Repeat key** sends the last key you pressed again. Type `a`, press Repeat, and you get another `a`.
- **Alt repeat key** repeats it in the opposite sense where one exists (for example a repeated Left arrow becomes Right), and otherwise acts like Repeat.

Both work over USB, Bluetooth and 2.4 GHz.
