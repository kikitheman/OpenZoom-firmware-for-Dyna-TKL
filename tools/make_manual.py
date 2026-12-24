#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Builds the OpenZoom key manual (PDF) from the tables below. Source of truth for the keys: docs/keybindings.md and the keymap.
Needs reportlab:  python -m pip install reportlab     Run:  python tools/make_manual.py [output.pdf]"""
import sys

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

VERSION = "v1.0.0-rc.7"
TAN = colors.HexColor("#EBD596")
GRID = colors.black
OK = "Tested (basic use)"
NT = "Built, not yet tested"

base = ParagraphStyle("b", fontName="Helvetica", fontSize=8.2, leading=10.2)
bold = ParagraphStyle("bold", parent=base, fontName="Helvetica-Bold")
ctr = ParagraphStyle("ctr", parent=base, alignment=1)
ctrb = ParagraphStyle("ctrb", parent=bold, alignment=1)
head = ParagraphStyle("head", parent=bold, fontSize=9)
note = ParagraphStyle("note", parent=base, fontSize=7.4, leading=9)
title = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=20, leading=24, alignment=1)
sub = ParagraphStyle("s", fontName="Helvetica", fontSize=9, leading=12, alignment=1, textColor=colors.HexColor("#444444"))

W = A4[0] - 2 * 14 * mm
COLS = [W * 0.15, W * 0.19, W * 0.15, W * 0.35, W * 0.16]


def P(t, st=base):
    return Paragraph(t, st)


def section(name):
    t = Table([[P(name, head)]], colWidths=[W])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TAN), ("BOX", (0, 0), (-1, -1), 0.6, GRID),
                           ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t


def keytable(groups, header=True):
    """groups: [(function, [(keys, operation, description, status)])]; the function cell spans its rows."""
    rows, r = [], 0
    style = [("GRID", (0, 0), (-1, -1), 0.5, GRID), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if header:
        rows.append([P(x, ctr) for x in ("Function", "Key combination", "Operation", "Description", "Notes")])
        r = 1
    for fn, items in groups:
        start = r
        for i, (keys, op, desc, st) in enumerate(items):
            rows.append([P(fn, ctrb) if i == 0 else "", P(keys, ctrb), P(op, ctr), P(desc), P(st, note)])
            r += 1
        if r - 1 > start:
            style.append(("SPAN", (0, start), (0, r - 1)))
    t = Table(rows, colWidths=COLS, repeatRows=1 if header else 0)
    t.setStyle(TableStyle(style))
    return t


def two_col(rows, widths=(0.2, 0.8), head_row=None):
    data = ([[P(head_row[0], ctr), P(head_row[1], ctr)]] if head_row else []) + [[P(a, ctrb), P(b)] for a, b in rows]
    t = Table(data, colWidths=[W * widths[0], W * widths[1]])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, GRID), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def build(out):
    s = []
    s += [Paragraph("ZOOM TKL DYNA", title), Paragraph("OpenZoom firmware: key and feature reference (%s)" % VERSION, sub), Spacer(1, 4 * mm)]

    s += [section("1. About this manual"),
          two_col([
              ("1", "This manual describes the open-source <b>OpenZoom</b> firmware for the Meletrix Zoom TKL Dyna (tri-mode, RGB, LCD). "
                    "It does not apply to the original firmware. OpenZoom is unofficial and experimental; flashing can leave the keyboard "
                    "unusable until you recover it (see docs/flashing.md)."),
              ("2", "Connection modes: USB, Bluetooth, 2.4 GHz. Bluetooth names: OpenZoom TKL BT1 / BT2 / BT3. Software: the OpenZoom PC app "
                    "(Windows) and VIA-compatible tools."),
              ("3", "Up to 3 Bluetooth hosts and one 2.4 GHz receiver. Plugging in the USB cable switches to USB; unplugging goes back to the last wireless host."),
              ("4", "On battery the lights switch off after 1 minute without typing; the screen, radio and processor go into deep sleep after 10 minutes. "
                    "Fn+Caps sleeps the keyboard at once. USB power keeps the keyboard awake."),
              ("5", "<b>Fn</b> is the key left of Right Ctrl. 'Hold Fn' means hold it while pressing the second key. Key names are the labels of the base layer."),
              ("6", "The Notes column says what was checked: <b>Tested (basic use)</b> = tried on the developer's keyboard, not fully verified; "
                    "<b>Built, not yet tested</b> = in the firmware but not yet tried on a real keyboard."),
          ]), Spacer(1, 3 * mm)]

    s += [section("2. Key and lighting effect description"), keytable([
        ("Wireless operation (3 Bluetooth devices and one 2.4 GHz receiver)", [
            ("Fn+Z", "Tap", "Switch to Bluetooth host 1 and reconnect. The Z key flashes green while it connects, then goes back to normal.", OK),
            ("Fn+Z", "Hold 3 s", "Start pairing with a new device. The Z key flashes fast blue. Pairing starts when the 3 seconds are up, even if you are still holding.", OK),
            ("Fn+X", "Tap / hold 3 s", "Bluetooth host 2: tap to switch, hold to pair. Same lights as host 1 on the X key.", OK),
            ("Fn+C", "Tap / hold 3 s", "Bluetooth host 3: tap to switch, hold to pair. Same lights as host 1 on the C key.", OK),
            ("Fn+V", "Tap", "Switch to the 2.4 GHz receiver.", OK),
            ("Fn+V", "Hold 3 s", "Pair the 2.4 GHz receiver, then unplug and replug the receiver (the original firmware needs this too).", OK),
            ("Fn+Space", "Tap", "Use the USB cable only. Works even if no cable is plugged in; the last wireless host stays saved.", OK),
        ]),
        ("Sleep", [
            ("Fn+Caps", "Tap", "Sleep now (battery only). Any other key cancels it or wakes the keyboard.", "Tested before a later fix; fix not yet tested"),
        ]),
    ]), Spacer(1, 3 * mm)]

    s += [keytable([
        ("Lighting control (main lights)", [
            ("Fn+Up / Fn+Down", "Tap", "Brightness + / -", OK),
            ("Fn+Right / Fn+Left", "Tap", "Effect speed + / -", NT),
            ("Fn+\\", "Tap", "Lights on / off", NT),
            ("Fn+]", "Tap", "Next lighting effect", NT),
            ("Fn+P / Fn+;", "Tap", "Hue + / -", NT),
            ("Fn+[ / Fn+'", "Tap", "Saturation + / -", NT),
            ("Fn+Insert", "Hold", "Show the battery level on the number row while held: keys 1 to 0 = 10% to 100%. Red at 20% or less, green otherwise, blue while charging, white if the level is not known yet.", OK),
        ]),
        ("Bottom light (the 8 under-glow LEDs)", [
            ("Fn+Shift+Up / Down", "Tap", "Bottom light brightness + / -", NT),
            ("Fn+Shift+Right / Left", "Tap", "Bottom light speed + / -", NT),
            ("Fn+Shift+\\", "Tap", "Bottom light on / off", NT),
            ("Fn+Shift+]", "Tap", "Bottom light mode: follow main lights, solid, breathing, rainbow, then follow again", NT),
            ("Fn+Shift+P / ;", "Tap", "Bottom light hue + / -", NT),
            ("Fn+Shift+[ / '", "Tap", "Bottom light saturation + / -", NT),
        ]),
    ], header=False), Spacer(1, 3 * mm)]

    s += [keytable([
        ("LCD screen control", [
            ("Fn+Del", "Tap", "Screen on / off (remembered). Fn+RShift+Del does the same.", OK),
            ("Fn + knob turn", "Turn", "Screen menu up (counter-clockwise) / down (clockwise). No volume change. See section 3.", NT),
            ("Fn + knob press", "Hold", "Back; held on for more than a second: the home page.", NT),
            ("Fn+Enter", "Tap", "Select / enter the sub-page. Fn + knob press does the same. Opens the screen menu or the notification reader (section 3).", OK),
            ("Fn+PgUp / Fn+PgDn", "Tap", "Menu down / up", OK),
            ("Fn+Esc", "Tap", "Back to the previous page. Fn+Backspace does the same.", OK),
            ("Fn+RShift+Enter", "Tap", "Back", NT),
            ("Fn+F3 / Fn+F4", "Tap or hold", "Screen backlight dimmer / brighter in steps of 5% (100 down to 5); repeats while held. Only with the OpenZoom screen firmware. Not the computer's display brightness (that is Fn+F1 / F2).", "Built, not yet tested (CHANGELOG says tested)"),
            ("Fn+F5", "Tap", "Screen stopwatch: first press starts, then pause / resume. Only with the OpenZoom screen firmware.", NT),
            ("Fn+F6", "Tap", "Screen Pomodoro timer, 25 minutes focus / 5 minutes break. A banner shows when a period ends.", NT),
            ("Fn+Home", "Tap", "Reset the screen timer", NT),
        ]),
        ("Keyboard settings", [
            ("Fn+N", "Tap", "N-key rollover on / off. The N key flashes green (now on) or red (now off) for half a second. On by default.", OK),
            ("Fn+Win", "Tap", "Lock / unlock the Windows key", OK),
            ("Fn+Q", "Hold 5 s", "Windows key layout (default). Released early, a plain Q is typed.", NT),
            ("Fn+W", "Hold 5 s", "Mac key layout (Alt and GUI swapped). Released early, a plain W is typed.", NT),
            ("Fn+F1 / Fn+F2", "Tap", "Display brightness down / up (sent to the computer; what happens depends on the computer)", NT),
            ("Fn+F7 / F8 / F9", "Tap", "Previous track / play-pause / next track", NT),
            ("Fn+F10 / F11 / F12", "Tap", "Mute / volume down / volume up", NT),
        ]),
        ("Knob", [
            ("Turn", "Turn", "Volume down / up (also with Fn held)", NT),
            ("Press", "Tap", "Play / pause (with Fn held: select on the screen)", NT),
            ("Ctrl + turn", "Turn", "Screen pages and menu (section 3); the computer gets no volume change", OK),
        ]),
        ("Reset and restart", [
            ("Fn+Left Shift+R", "Hold 5 s", "Factory reset: clears every saved setting (keymap, lighting, macros, tables, weather, wireless host, and more). The R key flashes red while held; let go of Left Shift to cancel.", NT),
            ("Fn+RShift+R or Fn+RShift+Esc", "Tap", "Restart the keyboard (does not enter flash mode)", NT),
        ]),
    ], header=False)]

    s += [PageBreak(), section("3. Screen commands (OpenZoom screen firmware)"), Spacer(1, 1 * mm),
          P("Keys and knob that act on the keyboard screen. They are sent only to the OpenZoom screen firmware. The screen menu "
            "was opened on a real screen (open, move, close) but its items are not each tested yet; its settings are kept in the screen's memory only (lost at power-off)."), Spacer(1, 1.5 * mm),
          keytable([
              ("Pages", [
                  ("Fn + knob turn, Fn+PgDn / Fn+PgUp", "Turn / tap", "While no menu or notification is open: counter-clockwise or Fn+PgDn goes to the next page, clockwise or Fn+PgUp to the previous one. Order: status page, picture page, then the other pages of the look (the built-in pages that are switched on).", NT),
              ]),
              ("Screen menu", [
                  ("Fn+Enter", "Tap", "Open the menu on any page except the picture page. It closes by itself after 12 s without a key. On the notifications page it opens the menu only while no notification is stored (otherwise it starts the reader, below).", OK),
                  ("Fn + knob turn / Fn+PgUp / Fn+PgDn", "Turn / tap", "Move up (counter-clockwise or Fn+PgDn) or down (clockwise or Fn+PgUp) in the list, wrapping round.", OK),
                  ("Fn+Enter or Fn+knob press", "Tap", "Change the highlighted item (below).", OK),
                  ("Fn+Esc (or Fn+Backspace)", "Tap", "Close the menu and return to the page.", OK),
              ]),
              ("Menu items", [
                  ("Brightness", "Select", "Cycles the backlight 100%, 75%, 50%, 25%, 10%, then 100% again.", NT),
                  ("Layer banner", "Select", "Banner when the layer changes: ON / OFF.", NT),
                  ("Battery banner", "Select", "Low-battery banner: ON / OFF.", NT),
                  ("Stopwatch", "Select", "Starts the stopwatch; selecting again while it runs resets it (shows RUN / OFF).", NT),
                  ("Pet page", "Select", "Typing pet page on / off.", NT),
                  ("Close", "Select", "Closes the menu.", NT),
              ]),
              ("Reading notifications", [
                  ("Fn+Enter", "Tap", "On the notifications page: open the newest notification.", OK),
                  ("Fn + knob turn, Fn+PgUp / Fn+PgDn", "Turn / tap", "Go through them one by one: clockwise or Fn+PgUp next, counter-clockwise or Fn+PgDn previous, wrapping round. A new message does not move the one being read.", OK),
                  ("Fn+Esc or Fn+Enter", "Tap", "Back to the overview. It also goes back by itself after a minute without a key.", OK),
              ]),
          ], header=True), Spacer(1, 1.5 * mm),
          P("Notification reading needs 'App and sender' or 'App, sender and message' in the PC app (Theme tab, Notifications page). Up to 18 pages; "
            "a long message uses several. The texts go to the screen only and are not saved. In the PC app the Theme tab also sets pages on the "
            "screen, the Screen font, brightness and the Update screen firmware button (docs/screen-update.md).", note), Spacer(1, 3 * mm)]

    s += [section("4. Flash mode (updating the firmware)"), two_col([
        ("LShift + RShift + B", "Hold both Shift keys and press B: the keyboard enters flash mode (USB device 2E3C:DF11). Tested."),
        ("Esc while plugging in", "Hold Esc while plugging in the USB cable. Built, not yet tested."),
        ("DFU button", "Hold the DFU button under the PCB and plug in the cable. Built, not yet tested."),
        ("OpenZoom PC app", "Settings > Update firmware downloads the latest release and does the flashing for you. Tested."),
        ("Screen firmware", "Theme tab > Update screen firmware... updates the screen module itself (separate from the keyboard; the first time you take the top half of the keyboard off and put it back on when the app asks). Tested on hardware (one unit, Windows): download, real update, skip when identical."),
    ], widths=(0.24, 0.76)), Spacer(1, 3 * mm)]

    s += [section("5. Typing tools (set in the PC app)"), Spacer(1, 1 * mm),
          P("These work over USB, Bluetooth and 2.4 GHz. None is on a key by default: choose it in the app's Keymap list (Keyboard page) "
            "and click a key. Combos and key overrides need no key. Details are in the docs folder."), Spacer(1, 1.5 * mm),
          keytable([
              ("SOCD cleaning", [("Settings page", "Setup", "For games: opposite keys (A/D, W/S) are never sent together. Modes: last key wins, first key wins, neutral. Up to 4 pairs. Key code 'SOCD on/off' (OpenZoom) turns it on and off. Pauses while Caps Word is on.", OK)]),
              ("Caps Word", [("Key code Caps Word (Extras)", "Tap", "Capital letters until the word ends (letters, digits, _ - and Backspace keep it on; Space, Enter etc. end it; 5 s idle ends it).", OK)]),
              ("Repeat key", [("Key codes Repeat, Alt repeat (Extras)", "Tap", "Sends the last key again. Alt repeat goes the other way where that makes sense (for example Left becomes Right).", "Repeat tested; Alt repeat built, not yet tested")]),
              ("Macros", [("Key codes Macro 0 to 15 (Macros)", "Tap", "Types a saved text or key sequence (16 macros, edited on the Macros tab).", OK)]),
              ("Tap dance", [("Key codes Tap dance 0 to 7 (Extras)", "Tap, hold, double tap", "One key sends different things depending on how you press it (8 tap dances, Advanced keys tab).", OK)]),
              ("Combos", [("Advanced keys tab", "Two keys together", "Two keys pressed within 30 ms send something else (8 combos).", OK)]),
              ("Key overrides", [("Advanced keys tab", "Modifier + key", "While a modifier is held a key sends something else, for example Shift+Backspace = Delete (8 overrides).", OK)]),
          ], header=False), Spacer(1, 3 * mm)]

    s += [section("6. Indicator lights"), two_col([
        ("Caps Lock", "The Caps Lock key lights white while Caps Lock is on."),
        ("Z / X / C / V", "The key of the selected wireless host flashes green while it connects and fast blue while pairing; then it goes back to its normal colour."),
        ("Number row", "While Fn+Insert is held, keys 1 to 0 show the battery level (see section 2)."),
        ("N key", "Flashes green or red after Fn+N."),
        ("R key", "Flashes red during the 5-second factory-reset hold."),
    ], widths=(0.2, 0.8)), Spacer(1, 3 * mm)]

    s += [section("7. Differences from the original manual"), Spacer(1, 1 * mm),
          P("The original Meletrix manual describes the original firmware. These items are different or missing in OpenZoom:"), Spacer(1, 1.5 * mm),
          two_col([
              ("Pairing time", "Hold 3 seconds (original: 5 seconds)."),
              ("Fn+Backspace", "Screen 'back' (original: show battery level). The battery level is on Fn+Insert."),
              ("Sleep time Space+Z / Space+X", "Removed: deep sleep after 10 minutes is the only setting."),
              ("Space+Backspace factory reset", "Replaced by Fn+Left Shift+R held 5 seconds."),
              ("Fn+Caps", "Sleeps the keyboard now (the original toggles a deep-sleep power state)."),
              ("Fn+M, Fn+/ and Fn+RShift+H", "The charging-indicator switch, lighting test and battery light brightness keys are not in the OpenZoom key list."),
              ("Fn+RShift+Del", "The per-key screen display of the original is not implemented; this combination only toggles the screen like Fn+Del."),
          ], widths=(0.28, 0.72)), Spacer(1, 4 * mm),
          P("Rebinding: the PC app's Keyboard tab and VIA-compatible tools can rebind keys; a saved keymap replaces the default one, so this manual "
            "describes the default keymap. If this manual and the firmware disagree, the firmware is right: please open an issue at "
            "github.com/kikitheman/OpenZoom-firmware-for-Dyna-TKL.", note)]

    def footer(c, d):
        c.saveState()
        c.setFont("Helvetica", 7.5)
        c.setFillColor(colors.HexColor("#555555"))
        c.drawString(14 * mm, 8 * mm, "OpenZoom firmware %s - unofficial, open source (GPL-3.0). Not made or endorsed by Meletrix." % VERSION)
        c.drawRightString(A4[0] - 14 * mm, 8 * mm, "Page %d" % d.page)
        c.restoreState()

    SimpleDocTemplate(out, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=16 * mm,
                      title="ZOOM TKL DYNA - OpenZoom key reference", author="OpenZoom").build(s, onFirstPage=footer, onLaterPages=footer)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "OpenZoom_TKL_Dyna_Key_Manual.pdf")
