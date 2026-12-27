# SPDX-License-Identifier: GPL-3.0-or-later
"""Films as backgrounds: the packer (tools/film/pack.c), the PC's unpacking (film.py) and the firmware's (film.h) agree, and damaged films do no harm."""
import math
import os
import random
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..", "..")
sys.path.insert(0, os.path.join(ROOT, "pc-app"))
from openzoom_app import film, screentheme as T  # noqa: E402

CC = os.environ.get("HOSTCC", "gcc")
pytestmark = pytest.mark.skipif(not shutil.which(CC), reason="needs a C compiler")
W, H, N = 320, 172, 14


def scene(i):
    """A picture of a made-up film: a slope of colours, a ball that goes round, a bar that jumps, some noise in a corner."""
    a, out, rnd = 2 * math.pi * i / N, bytearray(), random.Random(i)
    cx, cy = 160 + 90 * math.cos(a), 86 + 50 * math.sin(a)
    for y in range(H):
        for x in range(W):
            if (x - cx) ** 2 + (y - cy) ** 2 < 900:
                out += bytes((250, 120 + (x & 31) * 4, 40))
            elif 200 + 8 * (i % 3) < x < 214 + 8 * (i % 3):
                out += b"\x20\xe0\x40"
            elif x < 40 and y > 140:
                v = rnd.randrange(256)
                out += bytes((v, 255 - v, v))
            else:
                out += bytes((x * 200 // W, y, 90))
    return bytes(out)


@pytest.fixture(scope="module")
def made(tmp_path_factory):
    d = tmp_path_factory.mktemp("film")
    run = lambda *a: subprocess.run([str(x) for x in a], capture_output=True, text=True)
    pack, host = d / "pack.exe", d / "host.exe"
    jobs = [subprocess.Popen([CC, "-O2", "-o", str(pack), os.path.join(ROOT, "tools", "film", "pack.c"), "-lm"]),
            subprocess.Popen([CC, "-O1", "-w", "-fsanitize=bounds", "-fsanitize-undefined-trap-on-error", "-o", str(host), os.path.join(HERE, "film_host.c")])]
    assert [j.wait() for j in jobs] == [0, 0]
    (d / "in.rgb").write_bytes(b"".join(scene(i) for i in range(N)))
    r = run(pack, d / "in.rgb", d / "a.ozf", 30, 100, d / "check.rgb")
    assert r.returncode == 0, r.stderr
    data = (d / "a.ozf").read_bytes()
    p = film.Player(data)
    (d / "a.565").write_bytes(b"".join(p.seek(i).px.tobytes() for i in range(N)))
    ws = [T.Widget(T.T_BACKDROP, flags=T.B_FILM, pic=data), T.Widget(T.T_MOTION, x=0, y=60, w=320, h=80, scale=2, dec=20, fg=0xFFFF, flags=T.M_FALL, aperiod=9),
          T.Widget(T.T_TIME, 10, 8, scale=5, fg=0xFFFF, flags=T.F_TRANS), T.Widget(T.T_LAYER, 200, 150, scale=2, fg=0xFFE0, flags=T.F_TRANS, text="LAYER ")]
    (d / "a.ozt").write_bytes(T.Theme(widgets=ws).build())
    return d, data, host, run


def test_unpacks_what_the_packer_meant(made):
    d, data, _, _ = made
    want, p = (d / "check.rgb").read_bytes(), film.Player(data)
    for i in (0, 5, N - 1, 0):
        got = p.seek(i).picture()
        at = i * W * H * 3
        for k in range(0, W * H, 37):
            v = got[k]
            r, g, b = v >> 11, v >> 5 & 63, v & 31
            assert (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2) == tuple(want[at + 3 * k:at + 3 * k + 3])


def test_firmware_plays_the_same(made):
    d, _, host, run = made
    r = run(host, d / "a.ozt", "--check", d / "a.565")
    assert r.returncode == 0, r.stdout + r.stderr


def test_damaged_films_do_no_harm(made):
    d, data, host, run = made
    r = run(host, d / "a.ozt", "--damage", 60)
    assert r.returncode == 0 and "damaged" in r.stdout, (r.returncode, r.stdout[-300:], r.stderr[-300:])
    rnd = random.Random(3)
    for _ in range(12):
        b = bytearray(data)
        for _ in range(30):
            b[rnd.randrange(film.HEAD + film.STILL + film.BOOK, len(b))] = rnd.randrange(256)
        if film.length(b) == len(b):
            try:
                film.Player(bytes(b)).seek(N - 1)
            except (IndexError, film.struct.error):
                pass                              # the preview may give up


def test_a_shorter_film_takes_the_place_of_a_longer_one(made, tmp_path):
    """It begins at its first picture, though it lies at the same address as the one before (that stopped a screen on 2026-12-26)."""
    d, data, host, run = made
    pics = b"".join(scene(i) for i in range(3))
    (tmp_path / "in.rgb").write_bytes(pics)
    assert run(d / "pack.exe", tmp_path / "in.rgb", tmp_path / "b.ozf", 30, 100).returncode == 0
    names = {"long": data, "short": (tmp_path / "b.ozf").read_bytes()}
    for name, f in names.items():
        (tmp_path / name).write_bytes(T.Theme(widgets=[T.Widget(T.T_BACKDROP, flags=T.B_FILM, pic=f)]).build())
    out = []
    for first, steps in (("short", 0), ("long", 12)):
        assert run(host, tmp_path / first, "--then", tmp_path / "short", steps, tmp_path / "out").returncode == 0
        out.append((tmp_path / "out").read_bytes())
    assert out[0] == out[1] and len(out[0]) == 9 * 2 * W * H


def test_header(made):
    d, data, _, _ = made
    assert film.length(data) == len(data) and film.frames_rate(data) == (N, 30)
    for at, v in ((0, 0), (4, 0xFF), (8, 1), (12, 0), (14, 0), (16, 1), (24, 0xFF)):
        b = bytearray(data)
        b[at] = v if b[at] != v else v ^ 0x55
        if at == 12:
            b[13] = 0
        assert film.length(b) != len(b)
    assert not film.length(data[:-4]) and T.has_film((d / "a.ozt").read_bytes()) and not T.has_film(T.Theme(widgets=[]).build())
