# Third-party notices (draft)

OpenZoom is built on and uses the following work. Licence texts must be included or linked in the release.

| Component | Author / source | Licence | Used for |
|---|---|---|---|
| QMK Firmware | QMK contributors, https://github.com/qmk/qmk_firmware | GPL-2.0-or-later | Keyboard framework. This repo is a keyboard folder built inside a QMK tree |
| QMK AT32 support | QMK pull request #25215 (AT32F405 / AT32 platform) and its authors | GPL-2.0-or-later | MCU support; a QMK tree containing this PR is needed to build |
| ChibiOS | Giovanni Di Sirio | Apache-2.0 (v21+) | RTOS and HAL used by QMK |
| ChibiOS-Contrib AT32 port | HorrorTroll, Zhaqian, Maxjta, Artery Technology | Apache-2.0 | `boards/GENERIC_AT32_F405XX/*`, `ld/zoom_dyna_AT32F405xC.ld` are adapted from their files; notices kept in the files |
| zoom-sync | ozboar, https://github.com/ozboar/zoom-sync (branch `feat/zoom-tkl-dyna`) | MIT | Credit for the Zoom TKL Dyna LCD work: screen protocol and host-side tool that this project interoperates with. `zd_screen_hid.c` speaks its host protocol. Include the MIT text and copyright line from upstream |
| Meletrix Zoom Dyna stock firmware | Meletrix | Proprietary, not included | Hardware behaviour reference only (pins, module commands, USB IDs, measured on hardware). No vendor code or binary is distributed |
| bleak | Henrik Blidh and contributors | MIT | pc-app BLE |
| Pillow | Pillow contributors | MIT-CMU (HPND) | pc-app image conversion |
| sv-ttk | rdbende | MIT | pc-app theme |
| darkdetect | Alberto Sottile | BSD-3-Clause | pc-app dark mode detection |
| tkinterdnd2 | pmgagne and contributors | MIT | pc-app drag and drop |
| pytest | pytest-dev | MIT | tests |

## To do before release
- Add full licence texts (or a `licenses/` folder) for MIT, Apache-2.0, BSD-3-Clause.
- Check licence and copyright line of every package at the version used (this table is from memory, not verified against upstream).
- Add the QMK commit and the PR #25215 commit used to build.
- Project licence: GPL-3.0-or-later (see LICENSE).
