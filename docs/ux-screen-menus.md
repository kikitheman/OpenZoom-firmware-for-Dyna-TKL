# The page menu on the keyboard's screen: plan, design and how it is built

Status: **part of the normal screen firmware since release 1.1** (the release is built with `MENU=1 BLE=1`). It has run on the owner's keyboard since 2026-12-24, first as a test version. Both layouts open, turn and close there. It turns at 24.5 ms a picture and the owner calls it very smooth (see 5). Firmware 1.0 has no page menu.
Labels: **[measured]** on the owner's keyboard, **[simulated]** on the PC (the behaviour is the real code's, the times are a model), **[calculated]**, **[code]** read in our source, **[assumed]**.

## In short

- **The menu is one screen that lists every page.** Choose one and it opens. No settings in it: those stay in the app and on their keys.
- **Two layouts are built, the List and the Knob.** The user picks one in the app: Screen > Pages > Look and page menu. The List is the start value.
- The look: the page itself out of focus behind it, in the theme's colours (the status page's background and its strongest colour; `mn_colours`), a glass bar or ring, thin line signs, Barlow letters, movement like a soft spring.
- The panel's "refresh done" signal (TE) is **wired and arrives: 47.0 refreshes a second** [measured on 2026-12-24; since 1.1 it is 60 on the cable]; the menu waits for it.
- **Signs:** thin lines, lines in colour, lines on glass, names only, or the first coloured tiles. The user picks in the app; lines are the start value. The owner found the tiles too much like a cartoon.

## Decided by the owner

| Question | Answer |
|---|---|
| A menu with settings? | **No.** Only a page menu |
| Changes to the firmware? | Yes, where needed |
| Straight home | **Hold Fn+Backspace** |
| Clockwise means down | **Only in the page menu.** Everywhere else as today |
| Which key goes with the knob | **Fn, for everything** (2026-12-24): turn, press = select, hold = back, hold on = home. Ctrl + knob is out |
| Which layouts | **1 List and 2 Knob**, redesigned: blurred page, glass. The coloured signs were dropped as the start value after a look at the real screen |
| How it opens | **Turning the knob with Fn opens it** and goes on choosing; no Fn+Enter first |

## 1. Today [code]

**Graphics library: none.** All drawing is our own (`firmware/screen/app/theme.h`, `screen.c`). The chip maker's kit contains LVGL 7.11; we do not use it.

| Part | Today |
|---|---|
| Pages | home (theme or built-in), picture, the theme's own pages, 10 built-in pages, upload |
| On top | banners; reading notifications (up to 18, ends after 60 s) |
| Input | command 0x39 with 1 up, 2 down, 3 select, 4 back, and new: 5 home at once. One message for each click of the knob, without its speed |
| Page change | at once, no names, no movement. Clockwise goes to the page **before** |
| Display | JD9853-type controller, four data lines. The DMA (a copier that works beside the processor) is used for one-colour areas only |
| Picture memory | none: everything is drawn straight to the display. Of the 2 MB slow memory (PSRAM) only the album cover's 24 KB are used |
| Free fast memory | 392 bytes. 8 KB more passed a memory test, but not yet together with the radio |

## 2. Speed limits

One full screen is 320 x 172 x 2 = **110,080 bytes**.

| Step | Speed | Full screen | At most | |
|---|---|---|---|---|
| Display wire | 24 MB/s | 4.6 ms | 218 /s | [calculated] |
| Flash, read | 17 MB/s | 6.5 ms | 154 /s | speed [measured] |
| PSRAM, read in blocks by the processor | 11.6 MB/s | 9.5 ms | 105 /s | [measured] at 48 MHz |
| PSRAM, read word by word | 5.9 MB/s | 18.7 ms | 54 /s | [measured] at 48 MHz |
| PSRAM straight to the display by DMA | 6.6 MB/s | 16.5 to 18 ms | 55 to 60 /s | [measured] at 48 MHz |
| the same at 96 MHz | | 14.3 ms or less | 70 /s | [measured]: the 3D demo showed 70 whole pictures a second |
| Drawing a heavy page anew (*Cataclysm*) | | 65 ms | 15 /s | [measured] |

**What follows**

- The slow memory is the limit, not the wire.
- Never draw during a movement. Draw both screens once into the PSRAM, then only copy.
- One refresh of the panel lasts about 16.7 ms [assumed: 60 a second]. Two ways fit into it: **lines** (processor copies, DMA sends) about 10 ms, and **direct** (DMA alone) about 14 ms.
  Lines leaves little processor time, direct leaves nearly all of it. If neither holds, the rate is a steady 30.
- No 2D helper chip exists. Scaling, blur and see-through layers over the full screen are out.

### Tearing

- **TE is wired** to pin PA3, and the start-up commands already switch it on. Neither our firmware nor the maker's reads it. No hardware change is expected. Its rate is unknown until measured.
- The panel stands upright inside: it refreshes along our **long** side. Pictures written row by row would tear diagonally, even with TE. [inferred from the controller's rotation setting]
- So the prototype stores pictures column by column and writes them in the panel's own order. A sideways slide is then only a different starting column.
- The panel's own scrolling would move along the long side only and is not confirmed for this controller. Not used.

## 3. The page menu

![Page menu](images/ux/screen-menus/menu-tree.png)

It lists the pages in today's order: home, picture, the theme's own pages, then the built-in pages that are switched on. That is 2 to 19 pages.

| Input | On a page | In the page menu |
|---|---|---|
| **Fn + knob** (also Fn+PgUp / PgDn: the screen cannot tell them apart) | opens the page menu; the next notch chooses already | moves the choice; **clockwise is down** |
| **Select**: Fn + knob press, Fn+Enter | opens the page menu | opens the chosen page |
| **Back**: Fn + knob held 0.3 s, Fn+Esc, Fn+Backspace | nothing, as today | returns to the page you came from |
| **Hold Fn+Backspace**, or Fn + knob for 1.2 s | home at once | home at once |
| 30 s without a key | | returns to the page you came from |

- The menu opens with the present page chosen. It stops at both ends.
- **One exception:** on the notifications page, Select reads the notifications, as today. There **Back opens the menu** (so in 1.1; not yet agreed with the owner). If there are none, Select opens it.
- A theme's pages have no names in the theme file. They are called *Theme page 2* to *8*, but the one with live PC values is *System information* (*System info* on the screen, so that the temperature fits beside it), like the screen's own page that it replaces. The app says the same.

### The first four layouts

The owner chose from these. The look of 1 and 2 was then made anew, see 5.

![Four layouts](images/ux/screen-menus/page-menu-options.png)

Large: enlarged twice. Small: every pixel once. Colours are today's; the final look comes later.

| | Good | Less good | One picture while you turn [calculated] | Slow memory |
|---|---|---|---|---|
| **1 List** | clear, shows four pages, easy to extend | the most ordinary | 27,500 pixels, 4.5 ms; 10 ms when all rows move | 220 KB |
| **2 Knob** | largest letters, moves like your hand | shows only three pages | 50,000 pixels, 9 ms | 220 KB |
| **3 Previews** | you recognise the page itself | small print is not readable; the pictures can be a little old | 48,000 pixels, 8 to 9 ms | up to 750 KB |
| **4 Grid** | shows all pages at once, lightest | you must know the icons; the knob jumps from row to row | 18,000 pixels, 3 ms | 220 KB |

All four fit 60 pictures a second. *Previews* must draw every page once in small, 20 to 150 ms each, while nothing else happens. A page not drawn yet shows its icon.
All were also tried with 19 pages and the longest names. The names are never smaller than 2 mm.

### Home at once

Command 0x39 with the new value **5**, sent by the keyboard, also understood by a screen firmware built without the menu:

- Goes to the home page from every page and out of reading notifications. At home already: nothing is redrawn. During an upload: ignored.
- **Older OpenZoom screens ignore 5** (read in every version in git): they only confirm the message. What the maker's own firmware does with it is not known.
- Select still does nothing on pages where it did nothing before. Test: `firmware/screen/app/test/test_nav.py`.

## 4. The movements


| Moment | What moves |
|---|---|
| Open | the page goes out of focus in 0.2 s; the menu comes forward from 0.09 s on, in 0.26 s |
| Turn | the pages follow the knob on a spring, there after about 0.25 s |
| End of the list | goes on with the first page (and from the first back to the last): the list rolls there on the same spring |
| Select, Back | the menu fades in 0.13 s, then the page comes into focus in 0.2 s |
| Home at once | the same way out, to the home page |

- **Position follows time**, not the number of pictures. A late picture never slows the movement down.
- **Always interruptible.** Back in the middle turns round from the present place and speed. No key waits for a movement to end.
- The spring does not swing past its end and uses whole numbers only.
- **Data that changes meanwhile** goes into the stored picture, not onto the display. After the movement nothing old is shown.
- Upload, screen off or a failed copy end the menu at once.

## 5. How it is built

![Both layouts as the firmware draws them](images/ux/screen-menus/filmstrip.png)

Drawn by the firmware's own code on the PC, over the built-in status page, with the thin line signs (`docs/ux/screen/make_menus.py film`).

**How it is drawn.** Nothing of the menu is stored as a picture. The processor makes each column of 172 pixels while the DMA sends the one before, in the panel's own order. A column is the page out of focus (a grid of 21 x 12 colours), the glass, then the letters and signs. Those are ready-made pictures in the flash (`menu_art.h`, 270 KB, made by `docs/ux/screen/make_menu_art.py`).

| | |
|---|---|
| Image | 649,676 bytes with the looks of the pages (6), padded to 0x9F000; a firmware may have 2 MB less 4 KB |
| Stack while drawing | 3.2 KB of 8 KB, plus what it calls |

| One picture, longest [measured] | Turning | Opening |
|---|---|---|
| First version: code and letters from flash | not split | 64 ms |
| Code in RAM (0x11001000) | 47 ms | 62 ms |
| Pixel loop by hand, 11 instructions instead of a shuffle through the stack | 32 ms | 48 ms |
| Half the ground while it moves, only the signs of each strip | **24.7 ms** List, 24.5 ms Knob | 36.6 ms |

The aim is under 21 ms, one picture for every refresh. A pixel of the ground takes about 30 clock cycles for 11 instructions, so the processor seemed to wait for the RAM too.
Measured (a speed test in that image, since removed): code in RAM runs at **1 clock cycle** for a simple instruction, code from the flash at 1.8 to 2.7, a load or a store takes 2. So code in RAM does not wait.

**Tested on the PC:** every key path in both layouts, thousands of random keys from four pages, also without the TE signal. It always came to rest in the right place, with exactly the picture that plain drawing gives (`test/test_menu.py`). Built without `MENU=1`, the image was byte for byte the one from before the menu.

### Which layout

The app sends the choice with the built-in pages (command 0x74, the byte after the colours: bit 3 = a layout is given, bit 4 = the knob, bits 5 to 7 = the signs). Older screens ignore the bits, older apps do not send them. It counts from the next opening.
The screen keeps it in the key store (`ble_key_store.h`, byte 8 of the boot record) and writes only when it changes. So it is there after a restart, without the PC. Power cuts at every write and erase are simulated in `test/oks_host.c`: key and boot counter are never touched.

### Testing it on the keyboard

The steps of the first test, 2026-12-24. Image then: `firmware/screen/app/screen_menu_local.bin` (local, not in git), SHA-256 begins `4b3d12589763bc7c` (takes a new firmware while it runs, the menu opens after a restart too; written to the owner's keyboard and read back on 2026-12-24, 6 of 6 restarts fine). Build it again with `MENU=1 BLE=1 sh build.sh`.

1. Close the app. Write the image: `python tools/screenwrite.py firmware/screen/app/screen_menu_local.bin`.
2. Hold **Fn** and turn the knob: the List opens. Turn on to choose, press the knob (or Fn+Enter) to open the page, hold the knob (or Fn+Esc) to go back. Choose *Knob* in the app and open it again.
3. Does it move evenly? Is there a broken line in the picture while it moves? Does the ring stand level with the real knob?
4. Press Back in the middle of a movement. Does it turn round without a jump?
5. Type fast while it moves. Is a letter missing or doubled?
6. The same with a moving theme, and with the app connected over Bluetooth.
7. Read the times, app closed: `python firmware/screen/app/test/menu_read.py`.
8. Go back to the firmware without the menu: `python tools/screenwrite.py firmware/screen/app/screen_ble.bin`.

Fn + knob and holding Fn+Backspace also need the keyboard firmware 1.1.

## 6. The looks of the pages

![Glass](images/ux/screen-looks/glass.png)

![Calm](images/ux/screen-looks/calm.png)

The owner chose both from drawings (`docs/ux/screen/make_pages.py`). In the app: Screen > Pages > Look and page menu.

| Look | |
|---|---|
| **Glass** (start value) | the status page out of focus behind clear panels, as in the page menu |
| **Calm** | near black, thin lines, one colour |
| **Classic** | the pages as they were |

- For the ten built-in pages only. The status page and a theme's own pages keep their theme.
- **Two pages that no menu lists** follow the look too: the one while a picture or theme is uploaded, and the picture page without a picture (`looks.extra`, `lk_extra`). An upload erases the theme, so the
  ground for Glass is made just before; if it is missing, the page is Calm.
- **One description, two painters:** `pc-app/openzoom_app/looks.py` says what is on each page. The app draws it with `screentheme.py`, the screen with `looks.h` from the tables made of it (`lookimg.h`, `lookfont.h`, by `gen_sysimg.py`). `pc-app/tests/test_looks.py` compares every pixel.
- **In the image format:** background kind 10 (made by the screen: the look, with the page's panels on it), widget 27 (a panel) and 28 (a ring).
- **On the cable:** command 0x74, one byte after the menu's: bit 7 = a look is given, bits 0 and 1 = 0 classic, 1 glass, 2 calm. The screen keeps it with the menu's choice.
- **Older screens** ignore that byte. They refuse a now-playing or notification page made in a look; the app then sends the classic one and tries again after two minutes.

**On the owner's keyboard since 2026-12-24.** One whole drawing of a page, in ms, first version -> now [measured]:

| | Glass | Calm | Classic |
|---|---|---|---|
| Connections, layers, calendar | 215 to 275 -> 153 to 175 | 180 to 227 -> 122 to 126 | 31 to 37 |
| Weather, notifications, now playing, timer | 194 to 218 -> 127 to 143 | 167 to 189 -> 84 to 115 | 10 to 30 |
| Typing pet, spectrum | 120 to 165 -> 74 to 114 | 114 to 159 -> 46 to 86 | 16 to 24 |

(The system page is missing: the owner's theme brings its own, 81 ms in every look.) The menu stands still for that long when a page is chosen: 175 ms at most, 255 ms before. The first Glass page after a
restart takes about 0.18 s more, once, for its ground. The gain comes from making the backdrop anew: it runs from RAM, uses whole rows, and does the middle of a panel in one go. The same pixels, checked on the PC.

## Not checked

By eye on the keyboard: the uploading page during a real upload, tearing, typing during a movement, the DMA while the radio works, and where exactly the ring meets the knob.

## Ideas, not part of this

Faster steps when the knob turns fast; page names written in the theme.
