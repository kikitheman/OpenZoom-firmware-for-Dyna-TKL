import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from openzoom_app import settings as S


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
