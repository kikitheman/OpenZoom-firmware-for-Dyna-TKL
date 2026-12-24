# Two jobs on one key (Mod-Tap)

A key can type a letter when you tap it and be Ctrl, Shift, Alt, Windows or a layer while you hold it. The hard part is telling a slow tap from a quick hold. OpenZoom learns that from your own typing, for each such key. Status: built, not tested on hardware.

**Make one:** page **Keymap**, click a key, choose *While held* (for example Caps Lock with `Ctrl`). The page **Advanced keys** shows what each key learned.

How it decides, with **Learn how I type** on:
- **In fast typing** (within 100 ms after another letter) it is the letter at once. Not for Shift, since a capital may follow at once.
- **Alone:** held longer than your usual tap plus a margin (130 to 300 ms) counts as held.
- **With another key tapped inside:** it compares the time with your usual taps and your usual holds, and takes the nearer one.
- **Backspace within a second** after such a decision is a hint that it was wrong, and moves the border a little.
- A key that was "held" for a moment without doing anything was probably a slow tap: that counts as wrong too.

Everything stays inside fixed limits, **Forget what it learned** starts again, and with learning off it is a fixed 200 ms, as in plain QMK. "Wrong per 1000" is an estimate from those hints, not an exact count.

Only averages and counts per key are stored, never what you typed.

## For developers

`zd_taphold.c`, logic in `zd_taphold_core.h`; QMK asks through `get_tapping_term`, `get_permissive_hold` and `get_flow_tap_term`. Up to 16 keys, 12 bytes each, saved by `zd_health.c`. Settings report id 13 (`zd_smart.h`). PC test: `tests/smart`.
