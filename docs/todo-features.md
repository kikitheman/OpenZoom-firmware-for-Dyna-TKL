# Open features: what is known, what is not, and a plan

## Release checklist
- [ ] Remove `DFU_FALLBACK_MS` (test auto-jump to DFU) from `config.h` and `zoom_dyna.c`.
- [ ] Restore `ZW_SLEEP_MS` to 10 minutes (`1UL * 60UL * 1000UL` is a test value) and `ZW_IDLE_TIMES` to `"600"` (now `"60"`).
- [x] Deep sleep decided 2026-12-06: lights, screen, radio idle at 10 min; radio deep sleep + MCU sleep at 15 min (`ZW_DEEP_MS`). Key, cable and knob wake tested.
- [x] Screen-off reset solved (break-flag interrupt loop), see [investigation-sleep-reset.md](investigation-sleep-reset.md). The keep-alive workaround can be removed.
- [ ] Get an own USB vendor/product ID (now Meletrix 5542:C987, also sent to the radio module); update docs and `tools/winhid.py`.
- [ ] Update README features/limitations table and [testing.md](testing.md) from real hardware tests.
- [ ] Restore-from-backup test once on hardware ([flashing.md](flashing.md)); check LICENSE / SPDX headers and credits (zoom-sync, ChibiOS-Contrib).

Nothing here is implemented or tested unless it says so. Tags: **VERIFIED** (measured or owner-tested),
**ORIG** (behaviour of the original firmware, inferred, never seen on the wire), **UNKNOWN**.
Wire details: [protocol-specs.md](protocol-specs.md). Screen background: [lcd.md](lcd.md).

---

## A. Deep sleep (processor sleep on battery)

### Known
- Current setting: `ZD_MCU_SLEEP 0` in `config.h`. Reason: with it on, the keyboard did not wake. [VERIFIED by the owner, per project notes; details of the failure are not recorded]
- With it off, after 10 minutes idle on battery (`ZW_SLEEP_MS`): lights off, screen off (`32 00 02`), radio `AT+DISCONN` then `AT+DEEPSLEEP`.
  The processor keeps scanning keys, so any key wakes everything. Battery drain is higher than stock. [VERIFIED in use, owner-tested basic; the drain is not measured]
- Stock: the radio sleeps after idle on battery, and **Fn+Caps = deep sleep** (owner statement; the stock layer table has a custom key at that position, `KB_7`, but its handler was not decoded in these docs). [owner statement / ORIG table]
- Stock sleep path: screen off over UART, GPIOs set to analog, clock moved to the internal oscillator, wake handling through ERTC wake-up and standby wake. The core LDO is also lowered. [ORIG, partly "M" confidence]
- The OpenZoom attempt (`zd_sleep.c`): drive all columns low, arm EXINT *events* (no interrupts) on all row pins (falling), both encoder pins (both edges) and
  VBUS PA9 (rising); `SEV`, `WFE` to clear the latch, then `WFE` with SLEEPDEEP set (deep sleep, not standby); on wake restart the clock tree and the USB driver.
  [source read; the wake did not work, root cause UNKNOWN]

### Unknown
1. Does the MCU actually enter deep sleep (current drops) or does `WFE` return at once or never? Not measured.
2. Which wake source failed: keys, encoder, or the cable? Not recorded. Does cable plug-in wake it?
3. Does the chip need standby (not deep sleep) with ERTC or WKUP pin wake, as stock seems to use?
4. Is the 3.3 V rail or the radio/screen left in a state that blocks wake (screen select pins on battery, PC15 high, see protocol-specs B.2)?
5. Idle current targets and stock's actual idle current. Not measured.
6. What the stock Fn+Caps key sends exactly, and whether it sleeps immediately.

### Plan
1. **Instrument (no sleep yet).** Build with trace markers (`zd_trace` survives resets) before sleep, after `WFE` returns, after clock restart.
   Test: on battery, let the idle timer expire with `ZD_MCU_SLEEP 1`, press a key, then read the trace over USB. Shows whether it returned and where it stopped.
2. **Plain sleep first.** Replace deep sleep with ordinary `WFI` sleep plus a periodic timer wake. Test: keys wake it, typing latency feels normal.
   Confirms the scan and event plumbing without clock changes.
3. **Deep sleep with a timed wake.** Add a timer or ERTC wake (a few seconds) so a failed key wake still returns. Test: check current with a USB power meter or the battery
   percent drop over a night. Confirms the sleep state is entered and left.
4. **Add wake sources one at a time:** VBUS rising, then a key row, then the encoder. Test each: wake, first key is typed, radio reconnects (reset sequence, protocol-specs A.3), screen wakes.
5. **Fn+Caps key.** Add the custom key after step 4: immediate sleep request (`AT+DISCONN`, `AT+DEEPSLEEP`, screen off, then the same sleep). Test: key, wait, press any key.
6. **Compare with stock** idle current (stock flash is available in the backup); tune LDO or clocks only if the gap is large and the owner approves.

### Risks
- The keyboard may sleep and not wake: recovery is unplug / reset or the DFU button. Test first on a build that has a timed wake (step 3).
- Radio or screen left asleep: after a failed wake the module needs the reset sequence.
- USB peripheral breaks after sleep (clock lost): handled by restarting the USB driver; not verified.
- Battery drain from a bad idle state may not be noticed for hours. Measure with a meter, not by feel.
- Only test on battery with a known recovery path (DFU button, [flashing.md](flashing.md)).

---

## B. Stock screen keys

### Known
Stock layer table (Fn layer = layer 1, Fn+RShift = layer 2) gives custom keycodes `KB_n` = `0x7E00 + n`. [ORIG]

| Stock keys | Stock keycode | Sends to screen | Tag |
|---|---|---|---|
| Fn+PgDn | 0x7E10 (KB_16) | nav `39 00 01` | ORIG |
| Fn+PgUp | 0x7E0F (KB_15) | nav `39 00 02` | ORIG |
| Fn+Enter (subpage) | 0x7E17 (KB_23) | nav `39 00 03` | ORIG |
| Fn+RShift+Enter (return) | 0x7E16 (KB_22) | nav `39 00 04` | ORIG |
| Fn+Del | 0x7E0E (KB_14) | screen on/off toggle, stored in flash | ORIG; works in OpenZoom: VERIFIED |
| Fn+RShift+Del (characters on/off) | 0x7E18 (KB_24) | UNKNOWN | the function is the owner's description; the code path is not decoded |

Also in the stock table, not understood: layer 1 `KB_0`, `KB_1`, `KB_4`, `KB_5`, `KB_6`, `KB_20`, `KB_12`, layer 2 `KB_21` (Fn+RShift+H) and `F24`.
OpenZoom today: knob turn = nav 1 / 2, knob press = nav 3, Fn+Esc = nav 4, Fn+Del = on/off. [VERIFIED working: knob menu and Fn+Del.] The four paging keys and the character toggle are not mapped.

### Unknown
1. What Fn+RShift+Del sends: a nav value outside 1 to 4, command `0x3A`, a status flag (status bytes 20 or 21), or a setting stored in the MCU?
2. What "character display" means on screen (the key-label overlay? a typed-character view?). Not seen by us.
3. Whether the screen answers to anything the paging keys send (e.g. page number back to the MCU via cmd `0x33`).
4. Which of nav 1 and 2 is "next page". OpenZoom calls 1 "up"; the original firmware sends 1 for PgDn, so the label may be reversed.
5. Whether stock keeps state (current page) in the MCU. Not found.

### Plan
1. **Observe on hardware:** with the original firmware, press each paging key and record what the screen does; write the result in lcd.md.
2. **Map the four paging keys** (Fn+PgUp, Fn+PgDn, Fn+Enter, Fn+RShift+Enter) in the keymap, reusing the existing nav function. Bump `ZD_KEYMAP_VERSION` ([development.md](development.md)).
   Test: each key moves the on-screen menu as the knob does; compare with stock behaviour from the owner.
3. **Direction check:** with the stock key labels, press Fn+PgDn and note which way the menu moves; fix the label if reversed.
4. **Character toggle:** implement only a frame that has been observed. Test: key press changes the display as on stock (owner confirms); repeat press toggles back; survives sleep and wake.
5. If a stored setting turns out to be involved: save it with the other keyboard settings and replay it after screen wake.

### Risks
- Sending an untested command byte to the screen module might change its own stored settings or start an update. Send only commands seen in the analysis.
- A key that works only because of a stock state we do not track (page memory) may behave oddly. Compare against stock on the same screen page.
- Changing the keymap erases the user's VIA keymap once (version bump). Warn the owner.

---

## C. Screen image upload and the website screen page

### Known
- Screen size 320 x 172, RGB565 little endian. The phone app converts GIF frames to the same format. [ORIG/app read, zoom-sync source]
- zoom-sync uploads with cmd `0xFC` through the Raw-HID passthrough: 16-byte pages, a 452-byte header, end marker = page `0xFFFF`. Parts of the header are guesses in zoom-sync itself. [zoom-sync source; not re-derived]
- OpenZoom implements the passthrough (reassembly, CRC check, ACK, 1000 ms reply window, `0xBA` plus `0x1C` reply for 0xFC) in `zd_screen_hid.c`. **It has not been run against zoom-sync or the website on hardware.** [compiled only]
- The stock ACK format was captured on stock: `1c 01 00 00 00 00 eb 24 ...`. [VERIFIED on stock]
- Stock answers upload replies in a different report form (`0xBA`), so zoom-sync uploads might fail on stock. [ORIG analysis, unverified]
- The phone app uploads by BLE straight to the screen module and needs nothing from this firmware. [static app read only; owner confirmed the screen has its own BLE radio]
- The Meletrix website configurator has a Tool page (read by `zd_tune.c`); its screen page was **not analysed** in these docs. [UNKNOWN]

### Unknown
1. Does the passthrough deliver frames to the screen and return replies correctly at all (smoke test not done)?
2. Does the screen module need a mode (menu open, screen on) before accepting an upload?
3. Per-page acknowledgements, timing, retries and error replies of the screen during an upload.
4. Storage size, number of images, how an upload is committed or rolled back.
5. The website screen page: is it the same A5/0xFC protocol over the same Raw HID interface, and does it require the vendor's exact reply form?
6. Whether `0xFC` replies must reach the host as `0xBA` or `0x1C`.

### Plan
1. **Smoke test the passthrough** with read-only commands: `0xFB` info query via the existing `tools/winhid.py` or zoom-sync; expect an ACK then a reply report. Test: compare ACK bytes with the stock capture above; confirm the screen frame arrives within the window.
2. **Time sync and nav** through zoom-sync (`0x38`, `0x39`). Test: screen clock sets, menu moves. Harmless, reversible.
3. **Read the website screen page script** statically (the same way the Tool page was read). Write the message formats into protocol-specs.md. No hardware.
4. **Settle the reply form.** Either log what zoom-sync does on upload failure, or capture the screen UART (logic analyser on PB6/PB4) while the original firmware handles an upload. This needs the original image flashed (restore from your own backup, [flashing.md](flashing.md)).
5. **First upload** of a small known image with zoom-sync after steps 1 to 4. Test: image appears; reboot the keyboard and screen, image persists; upload again, replaced.
6. **Website screen page** upload with the same image. Test: same checks.
7. Only then consider our own upload tool, or media written from the keyboard itself.

### Risks
- An upload that stops half way may leave the screen module with a broken image set. Unknown whether it recovers by itself. The screen module's own firmware is not touched by uploads, but this is not proven.
- Commands outside the documented list could trigger a screen-module update or reset. Do not experiment with unknown command bytes.
- Timeouts: the passthrough waits for the UART with a 50 ms bound; a large upload could drop data if the screen is slower. Not measured.
- zoom-sync may reject our replies (see unknown 6); this is likely a software-only failure but is not tested.
- The screen resets or goes dark on battery (protocol-specs B.5, B.7). Upload only on USB power.
- Public release: zoom-sync is MIT; keep its credit.

## Screen dimming (owner request, 2026-12-06)
- **Known:** no brightness command is known for the Dyna screen (power on/off/deep-off 0x32, status 0x35,
  nav 0x39, poll 0x31). The Zoom65 v3 sister keyboard (ozboar/qmk_firmware, tag meletrix_zoom65_v3-v0.8.6)
  uses a different screen protocol (`A5 | group | command`) whose stock screen only has a backlight toggle;
  its dimming comes from custom LCD firmware loaded into the screen's RAM at every boot. Not applicable here.
- **Unknown:** whether the Dyna screen module has any brightness setting (the stock website screen page and
  the phone app may offer one).
- **Plan:** (1) look for a brightness command in zoom-sync, the stock image and the website screen page
  (software only); (2) if found, add an idle dim (for example after 1 minute on battery, as the Zoom65 does)
  and a key or Tool-page option; (3) if not, fall back to screen off after idle on battery with the existing
  0x32 command. Custom screen firmware is out of scope (large, risky).

## Status 2026-12-07
- Done: Fn+Backspace battery on the number row (while held), staggered start-up (lights 0 s, radio 1 s, screen 2 s), auto wireless on unplug / USB on plug-in.
- Screen off for more than ~10-15 s resets the keyboard (cause unknown, see docs/lcd.md). Workaround: 0 ms power-on pulse every 6 s, visible as a brief flash. Need a better fix or measurement (scope on NRST / 3.3 V).
- Measuring the wireless wake time after sleep (`winhid.py trace` shows `wake_link_ms`, `dropped_keys`) before changing `HID_HOLD_MS`.
- Still open: dimming, other stock screen keys, image upload, MCU deep sleep, onLine RGB, pre-release clean-up (see CLAUDE.md owner decisions).

- Stuck-key spam after wake: gone with drop-keys-until-link + screen-off fix (owner confirmed 2026-12-07).

- Fn+RShift+Del (stock KB_24): toggles showing each pressed key on the screen. Owner 2026-12-07: annoying, leave it off / not implemented.

- Fn+Win (Win lock, disables the Windows key): owner 2026-12-07: not needed, not implemented.

## Future firmware releases (added 2026-12-07)
- **80% charge limit** (not possible yet; docs/investigation-charge-limit.md). Owner will open the case and check the charger IC (marking, EN/CE pin to the MCU, PA0 polarity) on 2026-12-08. Stock has no such feature. If there is an MCU-controlled enable pin: implement as a setting (default off, stop at 80 %, resume at 75 %). Fallback: a screen or number-row LED notice at 80 %.
- Screen dimming (no command known).
- onLine RGB (website).
- Remove the radio AT log (`zd_rlog`, `winhid.py rlog`) and the diagnostic watchdog/PC sampler options (`ZD_WDT`, `zd_pcs`) before the public release, or keep them behind a debug flag.
