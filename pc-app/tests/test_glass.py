# SPDX-License-Identifier: GPL-3.0-or-later
"""The Glass style: its background picture stays calm enough for the app's text with every accent colour, and the setting is safe."""
import re

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QPointF, Qt                             # noqa: E402
from PySide6.QtGui import QColor                                   # noqa: E402
from PySide6.QtTest import QTest                                   # noqa: E402
from test_qt_preview import QML, app, window, pump                 # noqa: E402,F401
from test_qt_ux import connected, item                             # noqa: E402
from openzoom_app import settings, theme                           # noqa: E402
from openzoom_qt import backdrop as B                              # noqa: E402
from openzoom_qt.backend import DARK_ACCENTS, QUIET                # noqa: E402

THEME = open(QML + "/Theme.qml", encoding="utf-8").read()


def contrast(a, b):
    a, b = sorted((a, b), reverse=True)
    return (a + .05) / (b + .05)


@pytest.mark.parametrize("light", [True, False])
def test_text_is_readable_on_every_background(app, light):          # noqa: F811
    inks = []
    for name in ("fg", "dim", "good", "warn", "bad"):
        m = re.search(r'color %s: glass \? \(light \? "(#\w{6})" : "(#\w{6})"\)' % name, THEME)
        inks.append((name, B.brightness(QColor(m.group(1 if light else 2)))))
    sheet = int(re.search(r'color card: light \? "#(\w\w)ffffff" : "#(\w\w)ffffff"', THEME).group(1 if light else 2), 16) / 255
    for accent in [c if light else DARK_ACCENTS[c] for _n, c in QUIET] + [c for _n, c in theme.ACCENTS] + ["#ffff00", "#0000ff", "#808080"]:
        img = B.picture(light, accent)
        seen = [img.pixelColor(x, y) for x in range(5, B.W, 97) for y in range(5, B.H, 89)]
        worst = (min if light else max)(seen, key=B.brightness)
        on_sheet = QColor.fromRgbF(*(v * (1 - sheet) + sheet for v in (worst.redF(), worst.greenF(), worst.blueF())))
        for name, ink in inks:
            assert contrast(ink, B.brightness(worst)) >= 4.5, (accent, name, "picture")
            assert contrast(ink, B.brightness(on_sheet)) >= 4.5, (accent, name, "sheet")


def test_style_setting(app, window):                                # noqa: F811
    win, backend, warnings = window
    assert settings.sanitize("style", "glass") == "glass" and settings.sanitize("style", "x") == "flat" and settings.sanitize("style", 3) == "flat"
    assert backend.glass is False
    backend.set("style", "glass")
    pump(app, .1)
    assert backend.glass is True and settings.get("style") == "glass"
    backend.set("style", "flat")
    pump(app, .1)
    assert backend.glass is False and not warnings


def test_a_second_click_closes_a_list(app, window):                 # noqa: F811
    """It used to close when the button went down and open again when it came up."""
    win, backend, warnings = window
    connected(app, backend)
    backend.nav.go("keymap")
    pump(app, .3)
    field = item(win, "category")
    at = field.mapToScene(QPointF(20, 15)).toPoint()

    for expected in (True, False, True):
        QTest.mouseClick(win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
        pump(app, .3)
        assert field.property("listOpen") is expected
    backend.nav.go("speed")                                         # leaving the page takes its list along
    pump(app, .4)
    assert field.property("listOpen") is False and not warnings
