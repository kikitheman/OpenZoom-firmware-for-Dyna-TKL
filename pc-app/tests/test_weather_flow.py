import datetime, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from openzoom_app import screentime as T, weather as W, settings


# ---- screen date/time frame (no hardware, no Tk)
def test_dow_conversion_monday0_to_sunday0():
    d = datetime.date(2026, 10, 19)  # a Monday
    assert d.weekday() == 0 and T.dow_sunday0(d) == 1
    assert T.dow_sunday0(datetime.date(2026, 10, 18)) == 0   # Sunday
    assert T.dow_sunday0(datetime.date(2026, 10, 24)) == 6   # Saturday


def test_time_packet_matches_reference():
    """Same inputs as abi.rs time_packet_matches_reference: datetime(2026, 10, 19, 12, 30, 45, dow 1)."""
    r = T.time_report(datetime.datetime(2026, 10, 19, 12, 30, 45))
    assert len(r) == 32 and r[0] == 0x1C and r[1] == 0x03 and r[5] == 15
    assert r[8:12] == bytes([0xA5, 0x38, 0x00, 10])
    assert r[12:22] == bytes([0x00, 0x01, 0x07, 0xEA, 10, 19, 12, 30, 45, 1])
    assert r[22] == (sum(r[9:22]) & 0xFF) ^ 0xFF
    z = bytearray(r)
    z[6] = z[7] = 0
    assert W.crc16(bytes(z)) == r[6] | r[7] << 8
    assert r[23:] == bytes(9)


def test_time_report_sunday_and_year_edges():
    r = T.time_report(datetime.datetime(2027, 1, 3, 0, 0, 0))  # Sunday
    assert r[12:22] == bytes([0, 1, 0x07, 0xEB, 1, 3, 0, 0, 0, 0])


# ---- Weather tab flow with a fake HTTP layer and a fake USB sender


def _pump(root, cond, secs=5.0):
    end = time.time() + secs
    while time.time() < end:
        root.update()
        if cond():
            return True
        time.sleep(0.01)
    return False


def geo_calls(urls):
    return [u for u in urls if "geocoding" in u]


def test_time_settings_defaults_and_persist(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert settings.get("time_autosync") is True and settings.get("time_interval_min") == 30
    settings.update(time_autosync=False, time_interval_min=1)
    assert settings.get("time_autosync") is False and settings.get("time_interval_min") == 5  # clamped
