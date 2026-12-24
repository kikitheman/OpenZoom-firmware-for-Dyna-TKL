"""Places the 4-key test board from its netlist. Coordinates are the top view, in mm. All parts sit on the underside.
Usage: test_board_pcb.py ROUTER [--hand]        --hand: the version with larger parts, for soldering by hand"""
import json
import os
import subprocess
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kisch  # noqa: E402
import outline  # noqa: E402

NAME = "test-board"
DIR = os.path.join(HERE, "..", "kicad", NAME)
FPS = os.environ.get("KICAD10_FOOTPRINT_DIR", "D:/KiCad/share/kicad/footprints")
KEYS = [(116.0, 113.0), (135.05, 113.0), (116.0, 132.05), (135.05, 132.05)]
BESIDE = 2.85  # sensor to key centre: the centre hole belongs to the post of mechanical switches
X0, Y0, X1, Y1 = 100.0, 100.0, 192.0, 145.0
# A flex cut between the two rows of keys, in the same place as on the main board: does bending change the readings?
SLOT = (106.0, KEYS[0][1] + outline.FLEX_Y - outline.FLEX_W / 2, 144.5, KEYS[0][1] + outline.FLEX_Y + outline.FLEX_W / 2)
mm = pcbnew.FromMM


def P(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def placement():
    """ref -> (x, y, angle, underside)"""
    p = {"H1": (103.5, 103.5), "H2": (147.6, 103.5), "H3": (103.5, 141.5), "H4": (147.6, 141.5)}
    p = {k: (*v, 0, False) for k, v in p.items()}
    out_cap = {1: "C17", 2: "C19"}
    vcap = ["C15", "C16", "C18", "C20"]
    for i, (x, y) in enumerate(KEYS):
        p["SW%d" % (11 + i)] = (x, y, 180, True)
        p["U%d" % (11 + i)] = (x + BESIDE, y, 0, True)
        p["D%d" % (1 + i)] = (x, y + 5.08, 0, True)  # south side, as on the stock board
        p["C%d" % (25 + i)] = (x + 5.0, y + 5.08, 90, True)
        p[vcap[i]] = (x + 2.95, y + 2.1, 0, True)
        p["R%d" % (6 + i)] = (x + 2.95, y - 1.75, 0, True)
        if i in out_cap:
            p[out_cap[i]] = (x + 5.6, y - 1.75, 0, True)
        p["TP%d" % (1 + i)] = (x - 6.0, y + 4.0, 0, True)
    p.update({
        "J1": (168.6, 103.675, 0, True), "U1": (168.6, 111.4, 270, True), "R1": (174.6, 109.6, 90, True), "R2": (163.4, 110.6, 90, True),
        "F1": (178.6, 109.5, 90, True), "C1": (181.6, 109.5, 90, True),
        "U2": (186.5, 117, 0, True), "C2": (186.5, 113.6, 0, True), "C4": (186.5, 120.4, 0, True),
        "U3": (156.6, 107.5, 0, True), "C3": (156.6, 104.2, 0, True), "C5": (156.6, 111, 0, True),
        "U4": (171, 123, 90, True), "R4": (166.9, 115.8, 90, True),
        "C6": (175.6, 129.0, 90, True), "C7": (170.4, 116.4, 0, True), "C8": (177.8, 125.6, 90, True), "C9": (179.6, 125.6, 90, True),
        "C10": (168.9, 129.4, 90, True), "C11": (167.6, 129.4, 90, True),
        "Y1": (172.2, 132.6, 0, True), "C12": (175.4, 132.6, 90, True), "C13": (169.0, 132.6, 90, True),
        "R5": (182.0, 128.5, 90, True), "C14": (179.0, 131.2, 90, True),
        "SW1": (186.6, 139.8, 0, True), "SW2": (186.6, 131.2, 0, True),
        "J2": (172.6, 142.4, 90, True), "D5": (188.8, 124.4, 90, True), "R3": (186.2, 124.4, 90, True),
        "U5": (155.4, 119.5, 90, True), "U6": (155.4, 130.8, 90, True), "C21": (150.6, 119.5, 90, True), "C22": (150.6, 130.8, 90, True),
        "R13": (150.6, 115.8, 90, True), "R14": (150.6, 127.2, 90, True), "R12": (161.2, 125.2, 90, True),
        "R15": (150.6, 112.4, 90, True), "R16": (148.9, 112.4, 90, True), "C23": (147.2, 112.4, 90, True),
        "R10": (147.6, 119.6, 90, True), "R11": (147.6, 125.2, 90, True),
        "U7": (125.5, 104.4, 0, True), "C24": (129.4, 104.4, 90, True), "R17": (121.6, 104.4, 90, True),
        "TP5": (161.2, 138, 0, True), "TP6": (150.5, 137, 0, True), "TP7": (155, 137, 0, True),
    })
    return p


def by_hand(factory=placement):
    """Places for the larger parts. Keys, sensors, lights, holes and test points of the keys stay where they are."""
    p = factory()
    for i, (x, y) in enumerate(KEYS):
        p["C%d" % (25 + i)] = (x + 5.4, y + 5.08, 90, True)
        p["R%d" % (6 + i)] = (x + 3.25, y - 2.01, 180, True)
        p[["C15", "C16", "C18", "C20"][i]] = (x + 3.2, y + 2.3, 0, True)
        if i in (1, 2):
            p[{1: "C17", 2: "C19"}[i]] = (x + 6.6, y - 2.01, 0, True)
    p.update({
        "U7": (125.5, 103.3, 0, True), "C24": (130.4, 102.6, 90, True), "R17": (120.6, 102.6, 90, True),
        "J1": (171.0, 103.675, 0, True), "U1": (171.0, 111.4, 270, True), "R1": (177.6, 109.6, 90, True), "R2": (164.4, 109.6, 90, True),
        "F1": (181.2, 109.6, 90, True), "C1": (184.2, 109.6, 90, True),
        "U2": (190.4, 117.6, 0, True), "C2": (190.4, 114.2, 0, True), "C4": (190.4, 121.0, 0, True),
        "D5": (197.4, 117.6, 90, True), "R3": (195.0, 117.6, 90, True),
        "U3": (158.4, 107.3, 0, True), "C3": (158.4, 103.8, 0, True), "C5": (158.4, 110.8, 0, True),
        "U4": (174.0, 124.0, 90, True), "R4": (168.2, 115.2, 90, True), "C7": (174.9, 115.8, 0, True),
        "C6": (180.4, 132.4, 90, True), "C8": (182.6, 126.6, 90, True), "C9": (184.8, 126.6, 90, True),
        "C10": (171.6, 133.2, 90, True), "C11": (169.4, 133.2, 90, True),
        "Y1": (173.06, 138.0, 0, False), "C13": (170.6, 138.0, 90, True), "C12": (180.4, 138.0, 90, True),
        "R5": (188.0, 127.4, 90, True), "C14": (186.4, 138.6, 90, True), "SW1": (193.6, 139.6, 0, True), "SW2": (194.2, 129.6, 0, True),
        "J2": (174.6, 142.8, 90, True),
        "U5": (157.4, 119.4, 90, True), "U6": (157.4, 131.4, 90, True), "C21": (152.0, 119.4, 90, True), "C22": (152.0, 131.4, 90, True),
        "R13": (152.0, 115.6, 90, True), "R14": (152.0, 127.4, 90, True), "R12": (163.4, 125.0, 90, True),
        "R15": (152.0, 111.6, 90, True), "R16": (149.7, 111.6, 90, True), "C23": (147.4, 111.6, 90, True),
        "R10": (148.2, 119.4, 90, True), "R11": (148.2, 125.2, 90, True),
        "TP5": (163.6, 137.0, 0, True), "TP6": (152.4, 138.4, 0, True), "TP7": (157.4, 138.4, 0, True),
    })
    return p


def netlist():
    f = os.path.join(DIR, "netlist.tmp")
    cli = os.path.join(os.path.dirname(sys.executable), "kicad-cli.exe")
    subprocess.run([cli, "sch", "export", "netlist", "-o", f, os.path.join(DIR, NAME + ".kicad_sch")], check=True, stdout=subprocess.DEVNULL)
    with open(f, encoding="utf-8") as h:
        n = kisch.parse(h.read())
    os.remove(f)
    k = kisch.kids
    comps = {}
    for c in k(k(n, "components")[0], "comp"):
        ts = k(c, "tstamps")[0][1]
        sp = k(k(c, "sheetpath")[0], "tstamps")[0][1]
        fields = {str(k(x, "name")[0][1]): str(k(x, "value")[0][1]) if k(x, "value") else "" for x in k(c, "property")}
        comps[str(k(c, "ref")[0][1])] = (str(k(c, "value")[0][1]), str(k(c, "footprint")[0][1]) if k(c, "footprint") else "", str(sp) + str(ts), fields)
    nets = {}
    for x in k(k(n, "nets")[0], "net"):
        for a in k(x, "node"):
            nets[(str(k(a, "ref")[0][1]), str(k(a, "pin")[0][1]))] = str(k(x, "name")[0][1])
    return comps, nets


def build(partial=False):
    comps, nets = netlist()
    pos = placement()
    if partial:  # only part of the drawing is laid out so far
        comps = {ref: c for ref, c in comps.items() if ref in pos}
    assert set(pos) == set(comps), (set(pos) ^ set(comps))
    b = pcbnew.CreateEmptyBoard()
    b.SetCopperLayerCount(4)
    codes = {}
    for name in sorted(set(nets.values())):
        ni = pcbnew.NETINFO_ITEM(b, name)
        b.Add(ni)
        codes[name] = ni
    for ref, (value, fpid, path, fields) in comps.items():
        lib, name = fpid.split(":")
        folder = os.path.join(HERE, "..", "kicad", "lib") if lib == "openzoom_he" else FPS
        fp = pcbnew.FootprintLoad(os.path.join(folder, lib + ".pretty"), name)
        fp.SetFPIDAsString(fpid)
        fp.SetReference(ref)
        fp.SetValue(value)
        fp.SetPath(pcbnew.KIID_PATH(path))
        for key, v in fields.items():
            if key in ("LCSC", "MPN", "Note"):
                fp.SetField(key, v)
                fp.GetField(key).SetVisible(False)
        fp.SetDNP("dnp" in fields)
        fp.SetExcludedFromBOM("exclude_from_bom" in fields)
        x, y, a, under = pos[ref]
        b.Add(fp)
        if under:
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(a)
        fp.SetPosition(P(x, y))
        for pad in fp.Pads():
            net = nets.get((ref, pad.GetNumber()))
            if net:
                pad.SetNet(codes[net])
    r = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    r.SetStart(P(X0, Y0))
    r.SetEnd(P(X1, Y1))
    r.SetLayer(pcbnew.Edge_Cuts)
    r.SetWidth(mm(0.1))
    b.Add(r)
    return b, codes


CLR, TRACK, WIDE, VIA, DRILL = 0.13, 0.15, 0.3, 0.5, 0.3
WIDE_NETS = {"VBUS", "+5V"}
SECONDS = 30  # time for the router
SKIP = set()  # (part, pin): already joined to its net by copper laid by hand
GROUPS = []  # lists of (part, pin): joined to each other by wires, and only the first one goes down to its plane
COPPER = []  # areas laid by hand: (net, layer, x0, y0, x1, y1)
VIAS = []  # vias laid by hand: (net, x, y)
NO_VIAS = []  # (net, x0, y0, x1, y1): only this net may go through the board here, so its inner copper stays in one piece
WIRES = []  # wires laid by hand like locked(), on nets the router still has to finish
KEEP_OUT = []  # layers (1 top, 2 underside, 3 both), middle x, y, half width, half height, clearance
NO_VIA = {("U%d" % n, "5") for n in range(11, 15)}  # sensor: the middle pad gets its ground from the pin beside it
PLANES = {  # net: polygon on the first inner layer; GND has the whole second inner layer, next to the parts
    "+3.3VA": [(100.4, 100.4), (162.4, 100.4), (162.4, 127.8), (170.4, 127.8), (170.4, 144.6), (100.4, 144.6)],
    "+3.3V": [(162.8, 100.4), (191.6, 100.4), (191.6, 144.6), (170.8, 144.6), (170.8, 127.4), (162.8, 127.4)],
}
VIA_AREAS = {"GND": [(100.6, 100.6, 191.4, 144.4)], "+3.3VA": [(100.8, 100.8, 162.0, 144.2), (162.0, 128.2, 170.0, 144.2)],
             "+3.3V": [(163.2, 100.8, 191.2, 127.0), (171.2, 127.0, 191.2, 144.2)]}


USB_PAIR = 168.6, ((0.95, 112.55), (0.95, 113.4), (0.2, 114.15), (0.2, 118.4))  # middle of the pair; distance from it, y


def locked():
    """Wires laid by hand: (net, width, points) on the underside."""
    out = []
    for name, side in (("/USB_D_N", -1), ("/USB_D_P", 1)):  # 90 ohm pair: 0.25 mm wide, 0.15 mm apart (calculated)
        out.append((name, 0.25, [(USB_PAIR[0] + d * side, y) for d, y in USB_PAIR[1]]))
    for kx, ky in KEYS:  # sensor: middle pad to its ground pin; pin 2 is at the top left seen through the board
        out.append(("GND", 0.2, [(kx + BESIDE - 0.25, ky), (kx + BESIDE - 0.25, ky - 0.7)]))
    return out


def track(b, net, width, layer, a, c):
    t = pcbnew.PCB_TRACK(b)
    t.SetStart(P(*a))
    t.SetEnd(P(*c))
    t.SetWidth(mm(width))
    t.SetLayer(layer)
    t.SetNet(net)
    b.Add(t)


def add_via(b, net, x, y):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(P(x, y))
    v.SetWidth(mm(VIA))
    v.SetDrill(mm(DRILL))
    v.SetNet(net)
    b.Add(v)


def route(b, codes, exe):
    names = {n: i + 1 for i, n in enumerate(sorted(codes))}
    back = {i: n for n, i in names.items()}
    cell = 0.1
    job = ["%s %s %d %d %s %s %s %s %s" % (X0, Y0, round((X1 - X0) / cell) + 1, round((Y1 - Y0) / cell) + 1, cell, TRACK, WIDE, VIA, CLR)]
    xm, ym, xh, yh = (X0 + X1) / 2, (Y0 + Y1) / 2, (X1 - X0) / 2 + 5, (Y1 - Y0) / 2 + 5
    for x, y, hw, hh in ((X0, ym, 0, yh), (X1, ym, 0, yh), (xm, Y0, xh, 0), (xm, Y1, xh, 0)):
        job.append("S 3 -1 %s %s %s %s 0 0.3 0" % (x, y, hw, hh))
    job += ["S %d -1 %s %s %s %s 0 %s 0" % k for k in KEEP_OUT]
    pins = {}
    to_mm = pcbnew.ToMM
    for fp in b.GetFootprints():
        for item in fp.GraphicalItems():
            if item.GetLayer() == pcbnew.Edge_Cuts:
                bb = item.GetBoundingBox()
                job.append("S 3 -1 %s %s %s %s 0 0.25 0" % (to_mm(bb.GetCenter().x), to_mm(bb.GetCenter().y), to_mm(bb.GetWidth()) / 2, to_mm(bb.GetHeight()) / 2))
        for pad in fp.Pads():
            c, sz, drill = pad.GetPosition(), pad.GetSize(), pad.GetDrillSize()
            x, y, net = to_mm(c.x), to_mm(c.y), pad.GetNetname()
            thru = pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
            if not thru and not (pad.IsOnLayer(pcbnew.F_Cu) or pad.IsOnLayer(pcbnew.B_Cu)):
                continue
            mask = 3 if thru else 1 if pad.IsOnLayer(pcbnew.F_Cu) else 2
            npth = pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            hw, hh = (to_mm(drill.x) / 2, to_mm(drill.y) / 2) if npth else (to_mm(sz.x) / 2, to_mm(sz.y) / 2)
            box, turn = (x, y), pad.GetOrientationDegrees()
            if pad.GetShape() == pcbnew.PAD_SHAPE_CUSTOM:  # its size field is only the middle piece
                r = pad.GetBoundingBox()
                box, turn, hw, hh = (to_mm(r.GetCenter().x), to_mm(r.GetCenter().y)), 0, to_mm(r.GetWidth()) / 2, to_mm(r.GetHeight()) / 2
            job.append("S %d %d %.4f %.4f %.4f %.4f %.1f %s 1" % (mask, names.get(net, -1) if net else -1, *box, hw, hh, turn, 0.2 if npth else CLR))
            if net:
                pins.setdefault(net, []).append((0 if mask == 1 else 1, x, y, thru, fp.GetReference(), pad.GetNumber()))
    done = {w[0] for w in locked()} - set(VIA_AREAS)
    for net, width, pts in locked() + WIRES:
        for a, c in zip(pts, pts[1:]):
            track(b, codes[net], width, pcbnew.B_Cu, a, c)
            job.append("S 2 %d %.4f %.4f %.4f %.4f %.4f %s 0" % (names[net], (a[0] + c[0]) / 2, (a[1] + c[1]) / 2,
                       ((a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2) ** 0.5 / 2, width / 2,
                       __import__("math").degrees(__import__("math").atan2(-(c[1] - a[1]), c[0] - a[0])), CLR))
    for net, lay, x0, y0, x1, y1 in COPPER:
        job.append("S %d %d %.4f %.4f %.4f %.4f 0 %s 0" % (1 if lay == pcbnew.F_Cu else 2, names[net], (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2, CLR))
    for net, x0, y0, x1, y1 in NO_VIAS:
        job.append("S 0 %d %.4f %.4f %.4f %.4f 0 0 0" % (names[net], (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2))
    for net, x, y in VIAS:
        add_via(b, codes[net], x, y)
        job.append("S 3 %d %.4f %.4f 0 0 0 %.4f 0" % (names[net], x, y, VIA / 2 + CLR))
    follow = {p for g in GROUPS for p in g}
    for net, areas in VIA_AREAS.items():
        for z in areas:
            job.append("Z %d %s %s %s %s" % (names[net], *z))
    for net, pp in pins.items():
        if net in VIA_AREAS:
            seen = set()
            for lay, x, y, thru, ref, num in pp:
                if (x, y) in seen:
                    continue
                seen.add((x, y))
                if not thru and (ref, num) not in NO_VIA | SKIP | follow:
                    job.append("N %d %d 1 %d %.4f %.4f" % (names[net], net in WIDE_NETS, lay, x, y))
            for g in GROUPS:
                q = [p for p in pp if (p[4], p[5]) in g]
                if q:
                    q.sort(key=lambda p: g.index((p[4], p[5])))
                    job.append("N %d %d 1 " % (names[net], net in WIDE_NETS) + " ".join("%d %.4f %.4f" % p[:3] for p in q))
        elif net not in done and len([p for p in pp if (p[4], p[5]) not in SKIP]) > 1:
            pp = [p for p in pp if (p[4], p[5]) not in SKIP]
            job.append("N %d %d 0 " % (names[net], net in WIDE_NETS) + " ".join("%d %.4f %.4f" % q[:3] for q in pp))
    r = subprocess.run([exe, str(SECONDS)], input="\n".join(job), capture_output=True, text=True, timeout=SECONDS + 120)
    print(r.stderr.strip())
    print("nets:", {i: n for i, n in back.items() if "net %d " % i in r.stderr})
    for line in r.stdout.splitlines():
        t = line.split()
        net = codes[back[int(t[1])]]
        if t[0] == "V":
            add_via(b, net, float(t[2]), float(t[3]))
        else:
            q = [float(v) for v in t[4:]]
            track(b, net, WIDE if t[2] == "1" else TRACK, pcbnew.F_Cu if t[3] == "0" else pcbnew.B_Cu, q[:2], q[2:])


def zone(b, net, layer, pts, prio=0):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNet(net)
    o = z.Outline()
    o.NewOutline()
    for x, y in pts:
        o.Append(mm(x), mm(y))
    z.SetLocalClearance(mm(0.2))
    z.SetMinThickness(mm(0.2))
    z.SetThermalReliefGap(mm(0.25))
    z.SetThermalReliefSpokeWidth(mm(0.3))
    z.SetAssignedPriority(prio)
    b.Add(z)
    return z


def no_copper(b, r, wires=False):
    z = pcbnew.ZONE(b)
    z.SetIsRuleArea(True)
    z.SetLayerSet(pcbnew.LSET.AllCuMask(4))
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowTracks(not wires)
    z.SetDoNotAllowVias(not wires)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    z.Outline().NewOutline()
    for x, y in ((r[0], r[1]), (r[2], r[1]), (r[2], r[3]), (r[0], r[3])):
        z.Outline().Append(mm(x), mm(y))
    b.Add(z)


def place_names(b):
    """Moves every printed part name to a free spot beside its part, so it can be read while soldering."""
    def box(i, grow=0.0):
        r = i.GetBoundingBox(False) if isinstance(i, pcbnew.FOOTPRINT) else i.GetBoundingBox()
        return (r.GetLeft() / 1e6 - grow, r.GetTop() / 1e6 - grow, r.GetRight() / 1e6 + grow, r.GetBottom() / 1e6 + grow)

    def over(p, q):
        return max(0, min(p[2], q[2]) - max(p[0], q[0])) * max(0, min(p[3], q[3]) - max(p[1], q[1]))
    fps = [f for f in b.GetFootprints() if f.IsFlipped()]
    taken = [box(q, 0.1) for f in b.GetFootprints() for q in f.Pads()] + [SLOT]
    taken += [box(g, 0.05) for f in fps for g in f.GraphicalItems() if g.GetLayer() == pcbnew.B_SilkS]
    bodies = {f.GetReference(): box(f) for f in fps}
    for f in sorted(fps, key=lambda f: f.GetReference()):
        t, me = f.Reference(), bodies[f.GetReference()]
        t.SetTextSize(pcbnew.VECTOR2I_MM(0.8, 0.8))
        t.SetTextThickness(mm(0.13))
        t.SetKeepUpright(False)
        best = None
        for turn in (0, 90):
            t.SetTextAngleDegrees(turn)
            t.SetPosition(P(150, 120))
            r = box(t)
            w, h, dx, dy = r[2] - r[0], r[3] - r[1], (r[0] + r[2]) / 2 - 150, (r[1] + r[3]) / 2 - 120
            cx, cy = (me[0] + me[2]) / 2, (me[1] + me[3]) / 2
            for k in range(0, 9):
                far = 0.15 + 0.2 * k
                for s in (0, -0.4, 0.4, -0.9, 0.9, -1.4, 1.4):
                    for x, y in ((cx + s, me[1] - far - h / 2), (cx + s, me[3] + far + h / 2), (me[0] - far - w / 2, cy + s), (me[2] + far + w / 2, cy + s)):
                        q = (x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                        bad = sum(over(q, o) for o in taken) + sum(over(q, o) for ref, o in bodies.items() if ref[:2] != "SW")
                        if q[0] < X0 + 0.5 or q[2] > X1 - 0.5 or q[1] < Y0 + 0.5 or q[3] > Y1 - 0.5:
                            bad += 9
                        cost = bad * 100 + far + abs(s) * 0.3 + (0.1 if turn else 0)
                        if best is None or cost < best[0]:
                            best = (cost, turn, x - dx, y - dy, q, bad)
        t.SetTextAngleDegrees(best[1])
        t.SetPosition(P(best[2], best[3]))
        taken.append(best[4])
        if best[5] > 0.01:
            print("no free spot for the name of", f.GetReference())


def rules():
    f = os.path.join(DIR, NAME + ".kicad_pro")
    with open(f, encoding="utf-8") as h:
        d = json.load(h)
    d.setdefault("board", {}).setdefault("design_settings", {})["rules"] = {
        "min_clearance": 0.127, "min_copper_edge_clearance": 0.2, "min_hole_clearance": 0.2, "min_hole_to_hole": 0.25,
        "min_track_width": 0.13, "min_via_diameter": 0.5, "min_through_hole_diameter": 0.3, "min_via_annular_width": 0.1}
    d["net_settings"] = {"classes": [{"name": "Default", "clearance": 0.127, "track_width": TRACK, "via_diameter": VIA, "via_drill": DRILL,
                                      "diff_pair_width": 0.25, "diff_pair_gap": 0.15, "priority": 2147483647}], "meta": {"version": 4}}
    with open(f, "w", encoding="utf-8", newline="\n") as h:
        json.dump(d, h, indent=2)


if __name__ == "__main__":
    if "--hand" in sys.argv:
        NAME, X1, placement = "test-board-hand", 200.0, by_hand
        DIR = os.path.join(HERE, "..", "kicad", NAME)
        USB_PAIR = 171.0, ((0.95, 112.75), (0.95, 113.8), (0.2, 114.55), (0.2, 117.2), (0.25, 117.6), (0.25, 118.3))
        PLANES = {"+3.3VA": [(100.4, 100.4), (165.4, 100.4), (165.4, 130.8), (173.0, 130.8), (173.0, 144.6), (100.4, 144.6)],
                  "+3.3V": [(165.8, 100.4), (199.6, 100.4), (199.6, 144.6), (173.4, 144.6), (173.4, 130.4), (165.8, 130.4)]}
        VIA_AREAS = {"GND": [(100.6, 100.6, 199.4, 144.4)], "+3.3VA": [(100.8, 100.8, 165.0, 144.2), (165.0, 131.2, 172.6, 144.2)],
                     "+3.3V": [(166.2, 100.8, 199.2, 130.0), (173.8, 130.0, 199.2, 144.2)]}
    board, nets = build()
    outline.edge(board, outline.slot(tuple(v - outline.O for v in SLOT)))
    KEEP_OUT.append((3, (SLOT[0] + SLOT[2]) / 2, (SLOT[1] + SLOT[3]) / 2, (SLOT[2] - SLOT[0]) / 2, (SLOT[3] - SLOT[1]) / 2, 0.35))
    if NAME == "test-board-hand":
        for pad in board.FindFootprintByReference("J1").Pads():  # USB contacts: pads reach out 0.5 mm further, so an iron reaches them
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD:
                pad.SetSize(pad.GetSize() + pcbnew.VECTOR2I(0, mm(0.45)))
                pad.SetPosition(pad.GetPosition() + pcbnew.VECTOR2I(0, mm(0.275)))
    route(board, nets, sys.argv[1])
    full = [(X0 + 0.4, Y0 + 0.4), (X1 - 0.4, Y0 + 0.4), (X1 - 0.4, Y1 - 0.4), (X0 + 0.4, Y1 - 0.4)]
    for lay in (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu):
        zone(board, nets["GND"], lay, full)
    for name, pts in PLANES.items():
        zone(board, nets[name], pcbnew.In1_Cu, pts)
    no_copper(board, (SLOT[0] - 0.3, SLOT[1] - 0.3, SLOT[2] + 0.3, SLOT[3] + 0.3), wires=True)
    if NAME == "test-board-hand":
        place_names(board)
        for i in range(11, 15):  # sensor: no room for straight ground spokes
            for pin in ("2", "5"):
                board.FindFootprintByReference("U%d" % i).FindPadByNumber(pin).SetThermalSpokeAngleDegrees(45)
    rules()
    path = os.path.join(DIR, NAME + ".kicad_pcb")
    pcbnew.SaveBoard(path, board)
    board = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pcbnew.SaveBoard(path, board)
    rules()
