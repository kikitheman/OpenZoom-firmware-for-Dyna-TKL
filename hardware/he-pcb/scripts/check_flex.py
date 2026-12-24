"""Flex cuts of the finished board: distance to parts, wires and copper areas, and what is left of the light supply beside them.
Usage: check_flex.py BOARD.kicad_pcb        (the main board or the test board)"""
import sys

import pcbnew

import outline
import test_board_pcb

b, mm = pcbnew.LoadBoard(sys.argv[1]), pcbnew.FromMM
bad = 0
SLOTS = [tuple(v - outline.O for v in test_board_pcb.SLOT)] if "test-board" in sys.argv[1] else outline.flex()


def poly(r, grow):
    s = pcbnew.SHAPE_POLY_SET()
    s.NewOutline()
    x0, y0, x1, y1 = (v + outline.O for v in r)
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        s.Append(mm(x), mm(y))
    s.Inflate(mm(grow), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.003))
    return s


def hit(kind, limit, items):
    global bad
    n = 0
    for r in SLOTS:
        for name, shape in items:
            s = poly(r, limit - 0.005)
            s.BooleanIntersection(shape)
            if s.Area() > 1e6:
                n += 1
                print("  %s %s at slot x %.1f y %.1f" % (kind, name, r[0] + outline.O, r[1] + outline.O))
    print("%s closer than %.2f mm: %d" % (kind, limit, n))
    bad += n


def shape(t, layer):
    s = pcbnew.SHAPE_POLY_SET()
    t.TransformShapeToPolygon(s, layer, 0, mm(0.003), pcbnew.ERROR_INSIDE)
    return s


parts = []
for fp in b.GetFootprints():
    for side in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        if fp.GetCourtyard(side).OutlineCount():
            parts.append((fp.GetReference(), pcbnew.SHAPE_POLY_SET(fp.GetCourtyard(side))))
    parts += [(fp.GetReference() + " pad", shape(p, pcbnew.B_Cu)) for p in fp.Pads() if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH]
hit("part", 1.0, parts)
hit("wire", 0.34, [(t.GetNetname(), shape(t, t.GetLayer())) for t in b.GetTracks()])
hit("copper area", 0.29, [(z.GetNetname() + " " + b.GetLayerName(z.GetLayer()), pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(z.GetLayer()))) for z in b.Zones() if not z.GetIsRuleArea()])
holes = pcbnew.SHAPE_POLY_SET()
found = []
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.GetDrillSizeX():
            h = pcbnew.SHAPE_POLY_SET()
            p.TransformHoleToPolygon(h, 0, mm(0.003), pcbnew.ERROR_INSIDE)
            found.append((fp.GetReference(), h))
hit("hole", 1.5, found)
print("ALL OK" if not bad else "PROBLEMS: %d" % bad)
