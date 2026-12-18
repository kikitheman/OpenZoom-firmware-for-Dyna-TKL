# Making complex animated themes

How themes such as *Black Hole* and *Cataclysm* are made, and how to make your own, with or without programming.

![The demo theme: a turning planet](images/demo-planet.gif)

## The idea
The screen cannot calculate 3D. Everything difficult happens **once, on your PC**, and the screen only plays it back:

| Layer, back to front | What it is | Made with |
|---|---|---|
| Background | one still picture, 320 x 172, full colour | any picture |
| Dots | twinkling stars, snow, sparks | a few numbers |
| Moving part | up to 64 finished pictures that repeat | your 3D program or a script |
| Text | clock, battery, date: live, always on top | placed by the theme |

*Black Hole* is a still star field, some twinkling dots, and 64 ray-traced pictures of the gas, played in a loop of 3.2 seconds.

## Try the demo
You need [Python](https://www.python.org/downloads/) 3.10 or newer and this repository (*Code*, *Download ZIP*). In its folder:

```powershell
python -m pip install pillow
```
```powershell
python tools/make_theme.py
```

This makes **Demo Planet** and a preview GIF in `OpenZoom themes` in your user folder. In the app open **Screen Theme**, pick
**My: Demo Planet** under **Preset**, and press **Send theme to screen**.

## Your own, from a 3D program (no programming)
Blender is free and works well; any program that writes PNG pictures will do.

1. **Model.** Make or download one. Only use and share models whose licence allows it, and credit the author.
2. **Make it loop.** The picture *after* the last one must be the first one again. For a turning object: 64 frames, rotation 0 degrees at
   frame 1 and 360 degrees at frame **65**, interpolation *Linear*. Render frames 1 to 64.
3. **Light it for a small screen.** One strong light from the side, a faint coloured one from behind, dark shadows. Fine detail disappears;
   shape and contrast stay.
4. **Make the rest see-through.** *Render Properties, Film, Transparent*. Output: PNG, **RGBA**.
5. **Render** about 4 times larger than on the screen (for 128 pixels, render 512 x 512), into an empty folder.
6. **Background.** A picture of at least 320 x 172. Keep it dark and quiet where the text goes.
7. **Build the theme:**

```powershell
python tools/make_theme.py --name "My Moon" --background sky.png --frames renders --width 128 --at 180,30
```

8. Look at the preview GIF, change the numbers, repeat. Then send it from the app as above.

| Option | Meaning |
|---|---|
| `--width` | width of the moving part on the screen, in pixels |
| `--at x,y` | its top left corner; the screen is 320 wide and 172 high |
| `--pace` | 1 = 20 pictures a second, 2 = 10, 4 = 5 |
| `--clock x,y,w,h` | where the clock goes |
| `--stars` | number of twinkling dots, 0 to 32 |

## Limits
| | |
|---|---|
| Whole theme | 2 MB (2,097,144 bytes) |
| Moving part | at most 64 pictures; the tool cuts large ones into tiles of up to 128 x 128 |
| Size | about width x height x pictures, in bytes. 128 x 128 x 64 is 1 MB; the still background is 110 KB |
| Colours | 254 for each tile. The tool cuts strips 40 pixels wide, so a wide picture gets more colours |
| Speed | 20 pictures a second at most |

**Large moving parts are slower.** How fast the screen can play depends on how many pixels move. *Cataclysm* (280 x 128 moving pixels) reaches
about 17 steps a second, measured on one keyboard; the clock always keeps the right time. If yours is slower than you like, make the moving part
smaller, or use `--pace 2`. Judge the speed on the keyboard, not in the preview.

## What makes it look good
- **Move little, and slowly.** One moving thing on a still background looks better than many, and runs faster.
- **Light tells the depth.** A bright edge, a dark side and some haze on distant things do more than detail.
- **Hide the loop.** Let things that turn end where they began. For smoke, fire or gas, blend two copies half a loop apart, so that one
  fades out while the other fades in (`gas()` in `tools/render_black_hole_disk.py` does this).
- **Keep the text readable.** No bright, moving parts behind the clock.

## Going further, with Python
`pc-app/openzoom_app/designkit.py` is the kit all designs use. In `build()` of `tools/make_theme.py` you can add:

- `k.motion("rise", "#ff7a2a", 6, 1, 9, box=(0, 76, 320, 74))`: embers; also `"fall"`, `"twinkle"`, `"drift"`, `"rain"`.
- `k.sprite([picture], {}, "patrol", 1, 3, box=...)`: a picture that sways from side to side. This is how to do several **hanging moons**:
  render the model once for each, from different sides, and make the distant ones smaller and closer to the colour of the sky. It needs far
  less room than 64 pictures, so there is space for larger objects. Other paths: `"spin"` (plays in place), `"float"`, `"bob"`, `"streak"`,
  `"infall"` (spirals into the middle), `"blink"`.
- Something standing **in front of** a moving object: cut it out of the background as a picture of its own and add it last, with
  `k.sprite([piece] * 7, {}, "blink", 1, 255, box=...)`, which stands still.
- **Glow that flows** without any extra pictures: colour cycling, see `design_3d.py` (*Event Horizon*, *Planetfall*).
- Dots must be added before pictures.

Worked examples: `tools/render_black_hole_disk.py` (ray tracing), `tools/render_cataclysm.py` (a whole scene), `tools/render_shepherd.py`, and
`design_blackhole.py`, which puts them on the screen. File format: [screen-themes.md](screen-themes.md).

## Sharing
Send the `.ozt` file. Others open **Screen Theme**, **Import a theme...**, and find it under **Preset** as "My: ...". The file holds only
pictures and numbers, never program code. Share only artwork you are allowed to share; characters and scenes from games or films usually are not.
