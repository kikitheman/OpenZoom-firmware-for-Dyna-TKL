"""Physical TKL layout: which matrix cell(s) each drawn key uses.

Matrix cells come from keyboard.json (LED rows sorted by x; see layout_data.py). Key sizes are the
standard TKL ones (our own table, not taken from any vendor artwork); the F-row uses the LED x
positions directly because this PCB compresses it. Sizes and the knob/screen placement are approximate.
"""
from collections import defaultdict
from .layout_data import LEDS, MATRIX_CELLS

U = 12.8  # LED x units per key (224 / 17.5)

# physical rows: list of (width, ncells, kind). kind "nav" = placed at NAV_X in order.
ROWS = {
    1: [(1, 1)] * 13 + [(2, 2)] + ["nav"] * 3,
    2: [(1.5, 1)] + [(1, 1)] * 12 + [(1.5, 1)] + ["nav"] * 3,
    3: [(1.75, 1)] + [(1, 1)] * 11 + [(2.25, 1)],
    4: [(2.25, 2)] + [(1, 1)] * 10 + [(2.75, 2)] + ["nav"],
    5: [(1.25, 1)] * 3 + [(6.25, 3), (1.5, 1), (1.5, 1), (2.0, 1)] + ["nav"] * 3,
}
KNOB_CELL = (5, 10)  # in the matrix but has no LED: the encoder push


class Key:
    def __init__(self, cells, x, y, w, h=1.0, kind="key"):
        self.cells, self.x, self.y, self.w, self.h, self.kind = cells, x, y, w, h, kind


OPTION_NAMES = [("split_space", "Split Space"), ("split_lshift", "Split Left Shift"), ("iso_enter", "ISO-Enter"),
                ("split_rshift", "Split right Shift"), ("split_bspace", "Split BSpace")]
SPLIT_SPACE_W = (2.03, 2.3, 1.92)  # pieces from the three switch positions' LED x (approximate)
ENC_CELLS = (("enc", 0), ("enc", 1))  # knob down (counter-clockwise), knob up (clockwise)


def _apply_options(keys, o):
    out = []
    for k in keys:
        c = k.cells
        if len(c) == 3 and o.get("split_space"):
            x = k.x
            for cell, w in zip(c, SPLIT_SPACE_W):
                out.append(Key([cell], x, k.y, w))
                x += w
        elif c == [(4, 0), (4, 1)] and o.get("split_lshift"):
            out += [Key([(4, 0)], k.x, k.y, 1.25), Key([(4, 1)], k.x + 1.25, k.y, 1.0)]
        elif c == [(4, 12), (4, 13)] and o.get("split_rshift"):
            out += [Key([(4, 12)], k.x, k.y, 1.75), Key([(4, 13)], k.x + 1.75, k.y, 1.0)]
        elif c == [(1, 13), (3, 12)] and o.get("split_bspace"):
            out += [Key([(1, 13)], k.x, k.y, 1.0), Key([(3, 12)], k.x + 1.0, k.y, 1.0)]
        elif o.get("iso_enter") and c == [(2, 13)]:  # ANSI \ becomes ISO '#', next to the tall Enter
            out.append(Key(c, 12.75, 3.5, 1.0))
        elif o.get("iso_enter") and c == [(3, 13)]:
            out.append(Key(c, 13.75, 2.5, 1.25, 2.0))
        else:
            out.append(k)
    return out


def build(leds=LEDS, matrix_cells=MATRIX_CELLS, options=None, encoders=True):
    by_y = defaultdict(list)
    for r, c, x, y in leds:
        by_y[y].append((x, (r, c)))
    ys = sorted(k for k, v in by_y.items() if len(v) > 3)
    keys = []
    # row 0: LED x positions directly
    for x, cell in sorted(by_y[ys[0]]):
        keys.append(Key([cell], x / U, 0.0, 1.0))
    ypos = {1: 1.5, 2: 2.5, 3: 3.5, 4: 4.5, 5: 5.5}
    for i, tmpl in ROWS.items():
        pairs = sorted(by_y[ys[i]])
        cells = [cell for _, cell in pairs]
        pos, nav, k = 0.0, 0, 0
        for t in tmpl:
            if t == "nav":
                keys.append(Key([cells[k]], pairs[k][0] / U, ypos[i], 1.0))
                nav += 1
                k += 1
                continue
            w, n = t
            keys.append(Key(cells[k:k + n], pos, ypos[i], w))
            pos += w
            k += n
        if k != len(cells):
            raise ValueError("layout template does not match keyboard.json row %d" % i)
    # Up arrow sits in LED row 4 but at the nav column: the template above takes it as "nav" #1
    keys = _apply_options(keys, options or {})
    if KNOB_CELL in matrix_cells:
        keys.append(Key([KNOB_CELL], 19.7, 2.7, 1.4, 1.4, "knob"))
    if encoders:
        keys.append(Key([ENC_CELLS[0]], 19.1, 4.95, 1.25, 0.9, "enc"))
        keys.append(Key([ENC_CELLS[1]], 20.55, 4.95, 1.25, 0.9, "enc"))
    return keys


def total_size():
    return 21.9, 6.5
