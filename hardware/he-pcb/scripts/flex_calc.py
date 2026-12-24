"""How much softer the flex cuts make the bare board, per key row. Needs the Rust compiler. Usage: flex_calc.py FOLDER_FOR_THE_PROGRAM"""
import os
import subprocess
import sys

import keys
import outline as o

exe = os.path.join(sys.argv[1], "flex.exe")
subprocess.run(["rustc", "-O", "-C", "target-cpu=native", "-o", exe, os.path.join(os.path.dirname(os.path.abspath(__file__)), "flex", "flex.rs")], check=True)
job = ["B %s %s %s %s" % (o.CX - o.HALF_W, o.CY - o.HALF_H, o.CX + o.HALF_W, o.CY + o.HALF_H), "C %s %s %s %s" % o.CUTOUT]
job += ["S %s %s %s %s" % r for r in o.flex()] + ["K %s %s" % (19.05 * k["x"], 19.05 * k["y"]) for k in keys.load()]
job += ["T %s %d" % (o.CX + p + s * (o.TAB_IN + o.TAB_OUT) / 2, side) for p in o.PAIRS for s in (-1, 1) for side in (0, 1)]
out = subprocess.run([exe], input="\n".join(job), capture_output=True, text=True, check=True).stdout
rows = {}
for line in out.splitlines():
    x, y, a, b, r = map(float, line.split())
    rows.setdefault(round(y / 19.05, 2), []).append((a, b, r))
for y, v in sorted(rows.items()):
    print("row %.2f: %2d keys, %.4f mm/N without, %.4f with cuts, %.2f times (%.2f to %.2f)" % (
        y, len(v), sum(q[0] for q in v) / len(v), sum(q[1] for q in v) / len(v), sum(q[1] for q in v) / sum(q[0] for q in v), min(q[2] for q in v), max(q[2] for q in v)))
