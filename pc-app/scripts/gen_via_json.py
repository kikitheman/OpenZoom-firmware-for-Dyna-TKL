"""Generate firmware/.../zoom_dyna/via.json (VIA definition with layout options).

Layout options (VIA packs the LAST label at bit 0): labels index i <-> option i in key legends.
  Split BSpace=0 (bit 4), Split right Shift=1 (bit 3), ISO-Enter=2 (bit 2), Split Left Shift=3 (bit 1), Split Space=4 (bit 0).
Run from pc-app:  python scripts/gen_via_json.py
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from openzoom_app import kbd_layout as L  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "qmk", "keyboards", "meletrix", "zoom_dyna", "via.json")
LABELS = ["Split BSpace", "Split right Shift", "ISO-Enter", "Split Left Shift", "Split Space"]
OPT = {name: LABELS.index(label) for name, label in
       (("split_bspace", "Split BSpace"), ("split_rshift", "Split right Shift"), ("iso_enter", "ISO-Enter"),
        ("split_lshift", "Split Left Shift"), ("split_space", "Split Space"))}


def rep(k):
    return k.cells[1] if len(k.cells) == 3 else k.cells[0]


def main():
    # Keys that never change, plus the variants of each option (choice 0 = default shape).
    # Multi-switch keys use one matrix cell (the middle one for the 3-switch space, as the old via.json did).
    all_default = L.build(encoders=False)
    ent = []
    for name, idx in OPT.items():
        opt_keys = L.build(options={name: True}, encoders=False)
        opt_sigs = {(tuple(k.cells), round(k.x, 3), round(k.y, 3), round(k.w, 3), round(k.h, 3)) for k in opt_keys}
        def_sigs = {(tuple(k.cells), round(k.x, 3), round(k.y, 3), round(k.w, 3), round(k.h, 3)) for k in all_default}
        for k in all_default:
            s = (tuple(k.cells), round(k.x, 3), round(k.y, 3), round(k.w, 3), round(k.h, 3))
            if s not in opt_sigs:
                ent.append((k, s, idx, 0))
        for k in opt_keys:
            s = (tuple(k.cells), round(k.x, 3), round(k.y, 3), round(k.w, 3), round(k.h, 3))
            if s not in def_sigs:
                ent.append((k, s, idx, 1))
    varied = {s for _, s, _, _ in ent}
    items = []  # (x, y, w, h, row, col, opt, choice)
    for k in all_default:
        s = (tuple(k.cells), round(k.x, 3), round(k.y, 3), round(k.w, 3), round(k.h, 3))
        if s not in varied:
            items.append((k.x, k.y, k.w, k.h, rep(k), None, None))
    seen = set()
    for k, s, idx, ch in ent:
        key = (s, idx, ch)
        if key in seen:
            continue
        seen.add(key)
        # multi-switch keys: VIA wants one matrix position per key; use the first cell
        items.append((k.x, k.y, k.w, k.h, rep(k), idx, ch))
    items = [(round(x * 4) / 4, round(y * 4) / 4) + t[2:] for t in items for x, y in [(t[0], t[1])]]
    rows = {}
    for it in items:
        rows.setdefault(round(it[1], 3), []).append(it)
    keymap, cy = [], 0.0
    for y in sorted(rows):
        row, cx, first = [], 0.0, True
        for x, _, w, h, cell, idx, ch in sorted(rows[y], key=lambda t: (t[0], t[5] is not None, t[6] or 0)):
            props = {}
            if first and abs(y - cy) > 1e-6:
                props["y"] = round(y - cy, 3)
            if abs(x - cx) > 1e-6:
                props["x"] = round(x - cx, 3)
            if w != 1:
                props["w"] = w
            if h != 1:
                props["h"] = h
            if props:
                row.append(props)
            label = "%d,%d" % cell + ("\n\n\n%d,%d" % (idx, ch) if idx is not None else "")
            row.append(label)
            cx = x + w
            first = False
        keymap.append(row)
        cy = y + 1
    doc = {"name": "OpenZoom TKL Dyna", "vendorId": "0x5542", "productId": "0xC987",
           "matrix": {"rows": 6, "cols": 16},
           "layouts": {"labels": LABELS, "keymap": keymap}}
    with open(OUT, "w") as f:
        f.write("{\n")
        f.write('  "name": %s,\n  "vendorId": "0x5542",\n  "productId": "0xC987",\n' % json.dumps(doc["name"]))
        f.write('  "matrix": {"rows": 6, "cols": 16},\n  "layouts": {\n    "labels": %s,\n    "keymap": [\n' % json.dumps(LABELS))
        f.write(",\n".join("      " + json.dumps(r) for r in keymap))
        f.write("\n    ]\n  }\n}\n")
    print("wrote", OUT, len(items), "keys")


if __name__ == "__main__":
    main()
