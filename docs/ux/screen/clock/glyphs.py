# SPDX-License-Identifier: GPL-3.0-or-later
"""Figures and signs for the clock themes, all our own drawings: centre lines, drawn over with a pen."""
import math
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from make_options import (QPainterPath, QPainterPathStroker, QPointF, QRectF, Qt, QTransform, circle, poly, rounded, words, width)      # noqa: E402,F401

K = .5523                                          # a quarter circle as a curve


def pen(line, w, thin=None, angle=0, cap="round", join="round"):
    """A line drawn with a pen. thin = a flat nib, w wide and `thin` high, turned by angle: a circle seen through a skewed glass."""
    thin = thin or w
    t = QTransform(); t.rotate(angle); t.scale(w, thin)
    s = QPainterPathStroker(); s.setWidth(1); s.setCurveThreshold(.002)
    s.setCapStyle({"round": Qt.PenCapStyle.RoundCap, "flat": Qt.PenCapStyle.FlatCap}[cap])
    s.setJoinStyle({"round": Qt.PenJoinStyle.RoundJoin, "miter": Qt.PenJoinStyle.MiterJoin}[join])
    back, ok = t.inverted()
    big = QTransform.fromScale(100, 100)           # Qt simplifies better in large numbers
    s.setWidth(100)
    return (t * QTransform()).map(QTransform.fromScale(.01, .01).map(s.createStroke((back * big).map(line)).simplified()))


def oval(x0, y0, x1, y1, k=K):
    """An oval; k above .55 makes it squarer."""
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    p = QPainterPath(QPointF(cx, y0))
    p.cubicTo(cx + rx * k, y0, x1, cy - ry * k, x1, cy); p.cubicTo(x1, cy + ry * k, cx + rx * k, y1, cx, y1)
    p.cubicTo(cx - rx * k, y1, x0, cy + ry * k, x0, cy); p.cubicTo(x0, cy - ry * k, cx - rx * k, y0, cx, y0)
    p.closeSubpath()
    return p


def line(*pts):
    p = QPainterPath(QPointF(*pts[0]))
    for a in pts[1:]:
        p.lineTo(*a) if len(a) == 2 else p.cubicTo(*a)
    return p


def join(*ps):
    out = QPainterPath()
    for p in ps:
        out = out.united(p)
    return out


def moved(p, x, y, k=1):
    return QTransform(k, 0, 0, k, x, y).map(p)


# ------------------------------------------------------------ one cutter: every line one width, round ends (Milled)
def cutter(d, w, h, t, k=.72):
    a, b, c, e = t / 2, t / 2, w - t / 2, h - t / 2
    if d == "0":
        return pen(oval(a, b, c, e, k), t)
    if d == "1":
        x = w * .62
        return pen(line((x - w * .40, b + h * .20), (x, b), (x, e)), t)
    if d == "9":
        m = b + (e - b) * .60
        return join(pen(oval(a, b, c, m, .64), t), pen(line((c, (b + m) / 2), (c, e - (c - a) * .62), (c, e - (c - a) * .18, c - (c - a) * .25, e, (a + c) / 2, e), (a + (c - a) * .22, e, a + (c - a) * .08, e - h * .05, a + (c - a) * .02, e - h * .10)), t))
    raise ValueError(d)


# ------------------------------------------------------------ a flat nib: small figures and capital figures (Lower case)
def bowl(x0, y0, x1, y1, w, thin):
    """An oval with thick sides and thin top and foot."""
    return oval(x0, y0, x1, y1, .57).subtracted(oval(x0 + w, y0 + thin, x1 - w, y1 - thin, .60))


def nib(d, x, capital, w, thin, big=1.5):
    """Baseline at 0, x = the height of small figures; the capitals are `big` times as high. -> (outline, advance)"""
    a, b = w / 2, thin / 2
    H = x * big if capital else x
    if d == "0":
        W = x * (1.02 if capital else 1.06)
        return bowl(0, -H, W, 0, w, thin), W
    if d == "1":
        W = x * .62
        c = W * .54
        stem = QPainterPath(); stem.addRect(QRectF(c - w * .46, -H + b, w * .92, H - b))
        foot = QPainterPath(); foot.addRect(QRectF(c - x * .27, -thin, x * .54, thin))
        flag = poly((c - w * .46, -H), (c + w * .46, -H), (c + w * .46, -H + thin), (c - w * .46, -H + x * .20), (c - x * .30, -H + x * .24), (c - x * .30, -H + x * .24 - thin * .8))
        return join(stem, foot, flag), W
    if d == "9":
        W = x * (1.0 if capital else .98)
        top, low = (-H + b, -H * .40) if capital else (-x + b, -x * .06)
        end = -b if capital else x * .46
        r = W - a
        tail = line((r, (top + low) / 2), (r, low + (end - low) * .45, W * .66, end - x * .10, W * .20, end))
        return join(bowl(0, top - b, W, low + b, w, thin), pen(tail, w, thin)), W
    if d == ":":
        W = x * .40
        r = w * .44
        return join(circle(W / 2, -r, r), circle(W / 2, -x + r, r)), W
    raise ValueError(d)


# ------------------------------------------------------------ cut with a knife and a compass (Overprint)
def block(d, w, h, t):
    if d == "0":
        o = rounded(0, 0, w, h, w / 2)
        return o.subtracted(rounded(t, t, w - 2 * t, h - 2 * t, (w - 2 * t) / 2))
    if d == "1":
        return poly((w * .5 - t * .1, 0), (w * .5 + t * .9, 0), (w * .5 + t * .9, h), (w * .5 - t * .1, h), (w * .5 - t * .1, t), (0, t), (0, t * .55))
    if d == "9":
        r = w / 2
        leg = poly((w - t, r), (w, r), (w, h), (w - t, h))
        return circle(r, r, r).subtracted(circle(r, r, r - t)).united(leg)
    raise ValueError(d)


# ------------------------------------------------------------ signs, in a box of 24 x 24
def bluetooth(t=2.6):
    return pen(line((5.5, 6.6), (18, 17.2), (12, 22.6), (12, 1.4), (18, 6.8), (5.5, 17.4)), t)


def cloud_sign(t=0):
    """A cloud with a flat foot, 30 x 20."""
    p = rounded(0, 8.6, 30, 11.4, 5.7).united(circle(11.4, 8.4, 7.4)).united(circle(20.8, 9.6, 5.6))
    if not t:
        return p
    s = QPainterPathStroker(); s.setWidth(t * 2)
    return p.subtracted(p.intersected(s.createStroke(p)))


def diamond(cx, cy, rx, ry=None):
    ry = ry or rx
    return poly((cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy))
