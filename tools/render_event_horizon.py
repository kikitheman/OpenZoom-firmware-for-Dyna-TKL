#!/usr/bin/env python3
"""Renders the picture of the "Event Horizon" theme (pc-app/openzoom_app/design_3d.py) with the ray tracer of render_blackhole.py:
the hole in the middle of the screen under the clock, seen nearly edge on, with a finer, turbulent disk in 40 colour steps.

    python tools/render_event_horizon.py        (about a minute; EH_OUT overrides the output file)"""
import math
import os

import render_blackhole as B

B.CX, B.CY = 160.0, 110.0
B.ELEV = math.radians(8.0)
B.SE, B.CE = math.sin(B.ELEV), math.cos(B.ELEV)
B.SHADOW_PX = 25.0
B.R_OUT = 21.0
B.FPX = B.SHADOW_PX / math.tan(B.ALPHA_C)
B.ALPHA_MAX = math.atan(math.hypot(B.CX, max(B.CY, B.H - B.CY)) / B.FPX) * 1.02
B.ALPHA_IDX = (B.NA - 1) / B.ALPHA_MAX
B.NG, B.NPH = 5, 40
B.EXPO = 6.0


def disk_colour(g, p):
    x = 2.0 * math.pi * p / B.NPH
    m = 0.20 * math.sin(x) + 0.11 * math.sin(2 * x + 1.7) + 0.07 * math.sin(3 * x + 4.0)      # uneven streaks, not even waves
    r, gg, b = B.ramp(B.group_t(g))
    k = 1.0 + m
    return tuple(max(0, min(255, int(round(v)))) for v in (r * k, gg * k * (1 + 0.10 * m), b * k * (1 + 0.25 * m)))


def phase(az, r):
    clump = 0.16 * math.sin(5 * az + 1.3 * r) * math.sin(3 * az - 0.8 * r) + 0.07 * math.sin(11 * az + 2.9 * r)
    return int(round(B.NPH * (2.0 * az / (2 * math.pi) + 0.24 * r + clump))) % B.NPH


def zone(x, y):
    """1 where letters go: the top 64 rows (row of text and clock), the last rows, and the far left above the disk."""
    z = max(0.0, 1.0 - max(0.0, y - 62.0) / 14.0, 1.0 - max(0.0, 147.0 - y) / 14.0)
    left = min(1.0, max(0.0, 1.0 - (x - 66.0) / 18.0)) * min(1.0, max(0.0, 1.0 - (y - 94.0) / 8.0))
    return min(1.0, max(z, left))


B.disk_colour, B.phase, B.zone = disk_colour, phase, zone

if __name__ == "__main__":
    os.environ["BH_OUT"] = os.environ.get("EH_OUT") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app",
                                                                      "openzoom_app", "assets", "eventhorizon.png")
    B.main()
