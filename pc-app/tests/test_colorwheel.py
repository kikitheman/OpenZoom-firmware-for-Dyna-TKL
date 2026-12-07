import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from openzoom_app import colorwheel as C


def test_hue_angle_roundtrip():
    assert C.hue_to_angle(0) == 0 and C.hue_to_angle(128) == 180 and C.hue_to_angle(64) == 90
    assert all(C.angle_to_hue(C.hue_to_angle(h)) == h for h in range(256))
    assert C.angle_to_hue(360) == 0 and C.angle_to_hue(-90) == 192 and C.angle_to_hue(359.9) == 0


def test_point_to_hue_sat():
    c = 100
    assert C.point_to_hue_sat(200, 100, c, c, 100) == (0, 255)     # 3 o'clock rim = red, full saturation
    assert C.point_to_hue_sat(100, 0, c, c, 100) == (64, 255)      # 12 o'clock = 90 deg
    assert C.point_to_hue_sat(0, 100, c, c, 100) == (128, 255)
    assert C.point_to_hue_sat(100, 200, c, c, 100) == (192, 255)
    assert C.point_to_hue_sat(100, 100, c, c, 100)[1] == 0         # centre = no saturation
    assert C.point_to_hue_sat(150, 100, c, c, 100) == (0, 128)     # half radius
    assert C.point_to_hue_sat(900, 100, c, c, 100) == (0, 255)     # outside clamps to the rim
    x, y = C.hue_sat_to_point(64, 255, c, c, 50)
    assert abs(x - 100) < 1e-6 and abs(y - 50) < 1e-6


def test_point_roundtrip_all_hues():
    for h in range(256):
        x, y = C.hue_sat_to_point(h, 200, 150, 150, 120)
        assert C.point_to_hue_sat(x, y, 150, 150, 120)[0] == h


def test_qmk_hsv_matches_firmware_algorithm():
    assert C.qmk_hsv_to_rgb(0, 255, 255) == (255, 0, 0)
    assert C.qmk_hsv_to_rgb(86, 255, 255)[1] == 255          # ~green region
    assert C.qmk_hsv_to_rgb(170, 255, 255)[2] == 255         # ~blue region
    assert C.qmk_hsv_to_rgb(10, 0, 200) == (200, 200, 200)   # no saturation = grey
    assert C.qmk_hsv_to_rgb(6, 255, 81) == (81, 11, 0)       # hue 6 val 81, computed with QMK's integer maths
    assert C.hex_color(0, 255) == "#ff0000" and C.hex_color(0, 0) == "#ffffff"


def test_wheel_image():
    im = C.wheel_image(60)
    assert im.size == (60, 60)
    assert im.getpixel((0, 0))[3] == 0                        # corner outside the disc
    assert min(im.getpixel((30, 30))[:3]) > 240               # centre is white
    r, g, b, a = im.getpixel((57, 30))                         # near the 3 o'clock rim: red
    assert a == 255 and r > 240 and g < 60 and b < 60 and r > g
