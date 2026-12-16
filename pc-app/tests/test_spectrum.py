"""Audio spectrum: the frame, the band analysis, the single worker thread (with fake sources) and the USB sender (fake keyboard)."""
import math
import threading
import time

import pytest

from openzoom_app import oza, spectrum as S, weather

SR = 48000


def tone(f, amp=0.1, n=4096, sr=SR):
    return [amp * math.sin(2 * math.pi * f * i / sr) for i in range(n)]


def test_frame_layout_and_checksum():
    f = S.spectrum_frame(list(range(16)))
    assert f[:2] == b"\xa5\x75" and f[2:4] == b"\x00\x12" and f[4:6] == b"\x00\x10" and f[6:22] == bytes(range(16))
    assert len(f) == 23 <= 24                                # one keyboard report
    assert f[-1] == (sum(f[1:-1]) & 0xFF) ^ 0xFF
    assert len(S.spectrum_frame([0] * 24)) == 31             # two reports
    assert S.spectrum_frame([300, -5])[6:8] == b"\xff\x00"   # clamped
    for n in (0, 25):
        with pytest.raises(ValueError):
            S.spectrum_frame([0] * n)
    assert len(oza.fragments(f)) == 1 and len(oza.fragments(S.spectrum_frame([0] * 24))) == 2


def test_band_edges_are_log_spaced_and_capped():
    e = S.band_edges(16, 48000)
    assert abs(e[0][0] - 40) < 1e-6 and abs(e[-1][1] - 16000) < 1e-6
    assert all(abs(a[1] - b[0]) < 1e-6 for a, b in zip(e, e[1:]))
    ratios = [hi / lo for lo, hi in e]
    assert max(ratios) - min(ratios) < 1e-9
    assert abs(S.band_edges(16, 12000)[-1][1] - 5400) < 1e-6


def test_level_mapping():
    assert S.to_level(1e-6, 1000) == 0 and S.to_level(0.1, 1000) == 255 and S.to_level(1.0, 1000) == 255
    mid = S.to_level(10 ** (-45 / 20), 1000)
    assert 120 <= mid <= 135                                  # halfway between -70 and -20 dB
    assert S.to_level(0.01, 8000) > S.to_level(0.01, 1000) > S.to_level(0.01, 125)     # the tilt


def test_smoothing_rises_fast_and_falls_slowly():
    assert S.smooth([0, 200], [100, 0]) == [70, 130]
    assert S.smooth([5], [5]) == [5]


@pytest.mark.parametrize("f", (100, 440, 1000, 3000))
def test_python_fft_finds_the_band_of_a_tone(f):
    an = S.PyFftAnalyzer(16, SR)
    lv = an.levels(tone(f, n=2048))
    lo, hi = next((a, b) for a, b in S.band_edges(16, an.rate) if a <= f < b)
    best = lv.index(max(lv))
    assert lo * 0.8 <= an.centres[best] <= hi * 1.25, (f, lv)
    assert max(lv) >= 150 and sum(1 for v in lv if v > 60) <= 3
    assert an.levels([0.0] * 2048) == [0] * 16


def test_numpy_and_python_agree_when_numpy_is_there():
    pytest.importorskip("numpy")
    fft, py = S.FftAnalyzer(16, SR), S.PyFftAnalyzer(16, SR)
    for f in (200, 1000, 3000):
        a = fft.levels(tone(f, n=4096))
        b = py.levels(tone(f, n=2048))
        assert abs(a.index(max(a)) - b.index(max(b))) <= 1
        lo, hi = next((x, y) for x, y in S.band_edges(16, SR) if x <= f < y)
        assert lo * 0.8 <= fft.centres[a.index(max(a))] <= hi * 1.25
    assert fft.levels([0.0] * 100) == [0] * 16
    assert S.make_analyzer(16, SR).__class__ is S.FftAnalyzer


def test_without_numpy_the_python_analyzer_is_chosen(monkeypatch):
    import builtins
    real = builtins.__import__

    def fake(name, *a, **k):
        if name == "numpy":
            raise ImportError("no numpy")
        return real(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", fake)
    assert S.make_analyzer(16, SR).__class__ is S.PyFftAnalyzer


class FakeSource:
    """Plays a tone, 960 new samples (20 ms) per read."""
    paced = False

    def __init__(self, f=1000, sr=SR):
        self.sample_rate, self.f, self.pos, self.started, self.stopped = sr, f, 0, True, False

    def read(self):
        out = tone(self.f, n=960)
        self.pos += 960
        return out

    def stop(self):
        self.stopped = True


def wait_for(cond, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        time.sleep(0.005)
    return cond()


def test_nothing_is_opened_until_started_and_everything_closes_on_stop():
    opened, frames = [], []

    def opener():
        s = FakeSource()
        opened.append(s)
        return s
    feed = S.SpectrumFeed(frames.append, open_source=opener, rate_hz=200)
    time.sleep(0.05)
    assert not opened and not feed.running
    before = {t for t in threading.enumerate()}
    feed.start()
    assert wait_for(lambda: len(frames) >= 3)
    extra = [t for t in threading.enumerate() if t not in before]
    assert [t.name for t in extra] == ["openzoom-spectrum"]       # one worker thread, nothing else
    feed.start()                                                  # a second start does not add a thread
    assert len([t for t in threading.enumerate() if t.name == "openzoom-spectrum"]) == 1
    feed.stop()
    assert not feed.running and opened[0].stopped and not any(t.name == "openzoom-spectrum" for t in threading.enumerate())
    n = len(frames)
    time.sleep(0.1)
    assert len(frames) == n                                       # no more frames after stop
    f = frames[-1]
    assert f[1] == 0x75 and f[4] == 0 and f[5] == 16 and f[6:22].index(max(f[6:22])) in (9, 10, 11)    # 1 kHz band


def test_silence_is_sent_rarely_and_sound_often():
    frames = []

    class Silent(FakeSource):
        def read(self):
            return [0.0] * 960
    feed = S.SpectrumFeed(frames.append, open_source=lambda: Silent(), rate_hz=200)
    feed.start()
    time.sleep(0.4)
    feed.stop()
    assert len(frames) == 1 and feed.skipped > 20                 # one picture, then keep-alives only every second
    frames2 = []
    feed2 = S.SpectrumFeed(frames2.append, open_source=lambda: FakeSource(), rate_hz=200)
    feed2.start()
    time.sleep(0.4)
    feed2.stop()
    assert 1 <= len(frames2) < 90                                 # a steady tone changes little: still far fewer than the reads


def test_send_errors_are_reported_and_retried():
    calls = []

    def send(frame):
        calls.append(frame)
        if len(calls) < 3:
            raise oza.OzaError("Keyboard not found (USB cable).")
    feed = S.SpectrumFeed(send, open_source=lambda: FakeSource(), rate_hz=200, retry_s=0.05)
    feed.start()
    assert wait_for(lambda: feed.sent >= 1)
    feed.stop()
    assert feed.errors == 2 and len(calls) >= 3


def test_missing_capture_library_is_explained_not_fatal():
    def opener():
        raise S.SpectrumError("No audio capture available (pyaudiowpatch is not installed). Install pyaudiowpatch.")
    feed = S.SpectrumFeed(lambda f: None, open_source=opener, retry_s=0.02)
    feed.start()
    assert wait_for(lambda: "pyaudiowpatch" in feed.note)
    feed.stop()
    assert not feed.running


def test_open_source_tries_the_back_ends_in_order():
    class Missing:
        def start(self):
            raise ImportError("x")

    class Good:
        sample_rate = 44100

        def start(self):
            pass
    src = S.open_source((("a", Missing), ("b", Good)))
    assert src.name == "b"
    with pytest.raises(S.SpectrumError, match="a is not installed"):
        S.open_source((("a", Missing),))


def test_cpu_use_of_the_python_path():
    """The pure Python analysis at 20 frames a second: reported, with a loose bound (see docs/screen-spectrum.md)."""
    feed = S.SpectrumFeed(lambda f: None, open_source=lambda: FakeSource(), use_numpy=False)
    feed.start()
    time.sleep(2.0)
    feed.stop()
    assert feed.sent >= 1 and feed.cpu_percent() < 25.0, feed.cpu_percent()


class FakeTransport:
    def __init__(self):
        self.writes, self.closed, self.acks = [], False, []

    def write(self, rep):
        self.writes.append(bytes(rep))
        r = bytearray(32)
        r[0], r[1] = 0x1C, (rep[1] & 0xC0) | 1
        self.acks.append(bytes(r))
        return True

    def read(self, timeout):
        return self.acks.pop(0) if self.acks else None

    def close(self):
        self.closed = True


def test_usb_sender_keeps_the_device_open_and_one_report_per_frame(monkeypatch):
    from openzoom_app import hid
    opened = []
    monkeypatch.setattr(hid, "find_raw_path", lambda: "fake")
    monkeypatch.setattr(hid, "Transport", lambda path: opened.append(FakeTransport()) or opened[-1])
    monkeypatch.setattr(oza, "is_openzoom_screen", lambda link: True)
    s = S.UsbSender(fast=False)
    for _ in range(3):
        s.send(S.spectrum_frame([10] * 16))
    assert len(opened) == 1 and len(opened[0].writes) == 3          # opened once, one 32-byte report a frame
    r = opened[0].writes[0]
    assert r[0] == 0x1C and r[5] == 23 and r[8:10] == b"\xa5\x75"
    s.close()
    assert opened[0].closed


def test_usb_sender_reports_a_missing_keyboard_and_a_foreign_screen(monkeypatch):
    from openzoom_app import hid
    monkeypatch.setattr(hid, "find_raw_path", lambda: None)
    with pytest.raises(oza.OzaError, match="not found"):
        S.UsbSender().send(b"x")
    monkeypatch.setattr(hid, "find_raw_path", lambda: "fake")
    t = FakeTransport()
    monkeypatch.setattr(hid, "Transport", lambda path: t)
    monkeypatch.setattr(oza, "is_openzoom_screen", lambda link: False)
    with pytest.raises(oza.OzaError, match="OpenZoom"):
        S.UsbSender().send(b"x")
    assert t.closed


def test_page_mask_and_pages_frame_carry_the_spectrum_bit():
    from openzoom_app import extras_card, screenextras as X
    assert extras_card.page_mask({"bp_spectrum": True}) == 0x40
    assert extras_card.page_mask({"bp_system": True, "bp_pet": True, "bp_spectrum": True}) == 0x61
    assert extras_card.page_mask({"bp_spectrum": False}) == 0
    f = X.pages_frame(0x7F, 2)
    assert f[4:7] == bytes((0, 0x7F, 2))
    from openzoom_app import screentheme as T
    assert T.DEFAULT_OPTIONS["bp_spectrum"] is False


def test_spectrum_leaves_the_keyboard_alone_during_an_upload():
    from openzoom_app import oza, weather

    class Device:
        open = True

        def close(self):
            self.open = False

        def write(self, r):
            raise AssertionError("sent during an upload")
        read = write
    s = S.UsbSender(fast=False)
    with oza.exclusive_link():
        s.t = dev = Device()
        assert weather._send_lock.locked()              # weather, values, brightness wait
        s.send(S.spectrum_frame([0] * S.BANDS))
        assert s.t is None and not dev.open
    assert not oza.UPLOAD_ACTIVE.is_set() and not weather._send_lock.locked()


def test_theme_upload_keeps_the_link_to_itself(monkeypatch):
    from types import SimpleNamespace
    from openzoom_app import oza, theme_tab, weather
    seen = []

    class Tab:
        _busy, feeder, send_btn = False, None, SimpleNamespace(config=lambda **k: None, begin=lambda: None, progress=lambda f: None, finish=lambda *a: None)
        set_status = after = lambda *a: None

        def _open(self):
            seen.append((oza.UPLOAD_ACTIVE.is_set(), weather._send_lock.locked()))
            return SimpleNamespace(close=lambda: None), "link"
    monkeypatch.setattr(theme_tab.threading, "Thread", lambda target, **k: SimpleNamespace(start=target))
    theme_tab.ThemeTab._work(Tab(), lambda link: seen.append((oza.UPLOAD_ACTIVE.is_set(), weather._send_lock.locked())), "", "")
    assert seen == [(True, True)] * 2 and not weather._send_lock.locked()


def test_an_upload_overtakes_a_cover_being_sent():
    import threading
    import time
    from openzoom_app import oza, weather
    sent, result, started = [], [], threading.Event()

    class SlowLink(oza.UsbLink):                         # a long transfer: 1000 frames of 5 ms
        def _write_all(self, reports):
            sent.append(threading.get_ident())
            started.set()
            time.sleep(0.005)
            return [True] * len(reports)

    def cover():
        with weather._send_lock:
            try:
                for _ in range(1000):
                    SlowLink(None).send(b"x" * 20)
            except oza.UploadFirst:
                result.append("gave way")
    t = threading.Thread(target=cover)
    t.start()
    assert started.wait(2)
    t0 = time.monotonic()
    with oza.exclusive_link():
        assert time.monotonic() - t0 < 1.0 and result == ["gave way"]
        SlowLink(None).send(b"x" * 20)                   # the upload itself may send
        assert sent[-1] == threading.get_ident()
    t.join()
    SlowLink(None).send(b"x")                            # and everybody again afterwards
