"""Switch plate for the 4-key test board: bare FR4, 1.6 mm, no copper parts. It sits on 3.5 mm spacers above the test board."""
import os
import pcbnew
from test_board_pcb import HERE, KEYS, P, X0, Y0, Y1, mm, placement

DIR = os.path.join(HERE, "..", "kicad", "test-plate")
CUT = 14.0  # MX-style opening
b = pcbnew.CreateEmptyBoard()


def rect(x0, y0, x1, y1):
    r = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_RECT)
    r.SetStart(P(x0, y0))
    r.SetEnd(P(x1, y1))
    r.SetLayer(pcbnew.Edge_Cuts)
    r.SetWidth(mm(0.1))
    b.Add(r)


rect(X0, Y0, 151, Y1)
for x, y in KEYS:
    rect(x - CUT / 2, y - CUT / 2, x + CUT / 2, y + CUT / 2)
for ref, (x, y, _a, _u) in placement().items():
    if ref.startswith("H"):
        c = pcbnew.PCB_SHAPE(b, pcbnew.SHAPE_T_CIRCLE)
        c.SetCenter(P(x, y))
        c.SetEnd(P(x + 1.1, y))
        c.SetLayer(pcbnew.Edge_Cuts)
        c.SetWidth(mm(0.1))
        b.Add(c)
os.makedirs(DIR, exist_ok=True)
pcbnew.SaveBoard(os.path.join(DIR, "test-plate.kicad_pcb"), b)
