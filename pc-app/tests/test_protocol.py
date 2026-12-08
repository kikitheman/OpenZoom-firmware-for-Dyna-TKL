import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from openzoom_app import protocol as P
from openzoom_app.imaging import sample_indices, cover_crop_box


def test_xor():
    assert P.xor(b"") == 0
    assert P.xor(bytes([1, 2, 3])) == 0
    assert P.xor(bytes([0xFF, 0x0F])) == 0xF0


def test_full_packet():
    p = P.full_packet(bytes([0, 19, 0]))
    assert p == bytes([0x88, 0, 0, 0, 0, 0, 3, 19, 0, 19, 0])
    assert P.STATUS_CMD == p


def test_rgb565():
    assert P.rgb565_from_rgb(bytes([255, 255, 255])) == b"\xff\xff"
    assert P.rgb565_from_rgb(bytes([255, 0, 0])) == b"\xf8\x00"
    assert P.rgb565_from_rgb(bytes([0, 0, 255])) == b"\x00\x1f"


def test_speed_mapping():
    assert P.speed_to_delay(40) == 1 and P.speed_to_delay(1) == 40
    assert P.speed_to_delay(P.STOCK_SLOWEST_LEVEL) == P.STOCK_DELAY_MAX == 10
    assert P.speed_to_delay(999) == 1 and P.speed_to_delay(-5) == 40
    assert all(P.delay_to_speed(P.speed_to_delay(l)) == l for l in range(1, 41))
    assert P.clamp_delay(0) == 1 and P.clamp_delay(99) == 40


def test_settings_roundtrip(tmp_path, monkeypatch):
    from openzoom_app import settings
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert settings.load() == {}
    settings.save({"speed_level": 12})
    assert settings.load() == {"speed_level": 12}


def _frames(n):
    return [bytes(P.WIDTH * P.HEIGHT * 2)] * n


def test_blob_layout():
    n = 3
    blob = P.build_image_blob(_frames(n), 6)
    px = P.WIDTH * P.HEIGHT * 2
    assert len(blob) == 352 + 16 + 84 + 4 * n + px * n + 4
    assert blob[12] == n
    assert blob[-4:] == b"\xfc\xff\x00\x00"
    assert blob[368 + 28 + 4] == 6  # delay byte in table entry 2


def test_write_framing():
    blob = P.build_image_blob(_frames(2), 6)
    blocks = P.build_writes(blob)
    assert len(blocks) == (len(blob) + P.BLOCK - 1) // P.BLOCK
    assert blocks[0][0][:3] == b"\x88\x00\x00"
    for b in blocks:
        for w in b:
            assert P.xor(w[:-1]) == w[-1]
            assert len(w) <= P.CHUNK + 1 or w is blocks[0][0]
    # all blob bytes are carried
    data = blob[:218] + b"".join(
        w[:-1] if (bi, wi) != (0, 0) else b""
        for bi, b in enumerate(blocks) for wi, w in enumerate(b))
    assert data == blob


def test_dial_start():
    c = P.dial_start_cmd(0x1234)
    assert c[:3] == b"\x88\x00\x00" and P.xor(c[8:]) == c[7]


def test_sample_indices():
    assert sample_indices(1) == [0]
    assert sample_indices(9) == list(range(9))
    assert sample_indices(18) == [0, 2, 4, 6, 8, 10, 12, 14, 16]
    s = sample_indices(10)
    assert len(s) == 9 and s[0] == 0 and s == sorted(set(s))


def test_cover_crop():
    nw, nh, l, t = cover_crop_box(640, 344)
    assert (nw, nh, l, t) == (320, 172, 0, 0)
    nw, nh, l, t = cover_crop_box(100, 100)
    assert nw == 320 and nh == 320 and l == 0 and t == 74


def test_fps_cap():
    from openzoom_app.imaging import cap_fps_indices, source_fps
    assert cap_fps_indices(10, 30.0) == list(range(10))
    assert cap_fps_indices(10, None) == list(range(10))
    k = cap_fps_indices(120, 120.0)
    assert len(k) == 60 and k[0] == 0 and k == sorted(set(k))
    assert len(cap_fps_indices(100, 90.0)) == 66
    assert abs(source_fps([20] * 10) - 50.0) < 1e-6
    assert source_fps([100]) is None


def test_fit_modes():
    from PIL import Image
    from openzoom_app.imaging import fit_frame, contain_size, MODES
    im = Image.new("RGB", (100, 100), (255, 255, 255))
    for m in MODES:
        assert fit_frame(im, m).size == (P.WIDTH, P.HEIGHT)
    assert contain_size(100, 100) == (172, 172)
    f = fit_frame(im, "Fit (black bars)")
    assert f.getpixel((0, 0)) == (0, 0, 0) and f.getpixel((160, 86)) == (255, 255, 255)
    assert fit_frame(im, "Stretch").getpixel((0, 0)) == (255, 255, 255)


def test_blob_delay_byte_range():
    for d in (1, 10, 40):
        assert P.build_image_blob(_frames(1), d)[368 + 28 + 4] == d
    assert P.build_image_blob(_frames(1), 99)[368 + 28 + 4] == 40


def test_slot_tables():
    fr = _frames(2)
    b2 = P.build_image_blob(fr, 6)               # default = slot 2 = unchanged layout
    b2b = P.build_image_blob(fr, 6, slot=2)
    b1 = P.build_image_blob(fr, 6, slot=1)
    assert b2 == b2b
    t = 368
    assert (b2[t + 1], b2[t + 28 + 1], b2[t + 56 + 1]) == (1, 3, 4)
    assert (b1[t + 1], b1[t + 28 + 1], b1[t + 56 + 1]) == (1, 4, 3)
    assert b1[t + 28 + 7] == 2 and b1[t + 56 + 7] == 0 and b1[t + 28 + 4] == 6  # frames+delay stay on the frames entry
    assert len(b1) == len(b2)
    diff = [i for i in range(len(b1)) if b1[i] != b2[i]]
    assert diff == [t + 29, t + 57]
    import pytest
    with pytest.raises(ValueError):
        P.build_image_blob(fr, 6, slot=3)


def test_ble_time_cmd_matches_phone_frame():
    import datetime
    from openzoom_app import protocol as P
    assert P.time_cmd(datetime.datetime(2026, 12, 8, 3, 3, 30)) == bytes.fromhex("88000000000009f2040107ea0c0803031e")
