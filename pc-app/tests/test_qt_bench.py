# SPDX-License-Identifier: GPL-3.0-or-later
"""The new window (qml/bench) with the stand-in keyboard: one process of its own, because the app's window and settings are global."""
import json
import os
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
RUN = r'''
import json, os, sys, time
sys.path[:0] = [%(app)r, %(here)r]
import pretend; pretend.isolate(); S = pretend.state
from PySide6.QtCore import Qt, QMetaObject, QObject, QUrl
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
QQuickStyle.setStyle("Basic"); app = QGuiApplication([])
from openzoom_qt import main as M
from openzoom_qt.backend import Backend
from openzoom_qt.themebridge import ThemeBridge, PreviewProvider
from openzoom_qt.backdrop import BackdropProvider
from openzoom_qt.fontnames import FontNameProvider
from openzoom_qt.kbdbridge import KeyboardBridge
from openzoom_qt.uxbridge import register as ux
from openzoom_qt.updatebridge import register as upd
from openzoom_qt.services import Services
from openzoom_qt.shell import Shell
from openzoom_qt.gifbridge import GifBridge, GifProvider
ThemeBridge._autostart = lambda self: None
out, said = {}, []
e = QQmlApplicationEngine(); e.warnings.connect(lambda ws: said.extend(w.toString() for w in ws)); e.addImportPath(os.path.join(%(app)r, "openzoom_qt", "qml"))
c = e.rootContext(); b = Backend(); t = ThemeBridge(); k = KeyboardBridge(); b.attach_keyboard(k); t.kbd = k; k.themeFrames = t.lightFrames
for n, o in (("backend", b), ("themeModel", t), ("kbd", k)): c.setContextProperty(n, o)
e.addImageProvider("themepreview", PreviewProvider(t)); e.addImageProvider("fontname", FontNameProvider(t)); e.addImageProvider("backdrop", BackdropProvider())
nav, reach, sync = ux(e, b, k); u = upd(e, b, k); s = Services(b, k, foreground=lambda: "code.exe", start=False); c.setContextProperty("services", s)
sh = Shell(app, s); c.setContextProperty("shell", sh); g = GifBridge(); c.setContextProperty("gifModel", g); e.addImageProvider("gifframe", GifProvider(g))
board = M.register_bench(app, e, k); k.open_fn = S.open; S.kbd = k
S._d["plugged"] = False
e.load(QUrl.fromLocalFile(os.path.join(%(app)r, "openzoom_qt", "qml", "bench", "Bench.qml"))); w = e.rootObjects()[0]; w.show()
def walk(o):
    yield o
    for q in o.childItems(): yield from walk(q)
item = lambda n: next(o for o in walk(w.contentItem()) if o.objectName() == n)
def until(f, s=4):
    end = time.monotonic() + s
    while time.monotonic() < end and not f(): app.processEvents(); time.sleep(.002)
    return bool(f())
def rest(s=.35):
    until(lambda: False, s)
pages = [o for o in walk(w.contentItem()) if o.property("making") is not None]; most = []; until(lambda: (time.sleep(.1), most.append(sum(o.property("making") for o in pages)))[1], 5); out["pages made at a time"] = [len(pages) > 20, max(most)]
rest(); out["none"] = board.link; out["none says"] = board.linkSays["title"]
S.set("plugged", True); out["on"] = until(lambda: board.link == "on")
three = next(o for o in w.findChildren(QObject) if o.objectName() == "trio"); lamps = lambda: [round(three.property(n), 2) for n in "abc"]
rest(.7); out["lamps at rest"] = lamps(); S.set("delay", 150); k.setRgb("brightness", 40); rest(.2); out["trying a light"] = k.saving
seen = []; k.saveLighting(); out["saving"] = k.saving; until(lambda: seen.append(lamps()) or not (k.saving or three.property("playing")), 6); S.set("delay", 0)
out["lamps while saving"] = [min(x[0] for x in seen), any(x[1] > x[0] + .3 for x in seen), all(x[0] == x[2] for x in seen)]; rest(.6); out["lamps after"] = [lamps(), k.saving, three.property("flash")]
S.set("refuse", True); k.saveLighting(); until(lambda: not k.saving); out["refused save ends"] = not k.saving; S.set("refuse", False); rest(.8)
seen = []; k.connect(); until(lambda: seen.append(lamps()) or (len(seen) > 20 and not k.busy and not three.property("search"))); out["lamps while connecting"] = [max(x[i] for x in seen) for i in range(3)] + [min(x[i] for x in seen) for i in range(3)]; rest(.7); out["lamps connected"] = lamps()
key = lambda n: next(r[0] for r in board._rows if r[12].startswith(n)); kb = item("board"); caps, q = key("Caps Lock"), key("Q")
S.set("delay", 300); board.write(0, caps, 0xE0); out["shown at once"] = [board.code(0, caps), S.via.km[0][3][0]]
out["written"] = until(lambda: S.via.km[0][3][0] == 0xE0); until(lambda: not board._ahead); S.set("delay", 0)
was = board.code(0, q); S.set("refuse", True); board.write(0, q, 5); out["refused goes back"] = until(lambda: board.code(0, q) == was); S.set("refuse", False)
# a refused change on another layer, an accepted one elsewhere after it: the page shows the refused one and Try again sends that one
up = board.code(1, q); S.set("refuse", True); board.write(1, q, 6); until(lambda: board.refusedLayer() == 1); S.set("refuse", False); out["layer of the refused"] = board.layer; keep = board.code(0, caps); board.write(0, caps, 7); until(lambda: not board._ahead)
QMetaObject.invokeMethod(item("again"), "click"); out["try again"] = until(lambda: not board._ahead and board.code(1, q) == 6) and board.code(0, caps) == 7
board.write(1, q, up); board.write(0, caps, keep); until(lambda: not board._ahead); board.layer = 0; rest(.1)
out["found"] = sum(h.count("1") for h in board.found("volume")); out["nothing found"] = "1" in "".join(board.found("xyzzy"))
rest(); QTest.keyClick(w, Qt.Key_Right); QTest.keyClick(w, Qt.Key_Down); rest(.1); out["arrows chose"] = kb.property("sel") >= 0
QTest.keyClick(w, Qt.Key_Tab); rest(.1); out["tab moves on"] = w.activeFocusItem() is not None and w.activeFocusItem().objectName() != "board"
menus = []
for n in ("prefMenu",):
    m = item(n); QMetaObject.invokeMethod(m, "click"); rest(.3); pop = next(o for o in m.findChildren(QObject) if o.metaObject().className().startswith("Rare")); menus.append([pop.property("height"), len(pop.property("pages").toVariant() if hasattr(pop.property("pages"), "toVariant") else pop.property("pages"))]); QMetaObject.invokeMethod(pop, "close"); rest(.2)
out["menus"] = menus; QMetaObject.invokeMethod(item("keyboardWord"), "click"); rest(.2); out["the link word goes to"] = nav.page; nav.go("keymap"); rest(.2); out["lamps on the keyboard"] = [S.via.lamp_log[:2], sorted(set(S.via.lamp_log[2:]))]
be = item("keysBench")
for p in ("shape", "changes", "jobs"): be.setProperty("pane", p); rest(.2)
b.set("animations", False); rest(.1); k.setOption("split_space", True); rest(.1); b.set("animations", True); k.setOption("split_space", False); rest(.6)
be.setProperty("pane", "shape"); rest(.5)
flips = [o for o in walk(be) if o.metaObject().className().startswith("Flip")]
out["knobs in place"] = [round(kn.x(), 1) for f in flips for kn in [n for n in walk(f) if n.width() == 18 and n.height() == 18][:1]]
out["ends"] = [bool(f.property("checked")) for f in flips]
was = t.preset; t.applyPreset("Synthwave"); rest(.8); n = t.revision; rest(.6); out["preview moves"] = [t.playing, t.revision - n > 3]; w.showMinimized(); rest(.2); n = t.revision; rest(.4); out["preview minimised"] = t.revision - n
w.showNormal(); rest(.4); out["preview back"] = t.revision - n > 0; w.hide(); rest(.2); n = t.revision; rest(.3); out["preview in the tray"] = t.revision - n; w.show(); t.applyPreset(was); rest(.5); n = t.revision; rest(.4); out["same picture again"] = t.revision - n; rest(.2)
nav.go("lights"); board.calm = True; board.linkChanged.emit(); rest(.5); out["effects"] = {}       # Windows asks for calm: the lights show the keyboard and move all the same
ground = lambda: [(round(o.opacity(), 2), round(o.x(), 1), round(o.y(), 1), o.property("color").name() if o.property("color") else "", o.property("source").toString() if o.property("source") else "") for l in walk(kb) if l.metaObject().className().startswith("KeyLight") for o in walk(l) if o.isVisible() and o.width() > 0 and o.opacity() > 0.02 and o is not l]
for n in range(13):
    k.setRgb("effect", n); k.setRgb("speed", 200); rest(.25); one = ground(); rest(.4); until(lambda: ground() != one, 0 if n in (0, 1, 8, 12) else 3); out["effects"][str(n)] = [len(one) > 0, ground() != one]
board.calm = False; board.linkChanged.emit(); k.setRgb("effect", 1); rest(.1)
out["pages"] = []
def there(p): return item("page_" + p).property("item") is not None
for p in [p["key"] for a in nav.sections for p in a["pages"]]: nav.go(p); out["pages"].append([p, p == "keymap" or until(lambda: there(p))]); rest(.08)
for p in [p["key"] for a in nav.sections for p in a["tabs"] if ":" in p["key"]]: nav.go(p); rest(.08)
for p, n in (("theme", 8), ("pages", 14), ("advanced", 4), ("updates", 2)):                         # every part of the long pages
    nav.go(p); until(lambda: there(p)); it = item("page_" + p).property("item")
    for i in range(n): it.setProperty("cur" if p == "pages" else "at", i); rest(.06)
nav.go("pages"); rest(.2); it = item("page_pages").property("item"); it.setProperty("cur", 10); rest(.3); sent = []; t._send_frames = lambda f: sent.extend(f); was = t.preset
out["menu look"] = [t.get("bp_menu")]; mk = item("menu_knob"); mk.forceActiveFocus(); QTest.keyClick(w, Qt.Key_Space); until(lambda: sent); out["menu look"] += [t.get("bp_menu"), mk.property("on"), item("menu_list").property("on"), [f[-3] & 0x18 for f in sent], t.preset == was]
sent.clear(); ic = item("icons_2"); ic.forceActiveFocus(); QTest.keyClick(w, Qt.Key_Space); until(lambda: sent); out["menu icons"] = [t.get("bp_icons"), ic.property("on"), item("icons_0").property("on"), mk.property("on"), [f[-3] & 0xF8 for f in sent], t.preset == was]
sent.clear(); lk = item("look_2"); lk.forceActiveFocus(); QTest.keyClick(w, Qt.Key_Space); until(lambda: sent); out["pages look"] = [t.get("bp_look"), lk.property("on"), item("look_1").property("on"), ic.property("on"), [f[-2] for f in sent], t.preset == was, t.state["page"] != "Status page"]
nav.go("games:steer"); it = item("page_games").property("item"); [(it.setProperty("at2", i), rest(.06)) for i in range(4)]
rng = lambda: k.rgbValue("hue"); x0 = rng(); [k.setRgb("hue", v) for v in (10, 20, 30, 40, 77)]; out["last of a drag"] = until(lambda: S.via.rgb["hue"] == 77)
S.set("refuse", True); k.setRgb("hue", 200); out["refused light goes back"] = until(lambda: rng() == 77); S.set("refuse", False); rest(.2)
nav.go("keymap"); rest(.2)
S.set("plugged", False); out["lost"] = until(lambda: board.link == "lost"); out["kept"] = board.code(0, caps)
S.set("plugged", True); out["back"] = until(lambda: board.link == "on")
gal = QQmlComponent(e); gal.setData(b'import QtQuick\nimport "file:///%(bench)s"\nGallery { width: 900; height: 900 }', QUrl()); one = gal.create(); out["gallery"] = [x.toString() for x in gal.errors()]
bits = QQmlComponent(e); bits.setData(b'import QtQuick\nimport "file:///%(bench)s"\nItem { width: 400; height: 300; z: 99; Num { objectName: "bitNum"; value: 7 } Tabs { objectName: "bitTabs"; y: 60; model: ["One", "Two"] } Dye { objectName: "bitDye"; y: 120; label: "bit" } }', QUrl()); few = bits.create(); few.setParentItem(w.contentItem())
num = next(o for o in walk(item("bitNum")) if o.property("acceptableInput") is not None); num.forceActiveFocus(); num.setProperty("text", ""); item("bitTabs").forceActiveFocus(); rest(.4)
out["emptied number"] = num.property("text"); out["focus ring"] = [o.property("on") for o in walk(item("bitTabs")) if o.property("gap") == 3 and o.property("on") is not None]
dye = item("bitDye"); dye.setProperty("colour", "#ff0000"); QMetaObject.invokeMethod(dye, "click"); rest(.4); pick = next(o for o in walk(w.contentItem()) if o.property("hue") is not None and o.property("sat") is not None and o.width() == 268); drift = []
for h in range(256): dye.setProperty("hh", QColor.fromHsvF(h / 256, 1, 1).hsvHueF()); drift += [h] if pick.property("hue") != h else []
out["hue drifts"] = drift; few.setParentItem(None)
# Milled, the clock in the screen firmware: in the list like a theme, but nothing is uploaded
from types import SimpleNamespace
from openzoom_app import oza
frames, was = [], (oza.theme_area, oza.delete_theme, t._run, t._with_lights)
gone = []
oza.theme_area = lambda l: 1; oza.delete_theme = lambda l: gone.append(1) or True
t._run = lambda job, text: job(SimpleNamespace(send=frames.append)); t._with_lights = lambda img, tr, up, radio=False: up() or ""
t.setState("page", "Status page"); t.set("bp_look", 0); t.applyPreset("Milled (built in)"); t.send()
out["milled"] = [t.presetNames[0] == t.preset, t.get("bp_look"), t.metal, len(gone), frames[-1][-2] if frames else None]
silver = t.image.copy(); seconds = t.get("seconds"); t.set("seconds", not seconds); t.set("bp_look", 2); t.refresh()
out["milled stays"] = [t.preset == "Milled (built in)", t.get("seconds") == seconds, t.metal, t.image != silver, t.exportThemeFile("x.ozt") == "", t.layoutList == []]
t.send(); out["gunmetal sent"] = [len(gone), frames[-1] != frames[0]]
t.applyPreset("Classic"); out["milled left"] = [t.milled, t.preset]
oza.theme_area, oza.delete_theme, t._run, t._with_lights = was
out["said"] = said; print("OUT" + json.dumps(out)); sys.stdout.flush(); os._exit(0)
'''


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    app = os.path.dirname(HERE)
    code = RUN % {"app": app, "here": HERE, "bench": os.path.join(app, "openzoom_qt", "qml", "bench").replace("\\", "/")}
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", OZ_PRETEND="quiet", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", timeout=120, env=env, cwd=str(tmp_path_factory.mktemp("bench")))
    line = next((l for l in r.stdout.splitlines() if l.startswith("OUT")), None)
    assert line, r.stdout[-2000:] + r.stderr[-3000:]
    return json.loads(line[3:])


def test_link_is_followed(out):
    assert out["none"] == "none" and out["none says"] == "Connect your keyboard"
    assert out["on"] and out["lost"] and out["back"]


def test_a_change_shows_at_once_and_a_refused_one_goes_back(out):
    now, on_keyboard = out["shown at once"]
    assert now == 0xE0 and on_keyboard != 0xE0
    assert out["written"] and out["refused goes back"] and out["kept"] == 0xE0


def test_try_again_sends_the_refused_change(out):
    assert out["layer of the refused"] == 1 and out["try again"]


def test_small_parts(out):
    assert out["emptied number"] == "7"                           # left empty: the old number again
    assert out["focus ring"] == [True]                            # on a row of words, for people without a mouse
    assert out["hue drifts"] == []                                # a colour that is taken up again stays the same


def test_light_follows_the_slider_and_goes_back_when_refused(out):
    assert out["last of a drag"] and out["refused light goes back"]


def test_three_lamps_tell_what_goes_on(out):
    assert out["lamps at rest"] == [1, 1, 1] and out["saving"] and not out["trying a light"]
    low, middle_first, alike = out["lamps while saving"]
    assert low < .2 and middle_first and alike and out["lamps after"] == [[1, 1, 1], False, 0] and out["refused save ends"]
    assert min(out["lamps while connecting"][:3]) > .8 and max(out["lamps while connecting"][3:]) < .2 and out["lamps connected"] == [1, 1, 1]


def test_the_lamps_on_the_keyboard_do_the_same(out):
    """The app says when it connects and when it saves; nothing is said for a light that is only tried."""
    assert out["lamps on the keyboard"] == [["connecting", "done"], ["connecting", "done", "saving"]]


def test_preview_moves_only_while_the_window_is_seen(out):
    assert out["preview moves"] == [True, True] and out["preview minimised"] == 0 and out["preview back"] and out["preview in the tray"] == 0
    assert out["same picture again"] <= 1                         # a theme that stands still: only the clock, once a second, redraws the window


def test_every_light_effect_shows_and_moves(out):
    e = out["effects"]
    assert e["0"] == [False, False] and e["1"] == [True, False]
    assert {n: v for n, v in e.items() if int(n) in (2, 3, 4, 5, 6, 7, 9, 10, 11) and v[1] is not True} == {}


def test_the_menu_shows_every_line(out):
    """All rare pages lie behind Preferences. A Popup of the templates has no height of its own: once the menu had only its first line."""
    assert out["menus"] == [[9 * 34 + 25, 9]] and out["the link word goes to"] == "connection"


def test_the_look_of_the_page_menu_goes_to_the_screen(out):
    """List at first; choosing the knob sends it (0x74, last byte: bits 3 and 4) and does not touch the theme."""
    assert out["menu look"] == [0, 1, True, False, [0x18], True]
    assert out["menu icons"] == [2, True, False, True, [0x58], True]


def test_the_look_of_the_pages_goes_to_the_screen(out):
    """Glass at first; Calm goes out in a byte of its own (0x82), changes nothing else, and the preview turns to a page it is for."""
    assert out["pages look"] == [2, True, False, True, [0x82], True, True]


def test_search(out):
    assert out["found"] >= 2 and not out["nothing found"]


def test_works_without_a_mouse(out):
    assert out["arrows chose"] and out["tab moves on"]


def test_switch_knobs_end_where_they_belong(out):
    """A spring that got absurd values once threw them out of the window."""
    assert out["ends"] and all(0 <= x <= 24 for x in out["knobs in place"])


def test_the_other_pages_are_made_one_at_a_time(out):
    """On a slow PC they piled up, and the page that was chosen came after them."""
    assert out["pages made at a time"] == [True, 1]


def test_every_page_opens_and_nothing_complains(out):
    assert len(out["pages"]) > 20 and [p for p, ok in out["pages"] if not ok] == []
    assert out["gallery"] == [] and out["said"] == []


def test_title_bar_colours():
    """Windows stores colours as blue, green, red; a line with transparency is laid on the bar first."""
    from PySide6.QtGui import QColor
    from openzoom_qt import titlebar
    assert titlebar.colorref(QColor("#26292b")) == 0x2B2926
    assert titlebar.over(QColor("#80ffffff"), QColor("#000000")).name() == "#808080"


def test_milled_is_in_the_theme_list(out):
    """The screen's own clock: sending it removes the theme and tells the metal; with the look Classic it would be the plain clock, so Glass comes with it."""
    assert out["milled"][:4] == [True, 1, 0, 1] and out["milled"][4] is not None
    assert out["milled stays"] == [True, True, 1, True, True, True]
    assert out["gunmetal sent"] == [2, True] and out["milled left"] == [False, "Classic"]
