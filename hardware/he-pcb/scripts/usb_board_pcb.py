"""Places and wires the USB-C board from its netlist. Coordinates are the top view, in mm. All parts sit on top.
Arrangement from the owner's sketch: USB at the back edge, cells left and right with sideways plugs, cable at the front, a screw in each corner.
PLACEHOLDER: size, screw holes and how far the USB socket sticks out. Set them from docs/measuring.md (A8, C1 to C3)."""
import os
import pcbnew
import test_board_pcb as tb
from test_board_pcb import P, mm, track, zone

W, H, CORNER, HOLE = 33.0, 30.0, 1.5, 3.0  # HOLE: screw to both edges
SOCKET_OUT = 0.0  # USB socket past the board edge
X0, Y0 = 100.0, 100.0
CX, YB = X0 + W / 2, Y0 + H
F, IN2, B = pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu
JY = Y0 + 3.675 - SOCKET_OUT  # socket centre
PAD, GH = JY + 4.045, YB - 3.0 - 1.85  # rows of the USB contacts and of the cable connector
ESD = PAD + 3.5
CELL = Y0 + 13.5  # middle of the battery sockets
BX = W / 2 - 4.95 - 2.85  # battery contacts to the middle of the board
PLUS = {-1: CELL - 1, 1: CELL + 1}  # the two sockets are turned, so plus is at the back on the left and at the front on the right


def placement():
    p = {"H1": (X0 + HOLE, Y0 + HOLE, 0), "H2": (X0 + W - HOLE, Y0 + HOLE, 0), "H3": (X0 + HOLE, YB - HOLE, 0), "H4": (X0 + W - HOLE, YB - HOLE, 0),
         "J1": (CX, JY, 180), "U1": (CX, ESD, 90), "J2": (CX, YB - 3.0, 0), "J3": (X0 + 4.95, CELL, 270), "J4": (X0 + W - 4.95, CELL, 90),
         "F1": (CX - 4.9, ESD + 1.2, 270), "D1": (CX + 4.9, ESD + 1.2, 90), "R1": (CX + 3.125, ESD + 1.2, 90), "R2": (CX - 3.125, ESD + 1.2, 90),
         "C1": (CX + 4.3, ESD + 6.2, 270), "C2": (CX + 5.5, ESD + 6.2, 270)}
    return {k: (*v, False) for k, v in p.items()}


def wires():
    """(net, width, layer, points relative to the middle of the USB socket)"""
    e, g = ESD, GH
    pair = [(0.5, e + 1.6), (0.2, e + 1.9), (0.2, g - 2.1), (0.625, g - 1.65), (0.625, g)]  # 90 ohm pair, as on the test board
    out = [
        # D-: both contacts joined on top, then straight through the ESD part to the cable
        ("USB_D_N", 0.2, F, [(-0.25, PAD), (-0.25, PAD + 1.8), (0.75, PAD + 1.8)]),
        ("USB_D_N", 0.2, F, [(0.75, PAD), (0.75, PAD + 1.85), (0.5, PAD + 2.1), pair[0]]),
        ("USB_D_N", 0.25, F, pair),
        # D+: the second contact goes under D- on the bottom layer, 1 mm long
        ("USB_D_P", 0.2, F, [(-0.75, PAD), (-0.75, PAD + 1.85), (-0.5, PAD + 2.1), (-0.5, e + 1.6)]),
        ("USB_D_P", 0.25, F, [(-x, y) for x, y in pair]),
        ("USB_D_P", 0.2, F, [(0.25, PAD), (0.25, PAD + 1.2)]),
        ("USB_D_P", 0.2, B, [(-0.75, PAD + 1.2), (0.25, PAD + 1.2)]),
    ]
    for net, s, x in (("USB_CC1", 1, 1.25), ("USB_CC2", -1, -1.75)):
        out.append((net, 0.2, F, [(x, PAD), (x, PAD + 1.9), (s * 1.0, PAD + 1.9 + abs(x - s)), (s * 1.0, e + 1.0), (s * 1.71, e + 1.71), (s * 3.125, e + 1.71), (s * 3.125, g)]))
    for s in (-1, 1):
        out.append(("VBUS_IN", 0.5, F, [(s * 2.45, PAD), (s * 2.45, PAD + 2.0)]))
        out.append(("GND", 0.4, F, [(s * 3.25, PAD - 0.4), (s * 4.32, JY + 3.13)]))
        out.append(("VBUS", 0.6, F, [(s * 4.375, g), (s * 4.375, g - 4.85)]))
        out.append(("BAT_B", 0.5, F, [(s * 5.625, g), (s * 5.625, g - 1.45)]))
        out.append(("BAT_A", 0.5, F, [(s * 8.125, g), (s * 8.125, g + 1.4)]))
        out.append(("VBUS", 1.2, F, [(s * 4.9, e + 2.6), (s * 4.9, e + 4.4)]))
        out.append(("BAT_A" if s < 0 else "BAT_B", 1.0, F, [(s * BX, PLUS[s]), (s * (BX + 3.7), PLUS[s])]))
    out += [("VBUS_IN", 1.0, F, [(-2.7, PAD + 1.7), (-4.9, PAD + 3.0)]),
            ("VBUS", 0.6, F, [(4.9, e + 4.4), (4.9, e + 5.72)]), ("VBUS", 0.5, F, [(4.3, e + 5.72), (5.5, e + 5.72)])]
    return out


def vias():
    e, g = ESD, GH
    v = [("USB_D_P", 0.25, PAD + 1.2), ("USB_D_P", -0.75, PAD + 1.2)]
    for s in (-1, 1):
        v += [("VBUS_IN", s * 2.45, PAD + 1.35), ("VBUS_IN", s * 2.45, PAD + 2.0)]
        v += [("VBUS", s * 4.375 + d, g - 4.85) for d in (-0.3, 0.3)]
        v += [("BAT_B", s * 5.625 + d, g - 1.45) for d in (-0.3, 0.3)]
        v += [("BAT_A", s * 8.125 + d, g + 1.4) for d in (-0.3, 0.3)]
        v += [("GND", s * 6.875 + d, g - 1.45) for d in (-0.3, 0.3)]
        v += [("GND", s * 1.875, g - 1.3), ("GND", s * 3.125, e + 0.15)]
        v += [("VBUS", s * 4.9 + d, e + 4.4) for d in (-0.6, 0, 0.6)]
        v += [("BAT_A" if s < 0 else "BAT_B", s * (BX + d), PLUS[s]) for d in (2.5, 3.1, 3.7)]
        v += [("GND", s * (BX + d), CELL - s * 2.1) for d in (-0.6, 0, 0.6)]
        v += [("GND", s * 1.2, y) for y in (e + 4, e + 7, e + 10)]
    v += [("GND", 0, e), ("GND", 0, e + 1.1), ("GND", 4.9, e - 1.4), ("GND", 5.6, e - 1.4), ("GND", 4.3, e + 7.3), ("GND", 5.5, e + 7.3)]
    return v


def text(b, s, x, y, size=1.0, layer=pcbnew.F_SilkS):
    t = pcbnew.PCB_TEXT(b)
    t.SetText(s)
    t.SetPosition(P(x, y))
    t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(size * 0.15))
    t.SetMirrored(layer == pcbnew.B_SilkS)
    b.Add(t)


def outline(b):
    for d in [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]:
        b.Delete(d)
    r = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    r.SetStart(P(X0, Y0))
    r.SetEnd(P(X0 + W, YB))
    r.SetCornerRadius(mm(CORNER))
    r.SetLayer(pcbnew.Edge_Cuts)
    r.SetWidth(mm(0.1))
    b.Add(r)


if __name__ == "__main__":
    tb.NAME, tb.placement = "usb-board", placement
    tb.DIR = os.path.join(tb.HERE, "..", "kicad", tb.NAME)
    b, codes = tb.build()
    net = {n.split("/")[-1]: c for n, c in codes.items()}
    outline(b)
    for pad in b.FindFootprintByReference("J1").Pads():
        if pad.GetNumber() in ("A1", "A12", "B1", "B12"):
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for f in b.GetFootprints():
        if f.GetReference()[0] in "HJ":  # their names would fall off the board or on other print
            f.Reference().SetVisible(False)
        f.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        f.Reference().SetTextThickness(mm(0.12))
        at = {"U1": (2.4, -1.0), "C1": (3.9, 8.6), "C2": (6.0, 8.6), "R1": (2.2, 2.9), "R2": (-2.2, 2.9), "F1": (-4.9, 6.0), "D1": (6.0, -2.2)}.get(f.GetReference())
        if at:
            f.Reference().SetTextAngleDegrees(0)
            f.Reference().SetPosition(P(CX + at[0], ESD + at[1]))
    for name, width, layer, pts in wires():
        for a, c in zip(pts, pts[1:]):
            track(b, net[name], width, layer, (CX + a[0], a[1]), (CX + c[0], c[1]))
    for name, x, y in vias():
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(P(CX + x, y))
        v.SetWidth(mm(0.5))
        v.SetDrill(mm(0.3))
        v.SetNet(net[name])
        b.Add(v)

    def rect(x0, y0, x1, y1):
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    m, x1 = 0.4, X0 + W - 0.4
    for lay in (F, pcbnew.In1_Cu, B):
        zone(b, net["GND"], lay, rect(X0 + m, Y0 + m, x1, YB - m))
    l, r, y1, y2, y3 = X0 + m, x1, ESD + 1.65, GH - 4.1, GH + 0.8  # third layer: USB in, USB after the fuse, cell B, cell A
    c = 7.0  # the cells come down left and right of the middle
    zone(b, net["VBUS_IN"], IN2, rect(CX - c, PAD, CX + c, y1 - 0.15))
    zone(b, net["VBUS"], IN2, rect(CX - c, y1 + 0.15, CX + c, y2 - 0.15))
    zone(b, net["BAT_B"], IN2, [(CX - c, y2 + 0.15), (CX + c + 0.3, y2 + 0.15), (CX + c + 0.3, CELL - 3), (r, CELL - 3), (r, y3 - 0.15), (CX - c, y3 - 0.15)])
    zone(b, net["BAT_A"], IN2, [(l, CELL - 3), (CX - c - 0.3, CELL - 3), (CX - c - 0.3, y3 + 0.15), (r, y3 + 0.15), (r, YB - m), (l, YB - m)])
    for s, cell in ((-1, "A"), (1, "B")):
        text(b, "CELL " + cell, CX + s * 11.2, Y0 + 7.2, 1.0)
        text(b, "+", CX + s * 7.6, CELL + s * 2.5, 1.2)
        text(b, "-", CX + s * 7.6, CELL - s * 2.5, 1.2)
    text(b, "OpenZoom HE USB-C", CX, Y0 + 13, 1.4, pcbnew.B_SilkS)
    text(b, "DRAFT: size and holes not measured", CX, Y0 + 16, 1.0, pcbnew.B_SilkS)
    text(b, "Protection: Unified Daughterboard C5 (MIT)", CX, Y0 + 18.5, 0.8, pcbnew.B_SilkS)
    tb.rules()
    path = os.path.join(tb.DIR, tb.NAME + ".kicad_pcb")
    pcbnew.SaveBoard(path, b)
    b = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path, b)
    tb.rules()
