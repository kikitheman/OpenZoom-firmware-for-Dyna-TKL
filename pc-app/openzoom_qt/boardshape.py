# SPDX-License-Identifier: GPL-3.0-or-later
"""Where every key really is on the Zoom TKL Dyna, in key widths (19.05 mm) from the top left corner of Esc. The keys keep the numbers
of openzoom_app/kbd_layout.py, which reading and writing use; only the places differ. Measured: hardware/he-pcb/scripts/keys.py."""
from openzoom_app import kbd_layout

SIZE = (18.25, 6.25)                       # the field of keys; the case is 18.71 x 7.30 and starts 0.23, 0.50 before it
CASE = (18.71, 7.30, 0.23, 0.50)
TOP = (0, 1.25, 2.25, 3.25, 4.25, 5.5, 6.5, 7.5, 8.5, 9.75, 10.75, 11.75, 12.75, 14, 15.25, 16.25, 17.25)
BOTTOM = {(5, 0): (0, 1.5), (5, 1): (1.5, 1), (5, 2): (2.5, 1.5), (5, 3): (4, 3), (5, 6): (7, 1), (5, 7): (8, 3), (5, 9): (11, 1.5), (5, 11): (12.5, 1), (5, 12): (13.5, 1.5)}
WELLS = ((0, 0, 1, 1), (1.25, 0, 4, 1), (5.5, 0, 4, 1), (9.75, 0, 4, 1), (14, 0, 1, 1), (0, 1.25, 15, 5), (15.25, 1.25, 3, 2), (16.25, 4.25, 1, 1), (15.25, 5.25, 3, 1))
UNDER_SCREEN, UNDER_KNOB = ((0, 14), (0, 15)), ((3, 14),)          # switches the screen and the knob cover
LIGHT_CAPS = {(0, c) for c in (1, 2, 3, 4, 9, 10, 11, 12)} | {(1, c) for c in range(1, 13)} | {(2, c) for c in range(1, 13)} | {(3, c) for c in range(1, 12)} | {(4, c) for c in range(2, 12)} | {(5, c) for c in (3, 6, 7)}


def place(options=None, encoders=True, screen=True, knob=True):
    """[{i, cells, x, y, w, h, kind, dark}]: every key that can be reached with this screen and knob; i = its number in kbd_layout.build()."""
    built = kbd_layout.build(options=options or {}, encoders=encoders)
    top = {id(k): x for k, x in zip(sorted((k for k in built if k.kind == "key" and k.y == 0), key=lambda k: k.x), TOP)}
    out = []
    for i, k in enumerate(built):
        cell, y = k.cells[0], k.y - 0.25 if k.y else 0.0
        x, w = k.x, k.w
        if k.kind != "key":
            x, y, w = TOP[-1], 0.0, 1.0
        elif k.y == 0:
            x = top[id(k)]
        elif cell in BOTTOM:
            x, w = BOTTOM[cell]
            if len(k.cells) == 3:
                w = 7
        elif k.x > 15:                     # the block on the right: three columns
            x = 15.25 + min(2, max(0, round((k.x - 15.47) / 1.015)))
        if (screen and cell in UNDER_SCREEN) or (knob and cell in UNDER_KNOB) or (k.kind != "key" and not knob):
            continue
        out.append({"i": i, "cells": k.cells, "x": float(x), "y": float(y), "w": float(w), "h": float(k.h if k.kind == "key" else 1), "kind": k.kind, "dark": cell not in LIGHT_CAPS})
    return out
