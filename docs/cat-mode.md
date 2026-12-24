# Cat mode

When a cat steps on the keys, the keyboard locks: it turns red and types nothing more. Hold **both Shift keys** (they glow white) for one second to unlock it. Status: tested on hardware by the owner (basic use, 2026-12-24).

Switch it on in the app: page **Key lock**.

- **Careful / Normal / Sensitive:** a paw is 6, 5 or 4 keys next to each other, over more than one row, down at the same time. Ctrl, Shift, Alt, Windows and Fn do not count, so shortcuts are safe.
- The first few keys can still get through before it locks.
- It never locks by itself in [game mode](game-mode.md).
- **Fn+B** locks by hand, also with cat mode off: for cleaning the keyboard, or when something was spilled. The app has a button for both.
- A restart or an empty battery unlocks it too: the lock is not saved.
- Knob turns are ignored while it is locked.

After a spill: lock it, unplug it, switch it off and let it dry. The lock only stops the typing.

## For developers

`zd_cat.c`, logic in `zd_cat_core.h` (distances from the LED positions). Settings report id 13 (`zd_smart.h`). PC test: `tests/smart`.
