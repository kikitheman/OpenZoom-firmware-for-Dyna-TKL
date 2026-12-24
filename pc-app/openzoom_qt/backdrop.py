# SPDX-License-Identifier: GPL-3.0-or-later
"""The soft colour picture behind the Glass style: image://backdrop/<light|dark>/<rrggbb>. Drawn from the accent colour, no picture
file. It holds no detail, so see-through parts over it look frosted without any blur work."""
import random

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QRadialGradient
from PySide6.QtQuick import QQuickImageProvider

W, H = 1600, 1000
# place (part of the width, height), size (part of the width), turn of the hue from the accent, strength
SPOTS = ((0.05, 0.00, 0.62, 0, 1.0), (0.95, 0.08, 0.55, 42, 0.75), (0.62, 0.62, 0.50, -18, 0.55), (0.02, 0.98, 0.50, 58, 0.65), (1.00, 1.00, 0.55, -38, 0.75))
_grain = None


def grain():
    """A fine grain: hides the steps that a very slow change of colour shows on an 8-bit screen."""
    global _grain
    if _grain is None:
        r, n = random.Random(7), 128
        data = b"".join(bytes((v, v, v, 5)) for v in (r.choice((0, 5)) for _ in range(n * n)))     # premultiplied: black or white, 2 %
        _grain = QImage(data, n, n, n * 4, QImage.Format.Format_ARGB32_Premultiplied).copy()
    return _grain


def brightness(c):
    """How bright the eye sees a colour, 0..1 (the measure behind contrast ratios)."""
    r, g, b = ((x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4) for x in (c.redF(), c.greenF(), c.blueF()))
    return .2126 * r + .7152 * g + .0722 * b


def spot(hue, sat, light):
    """A colour for one spot. Yellow looks far brighter than blue: each is moved to where the app's text stays readable on it."""
    v = 0.74 if light else 0.29
    while True:
        c = QColor.fromHslF((hue % 360) / 360, sat, v)
        if (brightness(c) >= 0.58) if light else (brightness(c) <= 0.036):
            return c
        v += 0.01 if light else -0.01


def picture(light, accent):
    base = QColor(accent) if QColor.isValidColorName(accent) else QColor("#43636d")
    hue, sat = max(0, base.hslHue()), min(1.0, max(0.25, base.hslSaturationF()))
    img = QImage(W, H, QImage.Format.Format_RGB32)
    img.fill(QColor("#e3e9f1" if light else "#0b1017"))
    p = QPainter(img)
    for x, y, size, turn, power in SPOTS:
        c = spot(hue + turn, sat * (0.72 if light else 0.62), light)
        g = QRadialGradient(QPointF(x * W, y * H), size * W)
        for at, a in ((0.0, 0.85), (0.25, 0.70), (0.5, 0.40), (0.75, 0.13), (1.0, 0.0)):
            c.setAlphaF(a * power)
            g.setColorAt(at, c)
        p.fillRect(img.rect(), QBrush(g))
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
    p.fillRect(img.rect(), QBrush(grain()))
    p.end()
    return img


class BackdropProvider(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)

    def requestImage(self, name, size, wanted):
        look, _, accent = name.partition("/")
        img = picture(look == "light", "#" + accent)
        if wanted.width() > 0 and wanted.height() > 0:
            img = img.scaled(wanted, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        size.setWidth(img.width())
        size.setHeight(img.height())
        return img
