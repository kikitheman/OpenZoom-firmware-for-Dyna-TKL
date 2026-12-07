# Investigation: screen-off reset (A) and no wake after PC shutdown (B)

Date 2026-12-06. Research only, nothing built or flashed. Tags: V = verified on hardware or in our code, I = inference, U = unknown.

## 1. What is known about the original firmware (behaviour only)

- (I) On USB power the original firmware appears never to blank the screen on host suspend, and on battery it stops the MCU soon after
  switching the screen off. Ours blanks the screen on host suspend (`zd_screen_off()` when `USB_SUSPENDED`). This is the main behavioural difference.
- (V) Screen-off payloads are `00 02` (off), `00 04` (deep off), `00 01` (on and wake), the same as ours. No GPIO or UART change is needed for off.
- (V) PA4, PA11 and PC15 are chip selects held high; the screen only answers while they are high.
- (U) Whether the screen sends 0x33 around power-off. Our flog should show it.
- Our firmware does not resend an unanswered command; replies were always seen, so this is unlikely to matter.

## 2. Is the screen module what resets the keyboard?

Evidence for module or something on its rail:
- Its TX line drops (burst of 0x00 = break) about 0.2 s before NRST (flog). The module restarts or loses power first. (V, owner log)
- Only a power-on command prevents it; off, deep off, poll, status, pin changes do not. Looks like a module-side timer of ~10 s after off. (V)
- Same ~10 s pattern on battery: "screen dark by itself after unplug, reset ~10 s later"; PA4/PA11 high on battery also resets after 10-20 s. In every case the common factor is **screen dark for ~10 s with no wake**. (V)
- Reset is held until VBUS returns: something latched/supervised that releases on VBUS. (V)
Evidence against a plain supply collapse: the PVM (2.9 V) never tripped. But PVM is polled only by our loop, a brief dip could be missed. (I)
Public sources: Meletrix firmware page lists only keyboard .hex files for DYNA. 2025-08-20 "fixed knob failed after the small screen was turned off", 2025-10-13 "would not reconnect via cable after entering sleep mode".
No screen-module firmware is offered, so these fixes were done in the keyboard MCU. Search found no public report of NRST being pulled by an LCD module, and nothing in zoom-sync notes about PA4/PA11/PC15.
Both notes are consistent with Meletrix working around this same screen-off behaviour in keyboard firmware (I, not proven). The owner's unit runs a build that includes both fixes, yet still sees a similar problem on the original firmware. That needs a clean re-test (see E0).

## 3. B (no wake after PC shutdown) is probably A

PC off, USB power on: host suspended, our `sleep_task` blanks lights and screen (`zd_screen_off`). Screen dark for more than ~10 s then NRST is held, so keys cannot wake it and only a replug releases it (two were needed, as the reset is also hit during plug-in, see lcd.md "plugging the cable in resets once or twice").
The 6 s keep-alive (config.h) should have prevented that if that build was flashed. Confirm which build/config was running, and check `reset_flags` (diag report) after B. (I)
If the keepalive build still died there, the keep-alive runs only when `boot_state == BOOT_DONE`; a suspend during the boot window would skip it. (V, code)

## 4. Ranked hypotheses

1. Screen module (or a switch/supervisor on its rail) has an off-timer (~10 s) that ends in a hard reset path wired to NRST unless it is told "on" again. The original firmware seems to avoid it on USB by never leaving the screen off, and on battery by stopping the MCU (I). Likelihood high.
2. Back-powering/leakage: our driven lines (PB6 TX with pull-up, PA4/PA11/PC15, RX pull-up) feed the module while its supply is switched off, glitching it and a supervisor. Only "driven low" was tested, never floating. Medium-low.
3. Charger/power-path IC acting on load change (ship-mode style, released by VBUS). Medium-low, matches "dead until replug".
4. A keyboard firmware bug. Low: PIN flag, no fault, no watchdog, and the pulse test shows module-side dependence.

## 5. Experiments (small, ordered by value)

- **E0 (no code):** flash your own backup of the original firmware (recovery path in docs/flashing.md), Fn+Del off, wait 60 s on USB with the PC on. Survives: there is a real difference, go to E1/E2. Dies: it is module/hardware behaviour, only workarounds are possible.
- **E1 (like the original, best first code test):** USB power only: do not blank the screen on host suspend. In `zoom_dyna.c` `sleep_task`, change `want` to `zw_battery_idle()` only, or keep the line and drop `zd_screen_off()` when `zw_usb_power()` is true (keep lights off). Fixes B directly if A is the only cause. Cost: screen stays on while PC is off.
- **E2 (back-power test):** in `zd_screen_off()` after the off command plus ~300 ms, set PA4, PA11, PC15 to floating input (`gpio_set_pin_input`) and PB6/PB4 to analog (`palSetLineMode(UART_TX_PIN, PAL_MODE_INPUT_ANALOG)` and RX); restore in `zd_screen_on()`/wake and re-run `set_pins()`. Set `ZD_SCREEN_KEEPALIVE_MS 0`. If it survives, the cause is leakage.
- **E3 (timer measure):** `ZD_SCREEN_KEEPALIVE_MS` 9000, then 12000, with `ZD_SCREEN_KEEPALIVE_PULSE_MS 0`; the longest working interval gives the module timer and halves the flashing. From flog, read exact time off to reset (we have 19.9 s run; need off timestamp).
- **E4 (log more):** extend flog: record PB4 level as a 1 kHz GPIO sample while off, log any 0x33/other frame from the screen with its time, and read PWC->CTRLSTS PVMOF at 1 ms in the off window. Tells whether the TX drop is a break or a power loss.
- **E5 (hardware, owner):** with the screen ribbon unplugged, repeat the off test (module absent: resets stop = module culprit). Scope/meter NRST, 3.3 V and the screen TX at the moment of the reset. Check whether NRST sits low via a diode/resistor to the screen connector.
- **E6 (B):** repeat PC shutdown with the keep-alive build and `zd_screen_diag.keepalives`/reset flags read afterwards. Also try E1 for this case.
