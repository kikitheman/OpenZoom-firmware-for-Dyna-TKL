import json
import socket
import threading

from openzoom_app import hwsensors as H, sysinfo as S


def _server(reply):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]

    def run():
        s.settimeout(3)
        try:
            data, addr = s.recvfrom(64)
            s.sendto(json.dumps(reply).encode(), addr)
        except OSError:
            pass
        s.close()

    threading.Thread(target=run, daemon=True).start()
    return port


def test_query_reads_helper_reply():
    port = _server({"v": 1, "admin": True, "cpu": 47.5, "gpu": 52, "fan": 1100, "gpufan": 600, "fans": [], "err": ""})
    c = H.HelperClient(port=port, start=lambda: None, installed=lambda: True)
    d = c.query(timeout=2)
    c.close()
    assert d["cpu"] == 47.5 and d["fan"] == 1100


def test_not_installed_asks_nothing():
    started = []
    c = H.HelperClient(port=9, start=lambda: started.append(1), installed=lambda: False)
    assert c.query(timeout=0.1) is None and started == []


def test_silent_helper_is_started_once_a_minute():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))  # bound but never answers
    started = []
    c = H.HelperClient(port=s.getsockname()[1], start=lambda: started.append(1), installed=lambda: True)
    assert c.query(timeout=0.05) is None
    assert c.query(timeout=0.05) is None
    c.close()
    s.close()
    assert started == [1]


class _Src:
    def __init__(self, helper):
        self.helper = lambda: helper

    hwmon = staticmethod(lambda: None)
    thermal_zone = staticmethod(lambda: None)
    nvidia_smi = staticmethod(lambda: None)
    gpu_adapters = staticmethod(lambda: [(50.0, 700)])
    psutil_temps = staticmethod(lambda: None)
    psutil_fans = staticmethod(lambda: None)
    net_counters = staticmethod(lambda: None)


def test_monitor_prefers_helper():
    r = S.Monitor(_Src({"v": 1, "admin": True, "cpu": 61.2, "gpu": 55.0, "fan": 1250, "gpufan": 700})).sample()
    assert (r["cpu"].value, r["gpu"].value, r["fan"].value) == (61.2, 55.0, 1250)
    assert r["cpu"].source == "LibreHardwareMonitor"


def test_monitor_without_admin_says_so_and_keeps_gpu():
    r = S.Monitor(_Src({"v": 1, "admin": False, "cpu": None, "gpu": None, "fan": None, "gpufan": None})).sample()
    assert r["cpu"].value is None and "administrator" in r["cpu"].note
    assert r["gpu"].value == 50.0  # Windows graphics driver still works
    assert r["fan"].value == 700   # GPU fan from the graphics driver


def test_outdated_helper_is_not_started(tmp_path, monkeypatch):
    from openzoom_app import hwsensors as H
    inst, mine = tmp_path / "inst.exe", tmp_path / "b"
    mine.mkdir()
    inst.write_bytes(b"old console build")
    (mine / H.EXE).write_bytes(b"new windowless build")
    monkeypatch.setattr(H.sys, "platform", "win32")
    monkeypatch.setattr(H, "installed_exe", lambda: str(inst))
    monkeypatch.setattr(H, "bundled_dir", lambda: str(mine))
    assert H.is_outdated() and not H.is_ready()
    started = []
    c = H.HelperClient(port=1, start=lambda: started.append(1))
    assert c.query(timeout=0.05) is None and not started
    inst.write_bytes(b"new windowless build")
    assert not H.is_outdated() and H.is_ready()


def test_a_rebuilt_helper_from_the_same_sources_is_not_outdated(tmp_path, monkeypatch):
    mine, theirs = tmp_path / "app", tmp_path / "installed"
    mine.mkdir(), theirs.mkdir()
    monkeypatch.setattr(H, "bundled_dir", lambda: str(mine))
    monkeypatch.setattr(H, "installed_exe", lambda: str(theirs / H.EXE))
    monkeypatch.setattr(H.sys, "platform", "win32")
    (mine / H.EXE).write_bytes(b"built today")
    (theirs / H.EXE).write_bytes(b"built last week")
    (mine / "helper.ver").write_text("abc\n")
    assert H.is_outdated()                                  # installed before helper.ver: update once
    (theirs / "helper.ver").write_text("abc\n")
    assert not H.is_outdated()
    (mine / "helper.ver").write_text("def\n")
    assert H.is_outdated()
