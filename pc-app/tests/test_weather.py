import importlib.util, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from openzoom_app import weather as W


def test_temp_encoding():
    assert W.encode_temp(21.5) == 215
    assert W.encode_temp(-3.2) == 0x8000 | 32
    assert W.encode_temp(0) == 0 and W.encode_temp(-0.04) == 0
    assert W.encode_temp(5000) == 0x7FFF


def test_icon_mapping_matches_screen_icons():
    assert W.icon_for(0, True) == 1 and W.icon_for(1, False) == 6
    assert W.icon_for(2, True) == 2 and W.icon_for(2, False) == 7
    assert W.icon_for(3, True) == 3 and W.icon_for(45, False) == 3
    assert W.icon_for(63, True) == 4 and W.icon_for(73, False) == 5 and W.icon_for(95, True) == 4
    assert W.icon_for(999, True) == 3
    assert sorted(W.ICON_NAMES) == [1, 2, 3, 4, 5, 6, 7]


def test_payload_and_frame():
    p = W.weather_payload(1, 21.5, 25, -3.2)
    assert p == bytes([0, 1, 0, 215, 0, 250, 0x80, 32])
    f = W.screen_frame(0xFE, p)
    assert f == bytes.fromhex("a5 fe 00 08 00 01 00 d7 00 fa 80 20 87")
    assert (sum(f[1:-1]) & 255) ^ 255 == f[-1]
    with pytest.raises(ValueError):
        W.weather_payload(9, 0, 0, 0)


def test_report_crc_and_layout():
    r = W.weather_report(2, 10, 12, 8)
    assert len(r) == 32 and r[0] == 0x1C and r[1] == 2 and r[5] == 13 and r[8] == 0xA5 and r[9] == 0xFE
    z = bytearray(r); z[6] = z[7] = 0
    assert W.crc16(bytes(z)) == r[6] | r[7] << 8
    assert W.crc16(b"123456789") == 0x29B1  # CRC-16/CCITT-FALSE check value


def test_matches_repo_winhid_tool():
    path = os.path.join(os.path.dirname(__file__), "..", "..", "tools", "winhid.py")
    if not os.path.exists(path):
        pytest.skip("tools/winhid.py not present")
    spec = importlib.util.spec_from_file_location("winhid_t", path)
    m = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
    except Exception:
        pytest.skip("winhid not importable here")
    pl = W.weather_payload(5, -1.5, 3, -4)
    assert m.packet(0xFE, pl)[1:] == W.weather_report(5, -1.5, 3, -4)


def test_ack():
    assert W.ack_ok(bytes([0x1C, 0x01]) + bytes(30)) and W.ack_ok(bytes([0x1C, 0x41]) + bytes(30))
    assert not W.ack_ok(bytes([0x1C, 0x00]) + bytes(30)) and not W.ack_ok(bytes([0x35, 1]))


def test_lookup_with_fake_fetch():
    def fetch(url):
        if "geocoding" in url:
            assert "name=Testville" in url
            return {"results": [{"name": "Testville", "country": "Land", "latitude": 1.5, "longitude": 2.5}]}
        assert "latitude=1.5" in url and "Testville" not in url  # the forecast request carries coordinates only
        return {"current": {"temperature_2m": 12.3, "weather_code": 61, "is_day": 1},
                "daily": {"temperature_2m_max": [14.0], "temperature_2m_min": [9.5]}}
    d = W.lookup("Testville", fetch)
    assert d["icon"] == 4 and d["temp"] == 12.3 and d["tmax"] == 14.0 and d["text"] == "Light rain"
    with pytest.raises(W.WeatherError):
        W.lookup("", fetch)
    with pytest.raises(W.WeatherError):
        W.lookup("x", lambda u: {"results": []})
    with pytest.raises(W.WeatherError):
        W.lookup("x", lambda u: {"results": [{"latitude": 1, "longitude": 2}]} if "geocoding" in u else {})
