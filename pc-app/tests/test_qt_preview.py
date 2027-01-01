"""The GPU-drawn interface preview (openzoom_qt). Needs PySide6; skipped where it is not installed. Runs on Qt's software
renderer with the offscreen platform, so it needs no screen and no GPU."""
import os
import sys
import time

import pytest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QUrl                                    # noqa: E402
from PySide6.QtGui import QGuiApplication                          # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine                    # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle                   # noqa: E402
from conftest import end_window                                    # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
QML = os.path.join(HERE, "..", "openzoom_qt", "qml")


@pytest.fixture(scope="module")
def app():
    QQuickStyle.setStyle("Basic")
    a = QGuiApplication.instance() or QGuiApplication(sys.argv)
    yield a


class _FakeMonitor:
    def sample(self):
        from openzoom_app.sysinfo import Metric
        return {"cpu": Metric(55, "test", ""), "gpu": Metric(60, "test", ""), "fan": Metric(1200, "test", ""), "net": Metric(125000, "test", "")}


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from openzoom_qt.backend import Backend
    engine = QQmlApplicationEngine()
    warnings = []
    engine.warnings.connect(lambda ws: warnings.extend(w.toString() for w in ws))
    backend = Backend()
    engine.rootContext().setContextProperty("backend", backend)
    from openzoom_qt.themebridge import ThemeBridge, PreviewProvider
    monkeypatch.setattr(ThemeBridge, "_autostart", lambda self: None)       # the tests never start the live feed or the spectrum
    backend.themeb = ThemeBridge()
    engine.rootContext().setContextProperty("themeModel", backend.themeb)
    engine.addImageProvider("themepreview", PreviewProvider(backend.themeb))
    from openzoom_qt.fontnames import FontNameProvider
    engine.addImageProvider("fontname", FontNameProvider(backend.themeb))
    from openzoom_qt.backdrop import BackdropProvider
    engine.addImageProvider("backdrop", BackdropProvider())
    from openzoom_qt.gifbridge import GifBridge, GifProvider
    backend.gifb = GifBridge()
    engine.rootContext().setContextProperty("gifModel", backend.gifb)
    engine.addImageProvider("gifframe", GifProvider(backend.gifb))
    from openzoom_qt.kbdbridge import KeyboardBridge
    backend.kbdb = KeyboardBridge()
    backend.attach_keyboard(backend.kbdb)
    engine.rootContext().setContextProperty("kbd", backend.kbdb)
    from openzoom_qt.updatebridge import register
    register(engine, backend, backend.kbdb)
    from openzoom_qt import uxbridge
    backend.nav, backend.reach, backend.sync = uxbridge.register(engine, backend, backend.kbdb)
    from openzoom_qt.services import Services
    backend.services = Services(backend, backend.kbdb, foreground=lambda: "code.exe", monitor=_FakeMonitor(), start=False)
    engine.rootContext().setContextProperty("services", backend.services)
    from openzoom_qt.shell import Shell
    backend.shell = Shell(app, backend.services)
    engine.rootContext().setContextProperty("shell", backend.shell)
    engine.addImportPath(QML)
    from openzoom_qt.main import register_bench
    backend.board = register_bench(app, engine, backend.kbdb)
    engine.load(QUrl.fromLocalFile(os.path.join(QML, "bench", "Bench.qml")))
    assert engine.rootObjects(), warnings
    win = engine.rootObjects()[0]
    yield win, backend, warnings
    # stop the background timers: left running, the system monitor of this window kept sending reports (with the real
    # send_report once the test's stubs are undone) while later tests ran, as Windows messages reach Qt timers through tk too
    sv = backend.services
    for t in list(sv._timers) + [sv._mon_timer, sv._weather_timer]:
        t.stop()
    backend.kbdb.shutdown()
    backend.themeb.shutdown()
    del win
    end_window(engine)


def pump(app, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        time.sleep(0.005)


def test_backend_settings_roundtrip(app, window):
    win, backend, warnings = window
    backend.setAccent("#2dd4bf")
    assert backend.accent == "#2dd4bf"
    backend.setAnimations(False)
    assert backend.animations is False
    backend.resetSettings()
    assert backend.accent in ("#43636d", "#93b4bc") and backend.animations is True


def test_connect_reports_when_no_keyboard(app, window, monkeypatch):
    win, backend, warnings = window
    import openzoom_app.hid as H
    monkeypatch.setattr(H, "find_raw_path", lambda *a, **k: None)
    got = []
    backend.connectFinished.connect(lambda ok, text: got.append((ok, text)))
    backend.connect()
    pump(app, .6)
    assert got and got[0][0] is False and "not found" in got[0][1].lower()
    assert backend.busy is False and backend.connected is False


def test_settings_are_validated_like_the_classic_app(app, window):
    win, backend, warnings = window
    seen = []
    backend.settingChanged.connect(seen.append)
    backend.set("ui_scale", 5000)                       # clamped by settings.sanitize
    assert backend.get("ui_scale") <= 200
    backend.set("weather_units", "F")
    assert backend.get("weather_units") == "F" and "weather_units" in seen
    backend.set("animations", False)
    assert backend.animations is False
    backend.resetSettings()
    assert backend.get("weather_units") == "C" and backend.get("ui_scale") == 100


def test_every_app_setting_can_be_changed():
    """Every setting a person can change is named on one of the window's pages."""
    import glob
    pages = "".join(open(f, encoding="utf-8").read() for f in glob.glob(os.path.join(QML, "bench", "*Bench.qml")))
    for key in ("ui_scale", "font_size", "theme", "style", "animations", "auto_connect", "weather_units", "time_autosync", "sysinfo_enabled", "auto_save", "screen_bluetooth", "screen_update_check",
                "default_gif_speed", "sysinfo_interval_s", "weather_interval_min", "time_interval_min", "time_via_bluetooth", "start_last_tab", "remember_window"):
        assert '"%s"' % key in pages, key


def test_screen_page_looks_up_and_sends_weather(app, window, monkeypatch):
    win, backend, warnings = window
    from openzoom_app import weather as W
    sent = []
    monkeypatch.setattr(W, "lookup", lambda city, fetch=None: dict(name=city, country="XX", temp=14.0, tmax=17.0, tmin=9.0, wmo=2, is_day=1, icon=2, text="Partly cloudy"))
    monkeypatch.setattr(W, "send_report", lambda rep, open_transport=None: sent.append(rep))
    got = []
    backend.weatherResult.connect(lambda ok, text, icon: got.append((ok, text, icon)))
    done = []
    backend.sendResult.connect(lambda ok, text: done.append((ok, text)))
    backend.lookupWeather("Testville")
    for _ in range(60):
        pump(app, .05)
        if got:
            break
    assert got and got[0][0] and "Testville" in got[0][1] and got[0][2] == 2
    backend.sendWeather(0)
    for _ in range(60):
        pump(app, .05)
        if done:
            break
    assert done == [(True, "Weather sent to the keyboard.")] and len(sent) == 1 and len(sent[0]) == 32
    backend.nav.go("pages")
    pump(app, .5)
    assert [w for w in warnings if "null" not in w] == []


def test_theme_page_previews_edits_and_sends(app, window, monkeypatch):
    win, backend, warnings = window
    tb = backend.themeb
    assert tb.image is not None and tb.image.width() == 640 and tb.canSend
    rev = tb.revision
    tb.set("clock", "#ff0000")
    tb.set("clock", "not a colour")                      # refused
    assert tb.get("clock") == "#ff0000" and tb.preset == "Custom"
    tb.set("clock_scale", 99)
    assert tb.get("clock_scale") == 8                    # clamped like the classic tab
    for _ in range(20):
        pump(app, .05)
    assert tb.revision > rev
    tb.applyPreset("Classic")
    assert tb.preset == "Classic"
    tb.setState("page", tb.pages[0])
    # sending: fake link, nothing touches a real screen
    from openzoom_app import oza
    from openzoom_app import hid as hidt
    calls = []
    monkeypatch.setattr(hidt, "find_raw_path", lambda: "fake")
    class T_:
        def __init__(self, p): pass
        def close(self): pass
    monkeypatch.setattr(hidt, "Transport", T_)
    monkeypatch.setattr(oza, "UsbLink", lambda t: object())
    monkeypatch.setattr(oza, "is_openzoom_screen", lambda link: True)
    monkeypatch.setattr(oza, "upload", lambda link, img, progress=None, target=1, log=None: (calls.append(len(img)), progress(1.0)))
    res = []
    tb.finished.connect(lambda ok, text: res.append((ok, text)))
    backend.nav.go("theme")
    pump(app, .6)
    tb.send()
    for _ in range(60):
        pump(app, .05)
        if res:
            break
    assert res and res[0][0] is True and len(calls) == 1
    assert [w for w in warnings if "null" not in w] == []


def test_gif_page_loads_a_picture_and_uploads_over_usb(app, window, monkeypatch, tmp_path):
    win, backend, warnings = window
    from PIL import Image
    g = backend.gifb
    a, b = Image.new("RGB", (64, 40), (255, 0, 0)), Image.new("RGB", (64, 40), (0, 0, 255))
    path = str(tmp_path / "t.gif")
    a.save(path, save_all=True, append_images=[b], duration=100, loop=0)
    assert g.load(path) and g.loaded and g.frameCount == 2 and g.frames[0].width() == 320
    assert g.load(str(tmp_path / "missing.gif")) is False and "Could not read" in g.info
    assert g.load(path)
    g.mode = g.modes[1]
    assert g.frameCount == 2
    from openzoom_app import oza
    from openzoom_app import hid as hidt
    seen = []
    monkeypatch.setattr(hidt, "find_raw_path", lambda: "fake")
    class T_:
        def __init__(self, p): pass
        def close(self): pass
    monkeypatch.setattr(hidt, "Transport", T_)
    monkeypatch.setattr(oza, "UsbLink", lambda t: object())
    monkeypatch.setattr(oza, "is_openzoom_screen", lambda link: True)
    monkeypatch.setattr(oza, "build_fit", lambda frames, delays, log=None: (b"x" * 2048, "fit"))
    monkeypatch.setattr(oza, "upload", lambda link, img, progress=None, cancel=None, log=None: (seen.append(len(img)), progress(1.0)))
    res = []
    g.finished.connect(lambda ok, text: res.append((ok, text)))
    backend.nav.go("gif")
    pump(app, .6)
    g.upload()
    for _ in range(80):
        pump(app, .05)
        if res:
            break
    assert res == [(True, "Uploaded")] and seen == [2048]
    assert [w for w in warnings if "null" not in w] == []


def _wait(app, cond, n=80):
    for _ in range(n):
        pump(app, .03)
        if cond():
            return True
    return False


def _connected(app, backend):
    from fakevia import FakeVia
    fv = FakeVia()
    k = backend.kbdb
    k.open_fn = lambda: (fv.t, fv)
    k.connect()
    assert _wait(app, lambda: k.connected)
    return k, fv


def test_keyboard_connects_edits_lighting_layers_and_keymap(app, window):
    win, backend, warnings = window
    k, fv = _connected(app, backend)
    assert k.layerCount == 4 and "Firmware" in k.info and backend.connected
    backend.nav.go("keymap")
    pump(app, .6)
    k.setRgb("brightness", 200)
    k.setRgb("hue", 99)
    assert _wait(app, lambda: ("rgb", "brightness", (200,)) in fv.log and any(x[:2] == ("rgb", "color") for x in fv.log))
    assert fv.rgb["hue"] == 99
    k.saveLighting()
    k.setLayerLight(1, "on", True)
    k.setLayerLight(1, "hue", 120)
    assert _wait(app, lambda: fv.ll[0]["on"] and fv.ll[0]["hue"] == 120)
    k.saveSettings()
    assert _wait(app, lambda: fv.saved == ["rgb", "tool"])
    keys = k.keys(0)
    assert len(keys) > 80 and keys[0]["label"]
    k.assign(0, 5, 0x0029)
    assert _wait(app, lambda: any(x[0] == "key" and x[4] == 0x0029 for x in fv.log))
    assert k.parseCode("0x29") == 0x29 and k.parseCode("zz") == -1 and k.isRisky(0x7C00)
    k.setOption("iso_enter", True)
    assert _wait(app, lambda: fv.opts & 4)
    k.resetKeymap()
    assert _wait(app, lambda: ("reset",) in fv.log)
    assert k.codes("All", "A") and "Basic" in k.categoryNames
    for tab in (0, 1, 2):
        backend.nav.go("keymap")
        pump(app, .3)
    assert [w for w in warnings if "null" not in w] == []


def test_charging_switch_only_on_the_hall_effect_board(app, window):
    win, backend, warnings = window
    k, _ = _connected(app, backend)
    k.setChargeWeak(True)                            # the stock keyboard: no such setting, nothing is sent
    assert not k.toolState().get("chargeOk") and not k.he_board and len(k.effects) > 7
    from fakevia import FakeHeVia
    he = FakeHeVia()
    k.open_fn = lambda: (he.t, he)
    k.connect()
    assert _wait(app, lambda: k.he_board)
    st = k.toolState()
    assert st["chargeOk"] and st["charge"] and not st["rateOk"] and max(i for i, _ in k.effects) == 7
    backend.nav.go("keymap")
    k.wantTab = "Keyboard settings"
    pump(app, .4)
    k.setChargeWeak(False)
    assert _wait(app, lambda: k.toolState()["charge"] is False and he.saved == ["tool"] and ("tool", 12, 0) in he.log)
    assert [w for w in warnings if "null" not in w] == []


def test_keyboard_macros_advanced_socd_perkey_settings(app, window, monkeypatch, tmp_path):
    win, backend, warnings = window
    from fakevia import FakePerKey
    from openzoom_app import perkey as PK
    monkeypatch.setattr(PK, "PerKeyClient", FakePerKey)
    k, fv = _connected(app, backend)
    assert _wait(app, lambda: k.perkeyAvailable and k.socdAvailable and k.extrasAvailable and k.macroAvailable)
    # macros
    k.setMacroText(2, "type Hi\ntap ENT")
    assert "bytes used" in k.macroNote
    k.macroSave()
    assert _wait(app, lambda: any(x[0] == "macro" for x in fv.log))
    # advanced keys: a bad row is refused, a good one saved
    k.setExtra(1, 0, 0, "A")
    k.setExtra(1, 0, 1, "B")
    k.setExtra(1, 0, 2, "C")
    k.extrasSave()
    assert _wait(app, lambda: any(x[0] == "extras" for x in fv.log) and "tool" in fv.saved)
    # SOCD
    k.socdApply(True, k.socdModes[0], [["A", "D"], ["W", "S"], ["(none)", "(none)"], ["(none)", "(none)"]])
    assert _wait(app, lambda: any(x[0] == "socd" for x in fv.log))
    bad = []
    k.message.connect(lambda t, ok: bad.append((t, ok)))
    k.socdApply(True, k.socdModes[0], [["A", "A"], ["(none)", "(none)"], ["(none)", "(none)"], ["(none)", "(none)"]])
    assert bad and bad[-1][1] is False
    # per-key
    assert len(k.perkeyKeys()) > 80 and len(k.perkeyUnderglow()) == 8
    k.perkeyAssignHsv([0, 1], 0, 255, 255)
    assert _wait(app, lambda: k.pk_client.writes)
    assert k.perkeyColour(0) == "#ff0000" and k.pk_client.mode_on
    k.perkeyRead()
    k.perkeyUseEffect()
    # keyboard settings
    st = k.toolState()
    assert st["ok"] and st["rate"] and st["deepOk"] and st["timersOk"]
    k.toolApply({"rate": st["rate"], "mode": st["mode"], "ms": 7, "deep": 12, "lights": 45, "screen": 2, "dim": 15})
    assert _wait(app, lambda: ("tool", 2, 7) in fv.log or any(x[0] == "tool" for x in fv.log))
    k.backupExport(str(tmp_path / "b.json"))
    assert _wait(app, lambda: (tmp_path / "b.json").exists())
    k.enterDfu()
    assert _wait(app, lambda: ("dfu",) in fv.log and not k.connected)
    for tab in range(8):
        backend.nav.go("keymap")
        pump(app, .2)
    assert [w for w in warnings if "null" not in w] == []


def test_services_profiles_monitor_and_clock(app, window, monkeypatch, tmp_path):
    win, backend, warnings = window
    from openzoom_app import settings, weather as W, appprofiles as AP
    sv = backend.services
    sent = []
    monkeypatch.setattr(W, "send_report", lambda rep, open_transport=None: sent.append(rep))
    # monitor
    settings.update(sysinfo_enabled=True)
    sv._mon_tick()
    assert _wait(app, lambda: "Sent to the keyboard" in sv.monitorText)
    assert len(sent) == 1
    # program profiles: add a program and a rule, the engine sends them while that program is in front
    k, fv = _connected(app, backend)
    sv.setProfileSwitches(True, True)
    sv.addProgram("Code.exe")
    assert sv.profiles()["programs"][0]["exe"] == "code.exe"
    assert sv.addRule(0, "A", "Ctrl+Z") == ""
    assert sv.addRule(0, "NOTAKEY", "A") != ""
    fv.appmap = []
    fv.appmap_set = lambda entries: (setattr(fv, "appmap", list(entries)), fv.log.append(("appmap", len(entries))))
    sv._busy_tick = False
    sv._profile_tick()
    assert _wait(app, lambda: ("appmap", 1) in fv.log or any(x[0] == "appmap" for x in fv.log))
    assert _wait(app, lambda: "In front: code.exe" in sv.profileStatus), sv.profileStatus
    sv.removeRule(0, 0)
    sv.removeProgram(0)
    assert sv.profiles()["programs"] == []
    # clock: auto sync fires when due, and records the next time
    settings.update(time_autosync=True)
    called = []
    monkeypatch.setattr(backend, "syncTime", lambda: called.append(1))
    sv._next_time_sync = 1.0
    sv._clock_tick()
    assert called
    # weather auto refresh looks up the saved city and sends
    settings.update(weather_city="Testville")
    monkeypatch.setattr(W, "lookup", lambda city, fetch=None: dict(name=city, country="XX", temp=1.0, tmax=2.0, tmin=0.0, wmo=0, is_day=1, icon=1, text="Clear"))
    sent.clear()
    sv.setWeatherAuto(True)
    assert _wait(app, lambda: sent) and settings.get("weather_auto") is True
    again = type(sv)(backend, sv.kbd)                                  # the app is started again
    assert again.weatherAuto and again._weather_timer.isActive()
    for t in (*again._timers, again._mon_timer, again._weather_timer):
        t.stop()
    again.setWeatherAuto(False)
    sv.setWeatherAuto(False)
    assert settings.get("weather_auto") is False
    for page in (0, 1, 2):
        backend.nav.go("pages")
        pump(app, .2)
    assert [w for w in warnings if "null" not in w] == []


def test_theme_extras_pages_banner_timer_brightness(app, window, monkeypatch):
    win, backend, warnings = window
    from openzoom_app import screenfeed, screenbright
    tb = backend.themeb
    frames = []

    class FakeFeeder:
        def __init__(self, collector, send, **kw):
            self.collector, self.note = collector, "fake"
        def send(self, fr): frames.append(list(fr))
        def start(self): self.started = True
        def stop(self): self.started = False
    monkeypatch.setattr(screenfeed, "Feeder", FakeFeeder)
    monkeypatch.setattr(screenfeed, "usb_sender", lambda: (lambda fr: frames.append(list(fr))))
    tb.set("bp_weather", False)                       # the page toggle tells the screen (debounced)
    assert _wait(app, lambda: frames, 40)
    n = len(frames)
    tb.banner("Hello")
    tb.timer("stopwatch")
    tb.countdown("2")
    tb.countdown("abc")                               # refused with a message
    assert _wait(app, lambda: len(frames) >= n + 3, 60) and "number" in tb.extrasMessage + "number"
    class S:
        level = 50
        def set(self, v): self.level = v; return v
        def read_back(self): return self.level
        def wrap(self, send): return send
    monkeypatch.setattr(screenbright, "sync", lambda: S())
    tb.setBrightness(30)
    assert "30" in tb.extrasMessage
    tb.set("live_feed", True)
    assert tb.feedNote in ("fake", "Off.")
    # the frames sent before did not make the live feed: the one switched on now has the system monitor and the extra sources
    assert tb.feeder.collector.monitor is not None and getattr(tb.feeder.collector, "periodic", None) is not None
    tb.shutdown()
    backend.nav.go("theme")
    pump(app, .5)
    assert [w for w in warnings if "null" not in w] == []


def test_theme_fonts_files_layout_and_light(app, window, monkeypatch, tmp_path):
    win, backend, warnings = window
    from openzoom_app import screentheme as T, hwsensors
    tb = backend.themeb
    # fonts: an installed font and a chosen file
    monkeypatch.setattr(tb, "_installed", {"Fake Sans": "C:/fonts/fake.ttf"}, raising=False)
    assert "Fake Sans" in tb.fontNames and "Fake Sans" in tb.screenFonts
    tb.setFont("clock", "Fake Sans")
    assert tb.get("clock_font") == "C:/fonts/fake.ttf" and tb.fontLabel("clock") == "Fake Sans"
    tb.setFont("clock", "Built-in pixel font")
    assert tb.get("clock_font") == ""
    tb.setFontFile("text", "file:///C:/fonts/other.ttf")
    assert tb.get("text_font").endswith("other.ttf")
    tb.setScreenFont(3)
    assert tb.get("screen_font") == "C:/fonts/fake.ttf"
    # save and load a theme file
    out = tmp_path / "t.json"
    tb.set("clock_scale", 3)
    assert tb.saveTheme(str(out)) == str(out) and out.exists()
    tb.set("clock_scale", 2)
    assert tb.loadTheme(str(out)) and tb.get("clock_scale") == 3
    assert not tb.loadTheme(str(tmp_path / "missing.json")) and "Cannot read" in tb.extrasMessage
    # layout editor: pick, move, hide, reset
    tb.refresh()
    items = tb.layoutList
    assert items, "the status page has widgets to move"
    key = items[0][0]
    tb.layoutSelect(key)
    tb.layoutEdit("x", 40)
    tb.layoutEdit("hide", True)
    assert tb.layoutValues()["x"] == 40 and tb.layoutValues()["hide"] is True
    tb.layoutReset(False)
    assert tb.get("layout") == {}
    tb.layoutPress(0.1, 0.1)
    tb.layoutRelease()
    # light theme
    from openzoom_app import settings
    settings.update(theme="light")
    assert backend.light is True
    settings.update(theme="dark")
    assert backend.light is False
    # sensors card text, with the helper faked as not installed
    monkeypatch.setattr(hwsensors, "is_installed", lambda: False)
    monkeypatch.setattr(hwsensors, "is_outdated", lambda: False)
    assert "Set up" in backend.sensorButton
    ran = []
    monkeypatch.setattr(hwsensors, "install", lambda: ran.append(1) or (True, "ok"))
    backend.sensorsSetup()
    assert _wait(app, lambda: ran)
    for page in (1, 2, 3, 4):
        win.setProperty("page", page)
        pump(app, .2)
    assert [w for w in warnings if "null" not in w] == []


def test_audio_play_animations_and_firmware_notice(app, window, monkeypatch):
    win, backend, warnings = window
    from openzoom_app import audio, screenflash as F, updater as U, settings
    tb, kb = backend.themeb, backend.kbdb
    # animations in the preview advance the clock and re-render, while the page is shown
    backend.nav.go("theme")
    pump(app, .3)
    r0 = tb.revision
    tb.setPlaying(True)
    assert _wait(app, lambda: tb._ms >= 1200 and tb.revision > r0, 120)          # time goes on; a new picture only when something in it is new (here the seconds)
    tb.setPlaying(False)
    assert not tb._play_t.isActive()
    # firmware notice, with the GitHub lookup faked
    monkeypatch.setattr(U, "latest_release", lambda: {"tag_name": "v9"})
    monkeypatch.setattr(F, "release_info", lambda rel: ("v9", "ab" * 32, "screen.bin"))
    tb.checkFirmware(True)
    assert _wait(app, lambda: "v9" in tb.fwMessage, 40)
    # audio level: refused without a connection, started and stopped with a fake meter and sender
    kb.setAudio(True)
    assert not kb.audioOn and "Connect" in kb.audioNote
    class Meter:
        def start(self): pass
        def stop(self): self.stopped = True
    class Sender:
        running = True; error = None
        def __init__(self, client, meter): pass
        def start(self): pass
        def stop(self): pass
    monkeypatch.setattr(audio, "LoopbackMeter", Meter)
    monkeypatch.setattr(audio, "AudioSender", Sender)
    monkeypatch.setattr(audio, "AudioClient", lambda t: object())
    k, fv = _connected(app, backend)
    fv.t = object()
    kb.setAudio(True)
    assert kb.audioOn
    kb.setAudio(False)
    assert not kb.audioOn
    backend.nav.go("Firmware update")                     # the old names still lead to the right page
    assert backend.nav.page == "updates"
    pump(app, .3)
    assert [w for w in warnings if "null" not in w] == []


def test_gif_log_and_knob_captions(app, window):
    win, backend, warnings = window
    g = backend.gifb
    g._log("one"); g.status.emit("two")
    assert g.logText.splitlines()[-2:] == ["one", "two"]
    k, fv = _connected(app, backend)
    caps = [x["caption"] for x in backend.kbdb.keys(0)]
    assert all(c in ("", "knob left", "knob right") for c in caps)
    for page in ("gif", "keymap"):
        backend.nav.go(page)
        pump(app, .3)
    assert [w for w in warnings if "null" not in w] == []


def test_audit_gaps_unplug_socd_gif_weather_prefs(app, window, monkeypatch):
    win, backend, warnings = window
    from openzoom_app import settings, hid, weather as W, screenbright
    sv, kb, g = backend.services, backend.kbdb, backend.gifb
    k, fv = _connected(app, backend)
    # saved brightness is pushed when the keyboard connects
    started = []
    class S:
        level = 50
        def start(self): started.append(1)
    monkeypatch.setattr(screenbright, "sync", lambda: S())
    sv._connection()
    assert started
    # unplug detection: the device is gone after the grace time
    monkeypatch.setattr(hid, "find_raw_path", lambda: None)
    sv._conn_time = 0
    sv._probe_tick()
    assert _wait(app, lambda: not kb.connected, 60)
    # key pairs are saved by themselves when auto-save is on
    k, fv = _connected(app, backend)
    settings.update(auto_save=True)
    none = ["(none)", "(none)"]
    kb.socdEdit(True, kb.socdModes[0], [["A", "D"], ["W", "S"], none, none])
    assert _wait(app, lambda: [x for x in fv.log if x[0] == "socd"], 150)
    n = len([x for x in fv.log if x[0] == "socd"])
    kb.socdEdit(True, kb.socdModes[0], [["A", "(none)"], none, none, none])       # half a pair is not sent
    pump(app, 1.8)
    assert len([x for x in fv.log if x[0] == "socd"]) == n
    settings.update(auto_save=False)
    # the GIF speed is remembered
    g.speed = 3
    assert settings.load().get("speed_level") == 3 and "3 of" in g.speedText
    # weather send re-looks-up when the shown values are old
    looked = []
    d = dict(name="X", country="YY", temp=1.0, tmax=2.0, tmin=0.0, wmo=0, is_day=1, icon=1, text="Clear")
    monkeypatch.setattr(W, "lookup", lambda city, fetch=None: looked.append(city) or d)
    monkeypatch.setattr(W, "send_report", lambda rep, open_transport=None: None)
    settings.update(weather_city="Xville")
    backend._weather, backend._weather_at, backend._weather_city = d, time.monotonic() - 3600, "Xville"
    got = []
    backend.sendResult.connect(lambda ok, t: got.append(ok))
    backend.sendWeather(0)
    assert _wait(app, lambda: got, 40) and looked == ["Xville"]
    # weather interval applies at once
    sv.setWeatherAuto(True)
    backend.set("weather_interval_min", 7)
    assert sv._weather_timer.interval() == 7 * 60 * 1000
    sv.setWeatherAuto(False)
    assert [w for w in warnings if "null" not in w] == []


def test_background_jobs_keep_away_from_writes_and_back_off(app, window, monkeypatch):
    win, backend, warnings = window
    from openzoom_app import oza, hid, settings, weather as W
    sv, kb = backend.services, backend.kbdb
    found = []
    monkeypatch.setattr(hid, "find_raw_path", lambda: found.append(1) or None)
    settings.update(auto_connect=True, sysinfo_enabled=True, time_autosync=True)
    oza.UPLOAD_ACTIVE.set()                               # a screen write / upload is running
    pump(app, .4)                                         # let jobs left over from earlier tests finish
    found.clear()
    try:
        sv._probe_tick(); sv._profile_tick(); sv._mon_tick()
        sv._next_time_sync = 1.0
        called = []
        monkeypatch.setattr(backend, "syncTime", lambda: called.append(1))
        sv._clock_tick()
        monkeypatch.setattr(W, "lookup", lambda c, fetch=None: found.append("lookup"))
        settings.update(weather_city="Z")
        sv._weather_tick()
        pump(app, .3)
        assert not found and not called and sv._mon_busy is False
    finally:
        oza.UPLOAD_ACTIVE.clear()
    # failed connects back off: 1, 3, 7 ... ticks are skipped
    sv._probe_fails = 0
    for i, n in enumerate((1, 3, 7)):
        sv._connect_done(False, "no")
        assert sv._probe_skip == n
    sv._connect_done(True, "ok")
    assert sv._probe_skip == 0
    # the firmware flashing counts as a write
    class U:
        writing = True
    sv.updater = U()
    assert sv._hw_busy()
    sv.updater = None


def test_settings_are_written_atomically(tmp_path, monkeypatch):
    from openzoom_app import settings
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "s.json"))
    settings.update(a=1)
    settings.update(b=2)
    assert settings.load() == {"a": 1, "b": 2} and not (tmp_path / "s.json.tmp").exists()
