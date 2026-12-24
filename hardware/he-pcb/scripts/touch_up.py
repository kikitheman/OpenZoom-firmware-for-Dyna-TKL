"""Small changes on the wired main board without wiring it again: puts the printed picture in its place and turns the ground spokes of the
named pads by 45 degrees (or REF.PAD:ANGLE), for pads where the straight spokes are blocked. Usage: touch_up.py BOARD.kicad_pcb [REF.PAD ...]"""
import sys
import pcbnew
import piri
from main_board_pcb import FLEX, keep_from_slots

b = pcbnew.LoadBoard(sys.argv[1])
for d in list(b.GetDrawings()):
    if d.GetLayer() == pcbnew.F_SilkS and (isinstance(d, pcbnew.PCB_SHAPE) and d.GetShape() == pcbnew.SHAPE_T_POLY):
        b.Delete(d)
    elif isinstance(d, pcbnew.PCB_TEXT) and d.GetText() == "Piri Piri":
        d.SetPosition(pcbnew.VECTOR2I_MM(336.0, 103.5))
        d.SetTextSize(pcbnew.VECTOR2I_MM(2.0, 2.0))
        d.SetTextThickness(pcbnew.FromMM(0.3))
piri.add(b, 309.0, 115.5)
middle = lambda z: (z.GetBoundingBox().GetCenter().x / 1e6, z.GetBoundingBox().GetCenter().y / 1e6)
for z in [z for z in b.Zones() if z.GetIsRuleArea() and any(abs(middle(z)[0] - (f[0] + f[2]) / 2) + abs(middle(z)[1] - (f[1] + f[3]) / 2) < 0.2 for f in FLEX)]:
    b.Delete(z)  # the boxes round the flex cuts, made afresh
keep_from_slots(b)
for name in sys.argv[2:]:
    name, _, angle = name.partition(":")
    ref, num = name.split(".")
    b.FindFootprintByReference(ref).FindPadByNumber(num).SetThermalSpokeAngleDegrees(float(angle or 45))
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[1], b)
