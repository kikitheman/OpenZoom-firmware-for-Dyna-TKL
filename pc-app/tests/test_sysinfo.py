import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from collections import namedtuple
from openzoom_app import sysinfo as S, weather as W, settings


def test_payload_layout_and_clamping():
    p = S.sysinfo_payload(55, 61, None, 1234, 70000)
    assert p == bytes([0x00, 0, 55, 0, 61, 0, 0, 0x04, 0xD2, 0xFF, 0xFF])
    assert len(p) == 11


def test_report_frame():
    r = S.sysinfo_report(40, 50, 0, 900, 12)
    assert len(r) == 32 and r[0] == 0x1C and r[1] == 0x02 and r[5] == 16
    assert r[8:12] == bytes([0xA5, 0xFF, 0x00, 11])
    assert r[12:23] == bytes([0, 0, 40, 0, 50, 0, 0, 0x03, 0x84, 0, 12])
    assert r[23] == (sum(r[9:23]) & 0xFF) ^ 0xFF
    z = bytearray(r)
    z[6] = z[7] = 0
    assert W.crc16(bytes(z)) == r[6] | r[7] << 8


def test_parse_nvidia_smi():
    assert S.parse_nvidia_smi("61\n") == 61
    assert S.parse_nvidia_smi("45\n70\n") == 70
    assert S.parse_nvidia_smi("") is None
    assert S.parse_nvidia_smi("No devices were found") is None
    assert S.parse_nvidia_smi(None) is None


ROWS = [
    {"Identifier": "/intelcpu/0/temperature/0", "SensorType": "Temperature", "Name": "Core #1", "Value": 50.0},
    {"Identifier": "/intelcpu/0/temperature/5", "SensorType": "Temperature", "Name": "CPU Package", "Value": 58.0},
    {"Identifier": "/gpu-nvidia/0/temperature/0", "SensorType": "Temperature", "Name": "GPU Core", "Value": 47.0},
    {"Identifier": "/lpc/nct6798d/fan/0", "SensorType": "Fan", "Name": "Fan #1", "Value": 0.0},
    {"Identifier": "/lpc/nct6798d/fan/1", "SensorType": "Fan", "Name": "Fan #2", "Value": 1180.0},
    {"Identifier": "/lpc/nct6798d/fan/2", "SensorType": "Fan", "Name": "Fan #3", "Value": 900.0},
    {"Identifier": "/intelcpu/0/load/0", "SensorType": "Load", "Name": "CPU Total", "Value": 99.0},
    {"Identifier": "/intelcpu/0/temperature/9", "SensorType": "Temperature", "Name": "Core #2", "Value": None},
]


def test_parse_hwmon_rows():
    r = S.parse_hwmon_rows(ROWS)
    assert r == {"cpu": 58.0, "gpu": 47.0, "fan": 1180.0}
    assert S.parse_hwmon_rows([]) == {"cpu": None, "gpu": None, "fan": None}
    # no preferred name: hottest CPU temperature
    only = [{"Identifier": "/amdcpu/0/temperature/1", "SensorType": "Temperature", "Name": "Core #3", "Value": 44}]
    assert S.parse_hwmon_rows(only)["cpu"] == 44.0


def test_parse_thermal_zone():
    assert abs(S.parse_thermal_zone([{"CurrentTemperature": 3232}]) - 50.05) < 0.01
    assert S.parse_thermal_zone([{"CurrentTemperature": 0}]) is None      # junk constant
    assert S.parse_thermal_zone([]) is None
    assert S.parse_thermal_zone(None) is None


Ent = namedtuple("Ent", "label current")


def test_parse_psutil():
    t = {"coretemp": [Ent("Core 0", 40), Ent("Package id 0", 52)], "amdgpu": [Ent("edge", 66)], "nvme": [Ent("Composite", 33)]}
    assert S.parse_psutil_temps(t) == {"cpu": 52, "gpu": 66}
    assert S.parse_psutil_temps({}) == {"cpu": None, "gpu": None}
    assert S.parse_psutil_fans({"x": [Ent("", 0), Ent("", 1500)]}) == 1500
    assert S.parse_psutil_fans({}) is None


def test_net_rate():
    assert S.net_bytes_per_s(None, (1.0, 10, 10)) is None
    assert S.net_bytes_per_s((1.0, 0, 0), (3.0, 4_000_000, 2_000_000)) == 1_500_000.0
    assert S.net_bytes_per_s((1.0, 100, 100), (2.0, 50, 200)) is None  # counter reset
    assert S.net_value(1_500_000.0) == 150.0
    assert S.net_value(None) is None


class FakeSources:
    def __init__(self, rows=None, zone=None, smi=None, temps=None, fans=None, net=None):
        self.rows, self.zone, self.smi, self.temps, self.fans, self.net = rows, zone, smi, temps, fans, list(net or [])

    def hwmon(self): return self.rows
    def thermal_zone(self): return self.zone
    def nvidia_smi(self): return self.smi
    def psutil_temps(self): return self.temps
    def psutil_fans(self): return self.fans
    def net_counters(self): return self.net.pop(0) if self.net else None


def test_monitor_prefers_sources_in_order():
    m = S.Monitor(FakeSources(rows=ROWS, smi="62\n", net=[(0.0, 0, 0), (2.0, 2_000_000, 0)]))
    s1 = m.sample()
    assert s1["net"].value is None  # first sample cannot give a rate
    s2 = m.sample()
    assert s2["cpu"].value == 58.0 and "Hardware" in s2["cpu"].source
    assert s2["gpu"].value == 62 and s2["gpu"].source == "nvidia-smi"
    assert s2["fan"].value == 1180.0
    assert s2["net"].value == 500_000.0


def test_monitor_falls_back_and_reports_unavailable():
    m = S.Monitor(FakeSources(zone=[{"CurrentTemperature": 3232}], temps=None))
    s = m.sample()
    assert abs(s["cpu"].value - 50.05) < 0.01 and "thermal" in s["cpu"].source
    for k in ("gpu", "fan", "net"):
        assert s[k].value is None and s[k].note  # never invented
    text = "\n".join(S.describe(s))
    assert "GPU temperature: unavailable" in text and "Fan speed: unavailable" in text
    r = S.report_from_sample(s)
    assert r[12:23] == bytes([0, 0, 50, 0, 0, 0, 0, 0, 0, 0, 0])  # unavailable -> 0 in the fixed slots


def test_monitor_survives_failing_sources():
    class Bad(FakeSources):
        def hwmon(self): raise OSError("boom")
        def nvidia_smi(self): raise OSError("boom")
        def psutil_temps(self): raise RuntimeError("boom")
    s = S.Monitor(Bad()).sample()
    assert s["cpu"].value is None and s["gpu"].value is None


def test_settings_defaults():
    assert settings.DEFAULTS["sysinfo_enabled"] is True
    assert settings.sanitize("sysinfo_interval_s", 0) == 1
    assert settings.sanitize("sysinfo_interval_s", 99999) == 600


# ---- the card in the Weather tab, with a fake sensor layer and a fake USB sender
tk = pytest.importorskip("tkinter")


def _pump(root, cond, secs=6.0):
    end = time.time() + secs
    while time.time() < end:
        root.update()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def mon_tab(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    from openzoom_app import theme, weather_tab as WT
    theme.apply(root, "dark")
    settings.update(sysinfo_interval_s=1, time_autosync=False)
    sent = []
    mon = S.Monitor(FakeSources(rows=ROWS, smi="62\n", net=[(0.0, 0, 0), (1.0, 100000, 100000), (2.0, 300000, 300000)]))
    t = WT.WeatherTab(root, lambda s, d="": None, sender=sent.append, monitor=mon)
    t.pack()
    yield root, t, sent
    root.destroy()


def test_tab_sends_system_info_by_default(mon_tab):
    root, t, sent = mon_tab
    assert t.mon_on.get() is True                      # default on
    assert _pump(root, lambda: len(sent) >= 2)
    r = sent[1]
    assert r[8:10] == bytes([0xA5, 0xFF])
    assert r[12:23] == bytes([0, 0, 58, 0, 62, 0, 0, 0x04, 0x9C, 0, 10])  # cpu 58, gpu 62, fan 1180, net 100000 B/s / 10000
    assert "CPU temperature: 58" in t.mon_info.get() and "Sent to the keyboard" in t.mon_info.get()


def test_tab_toggle_off_stops_sending(mon_tab):
    root, t, sent = mon_tab
    assert _pump(root, lambda: len(sent) >= 1)
    t.mon_on.set(False)
    t._mon_toggled()
    assert settings.get("sysinfo_enabled") is False
    n = len(sent)
    _pump(root, lambda: False, secs=2.5)
    assert len(sent) == n and t.mon_info.get() == "Off."


def test_parse_gpu_adapters():
    assert S.parse_gpu_adapters([(48.0, 0), (58.0, 780), (0.0, 0)]) == (58.0, 780)
    assert S.parse_gpu_adapters([(0.0, 0)]) == (None, None)
    assert S.parse_gpu_adapters(None) == (None, None)
    assert S.parse_gpu_adapters([(300.0, 5)]) == (None, 5)  # junk temperature ignored


def test_windows_gpu_source_and_gpu_fan_fallback():
    class Src:
        hwmon = staticmethod(lambda: None)
        thermal_zone = staticmethod(lambda: None)
        nvidia_smi = staticmethod(lambda: None)
        gpu_adapters = staticmethod(lambda: [(61.0, 900)])
        psutil_temps = staticmethod(lambda: None)
        psutil_fans = staticmethod(lambda: None)
        net_counters = staticmethod(lambda: None)

    m = S.Monitor(Src())
    r = m.sample()
    assert r["gpu"].value == 61.0 and "Windows" in r["gpu"].source
    assert r["fan"].value == 900 and "GPU fan" in r["fan"].source
    assert r["cpu"].value is None  # never invented


def test_slow_source_not_retried_for_a_minute():
    calls = []

    class Src:
        hwmon = staticmethod(lambda: calls.append(1))
        thermal_zone = staticmethod(lambda: None)
        nvidia_smi = staticmethod(lambda: None)
        gpu_adapters = staticmethod(lambda: None)
        psutil_temps = staticmethod(lambda: None)
        psutil_fans = staticmethod(lambda: None)
        net_counters = staticmethod(lambda: None)

    m = S.Monitor(Src())
    m.sample(); m.sample(); m.sample()
    assert len(calls) == 1
