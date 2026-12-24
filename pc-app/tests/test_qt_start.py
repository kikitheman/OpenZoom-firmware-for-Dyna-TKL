"""Which window a start of the app opens, and that the present one asks before it quits during a screen write. The whole program (openzoom_qt.main) with the
stand-in keyboard, in a process of its own."""
import os
import subprocess
import sys

import pytest

pytest.importorskip("PySide6")
APP = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
RUN = r'''
import sys
sys.path.insert(0, %r)
from PySide6.QtCore import QObject, QTimer
from openzoom_qt import main, shell as S, updatebridge as U
from openzoom_app import tray
tray.Tray.start = lambda self: False            # no icon beside the clock while testing
attach = S.Shell.attach

def after(self, win):
    attach(self, win)
    asks = lambda: [o for o in win.findChildren(QObject) if o.property("title") == "Quit while writing?" and o.property("opened")]
    bench = "bench" in self.app.property("ozFile")

    def look():
        print("window:", win.title(), "| keyboard in the middle:", bench)
        if "--old" in sys.argv:
            return self.confirmedQuit()
        self._writing = lambda: True
        self.quit_app()
        QTimer.singleShot(400, answer)

    def answer():
        a = asks()
        print("asks:", len(a), "| still running:", not self.quitting)
        self.stopWritingAndQuit()
        print("quits after the yes:", self.quitting)
    QTimer.singleShot(1200, look)
from PySide6.QtQml import QQmlApplicationEngine
load = QQmlApplicationEngine.load
def loaded(self, url):
    from PySide6.QtCore import QCoreApplication
    QCoreApplication.instance().setProperty("ozFile", url.toString())
    load(self, url)
QQmlApplicationEngine.load = loaded
S.Shell.attach = after
sys.exit(main.main())
''' % APP


def start(tmp_path, *args):
    env = dict(os.environ, OZ_PRETEND="quiet", QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software", APPDATA=str(tmp_path), PYTHONUTF8="1")
    env.pop("OZ_OLD", None)
    r = subprocess.run([sys.executable, "-c", RUN, *args], capture_output=True, text=True, encoding="utf-8", timeout=90, env=env, cwd=APP)
    assert r.returncode == 0 and "QML:" not in r.stdout, r.stdout + r.stderr
    return r.stdout


def test_a_plain_start_opens_the_present_window_and_it_asks_before_quitting(tmp_path):
    out = start(tmp_path)
    assert "old window" not in out and "keyboard in the middle: True" in out
    assert "asks: 1 | still running: True" in out and "quits after the yes: True" in out


def test_the_deprecated_window_still_opens_and_says_so(tmp_path):
    out = start(tmp_path, "--old")
    assert "no longer developed" in out and "deprecated" in out and "keyboard in the middle: False" in out


def test_which_window():
    from openzoom_qt.main import old_window
    assert old_window(["x", "--old"]) and not old_window(["x"]) and not old_window(["x", "--next", "--minimized"])
