# One lamp: a new look for the keyboard's screen (proposal)

Status: **rejected by the owner, see [ux-screen-options.md](ux-screen-options.md). Nothing of it is in the firmware.** The pictures are mockups
([ux/screen/make_screens.py](ux/screen/make_screens.py)) with example data, drawn at the screen's 320 x 172 pixels and its 16-bit colours.
Labels: **[measured]** on the owner's keyboard, **[code]** read in our source, **[calculated]**, **[estimate]**, **[assumed]**.

| Home | Adjusting | Pages |
|---|---|---|
| ![Home](images/ux/screen-home-1x.png) | ![Brightness](images/ux/screen-adjust-1x.png) | ![Pages](images/ux/screen-menu-1x.png) |

Enlarged four times: [home](images/ux/screen-home-4x.png), [adjusting](images/ux/screen-adjust-4x.png), [pages](images/ux/screen-menu-4x.png).
All, with the longest texts, lowest and highest values and missing data: [screen-all.png](images/ux/screen-all.png).

## What was empty in the brief

| Question | Answer | How sure |
|---|---|---|
| Keyboard | Meletrix Zoom TKL Dyna, metal case, silver or gunmetal, light and dark keycaps, three diamond lamps above the arrows | known; the case colour does not matter here: the glass is black in both |
| Screen | 320 x 172 pixels, 16-bit colour, LCD with a backlight, top right, in the place of two keys, beside the knob | [code], owner's photos |
| Size | lit area 35 x 20 mm, without the black border; one pixel 0.109 mm across, 0.116 mm down (square pixels would give 35 x 18.8 mm, so about 1 mm is measuring error). The display chip (JD9853) is a strong guess | measured by the owner with a ruler |
| Corners | unknown. Panels of this size exist with round corners | everything stays 16 pixels (1.8 mm) from the edge |
| Control | no touch. Ctrl + knob, and Fn keys. The knob alone is volume | [code] |
| Most important first | time, link, battery; then Caps Lock and layer; then what the PC sends | [assumed] from today's home screen |
| Brand | the app's new design: Barlow, soft lamp green, diamonds | [ux-keyboard-first.md](ux-keyboard-first.md) |

## What is there today [code]

**No graphics library.** All drawing is our own (`firmware/screen/app/theme.h`, `screen.c`). It stays.

| Screen | Shows |
|---|---|
| Home (the "status page") | the user's theme, or a built-in one: link, battery, clock with seconds, layer, Windows / Mac, Caps |
| Picture | an uploaded picture or animation |
| The theme's own pages | up to 7 more |
| 10 built-in pages | System monitor, Weather, Notifications, Now playing, Timer, Typing pet, Audio spectrum, Calendar, Layers, Connections. The app switches them on and off |
| Reading notifications | one after another, up to 18; ends after a minute |
| Banner | over the bottom of a page: messages from the app, mute and media keys, macro, timer, low battery, layer, Bluetooth notes |
| Upload | a progress bar, for a picture or a theme |
| Off | the light fades for 0.24 s, at the start and on waking too |

There is **no menu**: Ctrl + knob goes straight from page to page, without names. There is no picture for adjusting, pairing, a lost link or an error.

**Inputs**

| Input | Does |
|---|---|
| Ctrl + knob, Fn+PgUp / PgDn | page before / after |
| Fn+Enter, Fn + knob press | read the notifications |
| Fn+Esc, Fn+Backspace | back |
| Fn+F3 / F4 | screen darker / brighter by 5 %; repeats while held |
| Fn+F5, F6, Home | stopwatch, Pomodoro, reset |
| Fn+Del | screen on / off |

**Data the screen gets**

| From | What |
|---|---|
| Keyboard, on a change (looked at 5 times a second) and every 2 s | which link is chosen, battery %, charging, layer, Num / Caps / Scroll Lock, Windows key lock, Windows / Mac, words per minute |
| Keyboard, now and then | time and date, screen brightness, key counter, stopwatch commands, page keys, screen on / off |
| PC, about once a second | temperatures, load, fans, memory, disk, network; weather; notifications; song, times, cover; sound levels 20 times a second |

**Going dark:** on battery the screen goes off after 10 minutes, on Bluetooth after 3 (the app can change it). On the cable it never does, and it never dims.

## The hardware and what movement costs

| Fact | Source |
|---|---|
| Processor up to 96 MHz. It reaches it on the owner's module; 48 MHz while storing, 16 with the screen off | [measured] |
| **No helper chip for pictures.** The maker's kit (SDK) has a copier for memory blocks and an output for another kind of display. Its graphics library (LVGL 7.11) has hooks for helper chips of other makers only. The kit is **not in this repo**; it was read from a private copy | read in the kit |
| Working memory: 56 KB, shared with Bluetooth. **244 bytes free** in the part our code uses; 8 KB more passed a memory test and are unused | [calculated] from the build of 19 December, newer code may leave less; [measured] |
| Slow extra memory: 2 MB, of which the album cover uses 24 KB | [measured] works |
| Storage: about 11 MB free for our own pictures and letters | [code] |
| The screen's "I am between two pictures" signal is wired but not used, so large movements may show a tear | [code]; tearing [assumed] |

A full screen is 320 x 172 x 2 = 110,080 bytes.

| Full screen of... | Time | Pictures a second |
|---|---|---|
| the wire alone, 24 million bytes a second | 4.6 ms | 218 [calculated], cannot be reached |
| one colour, sent by the processor | 8.5 ms | 118 [measured] |
| a stored picture | 21 ms | 48 [measured] |
| many layers mixed (theme *Cataclysm*) | 65 ms | 15 [measured] |
| a whole page (older firmware, 2026-12-15; faster now, not measured again) | 148 ms | [measured] |

**How much may change in one picture** [estimate, from the times above; half of the time stays free for typing and Bluetooth]

| | 60 a second (8 ms to draw) | 30 a second (16 ms to draw) |
|---|---|---|
| Ready-made pictures and letters | 21,000 pixels, 38 % | 42,000 pixels, 76 % |
| Several layers mixed | 6,800 pixels, 12 % | 13,500 pixels, 25 % |

So: small things move at 60, nothing larger than a quarter of the screen moves, and whole screens change at once.
Themes keep their present 20 steps a second.

## Where everything goes

| Steps | What |
|---|---|
| **Home** | the time, the link, the battery. Caps Lock or another layer stands in the link's place while it is on |
| **One** | brightness (Fn+F3 / F4). Timer (Fn+F5, F6). The page list (Ctrl + knob) |
| **Two** | any page: turn, stop. Notifications: turn, then Fn+Enter |
| **In the app only** | which pages exist, themes, colours, city, key lights, sleep times, Bluetooth hosts, updates |

**The page list** is the only menu, and it adds no function: it gives the names to what Ctrl + knob does already. Turn: the names step at once, as fast as you
turn. Stop for 0.4 s, or press Fn+Enter: the page opens. Fn+Esc: back to where you were. Only the page you want gets drawn, not each one you pass.
Clockwise goes down the list; today it goes to the page before.

**Not on home any more:** seconds and Windows / Mac. A change of Windows / Mac shows as a banner. Themes that show them keep them.

## The direction: one lamp

The keyboard's sign language is three small diamonds of light. The screen is a black window in the metal, and **the only coloured thing in it is one more of
those lamps**. Everything else is lettering, like the print on the keycaps.

**What people will remember:** the clock's colon is two lamps. The same lamp stands before the link, marks the chosen page and rides on the scale. It is always
the same size and the same green, so it seems to walk from job to job.

| Lamp | Means |
|---|---|
| full | yes, chosen |
| empty | no, not known. Without a time the colon is empty and dashes stand for the figures |
| three, filling one after another | on its way: start, pairing, upload |

- **Black, not grey.** An LCD glows a little even when black; black is the darkest it can do, and any grey would show the edge of the window sooner. In a dark
  room only a low brightness helps. To be seen on the keyboard.
- **Colours**, from the app: text #ECEEED, second text #A5ADAF, unlit #4B5254, lamp #8FCFBA, warning #FFACA4. One more: #7F878A for rows that are not chosen. No gradients, so no stripes.
- **Two sizes of one typeface**, Barlow Medium: 76 pixels (8.3 to 8.8 mm) for the one main thing, 26 pixels (2.8 to 3.0 mm) for all other text. Heights of a capital letter,
  from the owner's measurement. Nothing smaller in the new parts. Figures are equally wide, so nothing jumps.
- **Icons:** few, one family, drawn for their exact size: sun, bolt, next, previous, play, mute, lock, warning, arrow, tick. The weather icons stay.
- **Places:** 16 pixels from the edge; the main value above, one row of text below; the colon stays in the middle, so 9:05 and 13:07 do not shift.
- **The scale:** twenty engraved marks, like those round a knob. One press moves the lamp by one mark (5 %).

**Licences:** Barlow is under the SIL Open Font License: it may be built into a product that is sold, with its licence text included, not sold by itself. The icons are our own. The weather icons
(CC BY 4.0) may be used in products too, if their author is named.

### Every state

| State | What you see | Possible today |
|---|---|---|
| Start | three lamps fill, one after another; two glide to become the colon, the third goes to the link; the figures appear around them. 0.8 s, no cut. Typing is not affected: the keyboard has its own chip | yes |
| Adjusting | the value at once, back 1.2 s after the last press | screen brightness only |
| Notification, media key, timer, macro | the bottom row changes to the message, then back | yes |
| Caps, layer | in the link's place | yes |
| Battery 15 % or less | the number turns red, one banner; nothing blinks | yes |
| Charging | a bolt before the number | yes; the charging signal itself is not proven |
| Link chosen | its name with a full lamp. The lamp means *chosen*, not *connected* | yes |
| Pairing, connecting, link lost | lamps filling; empty lamp | **no**, see below |
| Upload of a theme or picture | three lamps, percent, the scale | yes |
| Screen firmware update | nothing: the screen cannot draw while it is rewritten. The app shows it | cannot change |
| Error | one sentence and what to do, for example "No picture. Send one from the app" | yes |
| Idle | nothing moves. The minute changes, that is all | yes |
| Sleep, waking | the light fades out in 0.24 s, as today; on waking the picture is ready before the light comes, and comes in 0.1 s | yes |

**Long text:** shortened with "..."; a song title may scroll once and then rests on its beginning. **Letters:** Latin with nearly all accents (Barlow has no Greek or Cyrillic). The PC drops accents and spells Cyrillic
in Latin letters today and can keep doing so; words in other scripts are left out, and if nothing is left, "Unknown title" stands there.
**Old data:** the PC's numbers already become "--" after 10 s. Weather never does; the screen should note when it came and dim it after 2 hours.

### Movement

| What | Time |
|---|---|
| Answer to a key or the knob | the first picture after it; aim under 50 ms [estimate: 15 to 40] |
| The lamp glides to its next place | 0.1 s, slows down at the end, no bounce |
| Another screen | text changes at once, the lamp glides over |
| Start | 0.8 s |

New input takes the lamp from where it is; nothing waits in a row. Movement follows the clock, not the number of pictures.

### Cost of each screen [estimate]

| Screen | Largest change in one picture | Rate | Own storage |
|---|---|---|---|
| Home | one figure, 4,600 pixels | once a minute | large figures 25 KB, text 70 to 120 KB, shared by all |
| Adjusting | two figures and the lamp, 10,000 | 60 | 1 KB |
| Page list | three names, 28,000, then the lamp, 600 | once, then 60 | names under 1 KB |
| Start | three lamps, 3,000; the figures appear in steps | 60 | 1 KB |
| Upload | figures and lamp, 10,000 | about 2 | none |

Working memory: under 200 bytes in all, set aside once. That is nearly all that is free, so the tested 8 KB should be opened first. Slow memory: none.
The firmware file grows past the size where it needs the keyboard firmware of the same generation.

### Brightness

- The steps are even in power, not to the eye: from 100 to 50 % looks small, from 10 to 5 % large. Even steps for the eye need finer control at the dark end.
  The stored number stays the same, **but 50 % will look darker than now**. To be judged on the keyboard.
- Changes glide over 0.1 s.
- One new timing, for the cable: after 10 minutes without a key the light drops to 30 % of the chosen level, because today it shines all night. The screen can notice typing from the
  words per minute and the key counter; how fast the first key brings it back must be tested. All other timings stay.
- No shifting of the picture: that protects OLED screens, this is an LCD.

## Living with your own themes

- **A theme owns its pages, completely.** Moving pictures, own figures, outlines, "Alerts", clock size, colours, 3D: nothing is touched, and the file format stays.
- **The new look replaces only what the firmware draws by itself:** the home screen when no theme is stored, the built-in pages, and the system parts: page list, adjusting, banners, upload, errors, start.
- **A stored theme stays** after the update. The present built-in look stays as the theme "Classic"; the new one is one more choice in the app.
- **System parts take the whole screen for a moment**, on black, and never mix with a theme's picture. The theme then comes back in one go, 20 to 65 ms [measured for one heavy theme].
  Banners stay a strip at the bottom; the theme above stands still meanwhile, as today.
- Pages the app designs (now playing with cover and colour sets, notifications) keep their colours and options.
- With a theme, the start shows the three lamps, then the theme fades in with the light.

## Data that is missing

| Missing | Without it |
|---|---|
| Whether the link is connected, connecting or pairing. The keyboard knows; it does not tell the screen | no honest picture for pairing or a lost link. The status message has 7 unused bits |
| Volume of the PC. The keyboard does not know it either | turning the knob shows nothing, as today |
| Brightness and effect of the key lights | no picture when Fn+Up / Down is pressed |
| Names of the paired computers | BT1, BT2, BT3 |
| Battery: full, time left, whether the last value is old | only the percent |

Nothing of this is drawn as if it were there.

## Questions

1. **How large is the lit area, and are its corners round?** *Answered: 35 x 20 mm; the corners are still unknown.*
2. **May the keyboard tell the screen whether the link is connected, connecting or pairing?** That uses two of the unused bits in a message it sends anyway; old firmware on either side is not disturbed.
   *Recommended: yes.* Without it those pictures cannot be made.
3. **May Ctrl + knob show names first and open the page when you stop?** It costs 0.4 s for a single step and saves drawing every page in between. *Recommended: yes.*

## Not known until it runs on the keyboard

Smoothness and tearing, black in a dark room, colours, viewing angle, reading from 50 to 70 cm, how the brightness steps look, the time from key to picture.

## Ideas, not part of this

Volume picture fed by the PC; key light picture; names for the Bluetooth hosts; the lamp in the theme's own colour; song titles in any script, sent as a small picture like the cover;
a night level by the clock; the three real lamps moving together with those on the screen.
