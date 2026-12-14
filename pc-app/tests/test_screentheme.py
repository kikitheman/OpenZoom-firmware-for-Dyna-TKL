"""Screen themes: the format, the preview renderer against the screen firmware's own drawing code, and the upload."""
import os
import random
import struct
import subprocess

import pytest

from openzoom_app import oza, screentheme as T

HERE = os.path.dirname(__file__)
SRC = os.path.join(HERE, "..", "..", "firmware", "screen", "app", "test", "theme_host.c")


def _host_gcc():
    import shutil
    for c in (shutil.which("gcc"), r"C:\QMK_MSYS\mingw64\bin\gcc.exe"):
        if c and os.path.exists(c):
            return c
    return None


@pytest.fixture(scope="module")
def c_renderer(tmp_path_factory):
    gcc = _host_gcc()
    if not gcc:
        pytest.skip("no host C compiler")
    exe = str(tmp_path_factory.mktemp("th") / "theme_host.exe")
    env = dict(os.environ, PATH=os.path.dirname(gcc) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([gcc, "-O1", "-Wall", "-Wextra", "-Werror", "-o", exe, SRC], check=True, env=env)
    return exe, env


def own_font(height=14, bpp=4, first=32, last=126, seed=3):
    """A made-up bitmap font (own content, no real typeface): random glyph shapes of varying width."""
    rnd = random.Random(seed)
    glyphs = []
    for code in range(first, last + 1):
        w = 4 + code % 7
        rowbytes = (w * bpp + 7) // 8
        glyphs.append((w, bytes(rnd.randrange(256) for _ in range(rowbytes * height))))
    return T.Font(height, bpp, first, glyphs, spacing=2, name="own")


def c_picture(c_renderer, tmp_path, img, st):
    exe, env = c_renderer
    f, out = tmp_path / "t.ozt", tmp_path / "t.rgb"
    f.write_bytes(img)
    args = [str(v) for v in (st.charge, st.battery, st.os, st.conn, st.layer, st.leds, st.sod, st.year, st.month, st.day, st.weekday)]
    subprocess.run([exe, str(out), str(f)] + args, check=True, env=env)
    data = out.read_bytes()
    return list(struct.unpack("<%dH" % (len(data) // 2), data))


STATES = (T.State(), T.State(charge=2, battery=100, os=2, conn=4, layer=3, leds=2, sod=0, month=1, day=31, weekday=0),
          T.State(battery=9, conn=1, sod=86399, month=2, day=28, weekday=6, leds=2), T.State(battery=0, conn=0, sod=-1, year=0))


def test_every_preset_matches_the_firmware_drawing(c_renderer, tmp_path):
    for name in T.PRESETS:
        for opts in ({}, {"hour12": True, "ampm": True, "seconds": True, "show_date": True, "show_weekday": True},
                     {"label": "Hello", "date_format": 3, "show_date": True}):
            img = T.theme_from_options(T.options(name, **opts)).build()
            for st in STATES:
                assert T.render(img, st) == c_picture(c_renderer, tmp_path, img, st), (name, opts)


def test_custom_fonts_match_the_firmware_drawing(c_renderer, tmp_path):
    for bpp in (1, 2, 4):
        th = T.theme_from_options(T.options("Classic"))
        font = own_font(bpp=bpp)
        th.fonts = [font, own_font(height=30, bpp=bpp, first=48, last=90, seed=5)]
        for w in th.widgets:
            w.font = 1 if w.type != T.T_TIME else 2
            w.scale = 1 if w.type != T.T_TIME else 2
        img = th.build()
        for st in STATES:
            assert T.render(img, st) == c_picture(c_renderer, tmp_path, img, st), bpp


def test_classic_theme_equals_the_built_in_one(c_renderer, tmp_path):
    exe, env = c_renderer
    out = tmp_path / "b.rgb"
    subprocess.run([exe, str(out), "-"] + [str(v) for v in (0, 87, 1, 5, 1, 2, 13 * 3600 + 7 * 60 + 9, 2026, 12, 14, 1)],
                   check=True, env=env)
    built_in = list(struct.unpack("<%dH" % (320 * 172), out.read_bytes()))
    assert T.render(T.theme_from_options(T.options("Classic")), T.State(leds=2)) == built_in


def test_image_is_checked_like_the_firmware_checks_it():
    img = T.theme_from_options(T.options()).build()
    T.parse(img)
    for bad in (img[:40], b"XXXX" + img[4:], img[:4] + struct.pack("<I", len(img) + 1) + img[8:]):
        with pytest.raises(T.ThemeError):
            T.parse(bad)
    th = T.theme_from_options(T.options())
    th.widgets[0].font = 2
    with pytest.raises(T.ThemeError):
        th.build()
    th = T.Theme(widgets=[T.Widget(T.T_TIME)] * 25)
    with pytest.raises(T.ThemeError):
        th.build()


def test_too_large_theme_is_refused_with_advice():
    th = T.Theme(fonts=[own_font(height=64, bpp=4)] * 4)
    th.fonts[0].glyphs = [(64, bytes(32 * 64))] * 95
    th.fonts = [th.fonts[0]] * 4
    with pytest.raises(T.ThemeError, match="smaller"):
        th.build()


def test_font_from_file_renders_text():
    path = next((p for p in (r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                             "/System/Library/Fonts/Supplemental/Arial.ttf") if os.path.exists(p)), None)
    if not path:
        pytest.skip("no TrueType font found")
    f = T.font_from_file(path, 30, bpp=2)
    assert 20 <= f.height <= 30 and len(f.glyphs) == 95
    w, bits = f.glyphs[ord("8") - 32]
    assert any(bits) and len(bits) == f.height * ((w * 2 + 7) // 8)
    th = T.theme_from_options(T.options(clock_font=path, clock_font_px=48))
    px = T.render(th.build())
    assert len(px) == 320 * 172 and len(set(px)) > 3


def test_options_round_trip_and_hex(tmp_path):
    o = T.options("Ocean", label="Hi")
    T.save_options(o, str(tmp_path / "o.json"))
    assert T.load_options(str(tmp_path / "o.json")) == o
    assert T.to_hex(T.hex565("#ff8000")) in ("#ff8100", "#ff8000", "#ff8200")
    with pytest.raises(T.ThemeError):
        T.hex565("red")


def test_theme_upload_end_to_end():
    from test_oza import FakeKeyboardScreen
    th = T.theme_from_options(T.options("Ocean"))
    th.fonts = [own_font()]
    for w in th.widgets:
        w.font = 1
    img = th.build()
    dev = FakeKeyboardScreen()
    link = oza.UsbLink(dev)
    assert oza.theme_area(link) == 0x40000
    seen = []
    oza.upload(link, img, progress=seen.append, log=lambda m: None, target=1)
    assert bytes(dev.theme_flash[:len(img)]) == img and seen[-1] == 1.0
    assert bytes(dev.flash[:16]) == b"\xff" * 16              # the animation area is untouched
    T.parse(bytes(dev.theme_flash[:len(img)]))
    assert oza.delete_theme(link) and dev.theme_flash[:4] == b"\xff\xff\xff\xff"


def test_theme_upload_needs_screen_firmware_v5():
    from test_oza import FakeKeyboardScreen
    dev = FakeKeyboardScreen()
    dev.themes = False
    link = oza.UsbLink(dev)
    assert oza.theme_area(link) is None
    with pytest.raises(oza.OzaError, match="v5"):
        oza.upload(link, T.theme_from_options(T.options()).build(), log=lambda m: None, target=1)
    assert bytes(dev.flash[:8]) == b"\xff" * 8                # nothing was written


def test_theme_tab_builds_and_sends(tmp_path, monkeypatch):
    import tkinter as tk
    from test_oza import FakeKeyboardScreen
    from openzoom_app import settings, theme_tab
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "s.json"))
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    dev, status = FakeKeyboardScreen(), []
    dev.close = lambda: None
    try:
        tab = theme_tab.ThemeTab(root, lambda *a: status.append(a), find_path=lambda: "x", make_transport=lambda p: dev)
        tab.preset.set("Terminal")
        tab._apply_preset()
        root.update()
        tab._refresh_now()
        assert tab._img and tab._img[:4] == b"OZT1"
        tab.send()
        for _ in range(200):
            root.update()
            if status and status[-1][0] in ("Done", "Error"):
                break
            import time
            time.sleep(0.02)
        assert status[-1][0] == "Done", status
        assert bytes(dev.theme_flash[:len(tab._img)]) == tab._img
        assert settings.load()["screen_theme"]["clock"] == T.PRESETS["Terminal"]["clock"]
    finally:
        root.destroy()
