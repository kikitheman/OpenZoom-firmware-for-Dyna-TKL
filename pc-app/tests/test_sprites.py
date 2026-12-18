"""Moving pictures (T_SPRITE / TW_SPRITE): the app and the firmware draw them alike, they move without leaving a trace, and bad ones are refused."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from openzoom_app import screentheme as T  # noqa: E402
from test_screentheme import _picture_theme, c_picture, c_renderer, own_font  # noqa: E402,F401


def bike_frames(frames=2, w=18, h=9, soft=False):
    """A light cycle; soft: with half-clear pixels all round and a fade, as rendered 3D objects have."""
    from PIL import Image, ImageDraw, ImageFilter
    out = []
    for f in range(frames):
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle([3, 2, w - 5, h - 4], fill=(255, 90, 40, 255))
        d.rectangle([w - 4, 3, w - 1, h - 5], fill=(60, 240, 255, 255))
        d.ellipse([0, h - 4, 4, h - 1], fill=(240, 240, 240, 255))
        d.ellipse([w - 6, h - 4, w - 2, h - 1], fill=(240, 240, 240, 255))
        d.point([6 + f, 1], fill=(255, 255, 255, 255))
        if soft:
            im.putalpha(im.getchannel("A").filter(ImageFilter.BoxBlur(1)))
            im.putdata([(r, min(255, g + 3 * i % 60), b, a) for i, (r, g, b, a) in enumerate(im.getdata())])
        out.append(im)
    return out


def sprite(kind, trail=0, count=3, frames=2, box=(10, 5, 300, 160), speed=30, soft=True, first=0, **kw):
    data, w, h, n = T.sprite_data(bike_frames(frames, soft=soft), T.hex565("#40f0ff"))       # the trail colour
    flags = kind | T.S_FINE | (T.S_TRAIL if trail else 0)
    return T.Widget(T.T_SPRITE, box[0], box[1], 0, 1, T.LEFT, w=box[2], h=box[3], fg=w, bg=h, flags=flags, dec=count, warn=n | (6 if trail else first) << 8,
                    crit=trail, aperiod=speed, pic=data, **kw)


TEXT = [T.Widget(T.T_TIME, 160, 60, 1, 3, T.CENTRE, fg=T.WHITE, flags=T.F_TRANS), T.Widget(T.T_BATTERY_ICON, 260, 8, fg=T.WHITE, bg=T.BLACK)]


def test_roundtrip_and_data():
    w = sprite(T.S_RIGHT, trail=40)
    img = T.Theme(0, 0, [w]).build()
    back = T.parse(img)[2][0]
    assert (back.type, back.fg, back.bg, back.dec, back.crit, back.flags, back.warn, back.pic) == (T.T_SPRITE, w.fg, w.bg, 3, 40, w.flags, w.warn, w.pic)
    assert T.sprite_bytes(18, 9, 2) == len(w.pic) == 1024 + 2 * 9 * 18


@pytest.mark.parametrize("kind", range(T.S_KINDS))
def test_sprites_match_the_firmware_and_leave_no_trace(c_renderer, tmp_path, kind):
    trail = 36 if kind in (T.S_RIGHT, T.S_LEFT) else 0
    frames = 6 if kind == T.S_INFALL else 2
    for count, box in ((3, (10, 5, 300, 160)), (8, (100, 30, 90, 60))):             # the second is crowded: copies overlap
        w = sprite(kind, trail, count, frames=frames, box=box)
        img, plain = _picture_theme([w] + TEXT, [own_font()]).build(), _picture_theme(TEXT, [own_font()]).build()
        a, b = T.State(ms=1000), T.State(ms=9350)
        first, last = T.render(img, a), T.render(img, b)
        assert list(first) == c_picture(c_renderer, tmp_path, img, a) and (kind == T.S_BLINK or first != last)
        assert list(last) == c_picture(c_renderer, tmp_path, img, a, extra_env={"TH_MOTION_TO": "9350"})
        still = T.render(plain, b)
        assert any(T.render(img, T.State(ms=m)) != T.render(plain, T.State(ms=m)) for m in range(0, 12000, 450))      # it shows up (a shooting star is away most of the time)
        assert all(last[y * 320 + x] == still[y * 320 + x] for y in range(8, 32) for x in range(260, 304))      # the battery is untouched


@pytest.mark.parametrize("change", ["dec0", "dec9", "kind9", "frames0", "frames65", "size129", "old_form", "fine_cut", "trail97", "trail_on_fall", "box_off", "data_cut"])
def test_bad_moving_pictures_are_refused(c_renderer, tmp_path, change):
    w = sprite(T.S_RIGHT, 20)
    img = bytearray(T.Theme(0, 0, [w]).build())
    woff = int.from_bytes(img[16:20], "little")
    p = woff
    edit = {"dec0": (p + 25, 1, 0), "dec9": (p + 25, 1, 9), "kind9": (p + 20, 2, 10 | T.S_FINE), "frames0": (p + 26, 1, 0), "frames65": (p + 26, 1, 65),
            "size129": (p + 12, 2, 129), "old_form": (p + 20, 2, T.S_RIGHT | T.S_TRAIL), "trail97": (p + 28, 2, 97), "trail_on_fall": (p + 20, 2, T.S_FALL | T.S_TRAIL | T.S_FINE), "box_off": (p + 4, 2, 310)}
    if change in ("data_cut", "fine_cut"):
        img = img[:len(img) - (20 if change == "data_cut" else 400)]
        img[4:8] = len(img).to_bytes(4, "little")
    else:
        at, n, v = edit[change]
        img[at:at + n] = v.to_bytes(n, "little")
    with pytest.raises(T.ThemeError):
        T.parse(bytes(img))
    default = T.theme_from_options(T.options()).build()              # the firmware shows its own page instead
    st = T.State(ms=1000)
    assert c_picture(c_renderer, tmp_path, bytes(img), st) == list(T.render(default, st))


def test_dots_after_pictures_on_a_page_are_refused():
    dots = T.Widget(T.T_MOTION, 0, 0, 0, 2, w=100, h=100, fg=T.WHITE, flags=T.M_FALL, dec=4, aperiod=20)
    with pytest.raises(T.ThemeError):
        T.Theme(0, 0, [sprite(T.S_RIGHT), dots]).build()
    T.Theme(0, 0, [dots, sprite(T.S_RIGHT), T.Widget(T.T_PAGE), dots]).build()      # a new page starts again


@pytest.mark.parametrize("kind", [T.S_RIGHT, T.S_LEFT, T.S_FALL])
def test_dots_and_pictures_together_match_the_firmware(c_renderer, tmp_path, kind):
    """Both kinds of moving things on one page, crossing each other: drawn fresh and moved step by step they agree."""
    for dots_kind in (T.M_FALL, T.M_DRIFT):
        dots = T.Widget(T.T_MOTION, 10, 5, 0, 2, w=300, h=160, fg=T.WHITE, alt=T.YELLOW, flags=dots_kind, dec=20, aperiod=25)
        w = sprite(kind, 40 if kind != T.S_FALL else 0, 5, box=(10, 5, 300, 160))
        img = _picture_theme([dots, w] + TEXT, [own_font()]).build()
        a, b = T.State(ms=1000), T.State(ms=7350)
        assert list(T.render(img, b)) == c_picture(c_renderer, tmp_path, img, a, extra_env={"TH_MOTION_TO": "7350"})
        assert list(T.render(img, a)) == c_picture(c_renderer, tmp_path, img, a)


@pytest.mark.parametrize("kind", [T.S_RIGHT, T.S_LEFT, T.S_FLOAT])
def test_pictures_pass_behind_the_letters_of_a_see_through_clock(c_renderer, tmp_path, kind):
    """The lane runs through the clock's box: the picture shows between the letters and the letters stay whole, drawn fresh and step by step."""
    font = own_font(height=30, bpp=4, first=48, last=90, seed=5)
    clock = T.Widget(T.T_TIME, 160, 60, 1, 2, T.CENTRE, fg=T.WHITE, flags=T.F_TRANS | 1)
    w = sprite(kind, 24 if kind != T.S_FLOAT else 0, 1, box=(0, 62, 320, 20), speed=40)
    img, plain = _picture_theme([w, clock], [font]).build(), _picture_theme([clock], [font]).build()
    seen = 0
    for ms in range(500, 9000, 700):
        st = T.State(ms=ms, sod=12 * 3600 + 34 * 60 + 56)
        got, still = T.render(img, st), T.render(plain, st)
        seen += sum(1 for i in range(62 * 320, 82 * 320) if got[i] != still[i])
        assert list(got) == c_picture(c_renderer, tmp_path, img, st)
    assert seen > 0                                                     # it shows between and around the letters
    st = T.State(ms=500, sod=12 * 3600 + 34 * 60 + 56)
    assert list(T.render(img, T.State(ms=8800, sod=st.sod))) == c_picture(c_renderer, tmp_path, img, st, extra_env={"TH_MOTION_TO": "8800"})


def cycling_picture():
    """A made-up picture: 48 static colours and 4 ramps of 20 colours (a periodic brightness wave each) that swirl around a centre."""
    pal = []
    for i in range(256):
        if i < 48:
            pal.append(T.rgb565(i * 3, 20 + i, 80))
        else:
            g, p = divmod(i - 48, 20)
            level = 90 + 40 * g
            wave = 0.75 + 0.25 * math.sin(2 * math.pi * p / 20)
            pal.append(T.rgb565(min(255, int(level * wave * 1.5)), int(level * wave * 0.8), int(level * wave * 0.3)))
    out = bytearray()
    for c in pal:
        out += bytes((c >> 8, c & 255))
    for y in range(T.HEIGHT):
        for x in range(T.WIDTH):
            dx, dy = x - 160, y - 86
            r = math.hypot(dx, dy)
            if 20 < r < 80:
                ang = math.atan2(dy, dx)
                out.append(48 + min(3, int(r / 22)) * 20 + int(20 * (ang / (2 * math.pi) * 3 + r * 0.07)) % 20)
            else:
                out.append((x + y) % 48)
    return bytes(out)


@pytest.mark.parametrize("with_sprite", [False, True])
def test_colour_cycling_matches_the_firmware_fresh_and_step_by_step(c_renderer, tmp_path, with_sprite):
    back = T.Widget(T.T_BACKDROP, flags=T.B_PICTURE, pic=cycling_picture())
    cycle = T.Widget(T.T_CYCLE, 60, 4, 0, 1, w=200, h=164, fg=48, bg=20, alt=4, aperiod=24)
    clock = T.Widget(T.T_TIME, 160, 30, 1, 2, T.CENTRE, fg=T.WHITE, flags=T.F_TRANS | 1)
    items = [back, cycle] + ([sprite(T.S_INFALL, 0, 2, frames=6, box=(60, 4, 200, 164), speed=20)] if with_sprite else []) + [clock]
    img = T.Theme(0, 0, items, [own_font(height=30, bpp=4, first=48, last=90, seed=5)]).build()
    for ms in (0, 250, 1000, 4300):
        st = T.State(ms=ms, sod=3600 * 10 + 61)
        assert list(T.render(img, st)) == c_picture(c_renderer, tmp_path, img, st), ms
    assert T.render(img, T.State(ms=0)) != T.render(img, T.State(ms=1000))           # it moves
    st0 = T.State(ms=0, sod=3600 * 10 + 61)
    assert list(T.render(img, T.State(ms=3100, sod=st0.sod))) == c_picture(c_renderer, tmp_path, img, st0, extra_env={"TH_MOTION_TO": "3100"})


def test_bad_colour_cycling_is_refused():
    back = T.Widget(T.T_BACKDROP, flags=T.B_PICTURE, pic=cycling_picture())
    for bad in (dict(fg=48, bg=0, alt=4), dict(fg=48, bg=20, alt=0), dict(fg=200, bg=20, alt=4), dict(fg=48, bg=20, alt=4, w=0)):
        kw = dict(x=0, y=0, w=100, h=100, aperiod=8)
        kw.update(bad)
        with pytest.raises(T.ThemeError):
            T.Theme(0, 0, [back, T.Widget(T.T_CYCLE, kw.pop("x"), kw.pop("y"), **kw)]).build()


def test_colours_edges_and_shared_frames():
    from PIL import Image
    im = Image.new("RGBA", (40, 30))
    im.putdata([(x * 6, y * 8, 255 - x * 6, 255 if 5 < x < 35 else x * 6 % 256) for y in range(30) for x in range(40)])
    data, w, h, n = T.sprite_data([im])
    used = set(data[T.FINE_PAL:])
    assert len(used) > 200 and 255 not in used and len(data) == T.sprite_bytes(w, h, n)             # many colours; 255 is the trail's
    assert {data[4 * i + 2] for i in used if i} >= {1, T.FINE_SOLID}                              # and strengths between clear and solid
    err = 0
    for i, (r, g, b, a) in enumerate(im.getdata()):
        k = data[T.FINE_PAL + i]
        c = data[4 * k] | data[4 * k + 1] << 8
        if a == 255:
            err = max(err, abs((c >> 11) * 8.2 - r), abs((c >> 5 & 63) * 4.05 - g), abs((c & 31) * 8.2 - b))
    assert err < 24
    one = sprite(T.S_RISE, 0, 1)
    two = sprite(T.S_RISE, 0, 1, first=1)
    assert len(T.Theme(0, 0, [one, two]).build()) == len(T.Theme(0, 0, [one]).build()) + 32          # stored once


@pytest.mark.parametrize("pace,first", [(1, 0), (1, 5), (3, 40), (0, 1)])
def test_pace_and_first_frame_match_the_firmware(c_renderer, tmp_path, pace, first):
    w = sprite(T.S_FLOAT, 0, 2, frames=48, first=first, slot=pace)
    img = _picture_theme([w] + TEXT, [own_font()]).build()
    a, b = T.State(ms=1000), T.State(ms=6150)
    assert list(T.render(img, b)) == c_picture(c_renderer, tmp_path, img, a, extra_env={"TH_MOTION_TO": "6150"})
    turn = [T._sprite_at(w, 0, t)[2] for t in range(0, 20)]
    assert turn[pace or 2] == (turn[0] + 1) % 48
