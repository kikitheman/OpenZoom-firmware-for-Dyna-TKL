# SPDX-License-Identifier: GPL-3.0-or-later
"""Is every bridge call and app setting that the app's pages use named in docs/ux-redesign.md, and does the new window (qml/bench)
use all of them too? Prints what is missing."""
import glob
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "pc-app"))
from openzoom_app import settings  # noqa: E402

doc = open(os.path.join(ROOT, "docs", "ux-redesign.md"), encoding="utf-8").read()
qml = "\n".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(ROOT, "pc-app", "openzoom_qt", "qml", "*.qml")))
# the short names some panels give a bridge
short = {"services.smart": "smart", "sm": "smart", "p.sm": "smart", "p.g": "games", "g": "games", "p.b": "battery", "b": "battery"}
owners = "kbd|backend|themeModel|gifModel|updater|services\\.smart|services|shell|p\\.sm|sm|p\\.g|p\\.b"
calls = {"%s.%s" % (short.get(o, o), f) for o, f in re.findall(r"(?<![\w.])(%s)\.(\w+)\(" % owners, qml)}
# plumbing, not something a person sets or presses
calls -= {"backend.get", "backend.startPage", "backend.rememberPage", "shell.closeToTray", "shell.hideToTray", "shell.quit_app", "shell.show_window", "shell.stopWritingAndQuit",
          "themeModel.get", "themeModel.spot", "themeModel.fontLabel", "themeModel.fontPath", "themeModel.layoutValues", "themeModel.spectrumSetNow", "themeModel.sysSetNow", "themeModel.nowSetNow",
          "themeModel.notificationShowIndex", "themeModel.screenFontIndex", "themeModel.screenFontLabel", "themeModel.qualityIndex"}
keys = set(re.findall(r'(?:key: |backend\.set\()"(\w+)"', qml)) & set(settings.DEFAULTS)
missing = sorted(c for c in calls if "`%s`" % c not in doc) + sorted(k for k in keys if "`%s`" % k not in doc)
named = {n for n in re.findall(r"`((?:kbd|backend|themeModel|gifModel|updater|services|smart|games|battery|shell)\.\w+)`", doc)}
print("%d calls and %d settings in the pages; missing in the document: %s" % (len(calls), len(keys), ", ".join(missing) or "none"))
src = "\n".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(ROOT, "pc-app", "openzoom_qt", "*.py")))
gone = sorted(n for n in named if not re.search(r"\b%s\b" % n.split(".")[1], src))
print("named in the document but not in the code: %s" % (", ".join(gone) or "none"))
# ---- the new window
bench = "\n".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(ROOT, "pc-app", "openzoom_qt", "qml", "bench", "*.qml")) if not f.endswith("Gallery.qml"))
other = {"kbd.assign": "board.write", "kbd.assignCombo": "board.write", "kbd.describe": "board.about", "kbd.changes": "board.changes", "kbd.categoryNames": "board.jobs", "kbd.codes": "board.jobs",
         "kbd.perkeyKeys": "board.leds", "kbd.perkeyUnderglow": "board.caseLights", "kbd.ledCount": "board.everyLight", "kbd.hexColour": "board.light", "kbd.rgbValue": "board.light"}      # done by its own bridge now
lost = sorted(c for c in calls if not re.search(r"\.%s\b" % c.split(".")[1], bench) and other.get(c, "-") not in bench) + sorted(k for k in keys if '"%s"' % k not in bench)
print("in today's pages but not in the new window: %s" % (", ".join(lost) or "none"))
sys.exit(bool(missing or gone or lost))
