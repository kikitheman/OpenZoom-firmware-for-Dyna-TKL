"""KiCad's layout check of the main board, split into parts that run side by side. In one piece it takes more than ten minutes, because of
the clearance of the large copper areas. That part is replaced by a direct test: filled copper areas against everything of another net.
Usage: check_layout.py BOARD.kicad_pcb NEW_WORK_FOLDER"""
import json
import os
import re
import shutil
import subprocess
import sys

import pcbnew

COPPER = "clearance shorting_items tracks_crossing hole_clearance copper_edge_clearance hole_to_hole holes_co_located items_not_allowed creepage".split()
LINKS = "unconnected_items track_dangling via_dangling isolated_copper zones_intersect".split()
MASK, FILL = ["solder_mask_bridge"], ["starved_thermal", "copper_sliver"]
OTHER = """annular_width drill_out_of_range via_diameter padstack padstack_invalid microvia_drill_out_of_range courtyards_overlap
missing_courtyard malformed_courtyard pth_inside_courtyard npth_inside_courtyard item_on_disabled_layer invalid_outline duplicate_footprints
lib_footprint_issues lib_footprint_mismatch unresolved_variable length_out_of_range skew_out_of_range too_many_vias diff_pair_gap_out_of_range diff_pair_uncoupled_length_too_long
track_width track_angle track_segment_length""".split()
PRINT = "silk_over_copper silk_overlap silk_edge_clearance text_height text_thickness text_on_edge_cuts".split()
PARTS = {"print": PRINT, "neck": ["connection_width"], "copper": COPPER, "links": LINKS, "mask": MASK, "fill": FILL, "other": OTHER}


def prepare(board, folder):
    src, name = os.path.split(board)
    with open(board[:-4] + "_pro", encoding="utf-8") as h:
        pro = json.load(h)
    shutil.copytree(os.path.join(src, "..", "lib"), os.path.join(folder, "lib"))
    for part, keep in PARTS.items():
        d = os.path.join(folder, part)
        os.makedirs(d)
        shutil.copy(board, d)
        shutil.copy(os.path.join(src, "fp-lib-table"), d)
        if part in ("copper", "print"):  # the filled areas do not matter for printed text and are slow
            subprocess.run([sys.executable, __file__, "--strip", os.path.join(d, name)], check=True, stderr=subprocess.DEVNULL)
        pro["board"]["design_settings"]["rule_severities"] = {k: "ignore" for v in PARTS.values() for k in v if k not in keep}
        with open(os.path.join(d, name[:-4] + "_pro"), "w", encoding="utf-8") as h:
            json.dump(pro, h)


def strip(board):
    b = pcbnew.LoadBoard(board)
    for z in [z for z in b.Zones() if not z.GetIsRuleArea()]:
        b.Remove(z)
    pcbnew.SaveBoard(board, b)


def areas(board):
    b, mm, worst = pcbnew.LoadBoard(board), pcbnew.FromMM, 0.0
    fills = [z for z in b.Zones() if not z.GetIsRuleArea()]
    for z in fills:
        lay = z.GetLayer()
        other, holes = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
        for t in list(b.GetTracks()) + list(b.GetPads()):
            pad = isinstance(t, pcbnew.PAD)
            if pad and t.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                t.TransformHoleToPolygon(holes, mm(0.19), mm(0.003), pcbnew.ERROR_INSIDE)
            elif t.IsOnLayer(lay) and t.GetNetCode() != z.GetNetCode():
                t.TransformShapeToPolygon(other, lay, mm(0.12), mm(0.003), pcbnew.ERROR_INSIDE)
        for q in fills:
            if q.GetLayer() == lay and q.GetNetCode() != z.GetNetCode():
                f = pcbnew.SHAPE_POLY_SET(q.GetFilledPolysList(lay))
                f.Inflate(mm(0.12), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, mm(0.003))
                other.Append(f)
        for what in (other, holes):
            what.Simplify()
            i = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(lay))
            i.BooleanIntersection(what)
            a = i.Area() / 1e12
            worst += a
            if a > 1e-4:
                c = i.BBox().GetCenter()
                print("AREA %s %s too close: %.4f mm2 near %.1f %.1f" % (z.GetNetname(), b.GetLayerName(lay), a, c.x / 1e6, c.y / 1e6))
    print("copper areas: %d, too close: %.4f mm2" % (len(fills), worst), flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "--strip":
        strip(sys.argv[2])
        sys.exit()
    board, folder = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    prepare(board, folder)
    cli = os.path.join(os.path.dirname(sys.executable), "kicad-cli.exe")
    run = {p: subprocess.Popen([cli, "pcb", "drc", "--severity-all", "-o", os.path.join(folder, p + ".rpt"),
                                os.path.join(folder, p, os.path.basename(board))], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for p in PARTS}
    areas(board)
    for p, r in run.items():
        r.wait()
        with open(os.path.join(folder, p + ".rpt"), encoding="utf-8") as h:
            found = re.findall(r"^\[(\w+)\].*\n(?:    .*\n)?((?:    @.*\n)+)", h.read(), re.M)
        print("%s: %d" % (p, len(found)), flush=True)
        for kind in sorted({f[0] for f in found}):
            hits = [f[1] for f in found if f[0] == kind]
            print("  %s: %d" % (kind, len(hits)))
            for h in hits[:12]:
                print("     " + " | ".join(re.sub(r"\s+", " ", x) for x in h.strip().splitlines())[:210])
