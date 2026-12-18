"""Bugs found and speed-ups made in the QA pass of the GPU interface (docs/app-qa.md). Everything is faked: no keyboard, no
screen, no radio, no network; the settings file and the theme folder are temporary ones."""
import os
import sys
import threading
import time

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(autouse=True)
def _no_device(monkeypatch):
    """The keyboard may well be plugged in while the tests run: nothing here may find it."""
    from openzoom_app import hid
    monkeypatch.setattr(hid, "find_raw_path", lambda *a, **k: None)
    try:
        from openzoom_app import hid_win
        monkeypatch.setattr(hid_win, "find_raw_path", lambda *a, **k: None)
    except Exception:
        pass


# ------------------------------------------------------------------ the preview's drawing (screentheme)
def _old_to_image(px):
    from PIL import Image
    from openzoom_app import screentheme as T
    im = Image.new("RGB", (T.WIDTH, T.HEIGHT))
    im.putdata([((v >> 11) << 3 | (v >> 14), ((v >> 5) & 63) << 2 | ((v >> 5) & 63) >> 4, (v & 31) << 3 | (v & 31) >> 2) for v in px])
    return im


def test_to_image_gives_the_same_pixels_as_before_for_every_colour():
    from openzoom_app import screentheme as T
    n = T.WIDTH * T.HEIGHT
    for start in (0, 65536 - n):                         # together every RGB565 value, in two pictures
        px = list(range(start, start + n))
        assert T.to_image(px).tobytes() == _old_to_image(px).tobytes()
    px = [(i * 7919) & 0xFFFF for i in range(n)]
    assert T.to_image(px).tobytes() == _old_to_image(px).tobytes()


def test_background_equals_back_at_at_every_pixel():
    import random
    from openzoom_app import screentheme as T
    rnd = random.Random(5)
    pic = bytes(rnd.randrange(256) for _ in range(T.PHOTO_BYTES))
    try:
        for kind in range(T.B_PHOTO + 1):
            for _ in range(3):
                back = (kind, pic if kind >= T.B_PICTURE else rnd.randrange(65536), rnd.randrange(65536), rnd.randrange(0, 40))
                for cycle in (None, (10, 7, 3, 4), (200, 5, 11, 2)):
                    T._CYCLE = cycle
                    want = [T.back_at(*back, x, y) for y in range(T.HEIGHT) for x in range(T.WIDTH)]
                    assert T.background(*back) == want, (kind, cycle)
    finally:
        T._CYCLE = None


# ------------------------------------------------------------------ the live feed (screenfeed.Feeder)
class _Clock:
    def __init__(self):
        self.t = 1000.0

    def monotonic(self):
        return self.t

    def perf_counter(self):
        return self.t


def _run_feeder(monkeypatch, collector, send, loops):
    from openzoom_app import screenfeed
    clock = _Clock()
    monkeypatch.setattr(screenfeed, "time", clock)
    count = [0]
    f = None

    def sleep(s):
        clock.t += 1.0
        count[0] += 1
        if count[0] >= loops:
            f._stop.set()
    f = screenfeed.Feeder(collector, send, sleep=sleep)
    f.run()
    return f


def test_feeder_sends_every_string_again_every_five_seconds(monkeypatch):
    class Col:
        def values(self):
            return {0: 1}

        def strings(self):
            return {1: "Paris"}
    sent = []
    _run_feeder(monkeypatch, Col(), lambda frames: sent.append([f[1] for f in frames]), 12)
    with_string = [i for i, cmds in enumerate(sent) if 0x71 in cmds]
    assert with_string == [0, 5, 10]          # before: only the first one (every value frame pushed the 5 s back)


def test_feeder_sends_a_changed_string_again_when_the_send_failed(monkeypatch):
    from openzoom_app import oza
    texts = iter(["A", "B", "B", "B"])

    class Col:
        def values(self):
            return {0: 1}

        def strings(self):
            return {1: next(texts, "B")}
    sent, fail = [], [False, True, False, False]

    def send(frames):
        if fail.pop(0) if fail else False:
            raise oza.OzaError("lost")
        sent.append([bytes(f) for f in frames if f[1] == 0x71])
    _run_feeder(monkeypatch, Col(), send, 4)
    assert any(b"B" in f for f in sent[1])     # "B" failed the first time, so it went out again at once


def test_feeder_reads_nothing_while_the_keyboard_is_unplugged(monkeypatch):
    from openzoom_app import oza
    calls = {"values": 0, "banners": 0}
    plugged = [False]

    class Col:
        def values(self):
            calls["values"] += 1
            return {0: 1}

        def banners(self):
            calls["banners"] += 1
            return []
    sent = []

    def send(frames):
        if not plugged[0]:
            raise oza.OzaError("Keyboard not found (USB cable).")
        sent.append(frames)
    send.ready = lambda: plugged[0]
    from openzoom_app import screenfeed
    clock = _Clock()
    monkeypatch.setattr(screenfeed, "time", clock)
    n = [0]
    f = None

    def sleep(s):
        clock.t += 1.0
        n[0] += 1
        if n[0] == 5:
            plugged[0] = True
        if n[0] >= 8:
            f._stop.set()
    f = screenfeed.Feeder(Col(), send, sleep=sleep)
    f.run()
    assert calls["values"] == 1 + 3            # the failed first round, then nothing until plugged in again (rounds 6 to 8)
    assert calls["banners"] >= 4               # banners still taken, so old ones do not all come at the next plug-in
    assert len(sent) == 3 and "not found" not in f.note


def test_usb_sender_knows_whether_anything_can_be_reached(monkeypatch):
    from openzoom_app import ble_feed, hid, screenfeed, screenbright
    monkeypatch.setattr(ble_feed, "fallback", lambda: False)
    send = screenfeed.usb_sender()
    assert send.ready() is False
    monkeypatch.setattr(hid, "find_raw_path", lambda *a, **k: "path")
    assert send.ready() is True
    assert screenbright.BrightnessSync(send=send).wrap(send).ready() is True     # the brightness wrapper keeps it


# ------------------------------------------------------------------ the theme page backend (themebridge)
@pytest.fixture
def qapp():
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQuickControls2 import QQuickStyle
    QQuickStyle.setStyle("Basic")
    return QGuiApplication.instance() or QGuiApplication(sys.argv)


@pytest.fixture
def bridge(qapp, monkeypatch, tmp_path):
    from openzoom_app import private_themes
    from openzoom_qt.themebridge import ThemeBridge
    monkeypatch.setattr(private_themes, "folder", lambda: tmp_path)
    monkeypatch.setattr(ThemeBridge, "_autostart", lambda self: None)
    return ThemeBridge()


def test_refresh_writes_the_settings_only_when_something_changed(bridge, monkeypatch):
    from openzoom_app import settings
    writes = []
    real = settings.update
    monkeypatch.setattr(settings, "update", lambda **kv: (writes.append(sorted(kv)), real(**kv))[1])
    for _ in range(3):
        bridge.refresh()                                   # what the playing preview does twice a second
    assert writes == []
    bridge.set("clock", "#123456")
    bridge.refresh()
    assert writes == [["screen_theme"]]
    assert settings.load()["screen_theme"]["clock"] == "#123456"


def test_my_theme_file_is_read_once_per_change(bridge, monkeypatch, tmp_path):
    from openzoom_app import private_themes, screentheme as T
    img = T.theme_from_options(T.options("Classic")).build()
    (tmp_path / "Mine.ozt").write_bytes(img)
    reads = []
    real = private_themes.load
    monkeypatch.setattr(private_themes, "load", lambda name: (reads.append(name), real(name))[1])
    bridge.applyPreset("My: Mine")
    bridge.refresh()
    keys = list(private_themes.LOOK) + list(private_themes.SWITCHES)
    first = [bridge.get(k) for k in keys]
    for _ in range(5):                                     # every row asks at every change
        assert [bridge.get(k) for k in keys] == first
    assert len(reads) == 1
    other = T.theme_from_options(T.options("Classic", clock="#00ff00")).build()
    p = tmp_path / "Mine.ozt"
    p.write_bytes(other)
    st = p.stat()
    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 2_000_000_000))
    assert bridge.get("clock") == private_themes.look_of(other, "clock") != first[keys.index("clock")]
    assert len(reads) == 2
    p.unlink()                                             # gone: the page says so instead of showing the old file
    bridge.refresh()
    assert bridge.canSend is False


def test_sending_a_frame_does_not_make_an_empty_live_feed(bridge, monkeypatch):
    from openzoom_app import screenfeed
    got = []
    monkeypatch.setattr(screenfeed, "usb_sender", lambda: (lambda frames: got.append(frames)))
    bridge.banner("Hello")
    end = time.time() + 3
    while not got and time.time() < end:
        time.sleep(0.01)
    assert got and getattr(bridge, "feeder", None) is None


def test_playing_preview_draws_only_while_it_can_be_seen(bridge):
    bridge.setPreviewShown(False)
    bridge.setPlaying(True)
    assert bridge.playing and not bridge._play_t.isActive()
    bridge.setPreviewShown(True)
    assert bridge._play_t.isActive()
    bridge.setPreviewShown(False)
    assert not bridge._play_t.isActive()
    bridge.setPreviewShown(True)
    bridge.setPlaying(False)
    assert not bridge._play_t.isActive()


# ------------------------------------------------------------------ controls keep following their owner (QML)
QML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "openzoom_qt", "qml")


def _window(qapp, body):
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    from openzoom_qt.backend import Backend
    eng = QQmlEngine()
    backend = Backend()
    eng.rootContext().setContextProperty("backend", backend)
    eng.addImportPath(QML)
    src = ('import QtQuick\nimport QtQuick.Window\nimport "%s"\nWindow { id: win; width: 500; height: 200; visible: true\n%s\n}'
           % (QUrl.fromLocalFile(QML).toString(), body)).encode()
    comp = QQmlComponent(eng)
    comp.setData(src, QUrl("file:///qa.qml"))
    w = comp.create()
    assert w is not None, comp.errors()
    _KEEP.append((eng, comp, w, backend))          # the window lives as long as its engine and component
    _pump(qapp, 0.2)
    return eng, w, backend


_KEEP = []


def _pump(qapp, s):
    end = time.time() + s
    while time.time() < end:
        qapp.processEvents()
        time.sleep(0.005)


def _click(qapp, w, x, y):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    QTest.mouseClick(w, Qt.LeftButton, Qt.NoModifier, QPoint(x, y))
    _pump(qapp, 0.05)


def test_switch_shows_a_refused_change_and_keeps_following_its_value(qapp):
    eng, w, _ = _window(qapp, '''property bool on: false; property bool accept: true
        Toggle { objectName: "t"; x: 10; y: 10; width: 50; height: 28; checked: win.on; onToggled: (v) => { if (win.accept) win.on = v } }''')
    t = w.findChild(__import__("PySide6.QtCore", fromlist=["QObject"]).QObject, "t")
    _click(qapp, w, 35, 24)
    assert w.property("on") is True and t.property("checked") is True
    w.setProperty("on", False)                            # changed elsewhere (settings reset): the switch follows
    _pump(qapp, 0.05)
    assert t.property("checked") is False                 # before: stayed on, the click had cut the binding
    w.setProperty("accept", False)
    _click(qapp, w, 35, 24)
    assert t.property("checked") is False                 # refused (e.g. Windows did not allow the startup entry): stays off
    w.close()


def test_tab_strip_follows_a_tab_opened_elsewhere(qapp):
    from PySide6.QtCore import QObject
    eng, w, _ = _window(qapp, '''property int cur: 0
        Segmented { objectName: "s"; x: 0; y: 0; model: ["One", "Two", "Three"]; current: win.cur; onPicked: (i) => win.cur = i }''')
    s = w.findChild(QObject, "s")
    _click(qapp, w, 4 + 60 + 20, 20)                      # the second tab
    assert w.property("cur") == 1 and s.property("current") == 1
    w.setProperty("cur", 2)                               # another page opens a tab (kbd.wantTab)
    _pump(qapp, 0.05)
    assert s.property("current") == 2                     # before: the strip stayed on the clicked tab
    w.close()


def test_number_field_follows_its_value_and_shows_a_refused_edit_back(qapp):
    from PySide6.QtCore import QObject
    eng, w, _ = _window(qapp, '''property int val: 5; property bool accept: true
        SpinField { objectName: "f"; x: 0; y: 0; width: 120; from: 0; to: 10; value: win.val; onEdited: (v) => { if (win.accept) win.val = v } }''')
    f = w.findChild(QObject, "f")
    _click(qapp, w, 120 - 16, 18)                         # +
    assert w.property("val") == 6 and f.property("value") == 6
    w.setProperty("val", 2)                               # a preset was chosen
    _pump(qapp, 0.05)
    assert f.property("value") == 2                       # before: kept 6
    w.setProperty("accept", False)
    _click(qapp, w, 120 - 16, 18)
    assert f.property("value") == 2
    w.close()


def test_slider_follows_its_value_after_a_drag(qapp):
    from PySide6.QtCore import QObject, QPoint, Qt
    from PySide6.QtTest import QTest
    eng, w, _ = _window(qapp, '''property real val: 10
        LabeledSlider { objectName: "l"; x: 0; y: 0; labelWidth: 50; from: 0; to: 255; value: win.val; onMoved: (v) => win.val = v }''')
    gs = [o for o in w.findChildren(QObject) if o.property("dragValue") is not None][0]
    x0 = 50 + 12 + int(gs.property("width") * 0.75)
    QTest.mousePress(w, Qt.LeftButton, Qt.NoModifier, QPoint(x0, 18))
    QTest.mouseRelease(w, Qt.LeftButton, Qt.NoModifier, QPoint(x0, 18))
    _pump(qapp, 0.05)
    assert 150 < w.property("val") < 220
    w.setProperty("val", 0)                               # read back from the keyboard
    _pump(qapp, 0.05)
    assert gs.property("pos") == 0                        # before: the knob stayed where it was dragged
    w.close()


def _items(root):
    out, stack = [], [root]
    while stack:
        it = stack.pop()
        out.append(it)
        stack.extend(it.childItems())
    return out


def _main_window(qapp, monkeypatch):
    """The whole window (Main.qml) with every bridge, nothing started; -> (engine, win, themeBridge, services, keyboard)."""
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlApplicationEngine
    from openzoom_qt.backend import Backend
    from openzoom_qt.themebridge import ThemeBridge, PreviewProvider
    from openzoom_qt.gifbridge import GifBridge, GifProvider
    from openzoom_qt.kbdbridge import KeyboardBridge
    from openzoom_qt.updatebridge import register
    from openzoom_qt.services import Services
    from openzoom_qt.shell import Shell
    monkeypatch.setattr(ThemeBridge, "_autostart", lambda self: None)
    monkeypatch.setattr(Backend, "lookupWeather", lambda self, city: None)
    engine = QQmlApplicationEngine()
    backend = Backend()
    ctx = engine.rootContext()
    ctx.setContextProperty("backend", backend)
    tb = ThemeBridge()
    ctx.setContextProperty("themeModel", tb)
    engine.addImageProvider("themepreview", PreviewProvider(tb))
    from openzoom_qt.fontnames import FontNameProvider
    engine.addImageProvider("fontname", FontNameProvider(tb))
    gb = GifBridge()
    ctx.setContextProperty("gifModel", gb)
    engine.addImageProvider("gifframe", GifProvider(gb))
    kb = KeyboardBridge()
    backend.attach_keyboard(kb)
    ctx.setContextProperty("kbd", kb)
    register(engine, backend, kb)

    class Mon:
        def sample(self):
            return {}
    sv = Services(backend, kb, foreground=lambda: "", monitor=Mon(), start=False)
    ctx.setContextProperty("services", sv)
    ctx.setContextProperty("shell", Shell(qapp, sv))
    engine.addImportPath(QML)
    engine.load(QUrl.fromLocalFile(os.path.join(QML, "Main.qml")))
    return engine, engine.rootObjects()[0], tb, sv, kb


def _close_main_window(qapp, engine, win, tb, sv, kb):
    tb.shutdown()
    for t in list(sv._timers) + [sv._mon_timer, sv._weather_timer]:
        t.stop()
    kb.shutdown()
    win.close()
    engine.deleteLater()
    qapp.processEvents()


def test_screen_brightness_slider_sends_the_dragged_level(qapp, monkeypatch):
    """The Level slider of the Screen page used to send the level it had before the drag."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from openzoom_app import screenbright
    sent = []

    class S:
        level = 80

        def set(self, v):
            sent.append(v)
            self.level = v
            return v
    s = S()
    monkeypatch.setattr(screenbright, "sync", lambda: s)
    engine, win, tb, sv, kb = _main_window(qapp, monkeypatch)
    win.setProperty("page", 2)
    _pump(qapp, 0.6)
    items = _items(win.contentItem())                     # the pages are in the item tree (a Loader's page is not a QObject child)
    level = [o for o in items if o.property("label") == "Level" and o.property("labelWidth") is not None][0]
    gs = [o for o in _items(level) if o.property("dragValue") is not None][0]
    flick = [o for o in items if o.isVisible() and o.property("contentY") is not None and o.property("contentHeight") is not None
             and o.property("height") > 300][0]
    p = gs.mapToItem(win.contentItem(), 0, 0)
    flick.setProperty("contentY", max(0, p.y() - 200))      # scroll the slider into view
    _pump(qapp, 0.3)
    p = gs.mapToItem(win.contentItem(), gs.property("width") * 0.25, gs.property("height") / 2)
    QTest.mousePress(win, Qt.LeftButton, Qt.NoModifier, QPoint(int(p.x()), int(p.y())))
    QTest.mouseRelease(win, Qt.LeftButton, Qt.NoModifier, QPoint(int(p.x()), int(p.y())))
    _pump(qapp, 0.6)                                      # the 250 ms debounce
    assert sent and sent[-1] != 80 and 15 < sent[-1] < 45
    _close_main_window(qapp, engine, win, tb, sv, kb)


def test_the_playing_preview_stops_on_another_page_and_while_the_window_is_hidden(qapp, monkeypatch):
    """The preview animation used to be drawn twice a second while the app sat in the tray (about 8 % CPU)."""
    engine, win, tb, sv, kb = _main_window(qapp, monkeypatch)
    win.show()
    win.setProperty("page", 3)                            # the Theme page
    _pump(qapp, 0.6)
    tb.setPlaying(True)
    assert tb._play_t.isActive()
    win.hide()                                            # to the tray
    _pump(qapp, 0.3)
    assert not tb._play_t.isActive() and tb.playing
    win.show()
    _pump(qapp, 0.3)
    assert tb._play_t.isActive()
    win.setProperty("page", 0)                            # another page
    _pump(qapp, 0.6)
    assert not tb._play_t.isActive()
    win.setProperty("page", 3)
    _pump(qapp, 0.6)
    assert tb._play_t.isActive()
    tb.setPlaying(False)
    _close_main_window(qapp, engine, win, tb, sv, kb)


def test_per_key_colours_that_failed_to_write_go_with_the_next_write(qapp):
    """A failed per-key write used to drop the LEDs it carried: the keyboard kept the old colours of those keys."""
    from openzoom_qt.kbdbridge import KeyboardBridge
    writes = []

    class Client:
        fail = True

        def info(self):
            return {"mode": 1, "effect_id": 1}

        def write(self, colors, leds):
            if self.fail:
                self.fail = False
                raise OSError("synthetic write failure")
            writes.append(sorted(leds))
    kb = KeyboardBridge()
    kb.pk_autosave = False
    kb._pk_init()
    kb.pk_client = Client()
    kb.perkeyAssign([1, 2], 10, 20, 30)
    _pump(qapp, 0.4)                                      # 70 ms debounce, the worker, the UI-thread callback
    assert writes == [] and kb.pk_dirty == {1, 2}
    kb.perkeyAssign([5], 1, 2, 3)
    _pump(qapp, 0.4)
    assert writes == [[1, 2, 5]] and kb.pk_dirty == set()
    kb.shutdown()


def test_keymap_layer_goes_back_to_0_when_the_keyboard_has_fewer_layers(qapp):
    """Layer 3 chosen, then a keyboard with 2 layers: the panel showed empty keys of a layer that does not exist."""
    from PySide6.QtCore import QUrl
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    from openzoom_qt.backend import Backend
    from openzoom_qt.kbdbridge import KeyboardBridge
    kb = KeyboardBridge()
    kb.layers = 4
    eng = QQmlEngine()
    backend = Backend()
    eng.rootContext().setContextProperty("backend", backend)
    eng.rootContext().setContextProperty("kbd", kb)
    eng.addImportPath(QML)
    src = ('import QtQuick\nimport QtQuick.Window\nimport "%s"\nWindow { width: 900; height: 700; visible: true\n'
           'property alias lyr: kp.lyr\nKeymapPanel { id: kp; width: 860 }\n}' % QUrl.fromLocalFile(QML).toString()).encode()
    comp = QQmlComponent(eng)
    comp.setData(src, QUrl("file:///qa_keymap.qml"))
    w = comp.create()
    assert w is not None, comp.errors()
    _KEEP.append((eng, comp, w, backend, kb))
    w.setProperty("lyr", 3)
    kb.dataChanged.emit()
    _pump(qapp, 0.1)
    assert w.property("lyr") == 3
    kb.layers = 2
    kb.dataChanged.emit()
    _pump(qapp, 0.1)
    assert w.property("lyr") == 0
    kb.shutdown()
    w.close()
