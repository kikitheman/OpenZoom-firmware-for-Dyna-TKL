# Screen optimization: options (2026-12-24)

Status: **replaced by [screen-mcu-analysis.md](screen-mcu-analysis.md), kept as notes; nothing started.** Aim: room for the 3D clock themes of [ux-clock-themes.md](ux-clock-themes.md). Measured numbers come from
[screen-ram-clock.md](screen-ram-clock.md), [screen-psram.md](screen-psram.md) and [ux-screen-menus.md](ux-screen-menus.md).

**Where it stands [measured]:** the processor and the flash already run at the fast setting that passed the tests. A heavy moving theme (*Cataclysm*) takes 50 to 58 ms a step.
Opening a page takes 74 to 175 ms in Glass, 46 to 126 in Calm, 10 to 37 in Classic. The 3D demo sent 70 whole pictures a second from the 2 MB picture memory (PSRAM); the normal firmware draws its pages
straight to the display and does not use that way.

| | What | Expected gain | Tag |
|---|---|---|---|
| 1 | **Draw in the picture memory, send finished pictures.** The page and its background are kept there; only what changed is drawn again | A finished picture is out in about 14 ms; cross-fades and moving 3D parts become possible; no half-drawn picture | sending measured in the demo, the rest estimated |
| 2 | **Keep pages ready there.** The memory holds 19 whole pictures at most, less what the menu, cover and backdrop use | Page change about 15 ms in place of up to 175 | estimated |
| 3 | **Pack the theme pictures.** A 3D picture is 110 KB, about 3.9 MB is free | Perhaps two to three times as many pictures; unpacking costs processor time | guess, try it on the six themes on the PC |
| 4 | **Free fast memory.** About 20 bytes are left in the main area | Room for the code and buffers of 1 to 3 | needed for 1 |
| 5 | **Flash safety margin.** Only 2 of 16 timing settings work at the fast speed | Not faster, safer when warm | open |

**Order:** 4 as far as needed, then 1, 2, 3. Before and after each step the same measurement on the real screen (`PERF=1`, `test/perf_read.py`); each needs a screen write and so the owner's yes.

**Risks:** the picture memory and the radio have to work at the same time (not tested under load); typing and Bluetooth keep priority.
