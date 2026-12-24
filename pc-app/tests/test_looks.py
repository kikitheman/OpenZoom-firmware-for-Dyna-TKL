# SPDX-License-Identifier: GPL-3.0-or-later
"""The looks Glass and Calm of the screen's own pages: the app's drawing (looks.py) against the firmware's (looks.h)."""
import os
import random

import pytest

from openzoom_app import designs, looks as K, screentheme as T  # noqa: F401
from test_screentheme import c_picture, c_renderer  # noqa: F401

S = T.SLOTS
ALL = 0x3FF
VALUES = {S[k]: v for k, v in dict(cpu_temp=54, gpu_temp=66, cpu_load=24, gpu_load=93, ram_pct=54, disk_pct=61, cpu_fan=1240, gpu_fan=980, net_down=24, wx_temp=-4, wx_hi=6, wx_lo=1,
                                   wx_hum=78, wx_wind=14, wx_code=4, notif_count=3, media_pos=91, media_left=-151, media_progress=38, wpm=72, keys=8412).items()}
WORDS = ["", "Berlin", "Mail: Anna Weber", "2 Mail  1 Chat", "Open Road", "Night Owl"]
BANDS = [107, 178, 234, 204, 158, 188, 140, 168, 122, 92, 132, 102, 71, 87, 51, 33]
STATES = [T.State(values=VALUES, strings=WORDS, bands=BANDS, tsecs=765, tmode=3, ttotal=1500, layer=2, month=12, day=24, weekday=4),
          T.State(),
          T.State(values={**VALUES, S["wx_code"]: 11, S["wpm"]: 0, S["cpu_load"]: 1, S["gpu_load"]: 100, S["ram_pct"]: 0, S["media_progress"]: 100}, strings=[""] * 6, bands=[0, 1, 5, 9, 255, 254],
                  tsecs=47, tmode=1, layer=4, conn=2, month=9, day=1, weekday=3, ms=3300),
          T.State(tsecs=90, tmode=2, ttotal=90, layer=0, conn=0, year=0), T.State(tsecs=3, tmode=4, ttotal=75, layer=1, conn=4, month=5, day=31, weekday=0, ms=1000)]
ITEMS = [("Mail", "Anna Weber", "Lunch at noon tomorrow? The place by the river has a table for four."), ("Chat", "Ben", "ok"), ("Mail", "Clara", "Hi")]


def env_of(look, st):
    return {"TH_LOOK": str(look), "TH_TOTAL": str(st.ttotal)}


def theme(name="Northern"):
    return T.theme_from_options(T.options(name)).build()


@pytest.mark.parametrize("look", [K.GLASS, K.CALM])
@pytest.mark.parametrize("page", range(len(T.BUILTIN_NAMES)))
def test_pages_match_the_firmware(c_renderer, tmp_path, look, page):  # noqa: F811
    img = theme()
    for st in STATES:
        want = list(T.render(img, st, 1 + page, ALL, look=look))
        assert c_picture(c_renderer, tmp_path, img, st, 1 + page, mask=ALL, extra_env=env_of(look, st)) == want
        assert c_picture(c_renderer, tmp_path, img, st, 1 + page, before=True, mask=ALL, bands_before=[200, 3, 0, 90] * 4 if st.bands else None, extra_env=env_of(look, st)) == want     # drawn over another state


@pytest.mark.parametrize("name", list(T.PRESETS))
def test_glass_is_the_users_theme_out_of_focus(c_renderer, tmp_path, name):  # noqa: F811
    img = theme(name)
    n = 1 + T.BUILTIN_NAMES.index("Calendar")
    n += len(T.split_pages(T.parse(img)[2], 0)) - 1
    assert c_picture(c_renderer, tmp_path, img, STATES[0], n, mask=ALL, extra_env=env_of(K.GLASS, STATES[0])) == list(T.render(img, STATES[0], n, ALL, look=K.GLASS))


@pytest.mark.parametrize("look", [K.GLASS, K.CALM])
def test_pages_from_the_pc(c_renderer, tmp_path, look):  # noqa: F811
    """Now playing and notifications come from the PC: they fit, the screen takes them, and both draw the same."""
    img, st = theme(), STATES[0]
    long = ("A Very Long Application Name", "Someone With A Very Long Name Indeed", "word " * 60)
    pages = []
    for opts in ({}, {"np_left": True}, {"np_left": True, "np_time_size": 4}, {"np_cover": False, "np_left": True}, {"np_rows": False}, {"np_c4": "#ff0000"}, {"np_artist": False, "np_bar": False}):
        for artist, title in (("Open Road", "Night Owl"), ("", ""), ("", "Hi"), ("A Very Long Artist Name Of Many Words", "x" * 60), ("Godspeed You! Black Emperor", "Storm: Lift Yr. Skinny Fists, Like Antennas to Heaven")):
            pages.append(("Now playing", "TH_MEDIA", "media", T.now_playing_page(T.options(bp_look=look, **opts), artist, title)))
    for show in range(3):
        for items in ([], ITEMS, [long] * 99):
            pages.append(("Notifications", "TH_NOTIF", "notif", T.notifications_page(T.options(bp_look=look, nt_show=show), items)))
    for items in (ITEMS, [long, ("App", "", "word " * 90), ("App", "T", "")]):
        pages += [("Notifications", "TH_NOTIF", "notif", p) for _, p in T.notification_pages(T.options(bp_look=look), items)]
    for name, var, arg, page in pages:
        assert len(page) <= T.PC_PAGE_MAX
        (tmp_path / "pc.ozt").write_bytes(page)
        n = 1 + T.BUILTIN_NAMES.index(name)
        assert c_picture(c_renderer, tmp_path, img, st, n, mask=ALL, extra_env={**env_of(look, st), var: str(tmp_path / "pc.ozt")}) == list(T.render(img, st, n, ALL, look=look, **{arg: page}))
        for w in T.parse(page)[2]:                                 # nothing leaves the screen
            rows = w.text.split("\n") if w.type in (T.T_TEXT, T.T_PARA) else []
            for r in rows:
                wide = K.letters().width(r, w.font, w.scale)
                assert (w.x + wide if w.align == T.LEFT else w.x) <= 320 and w.y + (len(rows) - 1) * w.h * (w.type == T.T_PARA) + K.letters().height(w.font, w.scale, r) <= 172, r


def test_the_upload_page_and_the_empty_picture_page(c_renderer, tmp_path):  # noqa: F811
    """Drawn whole and over an earlier per cent; without the status page behind it (a first upload, half erased) Glass turns into Calm."""
    img = theme()
    n = 1 + T.BUILTIN_NAMES.index("Now playing")
    for which in range(len(K.EXTRA)):
        for pct in (0, 1, 38, 100) if which == 0 else (0,):
            st = T.State(values={S["media_progress"]: pct}, strings=["", "", "", "", "", "Uploading picture"])
            for look, grid, drawn in ((1, True, 1), (2, True, 2), (1, False, 2)):
                want = list(T.render(img, st, n, ALL, look=look if drawn == look else drawn, media=K.theme(drawn, K.extra(which, drawn)).build()))
                for more in "01":
                    env = {"TH_LOOK": str(look), "TH_EXTRA": "%d,%s" % (which, more), **({} if grid else {"TH_NOGRID": "1"})}
                    assert c_picture(c_renderer, tmp_path, img, st, 0, mask=ALL, extra_env=env) == want, (which, pct, look, more)


def test_a_theme_cannot_use_the_made_background(c_renderer, tmp_path):  # noqa: F811
    """In a theme it is a plain colour, on both sides, and never the theme behind itself."""
    for look in (1, 2):
        img = T.Theme(0, 0, [T.Widget(T.T_BACKDROP, w=look, fg=0x1234, flags=T.B_MADE), T.Widget(T.T_TIME, 160, 60, flags=T.F_TRANS)]).build()
        assert c_picture(c_renderer, tmp_path, img, T.State()) == list(T.render(img, T.State()))


def test_bad_fields_are_refused():
    ok = T.Widget(T.T_PANEL, 10, 10, w=50, h=40, flags=12)
    assert T.parse(T.Theme(0, 0, [ok]).build())
    for w in (T.Widget(T.T_PANEL, 280, 10, w=50, h=40), T.Widget(T.T_PANEL, 10, 10, w=50, h=40, flags=21), T.Widget(T.T_RING, 20, 86, w=60, h=6), T.Widget(T.T_BACKDROP, w=3, flags=T.B_MADE)):
        with pytest.raises(T.ThemeError):
            T.parse(T.Theme(0, 0, [w]).build())


def test_headers_are_what_the_generator_writes():
    import importlib.util
    root = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "screen", "app")
    spec = importlib.util.spec_from_file_location("gen_sysimg", os.path.join(root, "gen_sysimg.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name, text in (("lookimg.h", mod.looks_text()), ("lookfont.h", mod.look_font_text())):
        with open(os.path.join(root, name), encoding="utf-8", newline="") as f:
            assert f.read().replace("\r\n", "\n") == text


def test_spectrum_moves_like_a_fresh_drawing(c_renderer, tmp_path):  # noqa: F811
    img, rnd, page = theme(), random.Random(4), 1 + 6
    for _ in range(12):
        a, b = [[rnd.choice((0, 2, rnd.randrange(60), rnd.randrange(256))) for _ in range(16)] for _ in range(2)]
        st = T.State(bands=b)
        assert c_picture(c_renderer, tmp_path, img, st, page, before=True, mask=ALL, bands_before=a, extra_env=env_of(1, st)) == list(T.render(img, st, page, ALL, look=1))


def test_an_older_screen_gets_the_classic_pages():
    """It refuses a page in a look (status 4): the next turn brings the classic one, for a while."""
    from openzoom_app import screenextras as X, screenfeed as F
    o = T.options()
    media, notif = X.MediaSource(), X.PaneSource()
    media.options = notif.options = lambda: o
    got = []

    class Send:
        def __call__(self, frames):
            pass

        def page(self, cmd, img):
            got.append((cmd, K.of(img)))
            return False if K.of(img) else True

    col = F.Collector.__new__(F.Collector)
    col.extras = [media, notif]
    f = F.Feeder(col, Send())
    f._page()
    f._page()
    f._page()
    assert o["bp_look"] == K.GLASS and got[0] == (0x7A, 1) and sorted(set(got)) == [(0x7A, 0), (0x7A, 1), (0x7B, 0), (0x7B, 1)] and got.count((0x7A, 0)) == 1


def test_a_refusal_is_not_a_lost_answer():
    from openzoom_app import oza

    class Link:
        def request(self, cmd, payload, timeout=0):
            return b"\xfe" + (b"\0" if len(payload) == 1 else b"\4") + b"\0\0\0\0"
    assert oza.put_page(Link(), 0x7A, b"x" * 80) is False


def test_the_colours_of_a_look_until_the_user_picks_some():
    assert K.spectrum_colours(T.options(bp_look=2)) == ["#8fcfba", "#e6bd7c", "#ffaca4"]
    assert K.spectrum_colours(T.options(bp_look=0)) == ["#00ff00", "#ffff00", "#ff0000"]
    assert K.spectrum_colours(T.options(bp_look=1, sp_c2="#123456")) == ["#00ff00", "#123456", "#ff0000"]


def test_a_system_page_in_the_theme_makes_way_for_the_look():
    """The page a theme brings cannot follow the look. One in the user's own colours stays, and so does everything with the Classic look."""
    o = T.options(page_system=True, bp_system=False)
    assert T.own_page_to_look(o) and not o["page_system"] and o["bp_system"] and not T.own_page_to_look(o)
    assert not T.own_system_page(o)
    for keep in ({"bp_look": 0}, {"sys_good": "#123456"}):
        o = T.options(page_system=True, bp_system=False, **keep)
        assert not T.own_page_to_look(o) and o["page_system"] and not o["bp_system"]
    off = T.options(bp_system=False)
    assert not T.own_page_to_look(off) and not off["bp_system"]
