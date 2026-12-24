"""Prints the portrait of Piri Piri (made by make_piri.py) in white on a board."""
import os
import pcbnew

DOT = 0.05  # mm per pixel, as in make_piri.py


def add(b, x, y, name="piri_big", layer=pcbnew.F_SilkS):
    """Puts the picture's middle at x, y (mm)."""
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".pbm"), "rb") as f:
        assert f.readline().strip() == b"P4"
        line = f.readline()
        while line.startswith(b"#"):
            line = f.readline()
        w, h = map(int, line.split())
        rows = f.read()
    step, stride = pcbnew.FromMM(DOT), (w + 7) // 8
    left, top = pcbnew.FromMM(x) - w * step // 2, pcbnew.FromMM(y) - h * step // 2
    area = pcbnew.SHAPE_POLY_SET()
    for r in range(h):
        c = 0
        while c < w:
            ink = lambda i: not rows[r * stride + i // 8] >> (7 - i % 8) & 1  # a PBM's 0 is white
            if not ink(c):
                c += 1
                continue
            e = c
            while e < w and ink(e):
                e += 1
            area.NewOutline()
            for i, j in ((c, r), (e, r), (e, r + 1), (c, r + 1)):
                area.Append(left + i * step, top + j * step)
            c = e
    area.Simplify()
    area.SimplifyOutlines(round(step * 0.8))  # takes the pixel steps out of slanted edges
    area.Fracture()
    for i in range(area.OutlineCount()):
        s = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_POLY)
        s.SetPolyShape(pcbnew.SHAPE_POLY_SET(area.Outline(i)))
        s.SetFilled(True)
        s.SetWidth(0)
        s.SetLayer(layer)
        b.Add(s)
