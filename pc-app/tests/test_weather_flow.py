import datetime, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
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
tk = pytest.importorskip("tkinter")


def _pump(root, cond, secs=5.0):
    end = time.time() + secs
    while time.time() < end:
        root.update()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def tab(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    from openzoom_app import theme, weather_tab as WT
    settings.update(sysinfo_enabled=False)  # the system monitor has its own tests (test_sysinfo.py)
    theme.apply(root, "dark")
    monkeypatch.setattr(WT, "DEBOUNCE_MS", 60)
    urls, sent = [], []

    def fetch(url):
        urls.append(url)
        if "geocoding" in url:
            name = "Alpha" if "name=Alpha" in url else "Beta"
            return {"results": [{"name": name, "country": "Land", "latitude": 1.5, "longitude": 2.5}]}
        return {"current": {"temperature_2m": 12.3, "weather_code": 61, "is_day": 1},
                "daily": {"temperature_2m_max": [14.0], "temperature_2m_min": [9.5]}}
    status = []
    t = WT.WeatherTab(root, lambda s, d="": status.append((s, d)), fetch=fetch, sender=sent.append,
                      now=lambda: datetime.datetime(2026, 10, 19, 12, 30, 45))
    t.pack()
    yield root, t, urls, sent, status
    root.destroy()


def geo_calls(urls):
    return [u for u in urls if "geocoding" in u]


def test_no_dry_run_widget(tab):
    root, t, *_ = tab
    assert not hasattr(t, "dry")


def test_lookup_starts_by_itself_after_typing(tab):
    root, t, urls, sent, _ = tab
    for ch in "Alpha":
        t.city.set(t.city.get() + ch)  # typing: only the last pause triggers one lookup
    assert not urls
    assert _pump(root, lambda: t.data is not None)
    assert len(geo_calls(urls)) == 1 and "Alpha" in t.summary.get() and not sent


def test_lookup_error_is_inline(tab):
    root, t, urls, sent, _ = tab
    t.fetch = lambda u: {"results": []}
    t.city.set("Nowhere")
    assert _pump(root, lambda: "not found" in t.summary.get().lower())


def test_send_uses_cached_result_when_fresh(tab):
    root, t, urls, sent, status = tab
    t.city.set("Alpha")
    assert _pump(root, lambda: t.data is not None)
    n = len(geo_calls(urls))
    t.send()
    assert _pump(root, lambda: len(sent) == 1)
    assert len(geo_calls(urls)) == n and sent[0][0] == 0x1C and sent[0][9] == 0xFE


def test_send_looks_up_first_when_city_changed_or_stale(tab):
    root, t, urls, sent, _ = tab
    t.city.set("Alpha")
    assert _pump(root, lambda: t.data is not None)
    t.city.set("Beta")       # typed, then Send clicked before the debounce fires: one click does both
    t.send()
    assert _pump(root, lambda: len(sent) == 1)
    assert t.data_city == "Beta" and len(geo_calls(urls)) == 2
    t.data_time -= 3600      # older than a few minutes: looked up again
    t.send()
    assert _pump(root, lambda: len(sent) == 2)
    assert len(geo_calls(urls)) == 3


def test_send_failure_shown_inline(tab):
    root, t, urls, sent, status = tab

    def bad(rep):
        raise W.WeatherError("Keyboard not found.")
    t.sender = bad
    t.city.set("Alpha")
    assert _pump(root, lambda: t.data is not None)
    t.send()
    assert _pump(root, lambda: "Not sent" in t.summary.get())


def test_sync_time_sends_local_time_frame_and_shows_last_sync(tab):
    root, t, urls, sent, status = tab
    t.sync_time()
    assert _pump(root, lambda: len(sent) == 1)
    assert sent[0] == T.time_report(datetime.datetime(2026, 10, 19, 12, 30, 45))
    assert _pump(root, lambda: "Last sync: 2026-10-19 12:30:45" in t.time_info.get())


def test_time_settings_defaults_and_persist(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert settings.get("time_autosync") is True and settings.get("time_interval_min") == 30
    settings.update(time_autosync=False, time_interval_min=1)
    assert settings.get("time_autosync") is False and settings.get("time_interval_min") == 5  # clamped
