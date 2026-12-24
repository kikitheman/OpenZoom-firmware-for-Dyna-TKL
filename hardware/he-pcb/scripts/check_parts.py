"""Every pin of every part must exist as a pad on its footprint, and every numbered pad must have a pin.
Usage: check_parts.py netlist-file (from kicad-cli sch export netlist)"""
import os
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kisch  # noqa: E402

FPS = os.environ.get("KICAD10_FOOTPRINT_DIR", "D:/KiCad/share/kicad/footprints")
k = kisch.kids
with open(sys.argv[1], encoding="utf-8") as f:
    n = kisch.parse(f.read())
pins, codes = {}, {}
for x in k(k(n, "nets")[0], "net"):
    for a in k(x, "node"):
        pins.setdefault(str(k(a, "ref")[0][1]), set()).add(str(k(a, "pin")[0][1]))
bad, pads, nocode, count = 0, {}, [], 0
for c in k(k(n, "components")[0], "comp"):
    ref, fpid = str(k(c, "ref")[0][1]), str(k(c, "footprint")[0][1]) if k(c, "footprint") else ""
    count += 1
    if fpid not in pads:
        lib, name = fpid.split(":")
        fp = pcbnew.FootprintLoad(os.path.join(HERE, "..", "kicad", "lib") + "/" + lib + ".pretty" if lib == "openzoom_he" else FPS + "/" + lib + ".pretty", name)
        pads[fpid] = {p.GetNumber() for p in fp.Pads() if p.GetNumber()} if fp else None
    if pads[fpid] is None or pads[fpid] != pins.get(ref, set()):
        bad += 1
        print(ref, fpid, "pads", sorted(pads[fpid] or []), "pins", sorted(pins.get(ref, [])))
    names = {str(k(p, "name")[0][1]) for p in k(c, "property")}
    if "LCSC" not in {str(k(x, "name")[0][1]) for y in k(c, "fields") for x in k(y, "field")} | names and "dnp" not in names:
        nocode.append(ref)
print(count, "parts,", bad, "mismatches; no JLCPCB number:", [r for r in nocode if not r.startswith(("SW1", "TP"))] )
