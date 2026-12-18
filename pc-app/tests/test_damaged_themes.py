"""A theme file can come from anyone: a damaged one is refused, it never crashes the app."""
import random
import struct

from openzoom_app import private_themes as P, screentheme as T

SIZES = [0, 1, 3, 9, 16, 33, 64, 97, 172, 255, 320, 0xffff, 0x10000, 0x7fffffff, 0xffffffff]


def damaged(img, r):
    b = bytearray(img)
    for _ in range(r.choice([1, 1, 2, 5])):
        woff = struct.unpack_from("<I", b, 16)[0]
        at = r.choice([r.randrange(4, 64), r.randrange(len(b)), min(len(b) - 1, woff + r.randrange(32 * 8))])
        w = r.choice([1, 2, 4])
        b[at:at + w] = (r.choice(SIZES + [len(b)]) & (1 << 8 * w) - 1).to_bytes(w, "little")[:len(b) - at]
    return bytes(b)


def test_damaged_themes_are_refused_or_drawn():
    base = [T.theme_from_options(T.options(name, **extra)).build() for name, extra in
            (("Classic", {"page_system": True}), ("Classic", {"screen_font": "pixel"}), ("Big clock", {}))]
    r = random.Random(1)
    accepted = 0
    for _ in range(600):
        img = damaged(r.choice(base), r)
        try:
            widgets = T.parse(img)[2]
            accepted += 1
            for page in range(len(T.split_pages(widgets, 0))):
                T.render(img, T.State(), page)
            P.with_items(img, {k: False for k in P.SWITCHES})
            [P.look_of(img, k) for k in P.LOOK]
            P.restyle(img, {"clock": "#ff0000", "clock_font_px": 40, "text_size": 2}, T.options())
        except T.ThemeError:
            pass
    assert accepted > 50
