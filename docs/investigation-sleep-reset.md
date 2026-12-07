# Investigation: keyboard reset after screen off + battery deep sleep (solved)

Dates 2026-12-06 to 2026-12-07. Tags: V = verified on hardware or in our source, I = inference, U = unknown, G = guess.

## Symptom
On battery, after the screen was switched off (Fn+Del or idle), the keyboard stopped accepting input about 10 s later and
appeared to reset. On USB power a similar failure happened after the host went to sleep. The original firmware, tested on the
same unit with the screen off on battery, kept working (V, owner test).

## Hypotheses tried (all wrong)
- **Pin levels on the screen chip selects and SPI lines (H1).** Test build with PA4, PA11 and PC15 all high on battery and the SPI
  pins at defined levels: the keyboard still stopped, sooner (V). Dead.
- **Screen module or power path pulling the reset line (H2, H3).** Weakened by the original firmware surviving the same test (V).
- **Stop-mode entry details such as LDO setting or wake source (H4).** Not plausible: the failure also happens awake, with no stop (V).
- **Software reset or fault in our code (H6).** The reset log showed `PIN+SW` start flags, which looked like a reset request, but
  the real cause is below.

## Diagnosis
A watchdog build (`ZD_WDT=1`) restarted the keyboard about 10 s after the screen-off (reset flag WDT) while the RGB stayed lit,
which means the main loop was starved, not that an external reset happened. A program-counter sampler (`zd_pcs`) found the CPU
inside the serial-port interrupt path (V). Reading the UART5 registers at the hang showed the break flag set and the UART5
interrupt active (V).

## Root cause (solved 2026-12-07)
About 9 s after the screen is switched off, the screen module drives a break on its TX line. The serial driver in the QMK/ChibiOS
AT32 port handles the break flag by writing the status register but cannot clear it, and it forces the break interrupt enable on,
so the interrupt re-fires forever and starves the main loop (RGB stays lit, keys dead).

Fix: disable the break-detect interrupt (and the error interrupts) on UART5 (screen) and USART2 (radio) after start.
Tested on hardware: screen off on battery for 60 s with key wake, and 1-minute deep sleep with key wake (screen returns).
This removed the need for the keep-alive pulses (which made the screen flicker) and the 60 s settle time. The earlier
external-reset and pin-level theories were wrong.

## Useful facts that came out of it
- On battery the screen only answers while PA4, PA11 and PC15 are high (V).
- Wake sources in stop mode are EXINT events on the matrix rows, the encoder pins and PA9 (VBUS). The screen RX pin has no EXINT route,
  so a stray byte from the module cannot wake the MCU (V, our code).
- The `PIN` reset flag alone is not proof of an external reset pull; log the raw flag byte (`zd_trace_boot` stores `CRM->CTRLSTS >> 24`) (I).
- Differences between our idle behaviour and the original firmware (I): the original does not blank the screen on host suspend on USB power,
  and sends nothing to the screen after the off command. Ours keeps a quiet link after off as well since the fix.
