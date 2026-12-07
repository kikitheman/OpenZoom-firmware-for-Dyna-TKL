# Investigation: keyboard reset after the screen was switched off (solved)

2026-12-06 to 2026-12-07. Tags: V = verified on hardware or in our code, I = inference.

## Symptom
On battery, after the screen was switched off (Fn+Del or idle), the keyboard stopped accepting input about 10 s later and
appeared to reset. On USB power a similar failure happened after the host went to sleep. The original firmware, tested on the
same unit with the screen off on battery, kept working (V, owner test).

## Hypotheses that turned out wrong
- Pin levels on the screen control pins (PA4, PA11, PC15): a build with all three high on battery still failed (V).
- The screen module or a power path pulling the reset line: the original firmware survived the same test (V).
- Stop-mode details such as the regulator setting or the wake source: the failure also happened awake (V).
- A software reset or fault in our code: the reset log showed pin and software flags, which looked like a reset request.

## Diagnosis
A watchdog build restarted the keyboard about 10 s after the screen-off while the RGB stayed lit, which means the main loop was
starved, not that an external reset happened. A program-counter sampler found the CPU inside the serial-port interrupt path,
and the UART5 registers showed the break flag set and the UART5 interrupt active (V).

## Root cause
About 9 s after the screen is switched off, the screen module drives a break on its TX line. The serial driver in the AT32
port handles the break flag by writing the status register but cannot clear it, and it forces the break interrupt enable on,
so the interrupt re-fires forever and starves the main loop (RGB stays lit, keys dead).

## Fix (2026-12-07)
Disable the break-detect, error and parity interrupts on UART5 (screen) and USART2 (radio) right after the serial driver
starts, with interrupts masked meanwhile, and re-check them every pass. Tested on hardware: screen off on battery for 60 s
with key wake, and a 1-minute deep sleep with key wake. This made the keep-alive pulses (which flickered the screen) and the
long settle time unnecessary.

## Useful facts that came out of it
- The screen answers only while PA4, PA11 and PC15 are high.
- Wake sources in stop mode are EXINT events on the matrix rows, the encoder pins and PA9 (USB power). The screen RX pin has
  no EXINT route, so a stray byte from the module cannot wake the MCU.
- The `PIN` reset flag alone is not proof of an external reset; the raw flag byte is logged in the reset log (`winhid.py trace`).
