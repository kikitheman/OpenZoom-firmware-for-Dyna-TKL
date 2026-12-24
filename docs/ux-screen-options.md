# Looks for the keyboard's screen: choose one

**The owner finds A and C ok** (24 December) and asked for more in that direction. B, D, E and F are out. The eight new ones, G to N, are [further down](#eight-more-g-to-n).

## The first six, A to F

Pictures only. **Nothing here is in the firmware.** They are drawn by [ux/screen/make_options.py](ux/screen/make_options.py) at the screen's 320 x 172 pixels and
16-bit colours, all with the same example: 10:09, USB, battery 64 %, layer 1, 4 degrees, brightness 65 %.

![Six options, three screens each](images/ux/screen-options/overview-2x.png)

Real pixels, not enlarged: [homes-1x.png](images/ux/screen-options/homes-1x.png). Other hours, rain, PC app closed, other links, low battery: [more-states-2x.png](images/ux/screen-options/more-states-2x.png).
Enlarged four times: [A](images/ux/screen-options/home-a-4x.png), [B](images/ux/screen-options/home-b-4x.png), [C](images/ux/screen-options/home-c-4x.png),
[D](images/ux/screen-options/home-d-4x.png), [E](images/ux/screen-options/home-e-4x.png), [F](images/ux/screen-options/home-f-4x.png).

| | Idea | Best at | Weak point |
|---|---|---|---|
| **A Watch face** | A brushed blue dial with real hands; battery and layer are small dials let into it. Brightness is a gauge, the pages are engraved on a wheel | Looks like part of an expensive object; calm all day | The exact minute takes a longer look than figures do |
| **B Print** | A poster: black figures hang from the top edge, one red block. The block's edge is the colon; for brightness its width is the value | Read from furthest away; the smoothest and cheapest | Loud: a bright area in a dark room, all day |
| **C Sky** | The time stands between hills. The sky follows the hour and the weather; a window is lit from dusk on. For brightness the sun rises | Never looks the same all day, and still large figures | The picture carries the look, so it must be drawn well for every hour and weather |
| **D Tiles** | Coloured tiles without gaps, and the tile itself is the gauge (battery, CPU, GPU). All pages are seen at once in the list | Most information | Smallest time of the five with figures (48 px, 5.6 mm), restless, and long song titles are cut |
| **E Split flap** | Cards in a yellow case that fall when the minute changes; brightness turns twenty discs | The most fun to watch, once a minute | The seam runs through every word, and a card moves in the corner of your eye each minute |
| **F Colour field** | The colour is the link, the height of the light is the battery, and there are no words | Largest figures; the link is seen without reading | You have to learn it, and it shows the battery only roughly (the number appears at 15 % and below) |

## When the PC app is closed

A, B, E and F use only what the keyboard sends, so nothing changes. **C** shows a clear sky for the hour and no temperature. **D** drops the weather, song, CPU and GPU tiles;
time, link, battery, layer and date grow into the space. No empty boxes, no old numbers.

## What each one costs

**Calculated, not measured on the keyboard**, from 0.38 microseconds for a stored pixel and 1.2 for a mixed one ([ux-screen-first.md](ux-screen-first.md)). To leave half of the time for typing
and Bluetooth, a picture may take 8 ms at 60 a second, 16 ms at 30, 33 ms at 15. Storage is for these three screens; about 11 MB is free.

| | Usual movement | Time per picture | Runs at | Cannot move well | Storage | Extra working memory |
|---|---|---|---|---|---|---|
| **A** | minute hand to the next mark, 5,200 px mixed | 6 ms | 60 | **the wheel of names**: 21 ms from stored steps, 66 ms if mixed. It turns at 15, or jumps | 0.6 MB; about 7 MB with every step of the wheel stored | 0.7 KB |
| **B** | the block's edge and two figures, 18,000 px | 6 ms | 60 | the list: a whole screen, 21 ms, changes in one step | 0.15 MB | none |
| **C** | the sun rises, 6,300 px mixed | 8 ms | 60 | **the whole sky**: 21 ms a step, a soft change 66 ms, under 15. Rain and clouds stand still | 1 MB for 8 skies and 6 kinds of weather; 2.2 MB more for brightness | 0.7 KB |
| **D** | one tile with a new number, 6,100 px | 2 ms | 60 | the list: 9 ms a step, no gliding needed | 0.2 MB | none |
| **E** | one card falls, 7,700 px | 3 to 9 ms | 60 or 30 | **four cards at once** (19:59 to 20:00): 12 to 37 ms, 30 to 15. The word cards in the list: 15 to 46 ms, 15 or a jump | 0.5 MB | 0.7 KB |
| **F** | the light rises, 24,000 px mixed | 29 ms | 15 | **its main movement**: 15, or a jump. A new link colour fades at less than 15 | 0.2 MB | 0.7 KB |

- Only 244 bytes of working memory were free in the build of 19 December. A, C, E and F need the 8 KB opened first that passed the memory test and are unused.
- More pictures make the screen's firmware file larger. Uploads reached 4 to 10 KB a second, so 1 MB takes about 2 to 4 minutes and 7 MB up to half an hour. I would not store every step of A's wheel.
- Nothing moves while nothing happens, in any option.

## Recommendation among the first six: A, the watch face

It fits your brief best: "closer to the display on a fine camera or watch than to a gadget's menu". It suits the metal and the knob, stays quiet all day, and its daily
movement is cheap. The wheel of names would jump from name to name instead of gliding. If you want to read the time in figures, take **C**.

Parts can be exchanged: for example D's page list, or another colour of dial for A.

## True for the first six

- The lit area is 35 x 20 mm (your measurement). Words have capitals of 24 pixels, 2.8 mm, or more. Words and main figures reach a contrast of at least 4.5 : 1 [calculated].
- Corners may be round, so no word stands in a corner. Most text keeps 16 pixels from the edge; in C and D some comes to 11 to 14, and in A's list the ends of the upper names come to about 4. B's figures touch the top edge on purpose.
- A theme you have stored keeps its pages. These looks replace only what the firmware draws by itself.
- Letters: Barlow (SIL Open Font License) and Ubuntu (Ubuntu Font Licence), both allowed in a product that is sold. The figures of B and F, the icons and all pictures are our own.
- Not known before it runs on the keyboard: real speed, tearing, colours, how dark blue and bright paper look in a dark room.

## Eight more, G to N

In the spirit of A and C: one calm picture with depth that lives with the hour. Pictures only, drawn by [ux/screen/make_options2.py](ux/screen/make_options2.py), same example data.

![The eight home screens, real pixels](images/ux/screen-options/homes-2-1x.png)

| | Idea | Weak point |
|---|---|---|
| **[G Night dial](images/ux/screen-options/option-g.png)** | A and C in one: gold hands on a night sky, tonight's moon in a window, battery and layer as beads on their paths. For brightness the moon fills | Hands: the exact minute takes a longer look |
| **[H Light dial](images/ux/screen-options/option-h.png)** | A bright dial, with day, battery and link large beside it. At night only hands and marks glow | Smallest dial, and the red hand moves every second, all day |
| **[I Cockpit](images/ux/screen-options/option-i.png)** | The time on number drums in a black panel, battery as a needle, the link lights up | The most technical one, the least picture |
| **[J Lighthouse](images/ux/screen-options/option-j.png)** | The coast at dusk. The beam lights the chosen page; a message is a boat | It is evening there at ten in the morning too, and the beam cannot turn all the time |
| **[K Paper cut](images/ux/screen-options/option-k.png)** | The time is cut out of paper; deeper sheets show through. At night a lamp shines from behind | Bright by day, and it shows little beyond the time |
| **[L Window with a cat](images/ux/screen-options/option-l.png)** | A black cat on the sill, the garden behind it follows hour and weather. It sleeps at night and turns round when a message comes | Many drawings are needed for the cat to move well |
| **[M Northern lights](images/ux/screen-options/option-m.png)** | Their strength is the battery, their colour the link | Made for the dark: in a bright office it is a dark picture |
| **[N Sunlit wall](images/ux/screen-options/option-n.png)** (own idea) | Metal figures on a plaster wall. Light, leaves and shadows move with the hour; a message is the shadow of a bird | The figures' own shadow makes them a little less sharp than the others |

### Cost

**Calculated, not measured**, with the same numbers as above (0.38 microseconds for a stored pixel, 1.2 for a mixed one). Storage is for the screens shown. All eight need about 0.7 KB more working memory, so the unused 8 KB must be opened first.

| | Usual movement | Time per picture | Runs at | Cannot move well | Storage |
|---|---|---|---|---|---|
| **G** | minute hand, 5,200 px mixed | 6 ms | 60 | nothing important; a new page list is one step of 21 ms | 1.4 MB |
| **H** | red hand once a second, 4,700 px mixed | 6 ms | 60 | the band for brightness: 7 to 21 ms, 30 at best. The drum of names: 16 ms from stored steps, 30 | 1.2 MB |
| **I** | one drum turns, 3,900 px | 2 to 5 ms | 60 | four drums at once (19:59 to 20:00): 6 to 19 ms, 30 | 0.5 MB |
| **J** | one new figure, 3,600 px mixed | 4 ms | 60 | **the beam**: 27 ms mixed, 15; 8 to 12 ms from stored steps, 30. It should sweep once after a key or a message, then stand still | 1.5 MB |
| **K** | one new figure, 3,700 px mixed | 4 ms | 60 | the rings for brightness: 9 ms from stored steps, 30 | 2 MB |
| **L** | the cat turns its head, 6,700 px stored | 3 ms | 60 | rain stands still on the glass; the light changes in steps of 21 ms | 1.6 MB |
| **M** | one new figure, 3,200 px mixed | 4 ms | 60 | **waving lights**: 31 ms, 15. They stand still | 2 to 3.5 MB |
| **N** | one new figure with its shadow, 7,100 px mixed | 9 ms | 30 | **the wandering sun**: a new picture about every half hour, 21 ms, no glide | 2.5 MB |

### My two best: G and L

- **G** joins what is ok in A and C, has the moon as a reason to look again, and everything in it moves well.
- **L** has large figures and is the only one with a life of its own: the cat says that a message has come, without a banner.

If neither: **K**, the easiest to read at real size.

### Limits and open points

- Small text has capitals of 24 pixels or more. Contrast was calculated from the pictures J to N and the small words of G to I; the hands of G and H and the time drums of I were judged by eye only.
- **N misses the limit of 4.5 : 1**: its figures have 6 to 8 : 1 against the sunny wall, but only about 2 : 1 against their own shadow, which is more than half of their outline. It would need a lighter shadow.
- Smaller misses: the night time in K (4.3 in its weakest parts), I's red 9 % at night (4.3), and L's number where it crosses the edge of the blind (about 3.6). In I the links that are not in use are dark on purpose (about 2).
- Words keep about 16 pixels from the edge, apart from long names in I's list and the lower row of K, about 9 pixels from the bottom edge, and L, 8 pixels. If the glass has very round corners, those rows must move up.
- The 4 degrees are on none of these homes. J, K and M have room for them between link and battery. Another layer than 1 shows on G and H; on the others it would stand in the link's place, not drawn yet.
- G needs the date (sent by the keyboard) to work out the moon. Rain in L and storm in J need the weather from the PC; without it the sky is clear for the hour.
- Only single pictures were judged, not movement. Not known before it runs on the keyboard: speed, tearing, colours, and how the bright ones (H, K, L by day, N) look in a dark room.
