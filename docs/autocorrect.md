# Auto-correct

The keyboard corrects typos itself, on every computer and over every connection. Off until you switch it on. **[built]**: compiled and tested on the PC, not yet on a keyboard.
The Hall Effect board does not have it.

## Start
1. PC app, **Keys > Auto-correct**. Choose the keyboard layout that Windows uses.
2. Add a word list, for English for example *English (US) (LibreOffice)*, and *English, the large list (codespell)* if you like. The app downloads it from its makers; none is included.
3. **Send to the keyboard** (USB cable only). The keyboard stores the words while nobody types.
4. Switch **Correct typos** on, or press Fn+A (A flashes green for on, red for off).

## What it does
- A whole word is compared when it ends: at a space or a punctuation mark, on Enter only if you switch that on. A capital at the start stays a capital; so does a word in capitals.
- **Backspace right after a correction** (within 5 seconds) brings back what you typed. Not after Enter.
- **Own words and shortcuts** win over the lists: `brb` becomes `be right back`. At most 24 keys typed and 120 written.
- **Words to leave alone** are never corrected.
- **The counter** counts corrections, never which. It is saved at most every 10 minutes, so unplugging can lose the last few.
- **It rests** in game mode, while steering is on, while SOCD cleaning is on, and while a chosen program or a password field is in front (the last two only with the Windows app running and connected).

## What it cannot do
- It sees keys, not the screen. It cannot know about a click with the mouse, text that the program changed, or another keyboard. After a shortcut, an arrow key or a pause of 3 seconds in a word it leaves that word alone, and after a shortcut or arrow also the next one until a space.
- **Password fields are best effort.** The app asks Windows a few times a second whether the field with the cursor is one. Some programs do not answer, and the first keys can be faster than the question. Switch it off with Fn+A when it matters.
- The wrong layout gives wrong letters. The layouts come from QMK's tables and were not compared with Windows. Letters that need more than one dead key, and scripts without a layout in the list, do not work.
- With Caps Lock on, words with keys outside A to Z are left alone.
- Keys pressed while a correction is typed are kept and typed after it. Over Bluetooth and 2.4 GHz a correction is typed more slowly, so that no letter is lost.

## Word lists
There is room for about 5,000 corrections (56 KB; own words have 8 KB more). When a list is larger, the app takes first the words with many known misspellings, then swapped letters and short words. **That is a guess**: nobody publishes how often a typo is made. The page says how many were taken and why others were left out: no room, more than one possible correction, not on this layout, or no typo of a single word (also: the "typo" is a real word).

| List | From | Licence |
|---|---|---|
| English (US and UK), Spanish, German, French, Italian, Portuguese (Portugal and Brazil), Dutch, Polish, Swedish, Danish, Czech, Hungarian, Turkish, Catalan, Romanian, Russian | LibreOffice, https://github.com/LibreOffice/core/tree/master/extras/source/autocorr/lang | MPL 2.0 |
| English, the large list | codespell, https://github.com/codespell-project/codespell (`codespell_lib/data/dictionary.txt`) | CC BY-SA 3.0 (made from English Wikipedia) |

They differ a lot in size: with US English the two English lists fill the room; Portuguese and Romanian give a few thousand corrections, most others 70 to 400. No list is part of this repository or of a release; if you pass one on, its licence applies.

**From a file.** *Open...* reads:
- `acor_*.dat` of LibreOffice (in its folder `share/autocorr`, one for each installed language) or the `DocumentList.xml` in it. Your own replacements are in the file of the same name in your LibreOffice profile.
- codespell text: `teh->the`. Lines with more than one correction are left out.
- plain text in UTF-8: typo, tab, correction, one pair a line.
- Hunspell `.dic`: this is a list of correct words, **not of typos**, so it corrects nothing. It only stops a typo list from "correcting" a real word, and only for the base forms in the file. Dictionaries: https://github.com/LibreOffice/dictionaries, each with its own licence.

## Privacy
- Typed text is never stored and never sent to the PC. The keyboard remembers the current word and the last correction in memory only.
- Your own words are in the keyboard's flash and in `autocorrect/words.json` next to the app's settings, as plain text. The keyboard has no command to read them back, but somebody with the keyboard in flash mode can read its whole flash. A flash backup holds them too.
- They are not in the settings backup (only the two switches are); use *Export*.
- openzoom.log has no words, typos, list file names or program names, and not whether a password field was in front.
- Words cannot be written over Bluetooth or 2.4 GHz.
- A factory reset erases your own words in the keyboard; the downloaded lists stay there. *Hold to erase the words in the keyboard* erases both. The files on the PC stay.

## For developers
- `zd_autocorrect_core.h`: the engine and the format, plain C; `zd_autocorrect.c`: flash, settings, keys. The app turns words into key strokes for the layout (`openzoom_app/autocorrect.py`), the keyboard knows no letters. `tools/make_aclayouts.py` makes the layout tables from QMK's.
- Flash: 0x08024000 to 0x08033FFF, taken from the room for code (now 144 KB, about 105 KB used).
- VIA channel 0, value 15; the commands are described in `zd_autocorrect.h`.
- Tests: `pc-app/tests/test_autocorrect.py` (compiles the C), `test_qt_autocorrect.py`.
