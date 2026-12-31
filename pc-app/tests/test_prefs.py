import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from openzoom_app import settings as S, autoconnect as A, theme as T


@pytest.fixture(autouse=True)
def tmp_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))


def test_defaults_and_clamping():
    assert S.get("ui_scale") == 100 and S.get("theme") == "system" and S.get("auto_connect") is True
    S.update(ui_scale=500, font_size="abc", theme="neon", weather_units="K", weather_interval_min=1)
    assert S.get("ui_scale") == 200 and S.get("font_size") == 13 and S.get("theme") == "system"
    assert S.get("weather_units") == "C" and S.get("weather_interval_min") == 5
    S.update(ui_scale=50)
    assert S.get("ui_scale") == 75


def test_reset_keeps_other_keys():
    S.update(ui_scale=150, weather_city="Oslo", layout_opts={"a": 1})
    S.reset_prefs()
    d = S.load()
    assert S.get("ui_scale") == 100 and d["weather_city"] == "Oslo" and d["layout_opts"] == {"a": 1}


def test_geometry_fit():
    assert S.parse_geometry("1280x720+10+-5") == (1280, 720, 10, -5) and S.parse_geometry("junk") is None
    assert S.fit_geometry("1280x720+100+50", 1920, 1080) == "1280x720+100+50"
    assert S.fit_geometry("1280x720+3000+900", 1920, 1080) == "1280x720+640+360"   # off-screen -> pulled back
    assert S.fit_geometry("4000x3000+0+0", 1920, 1080) == "1920x1080+0+0"
    assert S.fit_geometry("100x100+0+0", 1920, 1080) == "860x560+0+0"
    assert S.fit_geometry("", 1920, 1080) is None


def test_units():
    assert S.fmt_temp(0, "C") == "0.0 C" and S.fmt_temp(100, "F") == "212.0 F" and S.fmt_temp(-40, "F") == "-40.0 F"


def test_font_scaling():
    T._fs, T._scale = 13, 100
    plain, bold = ("Segoe UI", "Segoe UI Semibold") if os.name == "nt" else ("DejaVu Sans", "DejaVu Sans Bold")
    assert T.font(13) == (plain, -13) and T.font(17, True) == (bold, -17)
    T._fs, T._scale = 13, 150
    assert T.font(13) == (plain, -20)
    T._fs, T._scale = 16, 100
    assert T.font(13)[1] == -16
    T._fs, T._scale = 13, 100


def test_resolve_mode():
    assert T.resolve_mode("dark") == "dark" and T.resolve_mode("light") == "light"
    assert T.resolve_mode("system") in ("dark", "light")


def test_next_action():
    na = A.next_action
    assert na(True, True, False, False) == "connect"
    assert na(False, True, False, False) is None           # auto-connect off: manual button only
    assert na(True, False, True, False) == "disconnect"    # unplugged
    assert na(False, False, True, False) == "disconnect"
    assert na(True, True, True, False) is None
    assert na(True, True, False, True) is None             # busy connecting


def test_watcher_follows_probe():
    state = {"v": False}
    w = A.Watcher(lambda: state["v"], interval=0.01)
    w.start()
    try:
        time.sleep(0.05)
        assert not w.present
        state["v"] = True
        for _ in range(100):
            if w.present:
                break
            time.sleep(0.01)
        assert w.present and w.running
        state["v"] = False
        for _ in range(100):
            if not w.present:
                break
            time.sleep(0.01)
        assert not w.present
    finally:
        w.stop()
    assert not w.running


def test_watcher_survives_probe_errors():
    def boom():
        raise OSError("x")
    w = A.Watcher(boom, interval=0.01)
    w.start()
    time.sleep(0.05)
    assert w.running and not w.present
    w.stop()
