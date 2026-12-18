import pytest

from openzoom_app import private_themes as P, screentheme as T


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "folder", lambda: tmp_path / "themes")
    return tmp_path


def theme(name="Classic"):
    return T.theme_from_options(T.options(name)).build()


def test_import_lists_and_loads(home):
    f = home / "Blue.ozt"
    f.write_bytes(theme())
    assert P.add(f) == "My: Blue" and P.names() == ["My: Blue"] and P.load("My: Blue") == f.read_bytes()
    assert P.add(f) == "My: Blue" and len(P.names()) == 1          # the same file twice is one theme


def test_import_keeps_an_other_theme_of_the_same_name(home):
    f = home / "Blue.ozt"
    f.write_bytes(theme())
    P.add(f)
    f.write_bytes(theme("Terminal"))
    assert P.add(f) == "My: Blue (2)" and P.load("My: Blue") == theme()


@pytest.mark.parametrize("data", [b"", b"OZT1", b"not a theme" * 20, bytes(T.MAX_IMAGE + 1), theme()[:-1]])
def test_import_refuses_what_is_not_a_theme(home, data):
    f = home / "bad.ozt"
    f.write_bytes(data)
    with pytest.raises(T.ThemeError):
        P.add(f)
    assert P.names() == []


def test_export_then_import_through_the_theme_page(home, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtCore import QCoreApplication
    from openzoom_qt.themebridge import ThemeBridge
    monkeypatch.setenv("APPDATA", str(home))
    monkeypatch.setattr(ThemeBridge, "_autostart", lambda self: None)
    from PySide6.QtGui import QGuiApplication
    app = QCoreApplication.instance() or QGuiApplication([])
    b = ThemeBridge()
    b.applyPreset("Terminal")
    out = b.exportThemeFile(str(home / "shared"))
    assert out.endswith("shared.ozt") and b.importThemeFile(out)
    assert b.preset == "My: shared" and "My: shared" in b.presetNames
    (home / "junk.ozt").write_bytes(b"junk")
    assert not b.importThemeFile(str(home / "junk.ozt")) and b.preset == "My: shared"
    assert app is not None


def test_switches_take_items_off_an_imported_theme():
    img = T.theme_from_options(T.options("Classic", show_date=True)).build()
    assert P.has(img, "show_date") and P.has(img, "show_os")
    out = P.with_items(img, {"show_date": False, "show_os": False, "show_caps": True})
    assert not P.has(out, "show_date") and not P.has(out, "show_os") and P.has(out, "show_conn") and len(out) == len(img)
    T.parse(out)
    assert P.with_items(img, {}) == img


def test_switches_survive_a_theme_change_and_a_restart(home, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtGui import QGuiApplication
    from openzoom_qt.themebridge import ThemeBridge
    monkeypatch.setenv("APPDATA", str(home))
    monkeypatch.setattr(ThemeBridge, "_autostart", lambda self: None)
    app = QGuiApplication.instance() or QGuiApplication([])
    b = ThemeBridge()
    b.set("show_os", False)
    b.applyPreset("Terminal")
    assert b.get("show_os") is False
    f = home / "Mine.ozt"
    f.write_bytes(theme())
    b.importThemeFile(str(f))
    assert b.get("show_conn") is True and b.get("show_date") is False
    b.set("show_conn", False)
    b.refresh()
    assert b.preset == "My: Mine" and not P.has(b._img, "show_conn") and not P.has(b._img, "show_os")
    again = ThemeBridge()
    assert again.preset == "My: Mine" and again.get("show_conn") is False and app is not None


def test_an_imported_theme_stays_when_other_settings_change(home, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtGui import QGuiApplication
    from openzoom_qt.themebridge import ThemeBridge
    monkeypatch.setenv("APPDATA", str(home))
    monkeypatch.setattr(ThemeBridge, "_autostart", lambda self: None)
    app = QGuiApplication.instance() or QGuiApplication([])
    b = ThemeBridge()
    f = home / "Mine.ozt"
    f.write_bytes(theme())
    b.importThemeFile(str(f))
    scale = b.get("clock_scale")
    b.set("clock_scale", scale + 1)
    assert b.preset == "My: Mine" and b.get("clock_scale") == scale
    b.set("x_city", "Cluj")
    assert b.preset == "My: Mine" and b.get("x_city") == "Cluj" and app is not None


def test_picture_themes_are_listed_from_the_start():
    """A fresh process: the list must hold them although no design has been drawn yet."""
    pytest.importorskip("PySide6")
    import os
    import subprocess
    import sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = "import openzoom_qt.themebridge as b; assert 'Piri Piri' in b.designkit.DESIGNS"
    subprocess.run([sys.executable, "-c", code], cwd=root, check=True)


def test_system_page_colours_reach_an_imported_theme():
    img = T.theme_from_options(T.options("Classic")).build()
    assert T.with_system_colours(img, T.options()) == img                        # usual colours: the file as it is
    out = T.with_system_colours(img, T.options(sys_good="#123456"))
    bg, _, widgets, _ = T.parse(out)
    assert T.has_live_widgets(widgets)
    assert any(w.fg == T.hex565("#123456") for w in widgets)
    assert T.with_system_colours(out, T.options(sys_good="#ff00ff")) == out      # it has one now: not twice
