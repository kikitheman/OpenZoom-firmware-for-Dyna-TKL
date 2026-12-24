"""Shape of the main board: edge with the 16 notched tabs and the corner wing, loose holes, screen cut-out, flex cuts.

Read from the owner's photos of the stock board (3 of the top, 2 of the underside). Each photo was fitted to the 90 switch holes
(0.1 mm rms on the top, 0.08 mm underneath) and flattened, then every edge was measured in all of them. They agree within about +-0.2 mm, and the shape came
out symmetric about the middle of the board, so the symmetric mean is used. A caliper reading replaces a number here (docs/measuring.md A).
All values in mm in the key grid: (0, 0) is the top left corner of the first key's field; the board file adds 20 to both."""
import math
import pcbnew

O = 20.0
CX, CY = 173.8, 64.37     # middle of the board
HALF_W, HALF_H = 173.35, 59.07
PAIRS = (-120.1, -38.0, 38.0, 120.1)  # middle of each pair of tabs, from CX; the same on both long edges
TAB_IN, TAB_OUT = 7.6, 12.85  # inner and outer side of a tab, from the middle of its pair
TIP = 64.95               # tip of the tabs, from CY
RECESS = 58.18            # edge between the two tabs of a pair, from CY
NOTCH = (10.92, 1.4, 3.8)  # bottom of the notch (from the middle of the pair), its two sides (from the tip)
CORNER = 2.0
WING_X, WING_Y = 349.75, 10.8  # small wing at the top right corner
HOLES = [  # x, y, diameter
    (56.95, 26.2, 2.8), (289.4, 26.2, 2.8), (328.6, 22.55, 2.8), (302.1, 102.9, 2.8), (47.45, 104.85, 2.8),
    (347.8, 7.9, 2.5),  # in the wing
]
CUTOUT = (297.2, 22.45, 321.15, 29.1)  # room for the screen module
CUTOUT_CORNER = 0.5
# Flex cuts: slots between the key rows that make the board softer. Our own addition, the stock board has none. They lie in the middle of the
# free strip between the lights of one row and the sockets of the next. The gaps between them carry the wires and the strength, and are
# placed differently from row to row. The two on the right in rows 4 and 5 end beside the printed cat. None in the strip with the chip, coils and chargers (bending cracks large parts) and none at the
# radio. {y of the key row above, in keys: [(from x, to x)]}, x in board file coordinates (20 more than the grid).
FLEX_W, FLEX_Y = 1.5, 9.6  # width; middle of the slot below the middle of that key row
FLEX = {
    2: [(46.5, 91.0), (104.0, 166.5), (182.0, 242.5), (256.0, 270.5), (302.5, 341.0)],
    3: [(28.0, 137.0), (153.0, 214.0), (228.0, 281.0), (306.0, 354.0)],
    4: [(28.0, 66.5), (80.5, 123.5), (137.5, 187.0), (197.0, 263.5), (323.5, 354.0)],
    5: [(28.0, 64.0), (148.0, 178.0), (241.5, 264.0), (325.5, 354.0)],
}


def tab(mid, side, end):
    """Corner points (x, y, radius) of one tab from its inner to its outer side."""
    p = [(TAB_IN, RECESS, 1.0), (TAB_IN, TIP, 0.3), (TAB_OUT, TIP, 0.67), (TAB_OUT, TIP - NOTCH[1], 0.67), (NOTCH[0], TIP - NOTCH[1], 1.2),
         (NOTCH[0], TIP - NOTCH[2], 1.2), (TAB_OUT, TIP - NOTCH[2], 0.4), (TAB_OUT, HALF_H, 0.4)]
    return [(CX + mid + side * x, CY + end * y, r) for x, y, r in p]


def corners():
    """The whole edge, clockwise from the top left corner: (x, y, radius)."""
    left, right, top, low = CX - HALF_W, CX + HALF_W, CY - HALF_H, CY + HALF_H
    out = [(left, top, CORNER)]
    for m in PAIRS:
        out += tab(m, -1, -1)[::-1] + tab(m, 1, -1)
    out += [(WING_X, top, 1.5), (WING_X, WING_Y, 0.5), (right, WING_Y, 0.4), (right, low, CORNER)]
    for m in PAIRS[::-1]:
        out += tab(m, 1, 1)[::-1] + tab(m, -1, 1)
    return out + [(left, low, CORNER)]


def path(points=None):
    """Straight pieces and arcs: ("line", a, b) and ("arc", start, middle, end)."""
    pts, out, rounded = points or corners(), [], []
    for i, (x, y, r) in enumerate(pts):
        (ax, ay, _), (bx, by, _) = pts[i - 1], pts[(i + 1) % len(pts)]
        la, lb = math.hypot(ax - x, ay - y), math.hypot(bx - x, by - y)
        ua, ub = ((ax - x) / la, (ay - y) / la), ((bx - x) / lb, (by - y) / lb)
        assert abs(ua[0] * ub[0] + ua[1] * ub[1]) < 1e-9, "only right angles"
        a, b = (x + ua[0] * r, y + ua[1] * r), (x + ub[0] * r, y + ub[1] * r)
        c = (x + (ua[0] + ub[0]) * r, y + (ua[1] + ub[1]) * r)
        k = r * (1 - math.sqrt(0.5))
        rounded.append((a, (x + (ua[0] + ub[0]) * k, y + (ua[1] + ub[1]) * k), b, la, r, c))
    for i, (a, m, b, la, r, _) in enumerate(rounded):
        last = rounded[i - 1]
        assert la > last[4] + r - 1e-6, (i, la, last[4], r)
        if math.hypot(a[0] - last[2][0], a[1] - last[2][1]) > 1e-4:
            out.append(("line", last[2], a))
        out.append(("arc", a, m, b))
    return out


def cutout():
    x0, y0, x1, y1 = CUTOUT
    return path([(x, y, CUTOUT_CORNER) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])


def flex():
    """The slots as (x0, y0, x1, y1) in grid coordinates."""
    return [(a - O, 19.05 * r + FLEX_Y - FLEX_W / 2, c - O, 19.05 * r + FLEX_Y + FLEX_W / 2) for r, line in FLEX.items() for a, c in line]


def slot(r):
    x0, y0, x1, y1 = r
    return path([(x, y, FLEX_W / 2) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])


def draw(b):
    edge(b, path() + cutout() + [q for r in flex() for q in slot(r)])
    holes(b)


def edge(b, pieces):
    """Draws pieces of path() as board edge."""
    P = lambda p: pcbnew.VECTOR2I(*(pcbnew.FromMM(round(v + O, 4)) for v in p))
    for kind, *q in pieces:
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_SEGMENT if kind == "line" else pcbnew.SHAPE_T_ARC)
        if kind == "line":
            s.SetStart(P(q[0]))
            s.SetEnd(P(q[1]))
        else:
            s.SetArcGeometry(P(q[0]), P(q[1]), P(q[2]))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(pcbnew.FromMM(0.1))
        b.Add(s)


def holes(b):
    P = lambda p: pcbnew.VECTOR2I(*(pcbnew.FromMM(round(v + O, 4)) for v in p))
    for x, y, d in HOLES:
        fp = pcbnew.FOOTPRINT(b)
        fp.SetReference("HOLE")
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        fp.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        b.Add(fp)
        pad = pcbnew.PAD(fp)
        pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
        pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
        for f in (pad.SetSize, pad.SetDrillSize):
            f(pcbnew.VECTOR2I(pcbnew.FromMM(d), pcbnew.FromMM(d)))
        pad.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
        fp.Add(pad)
        fp.SetPosition(P((x, y)))
