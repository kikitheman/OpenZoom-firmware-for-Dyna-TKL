import os, re, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from openzoom_app import audio as A, via as V

FW = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "qmk", "keyboards", "meletrix", "zoom_dyna")


class FakeFw:
    """Mirror of zd_audio.c as written (raw HID 0x2B)."""

    def __init__(self, supported=True):
        self.supported, self.level, self.sent = supported, None, []

    def exchange(self, d):
        d = bytes(d)
        self.sent.append(d)
        if not self.supported or d[0] != 0x2B:
            return bytes([0xFF]) + d[1:]
        r = bytearray(32)
        r[0], r[1] = 0x2B, d[1]
        if d[1] == 0:
            r[3], r[4] = 1, 10
        elif d[1] == 1:
            self.level = d[2]
        else:
            r[2] = 1
        return bytes(r)


def test_encoding():
    assert A.enc_info() == bytes([0x2B, 0])
    assert A.enc_level(0) == bytes([0x2B, 1, 0])
    assert A.enc_level(255) == bytes([0x2B, 1, 255])
    with pytest.raises(ValueError):
        A.enc_level(256)
    with pytest.raises(ValueError):
        A.enc_level(-1)


def test_level_from_samples():
    assert A.level_from_samples([]) == 0
    assert A.level_from_samples([0.0] * 512) == 0
    assert A.level_from_samples([1.0, -1.0] * 256) == 255        # full scale (0 dBFS)
    assert A.level_from_samples([0.00316227766] * 64) in (0, 1)   # about -50 dBFS
    quiet = A.level_from_samples([0.01] * 64)
    loud = A.level_from_samples([0.1] * 64)
    assert 0 < quiet < loud < 255


def test_client_sets_level_and_reads_info():
    fw = FakeFw()
    c = A.AudioClient(fw)
    assert c.info() == {"version": 1, "timeout_ms": 1000}
    c.set_level(77)
    assert fw.level == 77


def test_client_reports_unsupported_firmware():
    c = A.AudioClient(FakeFw(supported=False))
    with pytest.raises(A.AudioError, match="does not take audio levels"):
        c.set_level(10)


class FakeMeter:
    def __init__(self, lvl=40):
        self.lvl = lvl

    def level(self):
        return self.lvl


class FailingClient:
    def set_level(self, level):
        raise A.AudioError("unplugged")


def test_sender_sends_and_stops():
    fw = FakeFw()
    s = A.AudioSender(A.AudioClient(fw), FakeMeter(90), interval_s=0.005)
    s.start()
    deadline = time.monotonic() + 3
    while s.sent < 3 and time.monotonic() < deadline:
        time.sleep(0.005)
    s.stop()
    assert s.sent >= 3 and fw.level == 90
    assert not s.running and s.error is None


def test_sender_gives_up_after_errors():
    s = A.AudioSender(FailingClient(), FakeMeter(), interval_s=0.001, max_errors=3)
    s.start()
    deadline = time.monotonic() + 3
    while s.running and time.monotonic() < deadline:
        time.sleep(0.005)
    assert not s.running
    assert s.error == "unplugged"


def test_meter_reason_is_text_or_none():
    r = A.LoopbackMeter.missing_reason()
    assert r is None or "sounddevice" in r


def test_meter_windows_polls_a_capture_source(monkeypatch):
    import types
    from openzoom_app import spectrum
    class Src:
        paced = False
        stopped = False
        def read(self):
            return [0.5] * 256
        def stop(self):
            self.stopped = True
    src = Src()
    monkeypatch.setattr(A, "_is_windows", lambda: True)
    monkeypatch.setattr(spectrum, "open_source", lambda: src)
    m = A.LoopbackMeter()
    m.start()
    for _ in range(100):
        if m.level():
            break
        time.sleep(0.01)
    assert m.level() > 0
    m.stop()
    assert src.stopped and m.level() == 0


def _firmware_effect_order():
    """Custom RGB effect names in the order rgb_matrix_kb.inc declares them (QMK numbers them after the built-ins)."""
    text = open(os.path.join(FW, "rgb_matrix_kb.inc"), encoding="utf-8").read()
    return re.findall(r"^RGB_MATRIX_EFFECT\((\w+)\)", text, re.M)


def test_effect_ids_match_firmware_order():
    order = _firmware_effect_order()
    assert order == ["ZD_PERKEY", "ZD_SNOW", "ZD_AUDIO_PULSE", "ZD_AUDIO_BARS", "ZD_THEME"]
    names = dict(V.EFFECTS)
    first = 8  # built-ins 0..7 (Off, solid, six listed animations), so the first custom effect is 8
    for i, n in enumerate(order):
        if n == "ZD_PERKEY":
            assert first + i not in names  # set from the per-key tab, not in the combobox
    assert names[9] == "Snow" and names[10] == "Audio pulse" and names[11] == "Audio bars" and names[V.THEME_EFFECT] == "Theme picture" and V.THEME_EFFECT == first + 4
    ids = [i for i, _ in V.EFFECTS]
    assert len(ids) == len(set(ids))


def test_protocol_constants_match_firmware_header():
    text = open(os.path.join(FW, "zd_audio.h"), encoding="utf-8").read()
    assert int(re.search(r"#define ZD_AUDIO_HID_ID (0x[0-9A-Fa-f]+)", text).group(1), 16) == A.HID_ID
    assert int(re.search(r"#define ZD_AUDIO_PROTOCOL (\d+)", text).group(1)) == A.PROTOCOL
    assert int(re.search(r"#define ZD_AUDIO_TIMEOUT_MS (\d+)", text).group(1)) == 1000


def test_meter_goes_on_with_the_new_output_device(monkeypatch):
    """Headphones plugged in: the capture ends. The lights stayed at the last level, and followed nothing any more."""
    from openzoom_app import spectrum
    class Src:
        paced = False
        def __init__(self, v, reads): self.v, self.left = v, reads
        def read(self):
            self.left -= 1
            if self.left < 0:
                raise RuntimeError("the output device changed")
            return [self.v] * 64
        def stop(self): pass
    made = [Src(0.9, 2), Src(0.01, 10 ** 6)]
    monkeypatch.setattr(A, "_is_windows", lambda: True)
    monkeypatch.setattr(A.LoopbackMeter, "RETRY_S", 0.01, raising=False)
    monkeypatch.setattr(spectrum, "open_source", lambda: made.pop(0))
    want, m = A.level_from_samples([0.01]), A.LoopbackMeter()
    m.start()
    for _ in range(300):
        if m.level() == want:
            break
        time.sleep(0.01)
    assert m.level() == want
    m.stop()
    m._thread.join(5)
    assert not m._thread.is_alive()
