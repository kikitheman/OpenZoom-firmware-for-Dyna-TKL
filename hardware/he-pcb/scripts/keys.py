"""The 90 key positions: ISO, split space, one-piece Backspace and Right Shift. Units: 1 = 19.05 mm, key centres.

Rows, columns and the order of the keys: firmware/qmk/keyboards/meletrix/zoom_dyna/via.json (the firmware's matrix cells).
Positions: that file is a drawing for the PC app and is off in several places, so the top row, the bottom row and the right-hand block
are set here. They were read from the owner's photos of the stock PCB: 46 key holes on a 19.05 mm grid fit with 0.08 mm rms, and every
other key hole then lands within 0.3 mm of a quarter-key step. Still to be confirmed on a flat scan (docs/measuring.md A1).
"""
import json
import os

VIA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../firmware/qmk/keyboards/meletrix/zoom_dyna/via.json")
CHOICE = {"0": "0", "1": "0", "2": "1", "3": "1", "4": "1"}  # backspace, right shift, enter, left shift, space
KNOB = "5,10"
TOP = [(x, 1.0) for x in (0.5, 1.75, 2.75, 3.75, 4.75, 6.0, 7.0, 8.0, 9.0, 10.25, 11.25, 12.25, 13.25, 14.5, 15.75, 16.75, 17.75)]
BOTTOM = [(0.75, 1.5), (2.0, 1.0), (3.25, 1.5), (5.5, 3.0), (7.5, 1.0), (9.5, 3.0), (11.75, 1.5), (13.0, 1.0), (14.25, 1.5),
          (15.75, 1.0), (16.75, 1.0), (17.75, 1.0)]
# Stabiliser holes: key centre, distance of each side in mm, turn. Seen on the stock board at the same places.
STABS = [((14.0, 2.0), 11.938, 0), ((14.375, 3.5), 11.938, 90), ((13.625, 5.0), 11.938, 0), ((5.5, 6.0), 19.05, 180), ((9.5, 6.0), 19.05, 180)]


def load():
    with open(VIA, encoding="utf-8") as f:
        rows = [r for r in json.load(f)["layouts"]["keymap"] if isinstance(r, list)]
    out, y = [], 0.0
    for row in rows:
        x, w, h = 0.0, 1.0, 1.0
        for k in row:
            if isinstance(k, dict):
                x, y, w, h = x + k.get("x", 0), y + k.get("y", 0), k.get("w", w), k.get("h", h)
                continue
            name, *rest = k.split("\n")
            option = rest[2] if len(rest) > 2 else ""
            if name != KNOB and (not option or CHOICE[option.split(",")[0]] == option.split(",")[1]):
                r, c = map(int, name.split(","))
                out.append({"row": r, "col": c, "x": x + w / 2, "y": y + h / 2, "w": w, "h": h})
            x += w
            w = h = 1.0
        y += 1
    assert len(out) == 90 and len({(k["row"], k["col"]) for k in out}) == 90, len(out)
    for row, y, places in ((0, 0.75, TOP), (5, 6.0, BOTTOM)):
        line = sorted((k for k in out if k["y"] == (0.5 if row == 0 else 6.0)), key=lambda k: k["x"])
        assert len(line) == len(places)
        for k, (x, w) in zip(line, places):
            k["x"], k["y"], k["w"] = x, y, w
    for k in out:
        if k["x"] >= 16 and 1 < k["y"] < 5.5:
            k["x"] -= 0.25  # the right-hand block stands a quarter key closer
    for i, k in enumerate(out):
        k["n"] = 101 + i
    # Lights: one chain that runs left to right and back, so no data wire crosses the whole board.
    chain = sorted(out, key=lambda k: (int(k["y"]), k["x"] * (1 if int(k["y"]) in (0, 3, 5) else -1)))
    for i, k in enumerate(chain):
        k["light"] = i
    return out


def assign(keys):
    """12 multiplexers of up to 8 neighbouring keys. The address is also the power group (0 to 7)."""
    top = sorted((k for k in keys if k["y"] < 3.3), key=lambda k: (k["x"], k["y"]))
    low = sorted((k for k in keys if k["y"] >= 3.3), key=lambda k: (k["x"], k["y"]))
    mux = 0
    for part, count in ((top, 7), (low, 5)):
        for i in range(count):
            for a, k in enumerate(part[len(part) * i // count:len(part) * (i + 1) // count]):
                k["mux"], k["addr"] = mux, a
            mux += 1
    assert all(k["addr"] < 8 for k in keys) and len({(k["mux"], k["addr"]) for k in keys}) == 90
    return keys


if __name__ == "__main__":
    ks = assign(load())
    print("sensors per group:", [sum(k["addr"] == a for k in ks) for a in range(8)])
    print("sensors per mux:  ", [sum(k["mux"] == m for k in ks) for m in range(12)])
