"""Main board layout. 90 keys with sensor, socket and light, the 12 multiplexers and stabiliser holes; chip, power and radio come from
main_board_rest.py. Not in the drawing yet: screen socket, knob contacts, bottom lights. Coordinates are the top view in mm; the top left corner of the key grid is at (20, 20). All parts sit on the underside.
Usage: main_board_pcb.py ROUTER_EXE [seconds]     (0 seconds: place only)

DRAFT: the shape (outline.py) is read from the owner's photos, about +-0.2 mm. A caliper has to confirm it, docs/measuring.md."""
import os
import sys
import pcbnew
import keys
import main_board_rest as rest
import outline
import piri
import test_board_pcb as tb
from test_board_pcb import P, mm, no_copper, zone

U, O = 19.05, 20.0
KEYS = keys.assign(keys.load())
EDGE = (O + 0.5, O + 6.2, O + 347.1, O + 122.5)  # parts, wires and copper stay in here: inside the set-back edges between the tabs
CUTOUT = tuple(O + v for v in outline.CUTOUT)
FLEX = [tuple(O + v for v in r) for r in outline.flex()]
KNOB = (17.75, 0.75)  # five gold pads around this key on the top side: no wires there
BESIDE = tb.BESIDE
REVERSED = (2, 4, 6)  # rows where the light chain runs right to left
F, IN1, IN2, B = pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu
for k in KEYS:
    k["mx"], k["my"] = O + U * k["x"], O + U * k["y"]


# The multiplexers stand in the gaps between the flex cuts: (x, key row above); each near the middle of its keys
MUX = [(40.3, 2), (97.5, 2), (145.1, 3), (173.7, 2), (221.3, 3), (249.9, 2), (349.9, 2), (73.7, 4), (130.8, 4), (197.5, 5), (235.6, 5), (312.4, 3.63)]


def slots():
    """Free places for a multiplexer: between two neighbouring keys, below the switches and beside the light."""
    out = []
    for y in (2.0, 3.0, 4.0, 5.0):
        row = sorted((k for k in KEYS if k["y"] == y), key=lambda k: k["mx"])
        out += [((a["mx"] + 10.8), a["my"] + 6.6) for a, b in zip(row, row[1:]) if abs(b["mx"] - a["mx"] - U) < 0.1]
    out.append((O + U * 15.35, O + U * 3.98))
    holes = [(O + U * kx + s, O + U * ky + (-8.255 if turn else 8.255)) for (kx, ky), side, turn in keys.STABS if turn != 90 for s in (-side, side)]
    holes += [(O + x, O + y) for x, y, _ in outline.HOLES]
    return [s for s in out if all(abs(s[0] - x) > 6.5 or abs(s[1] - y) > 6.5 for x, y in holes)]


def placement():
    p = {}
    for k in KEYS:
        x, y, n = k["mx"], k["my"], k["n"]
        p["SW%d" % n] = (x, y, 180)
        p["U%d" % n] = (x + BESIDE, y, 0)
        p["D%d" % n] = (x, y + 5.08, 180 if int(k["y"]) in REVERSED else 0)
        p["C%d" % (n + 200)] = (x + 5.0, y + 5.08, 90)
        p["C%d" % n] = (x + 2.95, y + 2.1, 0)
        p["R%d" % n] = (x + 2.95, y - 1.75, 0)
        p["C%d" % (n + 100)] = (x + 5.6, y - 1.75, 0)
    free = slots()
    assert all(any(abs(x - a) < 0.1 and abs(O + U * r + 6.6 - c) < 0.2 for a, c in free) for x, r in MUX)
    for m in range(12):
        x, y = MUX[m][0], O + U * MUX[m][1] + 6.6
        p["U%d" % (21 + m)] = (x, y, 90)
        p["C%d" % (21 + m)] = (x + 3.7, y + 1.5, 90)
        if m % 2 == 0:
            p["R%d" % (21 + m // 2)] = (x + 3.7, y - 1.5, 90)
    p.update(rest.PARTS)
    return {k: (*v, True) for k, v in p.items()}


def supply():
    """Third layer from below: 3.3 V for the sensors everywhere, and strips of light supply under the rows of lights, joined at the left
    edge. The strips keep 5 mm from the sensors, so the light current does not move their reading. Returns the strips."""
    x0, x1 = EDGE[0] + 0.4, O + 343.6
    rows = [0.75, 2.0, 3.0, 4.0, 5.0, 6.0]
    out = [(x0, O + U * 0.75 + 5, O + 7.2, O + U * 6 + 8.2)]
    for r, nxt in zip(rows, rows[1:] + [7.0]):
        a, b = O + U * r + 5, min(O + U * nxt - 7.3, EDGE[3] - 0.8)
        assert b - a > 2, (r, a, b)
        if r == 0.75:  # room for the digital 3.3 V under the chip
            out.append((x0, a, x1, 42.3))
        elif r == 6.0:  # not under the antenna: the right part gets its supply from the strip above
            out += [(x0, a, 103.0, b), (119.6, a, x1, b), (133.0, 126.0, 137.5, b)]
        elif r == 3.0:  # the Enter sensor sits in this strip: stop left of it, feed the right-hand keys from the strip above
            out += [(x0, a, O + 268, b), (O + 286.5, a, x1, b), (O + 286.5, O + U * 2 + 5, O + 289.5, b)]
        else:
            out.append((x0, a, x1, b))
    return out


def minus(area, cuts, pad):
    """Rectangles that cover 'area' without the cuts."""
    out = [area]
    for c in cuts:
        c = (c[0] - pad, c[1] - pad, c[2] + pad, c[3] + pad)
        nxt = []
        for a in out:
            if c[0] >= a[2] or c[2] <= a[0] or c[1] >= a[3] or c[3] <= a[1]:
                nxt.append(a)
                continue
            y0, y1 = max(a[1], c[1]), min(a[3], c[3])
            nxt += [r for r in ((a[0], a[1], a[2], c[1]), (a[0], c[3], a[2], a[3]), (a[0], y0, c[0], y1), (c[2], y0, a[2], y1))
                    if r[2] - r[0] > 0.05 and r[3] - r[1] > 0.05]
        out = nxt
    return out


def union(rects):
    """Outlines (lists of points) of overlapping rectangles."""
    s = pcbnew.SHAPE_POLY_SET()
    for r in rects:
        s.NewOutline()
        for x, y in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])):
            s.Append(mm(x), mm(y))
    s.Simplify()
    lines = [s.COutline(i) for i in range(s.OutlineCount())]
    return [[(pcbnew.ToMM(o.CPoint(j).x), pcbnew.ToMM(o.CPoint(j).y)) for j in range(o.PointCount())] for o in lines]


def keep_from_slots(b):
    """Copper areas end 0.3 mm from the flex cuts: the factory asks for 0.2 mm and mills to +-0.2 mm."""
    for x0, y0, x1, y1 in FLEX:
        no_copper(b, (x0 - 0.3, y0 - 0.3, x1 + 0.3, y1 + 0.3), wires=True)  # wires may pass the round ends


def add_rect(b, r, layer, radius=0.0, width=0.1):
    s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    s.SetStart(P(r[0], r[1]))
    s.SetEnd(P(r[2], r[3]))
    if radius:
        s.SetCornerRadius(mm(radius))
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    b.Add(s)


def stabilisers(b):
    """Holes for screw-in stabilisers: 3.05 mm and 4.0 mm, 6.985 and 8.255 mm from the key's middle line."""
    for (kx, ky), side, turn in keys.STABS:
        fp = pcbnew.FOOTPRINT(b)
        fp.SetReference("STAB")
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        fp.SetAttributes(pcbnew.FP_BOARD_ONLY | pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES)
        b.Add(fp)
        for s in (-side, side):
            for dy, d in ((-6.985, 3.048), (8.255, 3.988)):
                pad = pcbnew.PAD(fp)
                pad.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
                pad.SetShape(pcbnew.PAD_SHAPE_CIRCLE)
                pad.SetSize(pcbnew.VECTOR2I(mm(d), mm(d)))
                pad.SetDrillSize(pcbnew.VECTOR2I(mm(d), mm(d)))
                pad.SetLayerSet(pcbnew.PAD.UnplatedHoleMask())
                x, y = {0: (s, dy), 90: (dy, -s), 180: (-s, -dy)}[turn]
                pad.SetPosition(P(x, y))
                fp.Add(pad)
        fp.SetPosition(P(O + U * kx, O + U * ky))


def text(b, s, x, y, size, layer):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s)
    t.SetPosition(P(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(size * 0.15))
    b.Add(t)


if __name__ == "__main__":
    tb.NAME, tb.placement = "main-board", placement
    tb.DIR = os.path.join(tb.HERE, "..", "kicad", tb.NAME)
    tb.X0, tb.Y0, tb.X1, tb.Y1 = EDGE
    tb.KEYS = []
    b, codes = tb.build(partial=True)
    net = {n.split("/")[-1]: n for n in codes}
    for pad in b.FindFootprintByReference("U7").Pads():
        if pad.GetDrillSizeX():
            pad.SetDrillSize(pcbnew.VECTOR2I(mm(0.3), mm(0.3)))  # the library has 0.2 mm, which the factory may charge extra for
    stabilisers(b)
    for s in [s for s in b.GetDrawings() if s.GetLayer() == pcbnew.Edge_Cuts]:
        b.Delete(s)  # the plain rectangle of the test board
    outline.draw(b)
    kx, ky = O + U * KNOB[0], O + U * KNOB[1]
    knob = (kx - 6.2, ky - 6.0, kx + 6.2, ky + 5.4)
    strips = supply()
    whole = (EDGE[0] + 0.7, EDGE[1] + 0.7, EDGE[2] - 0.7, EDGE[3] - 0.7)
    p33 = rest.PLANE_33
    tb.VIA_AREAS = {net["GND"]: minus(whole, rest.ANTENNA, 0.3), net["+3.3V"]: [(p33[0] + .4, p33[1] + .4, p33[2] - .4, p33[3] - .4)],
                    net["+3.3VA"]: minus(whole, strips + [p33, *rest.ANTENNA], 0.65), net["VLED"]: [r for a, c, d, e in strips for r in minus((a + .3, c + .3, d - .3, e - .3), FLEX, 0.6) if r[3] - r[1] > 1.5]}
    tb.WIDE_NETS = {net[n] for n in rest.WIDE}
    tb.SKIP, tb.GROUPS = rest.SKIP, rest.GROUPS
    tb.COPPER = [(net[n], *r) for n, *r in rest.COPPER]
    tb.VIAS = [(net[n], x, y) for n, x, y in rest.VIAS]
    # the light supply must not be cut through by rows of vias: a free lane under the F row and round the antenna
    tb.NO_VIAS = [(net["VLED"], *r) for r in ((23.0, 41.4, 363.0, 41.9), (134.5, 126.5, 135.5, 141.0), (23.0, 140.9, 102.5, 141.3), (120.0, 140.9, 363.0, 141.3))]
    tb.NO_VIA = {("U%d" % k["n"], "5") for k in KEYS}
    tb.KEEP_OUT = [(3, (CUTOUT[0] + CUTOUT[2]) / 2, (CUTOUT[1] + CUTOUT[3]) / 2, (CUTOUT[2] - CUTOUT[0]) / 2, (CUTOUT[3] - CUTOUT[1]) / 2, 0.4),
                   *((3, (f[0] + f[2]) / 2, (f[1] + f[3]) / 2, (f[2] - f[0]) / 2, (f[3] - f[1]) / 2, 0.35) for f in FLEX),
                   (1, (knob[0] + knob[2]) / 2, (knob[1] + knob[3]) / 2, (knob[2] - knob[0]) / 2, (knob[3] - knob[1]) / 2, 0.1),
                   *((3, (a[0] + a[2]) / 2, (a[1] + a[3]) / 2, (a[2] - a[0]) / 2, (a[3] - a[1]) / 2, 0.0) for a in rest.ANTENNA)]
    ground = net["GND"]
    tb.locked = lambda: [(ground, 0.2, [(k["mx"] + BESIDE - 0.25, k["my"]), (k["mx"] + BESIDE - 0.25, k["my"] - 0.7)]) for k in KEYS] + [(net[n], w, p) for n, w, p in rest.DONE]
    tb.WIRES = [(net[n], w, p) for n, w, p in rest.WIRES]
    tb.SECONDS = int(sys.argv[2]) if len(sys.argv) > 2 else 60
    if tb.SECONDS:
        tb.route(b, codes, sys.argv[1])
    full = [(EDGE[0] + .4, EDGE[1] + .4), (EDGE[2] - .4, EDGE[1] + .4), (EDGE[2] - .4, EDGE[3] - .4), (EDGE[0] + .4, EDGE[3] - .4)]
    for lay in (F, IN2, B):
        zone(b, codes[net["GND"]], lay, full)
    zone(b, codes[net["+3.3VA"]], IN1, full)
    zone(b, codes[net["+3.3V"]], IN1, [(p33[0], p33[1]), (p33[2], p33[1]), (p33[2], p33[3]), (p33[0], p33[3])], 2)
    for n, lay in sorted({c[:2] for c in tb.COPPER}):
        for pts in union([c[2:] for c in tb.COPPER if c[:2] == (n, lay)]):
            z = zone(b, codes[n], lay, pts, 3)
            z.SetLocalClearance(mm(0.13))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
    for a in rest.ANTENNA:
        no_copper(b, a)
    keep_from_slots(b)
    for pts in union(strips):
        zone(b, codes[net["VLED"]], IN1, pts, 1)
    text(b, "DRAFT. Shape from photos, not measured", O + 319, O + 76.0, 1.5, pcbnew.F_SilkS)
    piri.add(b, 309.0, 115.5)
    text(b, "Piri Piri", 336.0, 103.5, 2.0, pcbnew.F_SilkS)
    for fp in b.GetFootprints():
        fp.Reference().SetVisible(False)  # 640 names on a board this full cannot be read; the assembly files carry them
    for k in KEYS:  # the sensor's middle pad has its own ground wire; a second, half-made joint to the ground area is not needed
        b.FindFootprintByReference("U%d" % k["n"]).FindPadByNumber("5").SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_NONE)
    b.FindFootprintByReference("U10").FindPadByNumber("4").SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)  # ground of the light supply: 2 A peaks
    tb.rules()
    path = os.path.join(tb.DIR, tb.NAME + ".kicad_pcb")
    pcbnew.SaveBoard(path, b)
    b = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path, b)
    tb.rules()
