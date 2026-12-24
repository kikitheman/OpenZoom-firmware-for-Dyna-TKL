"""Places and wires the receiver from its netlist. Coordinates are the top view, in mm. All parts sit on the underside, as on the main board.
Radio, crystal and antenna keep exactly the main board's arrangement, taken from main_board_rest.py.
Usage: receiver_pcb.py ROUTER SECONDS"""
import os
import sys
import pcbnew
import main_board_rest as rest
import piri
import test_board_pcb as tb
from main_board_pcb import no_copper
from test_board_pcb import P, mm, zone
from usb_board_pcb import text

F, IN1, IN2, B = pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu
W, CORNER = 18.0, 1.0
X0, Y0 = 100.0, 100.0
FEED = (133.6, Y0 + 4.9)  # antenna feed
X1, Y1 = FEED[0] + 6.6, Y0 + W
YM = (Y0 + Y1) / 2
SOCKET = X0 + 3.675  # middle of the USB socket; its front is level with the board edge, as on the USB-C board
PAD = SOCKET + 4.045  # row of its contacts
SAME = {"U1": "U11", "Y1": "Y2", "L1": "L3", "C1": "C59", "C2": "C60", "C3": "C61", "C4": "C62", "C5": "C63", "R1": "R80", "C8": "C80", "C9": "C81", "AE1": "AE1"}
DX, DY = FEED[0] - rest.FEED[0], FEED[1] - rest.FEED[1]
ANTENNA = (FEED[0] + 0.25, Y0, X1, Y1)
TP = "GND +3.3V RX TX RESET DEBUG_1 DEBUG_2".split()
TPX = [111.6 + 2.6 * i for i in range(7)]


def placement():
    p = {a: (rest.PARTS[b][0] + DX, rest.PARTS[b][1] + DY, rest.PARTS[b][2], True) for a, b in SAME.items()}
    ux = p["U1"][0]
    p.update({"J1": (SOCKET, YM, 90, True), "U3": (112.1, YM, 180, True), "R5": (110.4, 113.0, 0, True), "R6": (110.4, 104.6, 0, True),
              "U2": (114.6, 114.4, 0, True), "C6": (111.2, 115.4, 90, True), "C7": (117.6, 113.8, 90, True),
              "SW1": (123.0, 113.8, 0, True), "D1": (129.6, 115.2, 0, True), "R2": (129.6, 113.0, 0, True),
              "R4": (ux + 2.8, Y0 + 1.0, 0, True), "R3": (ux + 2.8, Y0 + 1.95, 0, True),
              "H1": (X0 + 2.2, Y0 + 2.1, 0, False), "H2": (X0 + 2.2, Y1 - 2.1, 0, False)})
    p.update({"TP%d" % (i + 1): (x, 115.7, 0, False) for i, x in enumerate(TPX)})
    return p


def usb():
    """The fast USB pair, 90 ohm (0.25 mm wide, 0.15 mm apart): from the socket through the ESD part, then round the capacitors to the chip.
    Returns wires (net, width, layer, points) and vias."""
    ux, uy = placement()["U1"][:2]
    ex, side, top, pin = placement()["U3"][0], placement()["U3"][0] + 2.2, Y0 + 0.8, uy - 1.94
    a = lambda pts: [(PAD + x, YM + y) for x, y in pts]
    dx = ex - PAD
    hop = [(ux - 1.4, top + 0.75), (ux + 0.05, top + 0.55)]  # the two lines arrive the wrong way round for the chip: one goes under the other
    return [
        # socket: D- joined on this side, the second D+ contact goes under it
        ("USB_D_N", 0.2, B, a([(0, -0.25), (1.8, -0.25), (1.8, 0.75)])), ("USB_D_N", 0.2, B, a([(0, 0.75), (1.85, 0.75), (2.1, 0.95), (dx, 0.95)])),
        ("USB_D_P", 0.2, B, a([(0, -0.75), (1.85, -0.75), (2.1, -0.95), (dx, -0.95)])), ("USB_D_P", 0.2, B, a([(0, 0.25), (1.2, 0.25)])),
        ("USB_D_P", 0.2, F, a([(1.2, -0.75), (1.2, 0.25)])),
        ("USB_D_P", 0.25, B, [(ex, YM - 0.95), (side - 0.6, YM - 0.95), (side, YM - 1.55), (side, top + 0.4), (side + 0.4, top), (ux - 1.0, top), (ux - 0.6, top + 0.4), (ux - 0.6, pin)]),
        ("USB_D_N", 0.25, B, [(ex, YM + 0.95), (side - 0.2, YM + 0.95), (side + 0.4, YM + 0.35), (side + 0.4, top + 0.57), (side + 0.57, top + 0.4), (ux - 1.75, top + 0.4), hop[0]]),
        ("USB_D_N", 0.25, F, hop), ("USB_D_N", 0.2, B, [hop[1], (ux - 0.2, top + 0.8), (ux - 0.2, pin)]),
    ], [("USB_D_P", *a([(1.2, -0.75)])[0]), ("USB_D_P", *a([(1.2, 0.25)])[0])] + [("USB_D_N", *h) for h in hop]


def outline(b):
    for d in [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]:
        b.Delete(d)
    r = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    r.SetStart(P(X0, Y0))
    r.SetEnd(P(X1, Y1))
    r.SetCornerRadius(mm(CORNER))
    r.SetLayer(pcbnew.Edge_Cuts)
    r.SetWidth(mm(0.1))
    b.Add(r)


if __name__ == "__main__":
    tb.NAME, tb.placement = "receiver", placement
    tb.DIR = os.path.join(tb.HERE, "..", "kicad", tb.NAME)
    tb.X0, tb.Y0, tb.X1, tb.Y1 = X0, Y0, X1, Y1
    b, codes = tb.build()
    net = {n.split("/")[-1]: n for n in codes}
    outline(b)
    a = ANTENNA
    inside = (X0 + 0.7, Y0 + 0.7, a[0] - 0.4, Y1 - 0.7)
    ux, uy = placement()["U1"][:2]
    tb.VIA_AREAS = {net["GND"]: [inside], net["+3.3V"]: [inside]}
    tb.WIDE_NETS = {net["VBUS"]}
    tb.SKIP = {("U1", "33"), *(("U3", p) for p in "1346"), *(("J1", p) for p in ("A6", "A7", "B6", "B7"))}
    tb.GROUPS = [[("C4", "1"), ("C5", "1"), ("U1", "4")]]
    tb.VIAS = [(net["GND"], ux + dx, uy + dy) for dx in (-0.6, 0.6) for dy in (-0.6, 0.6)] + [(net[n], x, y) for n, x, y in usb()[1]]
    tb.NO_VIA = set()
    tb.KEEP_OUT = [(3, (a[0] + a[2]) / 2, (a[1] + a[3]) / 2, (a[2] - a[0]) / 2, (a[3] - a[1]) / 2, 0.0)]
    tb.locked = lambda: [(net[n], w, [(x + DX, y + DY) for x, y in p]) for n, w, p in rest.DONE if n in ("R_ANT", "ANT_FEED")]
    tb.WIRES = [(net[n], w, p) for n, w, lay, p in usb()[0] if lay == B]
    under = [(net[n], w, p) for n, w, lay, p in usb()[0] if lay == F]
    tb.SECONDS = int(sys.argv[2])
    # the router only knows hand-laid wires on the underside: the short pieces on the top side are given to it as areas and then drawn as wires
    tb.COPPER = [(n, F, min(p[0][0], p[1][0]) - w / 2, min(p[0][1], p[1][1]) - w / 2, max(p[0][0], p[1][0]) + w / 2, max(p[0][1], p[1][1]) + w / 2) for n, w, p in under]
    tb.route(b, codes, sys.argv[1])
    for n, w, p in under:
        tb.track(b, codes[n], w, F, *p)
    for pad in b.FindFootprintByReference("J1").Pads():
        if pad.GetNumber() in ("A1", "A12", "B1", "B12"):
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    m = 0.4
    full = [(X0 + m, Y0 + m), (a[0], Y0 + m), (a[0], Y1 - m), (X0 + m, Y1 - m)]
    for lay in (F, IN2, B):
        zone(b, codes[net["GND"]], lay, full)
    zone(b, codes[net["+3.3V"]], IN1, full)
    no_copper(b, a)
    for f in b.GetFootprints():
        f.Reference().SetVisible(False)
    piri.add(b, 115.3, 106.6, "piri_small")
    for line, y, size in (("OpenZoom HE", 102.6, 1.2), ("receiver", 104.5, 1.2), ("DRAFT, not tested", 106.7, 0.8), ("Hold button and", 109.0, 0.8), ("plug in = update", 110.3, 0.8)):
        text(b, line, 127.2, y, size)
    for x, name in zip(TPX, ("GND", "3V3", "RX", "TX", "RST", "CK", "IO")):
        text(b, name, x, 113.9, 0.8)
    tb.rules()
    path = os.path.join(tb.DIR, tb.NAME + ".kicad_pcb")
    pcbnew.SaveBoard(path, b)
    b = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(path, b)
    tb.rules()
