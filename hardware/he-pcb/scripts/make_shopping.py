"""Shopping lists for soldering the test board by hand. Usage: make_shopping.py NETLIST OUT_DIR
NETLIST: kicad-cli sch export netlist kicad/test-board-hand/test-board-hand.kicad_sch
Writes shopping-tme.csv and shopping-lcsc.csv (what TME does not have), with spares and without the key lights.
Stock and prices seen on tme.eu and lcsc.com on 2026-12-23, without VAT; TME: price for a single piece, more pieces cost less."""
import csv
import os
import sys
import kisch

TME = {  # value, size: TME symbol, pieces, dollars each
    ("10uF", "0805"): ("CL21A106KAYNNNE", 8, .35), ("1uF", "0805"): ("CL21B105KBFNNNE", 6, .29), ("100nF", "0805"): ("CC0805KRX7R9BB104", 20, .128),
    ("30pF", "0805"): ("C0805C300J5GACTU", 4, .24), ("100nF", "0603"): ("CC0603KRX7R9BB104", 10, .082), ("100pF", "0603"): ("0603N101J500CT", 4, .09),
    ("220pF", "0603"): ("0603N221J500CT", 4, .15), ("100", "0805"): ("RC0805FR-07100R", 5, .056), ("3.3k", "0805"): ("RC0805FR-073K3", 5, .057),
    ("5.1k", "0805"): ("RC0805FR-075K1", 6, .059), ("10k", "0805"): ("RC0805FR-0710K", 5, .083), ("12k 1%", "0805"): ("RC0805FR-0712K", 5, .044),
    ("100k", "0805"): ("RC0805FR-07100K", 10, .072), ("3.3k", "0603"): ("RC0603FR-073K3", 10, .048), ("red", "0805"): ("LS-R976", 3, .039),
    ("500mA", "0805"): ("MF-PSMF050X-2", 2, .289), ("USBLC6-2SC6", ""): ("USBLC6-2SC6Y", 2, .527), ("12MHz", ""): ("12.00M-HC49-S", 5, .39),
    ("USB4105-GF-A", ""): ("USB4105-GF-A", 2, .70), ("RESET", ""): ("PTS645SM43SMTR92", 3, .30)}
LCSC = {"C35414983": (8, .8041), "C47090415": (2, 2.5855), "C494728": (3, .5731), "C485517": (5, .2050)}  # number: pieces, dollars each
ELSEWHERE = {"MX socket": "Kailh MX hot-swap socket, 4 pieces, from a keyboard shop. Only needed for mechanical switches: magnetic ones have no contacts"}
LIGHTS = {"D1", "D2", "D3", "D4", "U7", "C24", "C25", "C26", "C27", "C28", "R17"}  # the lights and what belongs to them
k, parts = kisch.kids, {}
for c in k(k(kisch.parse(open(sys.argv[1], encoding="utf-8").read()), "components")[0], "comp"):
    ref, value, fp = str(k(c, "ref")[0][1]), str(k(c, "value")[0][1]), str(k(c, "footprint")[0][1])
    code = next((str(f[-1]) for x in k(c, "fields") for f in k(x, "field") if str(k(f, "name")[0][1]) == "LCSC"), "")
    if ref in LIGHTS or ref[0] == "H" or ref[:2] == "TP" or ref == "J2":
        continue
    size = next((s for s in ("0603", "0805") if "_%s_" % s in fp), "")
    parts.setdefault((value.replace("BOOT", "RESET"), size, code), []).append(ref)
os.makedirs(sys.argv[2], exist_ok=True)
rows, used = {"tme": [], "lcsc": []}, set()
for (value, size, code), refs in sorted(parts.items(), key=lambda p: p[1][0]):
    if value in ELSEWHERE:
        print(" ".join(refs) + ":", ELSEWHERE[value])
        continue
    shop, key = ("lcsc", code) if code in LCSC else ("tme", (value, size))
    name, n, each = (code, *LCSC[code]) if shop == "lcsc" else TME[key]
    assert n > len(refs), "no spare: " + value
    used.add(key)
    rows[shop].append((name, n, {"RESET": "push button"}.get(value, value), size, len(refs), " ".join(refs), "%.2f" % (n * each)))
assert used == set(TME) | set(LCSC), "not needed: %s" % ((set(TME) | set(LCSC)) - used)
for shop, r in rows.items():
    with open(os.path.join(sys.argv[2], "shopping-%s.csv" % shop), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(("TME symbol" if shop == "tme" else "LCSC Part Number", "Quantity", "Value", "Size", "Needed on one board", "Places", "Dollars at most"))
        w.writerows(r)
    print("%s: %d part numbers, $%.2f at most" % (shop, len(r), sum(float(x[-1]) for x in r)))
