import pytest

from openzoom_app import oza, screenfeed as F, screentheme as T


class Ps:
    class _M:
        percent, total, available = 61.0, 16 * 1024 ** 3, 6 * 1024 ** 3
    class _F:
        current = 4400.0
    class _N:
        def __init__(s, r, w): s.bytes_recv, s.bytes_sent = r, w
    class _D:
        def __init__(s, r, w): s.read_bytes, s.write_bytes = r, w
    class _U:
        percent = 72.0

    def __init__(self):
        self.n = 0

    def cpu_percent(self, interval=None): return 34.0
    def virtual_memory(self): return self._M()
    def cpu_freq(self): return self._F()
    def net_io_counters(self):
        self.n += 1
        return self._N(self.n * 2_000_000, self.n * 500_000)
    def disk_io_counters(self): return self._D(self.n * 3_000_000, self.n * 1_000_000)
    def disk_usage(self, path): return self._U()


class Mon:
    def sample(self):
        from openzoom_app.sysinfo import Metric
        return {"cpu": Metric(58, "t", ""), "gpu": Metric(None, "", "none"), "fan": Metric(1180, "t", ""), "net": Metric(0, "", "")}


def make(now):
    return F.Collector(monitor=Mon(), ps=Ps(), smi=lambda: "82, 4096, 8192, 1900, 215.5\n", ping=lambda h: 23.4,
                       clock=lambda: now[0], disk_path="C:\\")


def test_values_come_from_the_sources_and_missing_ones_stay_missing():
    now = [100.0]
    c = make(now)
    c.values()
    now[0] += 1.0
    v = c.values()
    S = T.SLOTS
    assert v[S["cpu_temp"]] == 58 and v[S["cpu_fan"]] == 1180 and v[S["cpu_load"]] == 34
    assert v[S["gpu_temp"]] is None                      # no source: never invented
    assert v[S["gpu_load"]] == 82 and v[S["vram_pct"]] == 50 and v[S["gpu_mhz"]] == 1900 and v[S["power"]] == 216
    assert v[S["net_down"]] == 20 and v[S["net_up"]] == 5    # 2 MB/s and 0.5 MB/s in 0.1 MB/s
    assert v[S["ping"]] == 23 and v[S["ram_pct"]] == 61 and v[S["disk_pct"]] == 72
    assert v[S["ram_used"]] == 100


def test_slow_sources_are_not_read_every_second():
    now = [0.0]
    calls = {"smi": 0, "ping": 0}
    c = F.Collector(monitor=None, ps=False, smi=lambda: calls.__setitem__("smi", calls["smi"] + 1) or "", ping=lambda h: calls.__setitem__("ping", calls["ping"] + 1),
                    clock=lambda: now[0])
    for _ in range(10):
        c.values()
        now[0] += 1.0
    assert calls["smi"] == 4 and calls["ping"] == 2


def test_value_frame_layout():
    f = F.value_frames({0: 70, 2: -5, 3: None})[0]
    assert f[0] == 0xA5 and f[1] == 0x70
    n = f[2] << 8 | f[3]
    p = f[4:4 + n]
    assert p == bytes([0, 0, 4]) + (70).to_bytes(2, "little") + b"\x00\x80" + (-5).to_bytes(2, "little", signed=True) + b"\x00\x80"
    assert (sum(f[1:-1]) + f[-1]) & 0xFF == 0xFF or f[-1] == (~sum(f[:-1]) & 0xFF)  # checksum, either way of counting
    assert F.value_frames({}) == []
    assert F.value_frames({1: 99999})[0][4 + 3 + 2:4 + 3 + 4] == (0x7FFF).to_bytes(2, "little")   # clamped


def test_string_frame():
    f = F.string_frame(1, "Song \u00e9")
    assert f[1] == 0x71 and f[4:7] == bytes([0, 1, 6]) and f[7:13] == "Song \u00e9".encode("latin-1")


def test_parse_nvidia_smi():
    assert F.parse_nvidia_smi("12, 1000, 8000, 300, 20.0\n")["mem_total"] == 8000
    assert F.parse_nvidia_smi("garbage") is None and F.parse_nvidia_smi("") is None


def test_feeder_sends_and_reports_errors_and_pauses():
    sent = []
    flaky = {"fail": True}

    def send(frames):
        if flaky["fail"]:
            raise oza.OzaError("Keyboard not found")
        sent.append(frames)

    class C:
        def values(self): return {0: 1}
    f = F.Feeder(C(), send, sleep=lambda s: None)
    n = {"i": 0}

    def stepper(s):
        n["i"] += 1
        if n["i"] == 1:
            assert f.note == "Keyboard not found"
            flaky["fail"] = False
        elif n["i"] == 2:
            f.paused.set()
        elif n["i"] == 3:
            assert f.note.startswith("Paused") and len(sent) == 1
            f.stop()
    f._sleep = stepper
    f.run()
    assert len(sent) == 1


def test_gpu_load_is_the_busiest_engine_not_the_sum_of_engines():
    a = "pid_%d_luid_0x00000000_0x00013e38_phys_0_eng_%d_engtype_%s"
    samples = [(a % (1, 0, "3D"), 12.0), (a % (2, 0, "3D"), 8.0),       # two processes on 3D engine 0: 20
               (a % (1, 1, "3D"), 15.0),                                 # another 3D engine: not added
               (a % (3, 2, "VideoDecode"), 5.0),
               ("pid_4_luid_0x00000000_0x000161d2_phys_0_eng_0_engtype_3D", 3.0),     # a second adapter
               ("garbage", 99.0)]
    assert F.busiest_engine(samples) == 20.0
    assert F.busiest_engine([]) is None and F.busiest_engine([("x", 1.0)]) is None
    assert F.busiest_engine([(a % (1, 0, "3D"), 80.0), (a % (2, 0, "3D"), 70.0)]) == 100.0


def test_feed_waits_while_an_upload_runs():
    sent = []

    class C:
        def values(self): return {0: 1}
    f = F.Feeder(C(), lambda frames: sent.append(frames), sleep=lambda s: None)
    oza.UPLOAD_ACTIVE.set()
    try:
        n = {"i": 0}

        def stepper(s):
            n["i"] += 1
            if n["i"] == 3:
                oza.UPLOAD_ACTIVE.clear()
            if n["i"] == 5:
                f.stop()
        f._sleep = stepper
        f.run()
    finally:
        oza.UPLOAD_ACTIVE.clear()
    assert 0 < len(sent) < 5 and n["i"] == 5


def test_switched_off_and_on_at_once_goes_on():
    """The thread that was still measuring when the switch went off and on again counted as running, then ended: nothing was sent any more."""
    import threading
    measuring, go, sent = threading.Event(), threading.Event(), []

    class C:
        def values(self):
            measuring.set()
            go.wait(5)
            return {0: 1}
    f = F.Feeder(C(), sent.append, interval_s=0.05)
    f.start()
    assert measuring.wait(5)
    first = f._thread
    f.stop()
    f.start()
    go.set()
    first.join(5)
    n = len(sent)
    for _ in range(100):
        if len(sent) > n + 1:
            break
        threading.Event().wait(0.02)
    assert len(sent) > n + 1 and not first.is_alive()
    f.stop()
    f._thread.join(5)
    assert not f._thread.is_alive()


def test_a_card_that_does_not_tell_its_power_still_shows_its_memory():
    d = F.parse_nvidia_smi("12, 1000, 8000, 300, [N/A]\n")
    assert d == {"util": 12, "mem_used": 1000, "mem_total": 8000, "clock": 300, "power": None}
    col = F.Collector(ps=False, ping=False, smi=lambda: "[N/A], 1000, 8000, 300, [N/A]", gpu_counter=lambda: type("G", (), {"load": lambda s: 7})())
    v = col.values()
    assert v[F.T.SLOTS["vram_pct"]] == 12 and v[F.T.SLOTS["gpu_load"]] == 7 and v[F.T.SLOTS["power"]] is None
