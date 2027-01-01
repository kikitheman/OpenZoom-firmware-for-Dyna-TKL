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


def c_picture(c_renderer, tmp_path, img, st, page=0, before=False, mask=None, bands_before=None, extra_env=None):
    exe, env = c_renderer
    env = dict(env, TH_PAGE=str(page), TH_MS=str(st.ms))
    if before:
        env["TH_BEFORE"] = "1"       # draw another state first, then only what changed
    if st.values:
        env["TH_VALUES"] = ",".join("%d=%d" % kv for kv in sorted(st.values.items()))
    strs = [(i, t) for i, t in enumerate(st.strings[:T.STRINGS]) if t]
    if strs:
        env["TH_STR"] = ";".join("%d=%s" % kv for kv in strs)
    if mask is not None:
        env["TH_BMASK"] = str(mask)
    if st.bands:
        env["TH_BANDS"] = ",".join(str(v) for v in st.bands)
    if bands_before is not None:
        env["TH_BANDS_BEFORE"] = ",".join(str(v) for v in bands_before)
    env.update(extra_env or {})
    env["TH_TIMER"] = "%d,%d" % (st.tmode, st.tsecs)
    env["TH_FLAGS"] = str(st.flags)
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
    th = T.Theme(widgets=[T.Widget(T.T_TIME)] * 49)
    with pytest.raises(T.ThemeError):
        th.build()


def test_a_large_theme_needs_a_screen_that_keeps_it(monkeypatch):
    """Screen firmware from before the areas moved keeps 2 MB: nothing is sent, and the sentence says why."""
    from test_oza import FakeKeyboardScreen
    dev = FakeKeyboardScreen()
    link = oza.UsbLink(dev)
    monkeypatch.setattr(oza, "theme_area", lambda link: 0x200000)
    with pytest.raises(oza.OzaError, match="newer screen firmware"):
        oza.upload(link, b"OZT1" + bytes(3 << 20), log=lambda m: None, target=1)
    assert bytes(dev.theme_flash[:16]) == b"\xff" * 16


def test_too_large_theme_is_refused_with_advice(monkeypatch):
    monkeypatch.setattr(T, "MAX_IMAGE", 0x200000 - 8)
    pics = [bytes([i]) * T.sprite_bytes(128, 128, 64) for i in range(2)]        # two of the largest moving pictures: a little over 2 MB
    th = T.Theme(widgets=[T.Widget(T.T_SPRITE, w=200, h=150, fg=128, bg=128, flags=T.S_BOB | T.S_FINE, dec=1, warn=64, aperiod=1, pic=p) for p in pics])
    with pytest.raises(T.ThemeError, match="smaller"):
        th.build()


def test_font_from_file_renders_text():
    path = next((p for p in (r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                             "/System/Library/Fonts/Supplemental/Arial.ttf") if os.path.exists(p)), None)
    if not path:
        pytest.skip("no TrueType font found")
    f = T.font_from_file(path, 30, bpp=2)
    assert 20 <= f.height <= 30 and len(f.glyphs) == 96           # printable ASCII and the degree sign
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
    assert oza.theme_area(link) == 0x940000 == T.AREA == oza.MAX_THEME + 8
    seen = []
    oza.upload(link, img, progress=seen.append, log=lambda m: None, target=1)
    assert bytes(dev.theme_flash[:len(img)]) == img and seen[-1] == 1.0
    assert bytes(dev.flash[:16]) == b"\xff" * 16              # the animation area is untouched
    T.parse(bytes(dev.theme_flash[:len(img)]))
    assert oza.delete_theme(link) and dev.theme_flash[:4] == b"\xff\xff\xff\xff"


def test_theme_larger_than_an_older_screen_keeps_is_refused_before_anything_is_written():
    from test_oza import FakeKeyboardScreen
    dev = FakeKeyboardScreen(theme_area=0x10000)
    img = b"OZT1" + bytes(0x10000)
    with pytest.raises(oza.OzaError, match="newer screen firmware"):
        oza.upload(oza.UsbLink(dev), img, log=lambda m: None, target=1)
    assert dev.up is None and bytes(dev.theme_flash) == b"\xff" * 0x10000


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


def test_iso_week_matches_the_calendar():
    import datetime
    d = datetime.date(2000, 1, 1)
    while d.year <= 2100:
        wd = (d.weekday() + 1) % 7                     # 0 = Sunday
        assert T.iso_week(d.year, d.month, d.day, wd) == d.isocalendar()[1], d
        d += datetime.timedelta(days=1)


def feed_theme():
    """Two pages built by hand with every version 2 widget."""
    ws = [T.Widget(T.T_TEXT, 8, 6, 0, 2, T.LEFT, fg=T.WHITE, text="SYSTEM"),
          T.Widget(T.T_VALUE, 8, 30, 0, 3, T.LEFT, fg=T.GREEN, alt=T.YELLOW, alt2=T.RED, slot=0, dec=0, warn=65, crit=80, text="C"),
          T.Widget(T.T_VALUE, 160, 30, 0, 3, T.LEFT, fg=T.CYAN, slot=1, dec=2, text=" V"),
          T.Widget(T.T_VALUE, 8, 60, 0, 2, T.LEFT, fg=T.WHITE, slot=2, dec=1),
          T.Widget(T.T_BAR, 8, 90, w=200, h=12, fg=T.GREEN, bg=0x2104, alt=T.YELLOW, alt2=T.RED, slot=3, warn=60, crit=90),
          T.Widget(T.T_BAR, 8, 110, w=100, h=6, fg=T.CYAN, bg=0x2104, slot=4),
          T.Widget(T.T_STRING, 8, 130, 0, 2, T.LEFT, fg=T.WHITE, slot=0, dec=14),
          T.Widget(T.T_TIME, 312, 150, 0, 2, T.RIGHT, fg=T.YELLOW, warn=-90),
          T.Widget(T.T_PAGE, fg=0x0010),
          T.Widget(T.T_WEEK, 8, 8, 0, 4, T.LEFT, fg=T.WHITE, text="W"),
          T.Widget(T.T_TIME, 160, 80, 0, 3, T.CENTRE, fg=T.CYAN, warn=330, flags=T.TIME_12H | T.TIME_AMPM)]
    return T.Theme(widgets=ws)


FEED_STATES = (T.State(values={0: 45, 1: 1234, 2: -57, 3: 40, 4: 100}, strings=["Short"]),
               T.State(values={0: 72, 1: -5, 2: 999, 3: 75, 4: 0}, strings=["A rather long track title here"], ms=300 * 9),
               T.State(values={0: 95, 3: 100, 4: 55}, strings=["A rather long track title here"], ms=300 * 40),
               T.State(sod=3600, year=2025, month=1, day=1, weekday=3), T.State(sod=82000, year=2027, month=1, day=3, weekday=0))


def test_value_bar_string_week_and_pages_match_the_firmware(c_renderer, tmp_path):
    img = feed_theme().build()
    assert T.page_count(img) == 8            # values on the first page only: the system monitor page stays
    for page in range(8):
        for st in FEED_STATES:
            assert T.render(img, st, page) == c_picture(c_renderer, tmp_path, img, st, page), (page, st.values)


def test_a_theme_with_pages_is_checked():
    th = feed_theme()
    th.widgets[1].slot = 40
    with pytest.raises(T.ThemeError):
        th.build()
    th = T.Theme(widgets=[T.Widget(T.T_PAGE)] * 8)
    with pytest.raises(T.ThemeError):
        th.build()


def test_system_page_theme_has_two_pages_and_fits():
    th = T.theme_from_options(T.options(page_system=True))
    img = th.build()
    assert T.page_count(img) == 7 and len(img) <= T.MAX_IMAGE
    pic = T.render(img, T.State(values={T.SLOTS["cpu_temp"]: 70}), 1)
    assert pic != T.render(img, T.State(), 1)           # the value reaches the picture
    assert T.page_count(T.theme_from_options(T.options()).build()) == 7     # the firmware adds its own pages


ANIM_MS = (0, 400, 1300, 2750, 6100, 9999)


def test_backgrounds_and_animations_match_the_firmware(c_renderer, tmp_path):
    """Every preset, at several moments of its animations, drawn fresh and drawn over another state (the way the
    screen redraws only what changed): the same pixels as the PC preview."""
    for name in ("Ocean", "Neon", "Sunset", "Arcade", "Terminal", "Blueprint", "Pop"):
        img = T.theme_from_options(T.options(name, page_system=True)).build()
        for page in (0, 1):
            for ms in ANIM_MS:
                st = T.State(charge=2, battery=64, leds=2, ms=ms, values={0: 70, 3: 50, 14: 12})
                want = T.render(img, st, page)
                assert want == c_picture(c_renderer, tmp_path, img, st, page), (name, page, ms)
                assert want == c_picture(c_renderer, tmp_path, img, st, page, before=True), (name, page, ms, "incremental")


def test_every_background_kind_and_animation_is_drawn():
    for kind in range(8):
        img = T.theme_from_options(T.options(back_kind=kind)).build()
        px = T.render(img, T.State(sod=-1))
        assert len(set(px)) > (1 if kind else 0), kind
    for anim in range(5):
        o = T.options(clock_anim=anim, clock_anim_t=10, clock_alt="#ff0000", bars=True, bars_anim=anim)
        img = T.theme_from_options(o).build()
        seen = {tuple(T.render(img, T.State(ms=ms))) is not None and hash(tuple(T.render(img, T.State(ms=ms)))) for ms in range(0, 1000, 130)}
        assert (len(seen) > 1) == (anim != T.A_NONE), anim


def test_a_theme_with_a_bad_background_or_animation_is_refused():
    th = T.Theme(widgets=[T.Widget(T.T_BACKDROP, flags=9)])
    with pytest.raises(T.ThemeError):
        T.parse(th.build())
    th = T.Theme(widgets=[T.Widget(T.T_TIME, anim=7)])
    with pytest.raises(T.ThemeError):
        T.parse(th.build())


def test_old_saved_settings_do_not_switch_the_live_feed_off():
    o = T.options(**{k: v for k, v in {"feed": False, "clock": "#ffffff"}.items() if k in T.DEFAULT_OPTIONS})
    assert o["live_feed"] is True and o["clock"] == "#ffffff"


def test_builtin_system_page_is_appended_to_themes_without_live_widgets(c_renderer, tmp_path):
    values = {T.SLOTS[k]: v for k, v in dict(cpu_temp=58, gpu_temp=71, cpu_load=34, gpu_load=82, ram_pct=61,
                                              cpu_fan=1180, gpu_fan=1650, disk_pct=72).items()}
    st = T.State(values=values)
    for name in ("Classic", "Sunset", "Terminal"):
        img = T.theme_from_options(T.options(name)).build()
        assert T.page_count(img) == 7 and not T.has_live_widgets(T.parse(img)[2])
        assert T.render(img, st, 1) == c_picture(c_renderer, tmp_path, img, st, 1), name
        assert T.render(img, st, 1) != T.render(img, T.State(), 1)
        assert T.render(img, st, 1) == c_picture(c_renderer, tmp_path, img, st, 1, before=True), name
    own = T.theme_from_options(T.options("Neon", page_system=True)).build()       # has its own: no second one
    assert T.page_count(own) == 7
    two = T.Theme(widgets=[T.Widget(T.T_TIME, 160, 60), T.Widget(T.T_PAGE, fg=0x0010), T.Widget(T.T_TEXT, 8, 8, text="HI")]).build()
    assert T.page_count(two) == 8                                                # status, theme page, five built-in
    assert T.render(two, st, 2) == c_picture(c_renderer, tmp_path, two, st, 2)


def test_sysimg_header_is_what_the_generator_writes():
    import importlib.util
    import os
    root = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "screen", "app")
    spec = importlib.util.spec_from_file_location("gen_sysimg", os.path.join(root, "gen_sysimg.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    with open(os.path.join(root, "sysimg.h"), encoding="utf-8", newline="") as f:
        assert f.read().replace("\r\n", "\n") == mod.header_text()
    with open(os.path.join(root, "wxicons.h"), encoding="utf-8", newline="") as f:
        assert f.read().replace("\r\n", "\n") == mod.icons_text()


def test_weather_icons_match_the_firmware(c_renderer, tmp_path):
    img = T.Theme(widgets=[T.Widget(T.T_TIME, 160, 60)]).build()
    for n in range(0, len(T.WX_ICONS) + 2):                          # 0 and one too many: no icon
        st = T.State(values={T.SLOTS["wx_code"]: n, T.SLOTS["wx_temp"]: -12}, strings=["", "Bucharest"])
        assert T.render(img, st, 2) == c_picture(c_renderer, tmp_path, img, st, 2), n
        assert T.render(img, st, 2) == c_picture(c_renderer, tmp_path, img, st, 2, before=True), n


def test_builtin_pages_match_the_firmware(c_renderer, tmp_path):
    img = T.Theme(widgets=[T.Widget(T.T_TIME, 160, 60)]).build()
    S = T.SLOTS
    st = T.State(values={S["wx_temp"]: -34, S["wx_hi"]: 41, S["wx_lo"]: -8, S["wx_hum"]: 63, S["wx_wind"]: 17, S["notif_count"]: 12, S["cpu_temp"]: 58, S["wpm"]: 74, S["keys"]: 1234,
                         S["media_progress"]: 40, S["media_pos"]: 83, S["media_len"]: 3725},
                 strings=["Artist - A long track title", "Paris  Light rain", "Discord: hello there", "3 Discord  9 Mail"],
                 sod=3600, year=2026, month=12, day=15, weekday=2, tsecs=754, tmode=3)
    pages = T.page_count(img)
    assert pages == 7
    for ms in (0, 100, 3250):
        for wpm in (0, 40, 120):
            st2 = T.State(values={S["wpm"]: wpm}, ms=ms)
            assert T.render(img, st2, 6) == c_picture(c_renderer, tmp_path, img, st2, 6), (ms, wpm)
    for page in range(1, pages):
        pic = T.render(img, st, page)
        assert pic == c_picture(c_renderer, tmp_path, img, st, page), page
        assert pic == c_picture(c_renderer, tmp_path, img, st, page, before=True), page
        assert pic != T.render(img, T.State(), page)


# ---------------------------------------------------------------- the audio spectrum page and widget (command 0x75)

SPECTRUM_PAGE = 7                     # status page, then the six default built-in pages, then the spectrum (mask 0x7F)


def _plain_theme():
    return T.Theme(widgets=[T.Widget(T.T_TIME, 160, 60)]).build()


def test_spectrum_page_exists_only_when_asked_for():
    img = _plain_theme()
    assert T.page_count(img) == 7 and T.page_count(img, T.BUILTIN_EVERY) == 8       # off by default, like the firmware's mask 0x3F
    own = T.theme_from_options(T.options("Neon", page_system=True)).build()           # has its own system page: one built-in less
    assert T.page_count(own) == 7 and T.page_count(own, T.BUILTIN_EVERY) == 8
    assert T.BUILTIN_NAMES[6] == "Audio spectrum" and T.BUILTIN_SPECTRUM == 0x40 and T.BUILTIN_ALL | T.BUILTIN_SPECTRUM == T.BUILTIN_EVERY


def test_spectrum_page_matches_the_firmware(c_renderer, tmp_path):
    img = _plain_theme()
    rnd = random.Random(7)
    patterns = ([0] * 16, [255] * 16, list(range(0, 256, 16)), [rnd.randrange(256) for _ in range(16)],
                [rnd.randrange(256) for _ in range(16)], [1, 2, 3, 128, 254, 255, 0, 59, 60, 61, 84, 85, 86, 100, 150, 200])
    for bands in patterns:
        st = T.State(bands=bands)
        pic = T.render(img, st, SPECTRUM_PAGE, T.BUILTIN_EVERY)
        assert pic == c_picture(c_renderer, tmp_path, img, st, SPECTRUM_PAGE, mask=0x7F), bands
        assert pic != T.render(img, T.State(), SPECTRUM_PAGE, T.BUILTIN_EVERY) or not any(bands)


def test_spectrum_redraws_only_changes_and_gets_the_same_picture(c_renderer, tmp_path):
    img = _plain_theme()
    rnd = random.Random(11)
    for _ in range(6):
        before = [rnd.randrange(256) for _ in range(16)]
        after = [v if rnd.random() < 0.5 else rnd.randrange(256) for v in before]       # some bars unchanged, some up, some down
        st = T.State(bands=after, ms=3250)
        assert c_picture(c_renderer, tmp_path, img, st, SPECTRUM_PAGE, before=True, mask=0x7F, bands_before=before) == \
            T.render(img, st, SPECTRUM_PAGE, T.BUILTIN_EVERY), (before, after)


def test_spectrum_widget_geometry_and_zones_match_the_firmware(c_renderer, tmp_path):
    rnd = random.Random(5)
    for n, gap, x, y, w, h, warn, crit in ((24, 1, 0, 0, 320, 172, 0, 0), (1, 8, 10, 10, 100, 50, 50, 90), (7, 3, 13, 21, 251, 99, 30, 30),
                                           (24, 2, 6, 28, 308, 136, 60, 85), (3, 1, 300, 150, 20, 22, 0, 40), (12, 4, 5, 5, 200, 7, 90, 10)):
        wd = T.Widget(T.T_SPECTRUM, x, y, 0, gap, T.LEFT, w=w, h=h, fg=0x07E0, bg=0x0010, alt=0xFFE0, alt2=0xF800, dec=n, warn=warn, crit=crit)
        img = T.Theme(widgets=[wd]).build()
        for _ in range(3):
            bands = [rnd.randrange(256) for _ in range(n)]
            st = T.State(bands=bands)
            assert T.render(img, st) == c_picture(c_renderer, tmp_path, img, st), (n, gap, x, y, w, h, warn, crit)
            before = [rnd.randrange(256) for _ in range(n)]
            assert T.render(img, st) == c_picture(c_renderer, tmp_path, img, st, before=True, bands_before=before), (n, gap)


def test_spectrum_widget_is_checked_like_the_firmware_checks_it():
    for n in (0, 25):
        with pytest.raises(T.ThemeError):
            T.Theme(widgets=[T.Widget(T.T_SPECTRUM, 0, 0, w=100, h=50, dec=n)]).build()
    ok = T.Theme(widgets=[T.Widget(T.T_SPECTRUM, 0, 0, w=100, h=50, dec=24)]).build()
    assert T.parse(ok)[2][0].type == T.T_SPECTRUM
    bad = bytearray(ok)
    bad[T.parse.__globals__["HEADER"] + 25] = 0          # the bar count of the only widget
    with pytest.raises(T.ThemeError):
        T.parse(bytes(bad))


def test_band_fall_off_model():
    m = T.BandState(4)
    m.feed([200, 100, 0, 255], 0)
    assert m.band == [200, 100, 0, 255]                  # a rise is instant
    m.feed([0, 100, 0, 100], 100)
    assert m.band == [200 - 50, 100, 0, 255 - 39]        # a fall closes a quarter of the gap (rounded up)
    for _ in range(200):
        m.feed([0] * 4, 200)
    assert m.band == [0] * 4                             # and always arrives
    m.feed([240, 8, 1, 0], 1000)
    m.advance(1100)                                      # 100 ms after the frame: not idle
    assert m.band == [240, 8, 1, 0]
    m.advance(1300)                                      # 300 ms: the bars sink one step
    assert m.band == [240 - 31, 8 - 2, 0, 0]
    m.advance(1320)                                      # less than 50 ms after the last step: nothing
    assert m.band == [209, 6, 0, 0]
    for t in range(1350, 8000, 50):
        m.advance(t)
    assert m.band == [0] * 4


def test_band_sequence_with_fall_off_matches_the_firmware(c_renderer, tmp_path):
    img = _plain_theme()
    rnd = random.Random(3)
    frames = [[rnd.randrange(256) for _ in range(16)] for _ in range(8)] + [[0] * 16, [40] * 16]
    steps = [1300, 1320, 1350, 1400, 1650, 2000, 2400]
    m = T.BandState(24)
    for k, f in enumerate(frames):
        m.feed(f, 100 * k)
        m.advance(100 * k)
    for ms in steps:
        m.advance(ms)
    assert any(m.band[:16]) and m.band[16:] == [0] * 8
    env = {"TH_BANDS_SEQ": ";".join(",".join(map(str, f)) for f in frames), "TH_BANDS_STEPS": ",".join(map(str, steps))}
    st = T.State(bands=m.band[:16])
    assert c_picture(c_renderer, tmp_path, img, st, SPECTRUM_PAGE, mask=0x7F, extra_env=env) == T.render(img, st, SPECTRUM_PAGE, T.BUILTIN_EVERY)


def test_spectrum_page_colours_from_the_pc(c_renderer, tmp_path):
    """Command 0x74 can bring the three bar colours: only the built-in spectrum page takes them."""
    img, st = _plain_theme(), T.State(bands=[0, 60, 120, 200, 255] * 3 + [90])
    own = c_picture(c_renderer, tmp_path, img, st, SPECTRUM_PAGE, mask=0x7F)
    new = c_picture(c_renderer, tmp_path, img, st, SPECTRUM_PAGE, mask=0x7F, extra_env={"TH_SPCOL": "31,2047,65535"})
    swap = {T.GREEN: 31, T.YELLOW: 2047, T.RED: 65535}
    assert new == [swap.get(v, v) for v in own] and new != own
    widget = T.Theme(widgets=[T.Widget(T.T_SPECTRUM, 6, 28, 0, 2, w=308, h=136, fg=T.GREEN, dec=16)]).build()
    assert c_picture(c_renderer, tmp_path, widget, st) == \
        c_picture(c_renderer, tmp_path, widget, st, extra_env={"TH_SPCOL": "31,2047,65535"})


def test_now_playing_page_matches_the_firmware_and_leaves_the_cover_free(c_renderer, tmp_path):
    S = T.SLOTS
    st = T.State(values={S["media_pos"]: 49, S["media_left"]: -151, S["media_len"]: 200, S["media_progress"]: 25},
                 strings=["", "", "", "", "A Long Artist Name", "A Long Song Title"])
    img = _plain_theme()
    page = SPECTRUM_PAGE - 3                                # mask 0x7F: now playing is the fourth built-in page, spectrum the seventh
    c = c_picture(c_renderer, tmp_path, img, st, page, mask=0x7F)
    assert c == list(T.render(img, st, page, mask=0x7F))
    box = {c[y * 320 + x] for y in range(T.COVER_Y, T.COVER_Y + T.COVER) for x in range(T.COVER_X, T.COVER_X + T.COVER)}
    assert box == {T.BLACK}
    assert any(c[y * 320 + x] != T.BLACK for y in range(112, 133) for x in range(6, 24))      # the minus sign of -2:31


TRACKS = (("Ulver", "I Troldskog Faren Vild"), ("", "Hi"), ("Artist", ""), ("", ""), ("A Very Long Artist Name Of Many Words", "x" * 60),
          ("Godspeed You! Black Emperor", "Storm: Lift Yr. Skinny Fists, Like Antennas to Heaven, Gathering Storm, and more words"))


@pytest.mark.parametrize("opts", [{}, {"np_left": True}, {"np_left": True, "np_time_size": 4}, {"np_cover": False, "np_left": True, "np_time_size": 3},
                                  {"np_rows": False}, {"np_artist": False, "np_bar": False, "np_elapsed": False, "np_c2": "#ff8000"},
                                  {"np_left": True, "np_c3": "#ff0000", "np_c5": "#00ff00", "np_c4": "#0000ff", "np_c6": "#ffff00", "np_bg": "#400040"}])
def test_now_playing_page_from_the_pc(c_renderer, tmp_path, opts):
    """Every page fits the screen's 448 bytes, passes the firmware's own check, is drawn the same and leaves the cover free."""
    S = T.SLOTS
    for artist, title in TRACKS:
        page_img = T.now_playing_page(opts, artist, title)
        assert len(page_img) <= T.PC_PAGE_MAX
        (tmp_path / "np.ozt").write_bytes(page_img)
        st = T.State(values={S["media_pos"]: 754, S["media_left"]: -3599, S["media_progress"]: 25}, strings=["", "", "", "", artist, title])
        page = SPECTRUM_PAGE - 3
        c = c_picture(c_renderer, tmp_path, _plain_theme(), st, page, mask=0x7F, extra_env={"TH_MEDIA": str(tmp_path / "np.ozt")})
        assert c == list(T.render(_plain_theme(), st, page, mask=0x7F, media=page_img))
        if opts.get("np_cover", True):
            assert {c[y * 320 + x] for y in range(T.COVER_Y, T.COVER_Y + T.COVER) for x in range(T.COVER_X, 320)} == {T.hex565(opts.get("np_bg", "#000000"))}
        # no text row may run into another one
        boxes = sorted((w.y, w.y + (w.h or 7 * w.scale)) for w in T.parse(page_img)[2] if w.align != T.RIGHT)
        assert all(a[1] <= b[0] for a, b in zip(boxes, boxes[1:])) and all(b[1] <= 172 for b in boxes)


def test_song_name_rows():
    texts = lambda title, **o: [(w.scale, w.text) for w in T.now_playing_widgets(o, "", title) if w.type == T.T_TEXT]
    assert texts("Faren Vild") == [(3, "Faren Vild")]                                      # one row in large letters
    assert texts("I Troldskog Faren Vild") == [(3, "I Troldskog"), (3, "Faren Vild")]      # two rows in large letters
    assert [s for s, _ in texts("A Much Longer Song Name That Goes On")] == [2, 2, 2]      # too long for that: small ones
    assert len(texts("word " * 40)) == 4 and texts("word " * 40)[-1][1].endswith("...")
    assert not any(w.slot == T.SLOTS["media_left"] for w in T.now_playing_widgets({}, "A", "B") if w.type == T.T_VALUE)


def test_unticked_pages_leave_the_screen_and_the_preview(tmp_path, monkeypatch):
    import tkinter as tk
    from openzoom_app import extras_card, settings, spectrum_card, theme_tab
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "s.json"))
    sent = []
    monkeypatch.setattr(extras_card, "send", lambda tab, frames: sent.extend(frames))
    monkeypatch.setattr(theme_tab.ThemeTab, "_feed_toggled", lambda self: None)
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    try:
        tab = theme_tab.ThemeTab(root, lambda *a: None)
        for key in ("bp_timer", "bp_pet"):
            tab.v[key].set(False)
        extras_card._pages(tab)
        tab._refresh_now()
        names = tab.page_cb.cget("values")
        assert "Timer" not in names and "Typing pet" not in names and "Now playing" in names
        assert sent[-1][5] == 0x0F                              # mask: system, weather, notifications, now playing
        tab.page_v.set("Now playing")
        tab._refresh_now()
        assert tab._img
        assert settings.load()["screen_theme"]["bp_pet"] is False
    finally:
        root.destroy()


@pytest.mark.parametrize("show", [0, 1, 2])
def test_notifications_page_from_the_pc(c_renderer, tmp_path, show):
    long = ("A Very Long Application Name", "Someone With A Very Long Name Indeed", "word " * 60)
    for items in ([], [("WhatsApp", "Anna", "Hi")], [long] * 99, [("WhatsApp", "Anna", "x" * 300), ("Slack", "", ""), long, long, long, long]):
        page_img = T.notifications_page({"nt_show": show}, items)
        assert len(page_img) <= T.PC_PAGE_MAX
        (tmp_path / "nt.ozt").write_bytes(page_img)
        page = SPECTRUM_PAGE - 4
        c = c_picture(c_renderer, tmp_path, _plain_theme(), T.State(), page, mask=0x7F, extra_env={"TH_NOTIF": str(tmp_path / "nt.ozt")})
        assert c == list(T.render(_plain_theme(), T.State(), page, mask=0x7F, notif=page_img))
        ws = T.parse(page_img)[2]
        letters = T.system_font({})
        for w in ws:
            if w.type in (T.T_TEXT, T.T_PARA):
                rows = w.text.split("\n")
                assert all(w.x + letters.width(r, w.font, w.scale) <= 320 if w.align == T.LEFT else letters.width(r, w.font, w.scale) <= w.x for r in rows)
                high = letters.height(w.font, w.scale, rows[0])
                assert w.y + (len(rows) - 1) * (w.h if w.type == T.T_PARA else 0) + high <= 172
        assert ws[0].text == str(len(items))


def test_now_playing_colours_reach_their_parts():
    o = {"np_left": True, "np_c1": "#ff0000", "np_c2": "#00ff00", "np_c3": "#0000ff", "np_c4": "#ffff00", "np_c5": "#ff00ff", "np_c6": "#00ffff", "np_bg": "#808080"}
    bg, _, ws, _ = T.parse(T.now_playing_page(o, "Artist", "Song"))
    h = T.hex565
    assert bg == h("#808080") and all(w.bg == bg for w in ws if w.type != T.T_BAR)
    bar = next(w for w in ws if w.type == T.T_BAR)
    assert (bar.fg, bar.alt, bar.alt2, bar.bg) == (h("#ffff00"),) * 3 + (h("#00ffff"),)
    assert {w.text: w.fg for w in ws if w.type == T.T_TEXT} == {"Artist": h("#ff0000"), "Song": h("#00ff00")}
    assert {w.slot: w.fg for w in ws if w.type == T.T_VALUE} == {T.SLOTS["media_pos"]: h("#0000ff"), T.SLOTS["media_left"]: h("#ff00ff")}


def test_now_playing_colour_sets_are_complete():
    from openzoom_app import nowplaying_card as C
    assert all(len(c) == len(C.COLOURS) for c in C.SETS.values())
    assert C.set_name(T.DEFAULT_OPTIONS) == "Classic" and C.set_name({**T.DEFAULT_OPTIONS, "np_c1": "#123456"}) == "Custom"


def test_the_firmware_has_the_same_letters_and_all_of_ascii():
    """Both copies of the built-in font; a message may hold any printable character."""
    import ast
    import re
    head = open(os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "screen", "app", "font5x7.h"), encoding="utf-8").read()
    chars = ast.literal_eval(re.search(r'font_chars\[\] = (".*");', head).group(1))
    rows = [tuple(int(v, 16) for v in r.split(",")) for r in re.findall(r"^    \{([^}]*)\},", head, re.M)]
    assert len(rows) == len(chars) and {c: tuple(r) for c, r in T._GLYPHS.items()} == dict(zip(chars, rows))
    assert {chr(c) for c in range(32, 127)} - {chr(c) for c in range(97, 123)} | {T.DEGREE} == set(chars)


def test_theme_tab_notifications_and_colour_controls(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk
    from openzoom_app import nowplaying_card as C, settings, theme_tab
    monkeypatch.setattr(settings, "load", lambda: {"screen_theme": {**T.DEFAULT_OPTIONS, "live_feed": False}})
    monkeypatch.setattr(settings, "update", lambda *a, **k: None)
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    root.withdraw()
    try:
        tab = theme_tab.ThemeTab(root, lambda *a: None)

        def boxes(w):
            for ch in w.winfo_children():
                if isinstance(ch, ttk.Combobox):
                    yield ch
                yield from boxes(ch)

        def choose(value):
            for box in (b for b in boxes(tab) if value in b.cget("values")):
                if "Fire" in box.cget("values") and "Mint" in box.cget("values") and box.cget("width") != 20:
                    continue                                    # the spectrum card has sets with the same names
                box.set(value)
                box.event_generate("<<ComboboxSelected>>")
                root.update()
        choose("App, sender and message")
        assert tab.o["nt_show"] == T.NOTIF_MESSAGE and tab.page_v.get() == "Notifications"
        tab._refresh_now()
        choose("Fire")
        assert tuple(tab.o[k] for k, _ in C.COLOURS) == C.SETS["Fire"] and tab.page_v.get() == "Now playing"
        tab._refresh_now()
        tab.preset.set("Terminal")
        tab._apply_preset()                                     # a look of the theme leaves these pages alone
        assert tab.o["np_c1"] == C.SETS["Fire"][0] and tab.o["nt_show"] == T.NOTIF_MESSAGE
    finally:
        root.destroy()


ALL_SPOTS = {"spot_top": "CPU temperature", "spot_mid": "Weather temperature", "spot_low": "Notifications"}


@pytest.mark.parametrize("preset", ["Classic", "Sunset", "Minimal", "Day planner"])
def test_values_on_the_status_page(c_renderer, tmp_path, preset):
    """Drawn alike by both, over nothing else, and the built-in system monitor page stays."""
    plain, S = T.options(preset), T.SLOTS
    o = T.options(preset, **ALL_SPOTS)
    img = T.theme_from_options(o).build()
    st = T.State(values={S["wx_temp"]: -12, S["cpu_temp"]: 100, S["notif_count"]: 99}, battery=100, conn=4, leds=2)
    assert c_picture(c_renderer, tmp_path, img, st, 0) == list(T.render(img, st, 0))
    assert T.page_count(img) == T.page_count(T.theme_from_options(plain).build())
    status = [w for w in T.theme_from_options(o).widgets if w.type != T.T_BACKDROP]
    vals = [w for w in status if w.type == T.T_VALUE]
    assert {w.slot for w in vals} | {S[T.SPOTS[o[k]][0]] for k in T.spots_without_room(o)} == {S["wx_temp"], S["cpu_temp"], S["notif_count"]}
    assert S["wx_temp"] in {w.slot for w in vals} or preset == "Day planner"     # no room beside its large date

    def ink(ws):
        th = T.Theme(T.BLACK, 0, [T.Widget(**{**vars(w), "fg": T.WHITE, "bg": T.BLACK, "alt": T.WHITE, "alt2": T.WHITE, "anim": 0}) for w in ws],
                     T.theme_from_options(o).fonts)
        return {i for i, v in enumerate(T.render(th, st, 0)) if v}
    for w in vals:
        assert not ink([w]) & ink([x for x in status if x is not w])


def test_a_spot_without_room_is_reported():
    o = T.options("Classic", screen_font="pixel", **ALL_SPOTS)  # large pixel letters, with the Caps Lock badge in the bottom row
    assert T.spots_without_room(o) == ["spot_low"]
    assert T.spots_without_room({**o, "show_caps": False}) == [] and T.spots_without_room(T.options("Classic")) == []


def _picture_theme(widgets, fonts=()):
    from PIL import Image
    im = Image.new("RGB", (320, 172))
    im.putdata([(x * 255 // 319, y * 255 // 171, (x ^ y) & 255) for y in range(172) for x in range(320)])
    pic = T.picture(im)
    return T.Theme(T.BLACK, 0, [T.Widget(T.T_BACKDROP, flags=T.B_PHOTO, pic=pic)] + list(widgets), list(fonts))


def test_picture_background_matches_the_firmware(c_renderer, tmp_path):
    th = _picture_theme([T.Widget(T.T_TIME, 160, 40, 1, 2, T.CENTRE, fg=T.WHITE, flags=T.F_TRANS | 1),
                         T.Widget(T.T_CAPS, 20, 140, 0, 3, fg=T.BLACK, alt=T.YELLOW, flags=T.F_BACKERASE)], [own_font()])
    img = th.build()
    for st in STATES:
        want = list(T.render(img, st))
        assert want == c_picture(c_renderer, tmp_path, img, st) == c_picture(c_renderer, tmp_path, img, st, before=True)
    assert len(set(want)) > 5000                                  # not 256 colours any more
    two = _picture_theme([T.Widget(T.T_PAGE, fg=0)])
    two.widgets.append(T.Widget(T.T_BACKDROP, flags=T.B_PHOTO, pic=two.widgets[0].pic))
    assert len(two.build()) < T.PHOTO_BYTES + 400               # stored once for both pages
    bad = bytearray(img)
    off = 64 + 4
    bad[off:off + 4] = (len(img) - T.PHOTO_BYTES + 1).to_bytes(4, "little")
    with pytest.raises(T.ThemeError):
        T.parse(bytes(bad))
    default = T.theme_from_options(T.options()).build()            # the firmware shows its own page instead
    assert c_picture(c_renderer, tmp_path, bytes(bad), STATES[0]) == list(T.render(default, STATES[0]))


@pytest.mark.parametrize("kind", range(5))
def test_moving_dots_match_the_firmware_and_leave_no_trace(c_renderer, tmp_path, kind):
    """Drawn fresh at a time, and moved there step by step: the same picture, with the text untouched."""
    text = [T.Widget(T.T_TIME, 160, 60, 1, 3, T.CENTRE, fg=T.WHITE, flags=T.F_TRANS), T.Widget(T.T_BATTERY_ICON, 260, 8, fg=T.WHITE, bg=T.BLACK)]
    for size in (1, 2, 3):
        dots = T.Widget(T.T_MOTION, 10, 5, 0, size, w=300, h=160, fg=T.WHITE, alt=T.YELLOW, flags=kind, dec=7, aperiod=25)
        img, plain = _picture_theme([dots] + text, [own_font()]).build(), _picture_theme(text, [own_font()]).build()
        a, b = T.State(ms=1000), T.State(ms=9000)
        first, last = T.render(img, a), T.render(img, b)
        assert list(first) == c_picture(c_renderer, tmp_path, img, a) and first != last
        assert list(last) == c_picture(c_renderer, tmp_path, img, a, extra_env={"TH_MOTION_TO": "9000"})
        still = T.render(plain, b)
        assert 0 < sum(x != y for x, y in zip(last, still)) <= 7 * 5 * size * max(size, 1)
        assert all(last[y * 320 + x] == still[y * 320 + x] for y in range(8, 32) for x in range(260, 304))      # the battery


def test_dark_edge_round_letters_is_the_same_on_screen_and_in_preview(c_renderer, tmp_path):
    font = T.padded(own_font(height=20))
    assert font.height == 24 and font.spacing == 0
    for trans in (T.F_TRANS, 0):
        clock = T.Widget(T.T_TIME, 20, 30, 1, 1, fg=0xFFFF, bg=T.hex565("#305070"), flags=1 | T.F_OUTLINE | trans)
        img = T.Theme(T.hex565("#80a0c0"), 0, [clock], [font]).build()
        st = T.State(sod=10 * 3600 + 24 * 60 + 36)
        shot = T.render(img, st)
        assert shot == c_picture(c_renderer, tmp_path, img, st)
        assert T.EDGE_COLOUR in shot


def test_bytes_behind_the_items_are_not_an_item(c_renderer, tmp_path):
    """A font 12 pixels high begins with the number of the live value item. It lies right behind the last item, and was taken for one: the screen then left its
    own system page out, as if the theme had live values itself."""
    def own(height):
        page = [T.Widget(T.T_TIME, 8, 8), T.Widget(T.T_PAGE), T.Widget(T.T_DATE, 8, 8)]
        return T.Theme(widgets=page, fonts=[own_font(height)]).build()
    img = own(12)
    assert img[64 + 32 * 3] == T.T_VALUE
    st = T.State(values={0: 50})
    assert c_picture(c_renderer, tmp_path, img, st, page=2, mask=0x3F) == c_picture(c_renderer, tmp_path, own(14), st, page=2, mask=0x3F)


def test_a_text_wider_than_the_screen_clears_inside_it(c_renderer, tmp_path):
    """The letters are others, and less high, when the system letters lack one; what the higher ones covered is cleared, never beyond the screen."""
    for size in range(1, 9):
        img = T.Theme(widgets=[T.Widget(T.T_STRING, 200, 20, 0, size, slot=0)]).build()
        c_picture(c_renderer, tmp_path, img, T.State(strings=["\x7f" * 31] + [""] * 5), before=True, extra_env={"TH_STR_BEFORE": "A"})
