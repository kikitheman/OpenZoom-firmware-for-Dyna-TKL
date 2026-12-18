"""tools/mix_colours.py: the 3D themes' pictures within 254 colours a strip, and that the shipped ones are done."""
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import mix_colours as M  # noqa: E402


@pytest.mark.parametrize("name", [*M.SHEETS, "shepherd"])
def test_shipped_strips_fit_and_show_exactly_their_colours(name):
    path, parts = M.strips(name)
    with Image.open(path) as sheet:
        sheet = sheet.convert("RGBA")
    for (x, y, w, h), corner in parts:
        seen = set()
        for f in range(0, M.B.FRAMES, 7):
            cx, cy = corner(f)
            seen |= {c[:3] for _, c in sheet.crop((cx, cy, cx + w, cy + h)).getcolors(w * h) if c[3]}
        assert len(seen) <= M.COLOURS and all(M.on_screen(c) == c for c in seen)     # so the app takes them as they are


def test_mixed_colours_stay_near_the_original():
    im = Image.merge("RGBA", [Image.linear_gradient("L").resize((48, 48)).point(lambda v, k=k: v * k // 255) for k in (255, 150, 70)] + [Image.new("L", (48, 48), 255)])
    im.putpixel((0, 0), (9, 9, 9, 0))
    table = M.best_colours({c[:3]: n for n, c in im.getcolors(9999)}, 12)
    old, M.COLOURS = M.COLOURS, 12
    try:
        out, = M.mix([im])
    finally:
        M.COLOURS = old
    assert len(table) <= 12 and {c[:3] for _, c in out.getcolors(9999) if c[3]} <= set(table) and out.getpixel((0, 0))[3] == 0
    for a, b in zip(im.crop((8, 8, 40, 40)).convert("RGB").resize((4, 4), Image.BOX).tobytes(), out.crop((8, 8, 40, 40)).convert("RGB").resize((4, 4), Image.BOX).tobytes()):
        assert abs(a - b) <= 9


def test_few_colours_and_soft_edges_stay_as_they_are():
    few, soft = Image.new("RGBA", (8, 8), (1, 2, 3, 255)), Image.new("RGBA", (8, 8), (1, 2, 3, 90))
    assert M.mix([few]) == [few] and M.mix([soft]) == [soft]
