"""The network figure is the internet download speed of the main adapter; the ping is gone."""
from openzoom_app import screenfeed, screentheme as T, sysinfo as S


def test_download_only_speed():
    assert S.net_down_per_s(None, (1.0, 10, 10)) is None
    assert S.net_down_per_s((1.0, 0, 0), (3.0, 4_000_000, 2_000_000)) == 2_000_000.0      # upload is not counted
    assert S.net_down_per_s((1.0, 100, 0), (2.0, 50, 0)) is None                            # counter reset


def test_main_adapter_is_the_one_with_the_outgoing_address(monkeypatch):
    class A:
        def __init__(self, a): self.address = a

    class PS:
        @staticmethod
        def net_if_addrs(): return {"Loopback": [A("127.0.0.1")], "Ethernet": [A("192.168.1.20")], "Wi-Fi": [A("10.0.0.5")]}

        @staticmethod
        def net_io_counters(pernic=False):
            class C:
                def __init__(s, r, t): s.bytes_recv, s.bytes_sent = r, t
            return {"Ethernet": C(1000, 10), "Wi-Fi": C(5, 5)} if pernic else C(1005, 15)

    class Sock:
        def __init__(self, *a): pass
        def connect(self, addr): self.addr = addr
        def getsockname(self): return ("192.168.1.20", 5555)
        def close(self): pass
    import socket
    monkeypatch.setattr(socket, "socket", Sock)
    S._MAIN["at"] = -1e9
    assert S.main_adapter(PS, now=100.0) == "Ethernet"
    assert S.main_adapter_io(PS) == (1000, 10)
    S._MAIN["at"] = -1e9


def test_feed_has_no_ping_and_uses_the_main_adapter(monkeypatch):
    class PS:
        @staticmethod
        def cpu_percent(interval=None): return 1.0
        @staticmethod
        def virtual_memory():
            class M: percent, total, available = 10.0, 16e9, 8e9
            return M
        @staticmethod
        def cpu_freq(): return None
        @staticmethod
        def net_io_counters(pernic=False): raise AssertionError("must use the main adapter")
        @staticmethod
        def disk_io_counters(): raise OSError
        @staticmethod
        def disk_usage(p): raise OSError
    calls = []
    monkeypatch.setattr(S, "main_adapter_io", lambda ps: (calls.append(1) or (1_000_000, 0)))
    t = [0.0]
    col = screenfeed.Collector(ps=PS(), ping=False, main_adapter=True, clock=lambda: t[0], gpu_counter=False, smi=lambda: "")
    col.values()
    t[0] = 1.0
    monkeypatch.setattr(S, "main_adapter_io", lambda ps: (calls.append(1) or (3_000_000, 0)))
    v = col.values()
    assert calls and v[T.SLOTS["net_down"]] == 20            # 2 MB/s in 0.1 MB/s units
    assert v[T.SLOTS["ping"]] is None


def test_ping_spot_became_download_speed():
    assert "Ping" not in T.SPOTS and "Download speed" in T.SPOTS
    w = T._spot("Ping", 0, 320, 100, lambda s: (lambda sc: 10), 0, 3, 0xFFFF, 0)       # a saved "Ping" still gives the download widget
    assert w is not None and w.slot == T.SLOTS["net_down"] and w.dec == 1


def test_describe_never_fails_on_an_unavailable_download_speed():
    m = S.Metric(None, None, "Measuring (needs two samples).")
    ok = S.Metric(2_000_000.0, "psutil", "")
    s = {"cpu": ok, "gpu": ok, "fan": ok, "net": m}
    assert S.describe(s, download_only=True)[-1] == "Download speed: unavailable - Measuring (needs two samples)."
    s["net"] = ok
    assert S.describe(s, download_only=True)[-1] == "Download speed: 2.00 MB/s (psutil)"
    assert S.describe(s)[-1].startswith("Network speed: 2.00 MB/s (average")


def test_system_page_colours_are_options():
    o = T.options(sys_bg="#102030", sys_label="#112233", sys_text="#223344", sys_good="#00aa00", sys_warn="#aaaa00", sys_bad="#aa0000", sys_track="#303030")
    ws = T.system_page(o, 0)
    assert ws[0].fg == T.hex565("#102030")
    assert any(w.type == T.T_TEXT and w.fg == T.hex565("#112233") for w in ws)
    assert any(w.type == T.T_BAR and (w.fg, w.bg, w.alt, w.alt2) == tuple(T.hex565(c) for c in ("#00aa00", "#303030", "#aaaa00", "#aa0000")) for w in ws)
    d = T.system_page(T.options(), 0)                       # the defaults keep the look the firmware's built-in page has
    assert (d[0].fg, ) == (0, ) and any(w.type == T.T_BAR and w.bg == T.rgb565(32, 36, 40) for w in d)


def test_system_page_colour_sets():
    from openzoom_app import sysmon_colour_sets as D
    assert D.SETS["Classic"] == tuple(T.DEFAULT_OPTIONS[k] for k in D.KEYS)         # the first set is the default look
    for name, cols in D.SETS.items():
        assert len(cols) == len(D.KEYS) and all(len(c) == 7 and c[0] == "#" and int(c[1:], 16) >= 0 for c in cols), name
        assert D.which(dict(zip(D.KEYS, cols))) == name
    assert D.which({"sys_bg": "#123456"}) == "Custom"


def test_another_adapter_is_no_burst(monkeypatch):
    """A VPN that ends: the counter of the real adapter is far ahead of the VPN's, and the difference was shown as the speed."""
    now = {"name": "VPN", "io": (1_000_000, 0)}
    monkeypatch.setattr(S, "main_adapter", lambda *a, **k: now["name"])
    monkeypatch.setattr(S, "main_adapter_io", lambda ps: now["io"])
    monkeypatch.setattr(S, "_psutil", lambda: object())

    class PS:
        @staticmethod
        def cpu_percent(interval=None): raise OSError
    t = [0.0]
    col = screenfeed.Collector(ps=PS(), ping=False, main_adapter=True, clock=lambda: t[0], gpu_counter=False, smi=lambda: "")

    class Only(S.Sources):
        helper = hwmon = thermal_zone = nvidia_smi = gpu_adapters = psutil_temps = psutil_fans = staticmethod(lambda: None)
    mon, seen = S.Monitor(Only(), download_only=True), []
    for name, rx in (("VPN", 1_000_000), ("VPN", 2_000_000), ("Ethernet", 50_000_000_000), ("Ethernet", 50_001_000_000)):
        now.update(name=name, io=(rx, 0))
        seen.append((col.values()[T.SLOTS["net_down"]], mon.sample()["net"].value))
        t[0] += 1.0
        import time
        time.sleep(0.002)
    assert [a for a, _ in seen] == [None, 10, None, 10]
    assert [b is None for _, b in seen] == [True, False, True, False]
