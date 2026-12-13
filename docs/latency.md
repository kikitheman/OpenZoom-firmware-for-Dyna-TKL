# Key latency

Status 2026-12-07. Mostly code analysis; **no end-to-end latency measurement with a test rig or test page exists.** Tags:
VERIFIED (measured on the keyboard or computed from code constants), ESTIMATE (reasoned), UNKNOWN (needs a measurement).

## Cable
| Stage | Value | Tag |
|---|---|---|
| Matrix scan | About 8,000 scans/s with the fast reader (`zd_matrix.c`), about 1,700 with QMK's reader (`winhid.py trace`, `loops_per_s`) | VERIFIED (8,042 over 313 s, no resets, no dropped keys) |
| Debounce | Eager, 5 ms lock-out after a change: a press is reported at once. The old default (deferred 5 ms) added 5 ms to presses and releases. Modes none, eager and deferred are set on the Tool page | VERIFIED from code; feel reported by the owner |
| USB polling | Keyboard endpoints at 8 kHz (bInterval 1, 125 us) by default; the Tool page can set 1, 2 or 4 kHz. Needs a host and hub that support it | Set in firmware; the polling rate the host actually uses was not re-measured |
| Owner's report | Cable typing feels snappier than the original firmware | Subjective, one unit |

The fast reader keeps QMK's 30 us wait only after a column that has a pressed key and re-reads a column whose state changed.
An electrical RC-model test (`tests/scan`) shows the logic holds across recovery times; it is a model, not a measurement.
Not yet checked: double presses and ghosting with real switches, hot-plug, suspend and resume, latency with a test page.

## Faster column switching (2026-12-13, built, not hardware-tested)
Where the ~124 us pass (8,042 scans/s) went, read from the disassembly of the release build: the column scan was about
8,500 instructions of it. Most of that was ChibiOS' generic pin-mode function (`_pal_lld_setgroupmode`), called twice per
column (select, unselect): it walks the pin mask bit by bit and rewrites six registers, about 125 instructions per call.
- `ZD_FAST_PINS` (default 1, `zd_matrix.c`): select and unselect write only the two fields that differ between the two column
  modes (PULL, then CFGR, in the driver's order); the other fields are 0 in both modes (compile-time check). Register end
  state is the same as before: `tests/pins` runs the real driver function against the new code on random register
  contents (640,000 checks, 0 differences). 0 = QMK's gpio calls.
- The three 6-row loops per column (previous state, row reads, result) are unrolled (`#pragma GCC unroll`); same reads, same order.
- Per idle column about 530 instructions before, 215 after (count from the disassembly); about 5,000 fewer per scan.
  ESTIMATE: 20 to 30 us less per pass, about 10,000 scans/s instead of 8,000 (check with `winhid.py trace`, `loops_per_s`).
  Gain for a key press: on average half the saved pass time, so about 10 to 15 us. Small, but free.
- The 0.25 us select delay, the 30 us waits after a pressed column and the confirm read are unchanged. The column now goes
  low a few tens of ns closer to the row reads (fewer instructions in between); the select delay still comes first.
- Release build 73,352 -> 73,512 bytes.

## Wireless (2.4 GHz, Bluetooth)
Path of one press: scan (0 to 0.6 ms with the old reader), debounce (0 with eager), report queue (a few us), radio task (same
main-loop pass), frame gap, UART transfer at 230400 baud, then module, air interface and host (UNKNOWN, probably the bulk).

| Stage | Value | Tag |
|---|---|---|
| Frame gap | 2 ms (2.4 GHz) or 5 ms (Bluetooth) between frames; a first isolated tap pays none, a roll of n keys about gap x (n-1) | VERIFIED constants (design values, not module limits) |
| UART transfer | 2.4 GHz keyboard frame 15 bytes = 0.65 ms; NKRO 22 bytes = 0.96 ms; Bluetooth 18 bytes = 0.78 ms, NKRO 25 bytes = 1.08 ms | VERIFIED arithmetic |
| Commands | Rare spikes: battery query every 60 s, lock-LED query after a lock key or link up, reconnect commands. A frame waits for a running command | VERIFIED logic, reply time UNKNOWN |
| Idle yield | After 10 s idle on battery the first key waits up to one sleep step: 250 us on 2.4 GHz, 1 ms on other modes (3 ms after 30 s on Bluetooth) | VERIFIED code, ESTIMATE value |
| Module, air, host | Includes the Bluetooth connection interval (7.5 ms and up, set by host and module) | UNKNOWN |

Firmware-controlled wireless-only cost for an isolated press is about 1 to 1.5 ms. The owner reports 2.4 GHz latency about the
same as the original firmware and slightly above cable (not measured with a tool).

## How to measure
- MCU side: logic analyser on a row or column pin and USART2 TX (PA2): press to first UART byte (expect debounce plus under 1 ms).
- End to end: a host key-test page logging `event.timeStamp` with a repeatable actuator, same actuator on cable, 2.4 GHz and
  Bluetooth; compare medians and the 99th percentile, with the keyboard idle for over 10 s before each press.

## Ideas not done
- Skip the idle yield on 2.4 GHz (cost: battery).
- Send the module `AT` wake before the first frame if the module-idle event ever fires (needs a wire capture first).
- Lower the 2.4 GHz frame gap from 2 ms to 1 ms (risk: dropped frames; test a fast roll).
- Defer the battery and lock-LED queries while keys are held.
- Held keys cost 30 us per pass each (the wait after a column with a key down): 4 held keys in different columns add
  about 120 us, more than the rest of the pass. A shorter wait or actively driving the rows high to recharge them needs a
  scope or a test on the keyboard first (tests/scan is only a model).
- `timer_read32()` (QMK core) does a 64-bit division on every call, about a dozen calls per pass (a few us). Fixing it
  means changing the QMK tree, not this keyboard folder.
