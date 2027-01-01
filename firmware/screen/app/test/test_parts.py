# SPDX-License-Identifier: GPL-3.0-or-later
"""Live parts over a film (parts.h): the firmware, compiled for the PC, against a fresh drawing of every moment and against the preview (parts.py).

    python -m pytest firmware/screen/app/test/test_parts.py      (needs a gcc for the PC)"""
import os
import random
import struct
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "..", "..", "..", "pc-app")]
from test_speed import build                                     # noqa: E402
from openzoom_app import parts as P, screentheme as T            # noqa: E402

W, H, FRAME = 320, 172, 2 * 320 * 172


def film(colour, n=1):
    """The smallest film there is: n pictures of one colour."""
    still = struct.pack("<H", colour) * (W * H)
    strip = bytes([0x8F, 0x8F, 0x8A])                            # 43 blocks of one colour, 16 at most in a run
    head, pic = 32, b"\xff" * 10 + b"".join(strip[k:k + 1] + struct.pack("<H", colour) * c for _ in range(80) for k, c in enumerate((16, 16, 11)))
    pic += bytes(-len(pic) % 4)
    book = head + len(still)
    first = book + 1024
    offs = [first + i * len(pic) for i in range(n + 1)] + [first + n * len(pic) + 12]
    table = offs[-1]
    out = struct.pack("<4sIHHHBBIII4x", b"OZF1", table + 4 * len(offs), W, H, n, 30, 0, head, book, table) + still + bytes(1024) + pic * n + bytes(12)
    return out + struct.pack("<%dI" % len(offs), *offs)


def patch(rnd, x0, w):
    """A part: solid colours, one colour, light and glass, in lines of their own."""
    out = {}
    for x in range(x0, x0 + w):
        px = [None] * H
        for _ in range(3):
            a, n, kind = rnd.randrange(160), rnd.randrange(1, 60), rnd.randrange(3)
            one = rnd.randrange(65536)
            for y in range(a, min(H, a + n)):
                px[y] = one if kind == 0 else rnd.randrange(65536) if kind == 1 else (rnd.randrange(8) << 11 | rnd.randrange(16) << 5 | rnd.randrange(8), rnd.randrange(24))
        out[W - 1 - x] = P.line(px)
    return out


CURVES = [(10, [(-120 + 4 * i, .05, 8) for i in range(30)]), (20, [(-3 * i, -.04, 8) for i in range(20)]), (45, [(0, 0, 3), (0, 0, 6)]), (75, [(0, 0, v) for v in (2, 8, 5, 0)])]


def theme(baked, seed):
    rnd = random.Random(seed)
    some = []
    for i, x in enumerate((10, 90, 170, 240)):
        for d in range((3, 10, 6, 10)[i]):
            some.append(P.Part(i, (d,), patch(rnd, x, 50), 0, (0, 1), (200 + 90 * i, 90 * i), x + 25))
            if baked:
                some.insert(0, P.Part(i, (d,), patch(rnd, max(0, x - 40), 110), P.BAKED | P.SPREAD, (2, 2), (300, 20), x + 25, 6))
    some += [P.Part(P.CAPS, (1,), patch(rnd, 100, 90), P.BAKED if baked else 0, (2, 2)), P.Part(P.NEWS, (1,), patch(rnd, 280, 30), P.ONCE, (3, 3)),
             P.Part(P.LINK, (1, 2, 3), patch(rnd, 0, 20)), P.Part(P.BATTERY, (1,), patch(rnd, 20, 20)), P.Part(P.COUNT, (1,), patch(rnd, 290, 30))]
    for d in range(10):                                          # sequences: a figure that turns in and out, and one that plays at every change
        some.append(P.Part(P.M2, (d,), [patch(rnd, 200 + k % 5, 30 - k) for k in range(9)], P.FRAMES, (0, 0), (60 * (d % 3), 40), step=17, going=3))
    some.append(P.Part(P.M2, (0,), [patch(rnd, 150, 12) for _ in range(12)], P.FRAMES | P.ONCE, (0, 0), (30, 0), step=33))
    films = [T.Widget(T.T_BACKDROP, flags=T.B_FILM, pic=film(0x2104, 1 if baked else 3))]
    if not baked:
        films += [T.Widget(T.T_BACKDROP, flags=T.B_FILM, pic=film(0x1234, 2), alt=1 << 8 | 1 << 9), T.Widget(T.T_BACKDROP, flags=T.B_FILM, pic=film(0x4001, 3), alt=1 << 11)]
    return T.Theme(widgets=films + [T.Widget(T.T_PARTS, pic=P.build(some, CURVES)), T.Widget(T.T_VALUE, 200, 140, scale=2, fg=0xFFFF, flags=T.F_TRANS, slot=24, text="C"),
                                    T.Widget(T.T_VALUE, 290, 140, scale=2, fg=0xFFFF, flags=T.F_TRANS | 2, slot=30)]).build()


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    d = tmp_path_factory.mktemp("parts")
    for name, baked in (("still", True), ("film", False)):
        (d / name).write_bytes(theme(baked, 3))
    return build("parts_host", d), d


def test_random_changes(made):
    host, d = made
    jobs = [subprocess.Popen([host, "check", str(d / n), str(k), "1000"], stdout=subprocess.PIPE, text=True) for n in ("still", "film") for k in range(1, 5)]
    out = [j.communicate()[0] for j in jobs]
    assert all(o.strip() == "0 columns wrong" for o in out), out


def test_damage(made):
    host, d = made
    for n in ("still", "film"):
        r = subprocess.run([host, "damage", str(d / n), "3", "60"], capture_output=True, text=True)
        assert r.returncode == 0, r.stdout


def test_battery_sign():
    """Low only when the level is known, charging only while it charges: USB power with a full battery (charge 1) is neither."""
    at = lambda **kw: P.values(T.State(**kw))[P.BATTERY]
    assert [at(battery=0), at(battery=9), at(battery=16), at(battery=100, charge=1), at(battery=9, charge=1), at(battery=50, charge=2)] == [0, 1, 0, 0, 0, 2]


@pytest.mark.parametrize("name", ["still", "film"])
@pytest.mark.parametrize("event, state", [
    ("0:sod=36540", dict(sod=36540)), ("300:sod=74940", dict(sod=74940)), ("200:caps=1", dict(leds=2, sod=36598)), ("0:conn=2 300:battery=9", dict(conn=2, battery=9, sod=36598)),
    ("300:battery=0", dict(battery=0, sod=36598)), ("300:battery=9 600:charge=1", dict(battery=9, charge=1, sod=36598)), ("300:charge=2", dict(charge=2, sod=36598)),
    ("300:sky=8", dict(sod=36598, values={24: 4, 30: 3, 29: 8})), ("300:sky=11 800:count=0", dict(sod=36598, values={24: 4, 30: 0, 29: 11}))])
def test_ends_as_the_preview_shows_it(made, name, event, state, tmp_path):
    host, d = made
    subprocess.run([host, "play", str(d / name), str(tmp_path / "o"), "5500", event], check=True, capture_output=True)
    raw = (tmp_path / "o").read_bytes()[-FRAME:]
    got = struct.unpack("<%dH" % (W * H), raw)
    s = T.State(**{**dict(values={24: 4, 30: 3}), **state})
    s.sod += 5 if s.sod == 36598 else 0
    want = T.render((d / name).read_bytes(), s)
    far = lambda a, b: max(abs((a >> 11) - (b >> 11)), abs((a >> 5 & 63) - (b >> 5 & 63)) // 2, abs((a & 31) - (b & 31)))
    assert max(far(got[(W - 1 - x) * H + y], want[y * W + x]) for x in range(W) for y in range(H)) <= 1


def test_the_builder_says_what_the_screen_would_refuse(made):
    _, d = made
    good = (d / "still").read_bytes()
    at = good.index(b"OZP1")
    blob = good[at:at + struct.unpack_from("<I", good, at + 4)[0]]
    assert P.length(blob) == len(blob) and P.length(blob[:-4]) == 0 and P.length(b"OZP2" + blob[4:]) == 0
    assert T.film_level(good) == 2
