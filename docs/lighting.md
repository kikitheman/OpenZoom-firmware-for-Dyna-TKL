# Lighting effects

Status: **built, not hardware-tested** for everything on this page (the firmware compiles and the PC app tests pass; nothing has been run on the keyboard yet).

## Effects

Choose them in the PC app, Keyboard page, Lighting, Effects (the Effect list). The numbers are QMK effect ids; QMK numbers the custom effects after the built-in ones.

| Id | Effect | What it does |
|---|---|---|
| 8 | Per-key colours (`ZD_PERKEY`) | Each LED has its own colour, set from the per-key tab. Not in the Effect list. |
| 9 | Snow (`ZD_SNOW`) | Flakes start in the top row and fall down the keys, fading as they go, in the hue and saturation of the colour setting (low saturation gives white flakes). |
| 10 | Audio pulse (`ZD_AUDIO_PULSE`) | All keys light with the sound level, in your chosen colour. |
| 11 | Audio bars (`ZD_AUDIO_BARS`) | 15 columns of keys rise from the bottom with the sound level, each column in its own hue. |
| 12 | Theme picture (`ZD_THEME`) | The moving picture of the theme on the screen, every LED one pixel. |

Brightness, speed and colour work as for the other effects. Snow speed: one fall takes about 8 s at speed 0 and about 1 s at speed 255 (estimate from the code, not measured).

## Snow

Snow keeps no state between frames. Each column of keys (8 units wide) starts a flake in about 60% of its cycles. Every LED works out its own brightness from its position and the clock, so there are no per-key buffers. The cost is one small hash and one colour conversion per lit LED per frame.

## Audio effects

The keyboard does not listen to sound. The PC app measures the sound level and sends it over Raw HID report 0x2B (`firmware/.../zd_audio.h`, `docs/protocol-specs.md`):

- The level is 0 to 255 (RMS in dBFS, -50 dB = 0, 0 dB = 255), sent about 20 times a second.
- The firmware rises at once and falls a quarter of the gap per frame, so the lights do not flicker.
- If no level arrives for 1 s, the level is treated as 0 and the lights go dark. A PC that is off or asleep therefore leaves the keyboard dark, not stuck.

### Turning it on in the PC app

Lighting, Effects, below Save lighting: tick **Send system audio level**. This needs the optional package `sounddevice`:

    pip install sounddevice

Without it the checkbox is disabled and says why. The rest of the app works as before.

On Windows the app captures what the default output device plays (WASAPI loopback). On other systems it opens the default input device; on Linux this is the monitor source if you have set it up that way. Neither path has been tested on hardware.

Set the effect to Audio pulse or Audio bars. The checkbox stops itself if the keyboard disconnects or does not take levels (older firmware).

## Theme picture

When the app sends a theme to the screen, it also works out what the theme's picture looks like with every LED as one pixel, and sends that to the
keyboard (VIA custom value id 9, protocol in `zd_themelight.h`). Choose the effect once; after that it changes with every theme you send: the
keyboard gets the frames before the upload and switches when the screen has the new theme. If it missed one, the app sends it again when it connects
over the cable.

- **What is shown:** the background, moving pictures, moving dots and colour cycling of the status page, without the clock and the text. The keyboard's
  area is laid over the whole picture (18 x 6 keys on 320 x 172 pixels), so things sit where they sit on the screen. A theme that is only letters on
  black shows the whole page instead.
- **Small moving things** (snowflakes, rain, bats, birds, ships) would vanish in the average of a key, so each is drawn on the keys by itself: at least
  half a key large, bright things at full brightness, dark ones as a dark key. At most 12 falling dots, and 6 stars as a faint hint. Slow glows swing up
  to 4 times wider than on the screen, else nobody would see them on an LED.
- **Movement:** a loop of 16 s: 64 frames over the cable, 32 over Bluetooth. The keyboard fades from frame to frame. It plays at the theme's own
  speed, but is not in step with the screen.
- **Stored on the keyboard:** in 20 KB of flash of its own (sectors 104 to 113), written in small steps while nobody types. The effect needs no PC and
  also works on Bluetooth and 2.4 GHz.
- Brightness works as usual. Speed, hue and saturation are not used; before the first theme was sent the keys show your own colour.
- A theme sent with another program or an older app does not change the lights: the keyboard cannot see pictures in what passes through it.
- The effect is in the list only when the keyboard's firmware has it.

## Limits

- Nothing in this page is hardware-tested yet. Check the effects on the keyboard before relying on them.
- The effect ids come from reading the QMK source (custom effects come after the built-ins). The PC app's list is checked against the firmware source by `pc-app/tests/test_audio.py`, not against a running keyboard.
- Only one level value is sent, so the bars are not a real spectrum: every column moves with the same level, with a fixed per-column height profile and hue.
- Firmware size: 74,972 bytes with these effects, against 74,120 bytes without them (measured with `make meletrix/zoom_dyna:default`; 256 KB of flash).

## Lighting per layer
Keyboard > Lighting > Layers: layers 1 to 3 can have their own effect and colour (tick the layer, pick effect, hue, saturation, brightness, then Save). The keyboard switches to it when that layer is the highest one in use (for layer 1 that is while Fn is held) and back to your normal lighting when you leave it. The keyboard does this itself (`zd_layerlight.c`), so it also works over Bluetooth and 2.4 GHz. Nothing is written to flash when switching.
Status: **compiles; the app side is tested with a fake keyboard; not yet tried on a real keyboard.** Needs the firmware that has it.
