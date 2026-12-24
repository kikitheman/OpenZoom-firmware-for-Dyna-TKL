"""JLCPCB order files. Usage: make_order.py BOARD.kicad_pcb OUT_DIR [REF=CHANGE ...]
Writes NAME-gerbers.zip and, when the board has parts, NAME-bom.csv and NAME-cpl.csv.
REF=- leaves a part off, REF=VALUE:LCSC fits another one with the same outline. The board stays the same.
ONLY=REF,REF fits these parts only, for example the sensors of the hand soldered board: ONLY=U11,U12,U13,U14
Test board without key lights: D1=- D2=- D3=- D4=- U7=- C12=33pF:C1562 C13=33pF:C1562"""
import csv
import glob
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pcbnew

CLI = os.path.join(os.path.dirname(sys.executable), "kicad-cli.exe" if os.name == "nt" else "kicad-cli")
# Quarter turns between KiCad's drawings and JLCPCB's. Chips: the table of JLCKicadTools (github.com/matthewlai/JLCKicadTools).
# X2SON: compared pad by pad with the factory's drawing of C35414983.
TURN = (("SOT-23", 270), ("LQFP-", 270), ("TSSOP-", 270), ("TI_DMR0004A_X2SON-4", 270),
        # no turn needed, seen in the preview on 2026-12-22
        ("LED_SK6812MINI-E", 0), ("LED_0603", 0), ("USB_C_Receptacle_HRO_TYPE-C-31-M-12", 0), ("SW_Push_1P1T_XKB_TS-1187A", 0), ("Crystal_SMD_3225-4Pin", 0))
# Single parts whose factory drawing is turned differently, seen in JLCPCB's placement preview on 2026-12-22.
TURN_PART = {"C19674180": 0, "C7484": 180, "C41430893": 180}
# The direction does not matter for these.
ANY = ("C_0402", "C_0603", "R_0402", "Fuse_0805")


def main():
    path, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    name, board = os.path.splitext(os.path.basename(path))[0], pcbnew.LoadBoard(path)
    change = dict(a.split("=") for a in sys.argv[3:])
    only = set(filter(None, change.pop("ONLY", "").split(",")))
    assert not (set(change) | only) - {f.GetReference() for f in board.GetFootprints()}, "unknown part"
    os.makedirs(out, exist_ok=True)
    layers = ["F.Cu"] + ["In%d.Cu" % i for i in range(1, board.GetCopperLayerCount() - 1)] + ["B.Cu"]
    layers += ["F.Paste", "B.Paste", "F.SilkS", "B.SilkS", "F.Mask", "B.Mask", "Edge.Cuts"]
    tmp = tempfile.mkdtemp()
    try:
        for args in (["gerbers", "--no-x2", "--no-netlist", "--subtract-soldermask", "-l", ",".join(layers), "-o", tmp + os.sep, path],
                     ["drill", "--excellon-separate-th", "-o", tmp + os.sep, path]):
            subprocess.run([CLI, "pcb", "export"] + args, check=True, stdout=subprocess.DEVNULL)
        with zipfile.ZipFile(os.path.join(out, name + "-gerbers.zip"), "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(glob.glob(os.path.join(tmp, "*"))):
                if not f.endswith(".gbrjob"):
                    z.write(f, os.path.basename(f))
    finally:
        shutil.rmtree(tmp)
    groups, places, check = {}, [], set()
    for fp in sorted(board.GetFootprints(), key=lambda f: f.GetReference()):
        code = next((f.GetText() for f in fp.GetFields() if f.GetName() == "LCSC"), "")
        if fp.IsDNP() or fp.IsExcludedFromBOM() or fp.IsExcludedFromPosFiles():
            continue
        new = change.get(fp.GetReference())
        if new == "-" or only and fp.GetReference() not in only:
            continue
        value, code = new.split(":") if new else (fp.GetValue(), code)
        assert code, "no part number: " + fp.GetReference()
        kind = str(fp.GetFPID().GetLibItemName())
        groups.setdefault((code, kind), []).append((fp.GetReference(), value))
        turn = TURN_PART.get(code, next((t for k, t in TURN if kind.startswith(k)), None))
        if turn is None and not kind.startswith(ANY):
            check.add(fp.GetReference())
        a = fp.GetOrientationDegrees()
        a = ((180 - a if fp.IsFlipped() else a) + (turn or 0)) % 360  # underside angles are seen from below
        # JLCPCB places a part by the middle of its pads. KiCad's own centre differs for the USB socket and the key sockets.
        boxes = [q.GetBoundingBox() for q in fp.Pads() if q.GetNumber()]
        x = (min(b.GetLeft() for b in boxes) + max(b.GetRight() for b in boxes)) / 2
        y = (min(b.GetTop() for b in boxes) + max(b.GetBottom() for b in boxes)) / 2
        places.append((fp.GetReference(), "%.4fmm" % (x / 1e6), "%.4fmm" % (-y / 1e6), "Bottom" if fp.IsFlipped() else "Top", "%g" % a))
    if not places:
        return
    with open(os.path.join(out, name + "-bom.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(("Comment", "Designator", "Footprint", "JLCPCB Part #"))
        for (code, kind), fps in groups.items():
            w.writerow(("/".join(dict.fromkeys(v for _, v in fps)), ",".join(ref for ref, _ in fps), kind, code))
    with open(os.path.join(out, name + "-cpl.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(("Designator", "Mid X", "Mid Y", "Layer", "Rotation"))
        w.writerows(places)
    print(len(places), "parts,", len(groups), "part numbers. Direction not confirmed, look at them in the preview:", " ".join(sorted(check)))


main()
