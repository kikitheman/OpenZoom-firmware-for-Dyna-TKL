# Audio spectrum page

Status: **built and tested on the PC** (the screen firmware's drawing code runs on the PC and is compared pixel for pixel
with the app's preview; the PC module runs against fake audio and a fake keyboard). **Not tested on the keyboard, the
screen or a real audio device.** Levels as in CLAUDE.md: built = code and tests, compiled; hardware = seen working.

What it is: a built-in screen page (the seventh, bit 6 of the command `0x74` page mask, **off by default**) that shows
16 bars. The PC listens to the sound it plays (only while the page is switched on in the app), splits it into
log-spaced bands and sends the levels about 20 times a second.

## What the existing path can carry

| Item | Value | Verified or estimated |
|---|---|---|
| Host to keyboard | raw HID report of 32 bytes, 24 bytes of A5 frame each (`oza.fragments`, `zd_screen_hid.c`), one ACK report back per report | verified in code |
| Keyboard to screen | UART, 115200 baud by default; the 460800 / 921600 speeds (command `0x64`) are only used for uploads and the keyboard drops back to 115200 after 3 s without upload commands, so the spectrum runs at 115200 | verified in code (`zd_screen_clean.c`) |
| Keyboard queue | 512-byte transmit queue; a frame that does not fit is refused as a whole (the PC retries); frames that carry a screen answer are passed back to the PC | verified in code |
| What the live feed uses today | one write a second: opens the HID device, checks the screen, sends the 0x70 frame, closes (`screenfeed.usb_sender`) | verified in code |
| Throughput seen in practice | animation upload about 4 to 10 KB/s over the fast link (36 s for 147 KB; 10 KB/s for a GIF), i.e. several hundred 24-byte reports a second including ACKs | measured on the owner's keyboard (docs/investigation-screen-firmware.md, screen-features.md) |
| One 16-band frame | A5 75 00 12 00 10 + 16 bytes + checksum = **23 bytes**: one report, 2.0 ms of UART at 115200 baud, 4 % of the UART at 20 frames a second | arithmetic |
| One 24-band frame | 31 bytes: two reports (the second carries 7 bytes), 2.7 ms, 5.4 % of the UART at 20 frames a second | arithmetic |
| USB round trip per report | a write, the keyboard's ACK; raw HID endpoints poll every 1 ms, so about 2 to 5 ms | **estimated, not measured**: 20 to 30 frames a second need 20 to 30 round trips a second, far below the several hundred the uploads showed |
| The screen's work per frame | only changed bars are redrawn: a typical frame changes some 10 to 25 % of the bar heights, 4 to 10 ms of display writes; the worst case (all 16 bars flip from empty to full) is about 37,000 pixels, 25 to 50 ms | **estimated** from the SPI clock (24 MHz at best, the byte loop is software): not measured |
| The screen's receive buffer | UART FIFO 16 bytes; the draw polls the UART between bars and every 64 pixels of a fill, as the other widgets do | verified in code; behaviour under load not measured |

Conclusion (estimate): the path can carry 20 to 30 frames a second of 16 bands (one report each) with the keyboard and the
UART mostly idle; the part that can limit the rate is the screen's drawing in the worst case, not the link. The existing
1-frame-a-second live feed is separate and unchanged. The keyboard firmware needs **no change**: frames reach the screen
as they are; 0x75 gets no answer from the screen, so the keyboard has nothing to relay back.

## Protocol

Command `0x75`, payload `00 n b0 .. b(n-1)` with `n` = 1 to 24 and one byte of 0 to 255 per band (a frame with fewer than
`n` bytes, or `n` outside 1 to 24, is ignored). **No answer** (like 0x70 and 0x71). The screen keeps the levels in
`th_band[24]` (24 bytes) and what is drawn in `th_band_px[24]` (24 bytes) plus 2 bytes of time:

- a bar **rises at once** to a higher level;
- a lower level **closes a quarter of the gap per frame** (rounded up, so it always arrives): the PC can send raw levels;
- with **no frame for 200 ms** the bars sink one step (an eighth plus 1) at every redraw at least 50 ms after the last
  step, so they fall to nothing when the PC stops;
- only the bars whose pixel height changed are redrawn, and only while the spectrum page is the one shown;
- the page background and the colour zones are the widget's: `T_SPECTRUM` (type 21, version 2 widget): `dec` = bars,
  `scale` = gap in pixels, box `x y w h`, `fg` below `warn` per cent of the height, `alt` from `warn`, `alt2` from `crit`
  (0 = zone unused), `bg` behind the bars; bars are of equal width, centred in the box; level `v` is `v * h / 255` pixels
  high. Valid only with 1 to 24 bars. Any theme can use it; the built-in page (SPECTRUM, 6/28, 308 x 136, gap 2, 60 and
  85 %) is image 6 of `sysimg.h`. The PC app can replace the three colours (Theme tab, "Bar colours"; command `0x74`).

The screen firmware mirrors are `th_bands_feed` / `th_spectrum` in `firmware/screen/app/theme.h` (the handler is
`handle_spectrum` in `screen.c`, run from flash) and `screentheme._spectrum` / `screentheme.BandState` in the PC app.
`tests/test_screentheme.py` compares the C drawing with the Python one pixel for pixel, drawn fresh, drawn over another
spectrum (only the changes), and after a sequence of frames with the fall-off and the idle sink.

## Screen RAM

The screen's RAM is nearly full. Before: 9144 of 9216 bytes used (`.ram` 6548 + `.bss` 2596); after: **9204**
(`.ram` 6564 + `.bss` 2640), **12 bytes free**. The state sits last in `.bss` (`TH_BSS`, section `.bss.zz_spectrum`) because
putting it among the other variables pushed their offsets out of the short Thumb load range and grew the RAM-resident
code by 48 bytes. The code runs from flash (`TH_CODE`). Anything else that needs RAM will have to make room first. (Later, start-up code, the font and other cold code moved to flash: see [screen-themes.md](screen-themes.md#ram).)

## The PC side (`pc-app/openzoom_app/spectrum.py`)

- Setting: the **Audio spectrum** card in the Theme tab, one checkbox, **off by default**. Ticking it adds bit 6 to the
  page mask (so the page exists) and starts the capture; unticking removes both. With it off no audio device is opened and no
  thread exists. The app starts it at launch only if the saved setting is on.
- One worker thread (`openzoom-spectrum`): wait for the next 50 ms tick, read the new samples, analyse, smooth lightly
  (the screen adds its own fall-off), send. An unchanged picture is sent at most once a second (silence costs nearly nothing).
- Capture, first that works: `pyaudiowpatch` (WASAPI loopback, **no numpy needed**: `pip install pyaudiowpatch`), `soundcard`
  (needs numpy), `sounddevice` (only with a loopback-capable PortAudio or a "Stereo Mix" input). None of them is installed
  here; the code follows each library's documented API but **was never run against a real device**.
- Analysis: numpy's `rfft` over 2048 samples (43 ms at 48 kHz), 16 log-spaced bands from 40 Hz to 16 kHz, loudest bin of
  each band, +3 dB per octave above 1 kHz, -70 dBFS to -20 dBFS mapped to 0-255. Without numpy a pure Python radix-2 FFT of
  512 points at about 12 kHz (top band 5.4 kHz). Unit tested: a tone lands in the right band, silence gives zeros. The
  numpy path is tested only where numpy is installed (it is not on the development PC: skipped there).
- Sending: `UsbSender` keeps the keyboard's HID interface open between frames and takes the app's shared send lock for each
  frame; the 1-second feed still opens it per send. Reports the keyboard sent on its own are drained before each frame.

### CPU use (measured on the development PC, Python 3.15.2, pure Python path, fake audio, no keyboard)

| What | Result |
|---|---|
| analysis of one frame (512-point FFT) | 0.58 ms, about 1.2 % of one core at 20 frames a second |
| converting one capture block (50 ms of stereo float32) to mono | 0.34 ms, about 0.7 % of one core |
| whole worker thread, 10 s at 20 frames a second | 3.7 % of one core, **including** the fake source making its own test signal (the largest part), so the real figure is nearer 2 % |
| numpy path | **not measured** (numpy is not installed here); expected below the Python path |
| the capture library's own thread and the HID write | not measured |

## Not verified, needs the owner's hardware

- the screen firmware with the new page, command and widget (it was only built and run as host C code);
- real audio capture on Windows with any of the three libraries, and the numpy analysis;
- the actual USB round trip, the achievable frame rate and the screen's redraw time per frame; flicker or tearing of the bars;
- that the page mask with bit 6 reaches the screen (the app resends it every 30 s with the live feed, and when the box is ticked);
- whether `th_drawn`/page switching leaves stale bars (the code redraws everything when the page is entered).

## Found on the way

`audio.LoopbackMeter` (the RGB audio effect) asks for `sd.WasapiSettings(loopback=True)`; the `sounddevice` 0.5.6 installed
here has no `loopback` argument (stock PortAudio builds do not offer WASAPI loopback), so that call raises TypeError on
Windows unless a patched build is used. Not changed here; `pyaudiowpatch` would also be the right capture for that effect.
