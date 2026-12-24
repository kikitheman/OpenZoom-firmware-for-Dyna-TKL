"""Writes docs/bom.md from the drawings and parts.csv. Usage: make_bom.py MAIN.net USB.net TEST.net RECEIVER.net (kicad-cli sch export netlist)."""
import os
import re
import sys
import kisch
from parts import LCSC

HERE = os.path.dirname(os.path.abspath(__file__))
# Open checks by part. Everything not named here is a plain resistor or capacitor.
CHECK = {
    "AT32F405RCT7-7": "Pins: SHEET, direction seen in the preview. **VERIFY stock** just before ordering: only 76 seen. The boards are useless without it",
    "TMAG5253BA2": "Pins: SHEET, direction seen. **VERIFY** with the test board: output against switch travel. BA3 (C22401868) fits the same pads. Stock 254 seen: enough for 2 boards",
    "TMUX1208PWR": "Pins: SHEET, direction seen. **VERIFY** settling time on the test board",
    "TLV75733PDBV": "Pins: SHEET, direction seen", "USBLC6-2SC6": "Pins: SHEET, direction seen",
    "74AHCT1G125": "Pins: SHEET, direction seen in the preview (Standard assembly quote)",
    "SK6812MINI-E": "Pads compared corner by corner with the maker's drawing: right. The maker numbers the pins the other way round than KiCad (1 = supply, not ground), so **VERIFY** the direction again in every preview. Needs JLCPCB's Standard assembly",
    "MX socket": "Direction seen. **VERIFY** fit with the wanted magnetic switches and with 5-pin mechanical switches on the test board",
    "LM66200DRLR": "Pins: SHEET. **VERIFY** direction in the preview",
    "TP4056": "Pins: SHEET. Only this maker: others use different resistor values. **VERIFY** direction, and the temperature of the Backspace sensor next to it while charging",
    "TPS63000DRCR": "Pins: SHEET. **VERIFY** direction, and the 0.3 mm holes in its middle pad with the factory",
    "TPS61023DRLR": "Pins: SHEET. **VERIFY** direction",
    "CH585F": "Pins and middle pad: SHEET. **VERIFY** direction, the update over the slow USB pins, and the radio test with two receivers before the main board is ordered",
    "2N7002": "**VERIFY** pins against the maker's datasheet, and direction",
    "MSK12C02": "**VERIFY** drawing against the datasheet. Its place depends on the knob opening (measuring.md D3)",
    "SM14B-GHS-TB": "**VERIFY** drawing, direction, and free height under the PCB (measuring.md D4)",
    "XY-S2B-PH-SM4-TB": "**Placeholder**: battery plug type and polarity unknown (measuring.md C)",
    "TYPE-C-31-M-12": "Pins: SHEET, direction seen", "TS-1187A": "Pins: SHEET, direction seen",
    "12MHz": "Pins: SHEET, direction seen", "32MHz": "**VERIFY** pins, direction and the 12 pF rating",
    "1uH": "**VERIFY** pad size against the datasheet", "2.2uH": "**VERIFY** pad size against the datasheet", "10uH": "**VERIFY** size and rating against the datasheet",
    "TPD4E05U06DQA": "**VERIFY** direction", "SMF6.0A": "**VERIFY** direction: the band must face VBUS",
    "2A": "Holds 2 A. **VERIFY** size against the datasheet", "500mA": "Test board only", "red LED": "Direction seen", "100pF": "**VERIFY** value, or leave off: decided with the test board",
}


def read(path):
    out = {}
    for c in kisch.kids(kisch.kids(kisch.parse(open(path, encoding="utf-8").read()), "components")[0], "comp"):
        one = lambda k: str(kisch.kids(c, k)[0][1]) if kisch.kids(c, k) else ""
        props = {str(kisch.kids(p, "name")[0][1]) for p in kisch.kids(c, "property")}
        fields = {str(kisch.kids(f, "name")[0][1]): str(f[-1]) for x in kisch.kids(c, "fields") for f in kisch.kids(x, "field")}
        out[one("ref")] = (one("value"), fields.get("LCSC", ""), "dnp" in props or "exclude_from_bom" in props)
    return out


names = {}
with open(os.path.join(HERE, "parts.csv"), encoding="utf-8") as f:
    for line in f:
        if line.strip() and not line.startswith("#"):
            v, code, name = line.strip().split(",", 2)
            names[code] = (v, name)
boards = [read(p) for p in sys.argv[1:5]]
rows, loose = {}, []
for i, parts in enumerate(boards):
    for ref, (value, code, off) in parts.items():
        if not code:
            loose.append((("main", "USB-C", "test", "receiver")[i], ref, value))
            continue
        rows.setdefault(code, [[], [], [], []])[i].append(ref + ("*" if off else ""))
assert set(rows) <= set(names), set(rows) - set(names)


def short(refs):  # C101..C190 for long runs
    refs = sorted(refs, key=lambda r: (re.match(r"[A-Z]+", r)[0], int(re.search(r"\d+", r)[0])))
    runs = []
    for r in refs:
        a, n, star = re.match(r"([A-Z]+)(\d+)(\*?)", r).groups()
        if runs and runs[-1][0] == a and runs[-1][3] == star and runs[-1][2] == int(n) - 1:
            runs[-1][2] = int(n)
        else:
            runs.append([a, int(n), int(n), star])
    return " ".join(a + str(x) + ("" if x == y else " to " + a + str(y)) + s for a, x, y, s in runs)


order = sorted(rows, key=lambda c: (names[c][0] not in CHECK, -len(rows[c][0]), names[c][0]))
with open(os.path.join(HERE, "../docs/bom.md"), "w", encoding="utf-8", newline="\n") as f:
    f.write("""# Parts list

Made by `scripts/make_bom.py` from the four drawings and `scripts/parts.csv`. Do not edit by hand. Nothing has been ordered.

- Numbers are for one board. `*` = in the drawing, not fitted.
- "SHEET": pin numbers compared with the maker's datasheet. "Direction seen": looked right in JLCPCB's placement preview of the test board.
- **VERIFY**: open check. All of them must be closed before the order that uses the part.
- Prices are left out: they change, and only the quote for the finished files counts. Stock was read on 2026-12-22 where a number is given;
  for every other part it is unknown. **VERIFY** all stock on the day of the order.

## Parts with their own checks

| Part | JLCPCB | Main | USB-C | Test | Receiver | Places on the main board | Checks |
|---|---|---|---|---|---|---|---|
""")
    n = lambda refs: str(sum(not r.endswith("*") for r in refs)) + (" (+%d*)" % sum(r.endswith("*") for r in refs) if any(r.endswith("*") for r in refs) else "")
    done = False
    for c in order:
        v, name = names[c]
        if v not in CHECK and not done:
            done = True
            f.write("\n## Resistors and capacitors\n\nThe direction does not matter. No open checks apart from stock.\n\n| Value | JLCPCB | Part | Main | USB-C | Test | Receiver | Places on the main board |\n|---|---|---|---|---|---|---|---|\n")
        m, u, t, r = rows[c]
        if v in CHECK:
            f.write("| %s | %s | %s | %s | %s | %s | %s | %s |\n" % (name, c, n(m), n(u), n(t), n(r), short(m), CHECK[v]))
        else:
            f.write("| %s | %s | %s | %s | %s | %s | %s | %s |\n" % (v, c, name, n(m), n(u), n(t), n(r), short(m)))
    f.write("\n## In the drawings without a part number (not fitted by the factory)\n\n" + "\n".join("- %s board: %s, %s" % x for x in loose) + "\n")
    f.write("""
## Not in the drawings yet

Screen socket, bottom and corner lights, 3 indicator lights, a case for the receiver, the 14-wire cable (JST GHR-14V housings with crimped wires, two of
them; **VERIFY** that a ready-made cable of the right length exists), switches, stabilisers and the knob's encoder (kept from the stock keyboard).
""")
print(len(rows), "part numbers;", [sum(not r[2] and bool(r[1]) for r in b.values()) for b in boards], "fitted parts")
