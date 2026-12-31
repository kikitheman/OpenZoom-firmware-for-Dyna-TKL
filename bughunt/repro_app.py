"""Reproductions of the app-side findings against a fake keyboard. Run from the repo root:
    QT_QPA_PLATFORM=offscreen python bughunt/repro_app.py
Uses a temporary settings folder; no device is opened."""
import os
import sys
import tempfile

tmp = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = os.environ["APPDATA"] = tmp
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app")
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]

from openzoom_app import appprofiles as AP, macros as M, via as V  # noqa: E402
from fakevia import FakeVia  # noqa: E402


class Kb(FakeVia):
    appmap = []

    def appmap_set(self, entries):
        self.appmap = list(entries)


def stale_appmap_and_light():
    kb = Kb()
    base = kb.read_keymap(4)[0]
    src = V.keycode_name(base[0][0])
    cfg = {"enabled": True, "profiles": [{"name": "g", "exe": "game.exe", "rules": [{"src": src, "dst": "Z"}],
                                          "light": {"on": True, "effect": 1, "hue": 200, "sat": 255, "brightness": 255}}]}
    AP.save(cfg)
    own = kb.rgb_get()
    front = ["game.exe"]
    e = AP.Engine(lambda: (kb, kb.km), foreground=lambda: front[0])
    e.tick()
    n = len(kb.appmap)
    if not n:
        print("   rule errors:", e.errors)
    # the app is killed here; it is started again with another program in front
    front[0] = "explorer.exe"
    e2 = AP.Engine(lambda: (kb, kb.km), foreground=lambda: front[0])
    for _ in range(5):
        e2.tick()
    print("A1 replacements on the keyboard: before kill %d, after restart %d (expected 0)" % (n, len(kb.appmap)))
    front[0] = "game.exe"
    e2.tick()
    front[0] = "explorer.exe"
    e2.tick()
    print("A2 hue: own %d, after restart + leaving the program %d (expected %d)" % (own["hue"], kb.rgb_get()["hue"], own["hue"]))


class Unplugged(Kb):
    """The cable comes out after `left` blocks of macros."""
    left = 1

    def __init__(self):
        super().__init__()
        self.macro = bytearray(1024)

    def macro_write(self, old, new):
        def x(cmd, hi, lo, n, *blk):
            if not self.left:
                raise V.TransportError("unplugged")
            self.left -= 1
            self.macro[(hi << 8) | lo:((hi << 8) | lo) + n] = bytes(blk)
        real = V.Via.__new__(V.Via)
        real._x = x
        V.Via.macro_write(real, old, new)


def torn_macros():
    kb = Unplugged()
    old = M.pack(["type " + "a" * 40, "type git status"] + [""] * (V.MACRO_COUNT - 2), 1024)
    new = M.pack(["type " + "b" * 40, "type git status"] + [""] * (V.MACRO_COUNT - 2), 1024)
    kb.macro = bytearray(old)
    try:
        kb.macro_write(old, new)
    except V.TransportError:
        pass
    print("A3 last byte after a torn write: %d (0 = the keyboard still plays it)" % kb.macro[-1])
    print("   macros now:", M.unpack(bytes(kb.macro), 4))
    print("   wanted old:", M.unpack(old, 4), " or new:", M.unpack(new, 4))


stale_appmap_and_light()
torn_macros()


def layer_light_save_race():
    import time
    from PySide6.QtCore import QCoreApplication
    from openzoom_qt.kbdbridge import KeyboardBridge

    class Slow(Kb):
        kept = None

        def layerlight_set(self, n, d):
            time.sleep(0.1)
            super().layerlight_set(n, d)

        def tool_save(self):
            self.kept = [dict(x) for x in self.ll]

    app = QCoreApplication.instance() or QCoreApplication([])
    k = KeyboardBridge()
    kb = Slow()
    k.via, k._connected = kb, True
    k.setLayerLight(1, "on", True)
    k.setLayerLight(2, "on", True)      # waits behind the first write
    k.saveSettings()                    # "Save" while it waits
    end = time.time() + 2
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)
    print("A4 app thinks saved:", [d["on"] for d in k.ll_kept], " keyboard's memory holds:", [d["on"] for d in kb.kept])
    k._ex.shutdown()


layer_light_save_race()


def damaged_settings():
    from openzoom_app import settings
    settings.save({"app_profiles": {"enabled": True, "profiles": []}, "theme": "dark"})
    open(settings.path(), "w").write('{"theme": "da')      # cut short (power loss, a sync program)
    settings.update(last_page="keys")
    print("A5 settings after one change to a damaged file:", settings.load())


damaged_settings()
