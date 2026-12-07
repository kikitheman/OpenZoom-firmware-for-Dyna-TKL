import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from openzoom_app import kbd_layout as L, via as V
from openzoom_app.layout_data import LEDS, MATRIX_CELLS
from openzoom_app.kbd_view import compose_overlay, key_rects

KB = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "qmk", "keyboards", "meletrix", "zoom_dyna", "keyboard.json")


def test_every_cell_once():
    keys = L.build(encoders=False)
    cells = [c for k in keys for c in k.cells]
    assert len(cells) == len(set(cells)) == 93
    assert set(cells) == set(MATRIX_CELLS)
    assert sum(1 for k in keys if k.kind == "knob") == 1 and (5, 10) in [c for k in keys if k.kind == "knob" for c in k.cells]


def test_no_overlap_and_shapes():
    keys = [k for k in L.build() if k.kind == "key"]
    w = {k.cells[0]: k.w for k in keys}
    assert w[(5, 3)] == 6.25 and w[(2, 0)] == 1.5 and w[(3, 0)] == 1.75 and w[(4, 0)] == 2.25 and w[(4, 12)] == 2.75
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if abs(a.y - b.y) < 0.5:
                assert a.x + a.w <= b.x + 1e-6 or b.x + b.w <= a.x + 1e-6, (a.cells, b.cells)


def test_matches_firmware_json_if_present():
    if not os.path.exists(KB):
        pytest.skip("firmware not present")
    j = json.load(open(KB))
    leds = [(k["matrix"][0], k["matrix"][1], k["x"], k["y"]) for k in j["rgb_matrix"]["layout"] if k.get("flags") == 4 and "matrix" in k]
    cells = [tuple(k["matrix"]) for k in j["layouts"]["LAYOUT_matrix"]["layout"]]
    from openzoom_app.layout_data import DRAW_ONLY_CELLS
    assert sorted(leds) == sorted(l for l in LEDS if l[:2] not in DRAW_ONLY_CELLS) and sorted(cells) == sorted(MATRIX_CELLS)


def test_categories():
    cats = V.categories()
    allc = [c for v in cats.values() for _, c in v]
    assert 0x7C00 not in allc and 0x7C01 not in allc
    assert (0x7E15 in [c for _, c in cats["OpenZoom"]]) and (0x04 in [c for _, c in cats["Letters / Numbers"]])
    assert "Mouse" not in cats


def test_overlay():
    from PIL import Image
    ph = Image.new("RGB", (50, 30), (10, 20, 30))
    out = compose_overlay(ph, (200, 100), [(10, 10, 60, 40)])
    assert out.size == (200, 100) and out.getpixel((30, 25)) != out.getpixel((150, 80))


def test_rects_scale():
    r = key_rects(L.build(), 40, 0, 0)
    assert len(r) == 90 and all(x1 > x0 and y1 > y0 for _, x0, y0, x1, y1 in r)


ALL_OPTS = {k: True for k, _ in L.OPTION_NAMES}


def test_options_keep_every_cell_reachable():
    for opts in ({}, ALL_OPTS, {"split_space": True}, {"iso_enter": True}):
        keys = L.build(options=opts, encoders=False)
        cells = [c for k in keys for c in k.cells]
        assert sorted(cells) == sorted(MATRIX_CELLS), opts


def test_split_counts():
    n0 = len(L.build(encoders=False))
    assert len(L.build(options={"split_space": True}, encoders=False)) == n0 + 2
    assert len(L.build(options={"split_lshift": True}, encoders=False)) == n0 + 1
    assert len(L.build(options={"split_rshift": True}, encoders=False)) == n0 + 1
    assert len(L.build(options={"split_bspace": True}, encoders=False)) == n0 + 1
    assert len(L.build(options=ALL_OPTS, encoders=False)) == n0 + 5
    sp = [k for k in L.build(options={"split_space": True}) if k.cells[0] in [(5, 3), (5, 6), (5, 7)]]
    assert abs(sum(k.w for k in sp) - 6.25) < 0.01
    ks = L.build(options=ALL_OPTS)
    keys = [k for k in ks if k.kind == "key"]
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if a.y < b.y + b.h - 0.01 and b.y < a.y + a.h - 0.01:
                assert a.x + a.w <= b.x + 1e-6 or b.x + b.w <= a.x + 1e-6, (a.cells, b.cells)


def test_encoder_keys():
    enc = [k for k in L.build() if k.kind == "enc"]
    assert [k.cells[0] for k in enc] == [("enc", 0), ("enc", 1)]


def _parse_via_json():
    path = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "qmk", "keyboards", "meletrix", "zoom_dyna", "via.json")
    return json.load(open(path))


def _kle_keys(doc):
    out, cy = [], 0.0
    for row in doc["layouts"]["keymap"]:
        cx, p = 0.0, {}
        for e in row:
            if isinstance(e, dict):
                p.update(e)
                continue
            cy += p.get("y", 0) if cx == 0 else 0
            cx += p.get("x", 0)
            parts = e.split("\n")
            r, c = map(int, parts[0].split(","))
            opt = tuple(map(int, parts[3].split(","))) if len(parts) > 3 and parts[3] else None
            out.append(((r, c), opt, cx, cy, p.get("w", 1), p.get("h", 1)))
            cx += p.get("w", 1)
            p = {}
        cy += 1
    return out


def test_via_json_options():
    if not os.path.exists(KB):
        pytest.skip("firmware not present")
    doc = _parse_via_json()
    assert doc["layouts"]["labels"] == ["Split BSpace", "Split right Shift", "ISO-Enter", "Split Left Shift", "Split Space"]
    keys = _kle_keys(doc)
    assert {k[0] for k in keys} == set(MATRIX_CELLS)
    bits = {"split_bspace": 0, "split_rshift": 1, "iso_enter": 2, "split_lshift": 3, "split_space": 4}
    for mask in range(32):
        sel = {n: bool(mask >> (4 - i) & 1) for n, i in bits.items()}  # label i is bit (4 - i)
        vis = [k for k in keys if k[1] is None or (k[1][1] == (1 if sel[[n for n, i in bits.items() if i == k[1][0]][0]] else 0))]
        assert len(vis) == len(L.build(options=sel, encoders=False)), mask


def test_option_bits_in_app():
    from openzoom_app.keyboard_tab import pack_options, unpack_options
    assert pack_options({"split_space": True}) == 1
    assert pack_options({"split_lshift": True}) == 2 and pack_options({"iso_enter": True}) == 4
    assert pack_options({"split_rshift": True}) == 8 and pack_options({"split_bspace": True}) == 16
    assert unpack_options(31) == {k: True for k, _ in L.OPTION_NAMES}
    assert unpack_options(0x101)["split_space"] is True and unpack_options(0x101)["iso_enter"] is False
