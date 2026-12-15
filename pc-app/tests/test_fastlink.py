"""The display speed switches (screen command 0x78) and the fast link keeper (oza.FastLink), against fake links."""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from openzoom_app import oza  # noqa: E402


def reply(status, value):
    return bytes((0xFE, status)) + struct.pack("<I", value)


class FakeLink:
    """request(cmd, payload) -> the answer a screen gives; records what was asked."""

    def __init__(self, answer):
        self.answer = answer
        self.asked = []

    def request(self, cmd, payload, timeout=1.2):
        self.asked.append((cmd, bytes(payload)))
        return self.answer(cmd, bytes(payload))


class Screen:
    """Model of the screen side of 0x78: mode bits, query FF, timings FE."""

    def __init__(self):
        self.mode, self.fails, self.lost, self.last, self.worst = 7, 0, 0, 0, 0

    def __call__(self, cmd, p):
        if cmd != 0x78 or len(p) < 2:
            return None
        if p[1] == 0xFF:
            return reply(0, self.mode | self.fails << 8 | self.lost << 16)
        if p[1] == 0xFE:
            return reply(0, self.last | self.worst << 16)
        if p[1] > 7:
            return reply(1, self.mode)
        self.mode = p[1]
        return reply(0, self.mode)


def test_display_mode_set_and_query():
    sc = Screen()
    link = FakeLink(sc)
    assert oza.get_display_mode(link) == (7, 0, 0)
    assert oza.set_display_mode(link, oza.FAST_QUAD) == 1 and sc.mode == 1
    sc.fails, sc.lost = 2, 300
    assert oza.get_display_mode(link) == (1, 2, 300)
    sc.last, sc.worst = 123, 456
    assert oza.draw_times(link) == (12.3, 45.6)
    try:
        oza.set_display_mode(link, 9)
        raise AssertionError("9 accepted")
    except ValueError:
        pass


def test_display_mode_on_older_firmware_is_none():
    link = FakeLink(lambda c, p: None)
    assert oza.get_display_mode(link) is None and oza.set_display_mode(link, 0) is None and oza.draw_times(link) is None


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def test_fast_link_switches_once_then_keeps_it_alive():
    clk = Clock()
    link = FakeLink(lambda c, p: reply(0, 0))
    f = oza.FastLink(clock=clk)
    assert f.tick(link) and [c for c, _ in link.asked] == [oza.CMD_SPEED, oza.CMD_CONTROL]
    assert link.asked[0][1] == bytes((0, 2, 0))
    link.asked.clear()
    clk.t += 1.0
    assert f.tick(link) and link.asked == []                         # not yet time
    clk.t += 1.2
    assert f.tick(link) and link.asked == [(oza.CMD_CONTROL, b"\x00\x00")]   # keep-alive query only


def test_fast_link_switches_again_after_a_long_pause():
    clk = Clock()
    link = FakeLink(lambda c, p: reply(0, 0))
    f = oza.FastLink(clock=clk)
    f.tick(link)
    link.asked.clear()
    clk.t += 6.0                                                      # both ends went back to 115200
    assert f.tick(link) and link.asked[0][0] == oza.CMD_SPEED


def test_fast_link_backs_off_when_the_screen_does_not_answer():
    clk = Clock()
    answers = {"ok": True}
    link = FakeLink(lambda c, p: reply(0, 0) if answers["ok"] or c == oza.CMD_SPEED else None)
    f = oza.FastLink(clock=clk)
    assert f.tick(link)
    answers["ok"] = False
    clk.t += 2.1
    assert not f.tick(link)
    link.asked.clear()
    clk.t += 10
    assert not f.tick(link) and link.asked == []                     # backing off
    clk.t += 25
    answers["ok"] = True
    assert f.tick(link)


def test_fast_link_refused_by_an_older_screen():
    clk = Clock()
    link = FakeLink(lambda c, p: reply(1, 0) if c == oza.CMD_SPEED else reply(0, 0))
    f = oza.FastLink(clock=clk)
    assert not f.tick(link) and [c for c, _ in link.asked] == [oza.CMD_SPEED]


def test_usb_sender_burst_goes_fast_single_frames_do_not(monkeypatch):
    from openzoom_app import hid, screenfeed
    ticks = []
    monkeypatch.setattr(oza.FastLink, "tick", lambda self, link: ticks.append(1) or True)
    monkeypatch.setattr(hid, "find_raw_path", lambda: "fake")

    class T:
        def write(self, r):
            pass

        def read(self, timeout):
            return b""

        def close(self):
            pass
    monkeypatch.setattr(hid, "Transport", lambda path: T())
    monkeypatch.setattr(oza, "is_openzoom_screen", lambda link: True)
    monkeypatch.setattr(oza.UsbLink, "send", lambda self, f: None)
    send = screenfeed.usb_sender()
    send([b"a"])
    assert ticks == []
    send([b"a"] * screenfeed.BURST_FRAMES)
    assert ticks == [1]


def test_screen_receive_ring_in_c(tmp_path):
    """firmware/screen/app/rx_ring.h built for the PC: bytes wait during draws, no re-entry, gaps on arrival only."""
    import subprocess
    import pytest
    from test_screenbright import _gcc
    gcc = _gcc()
    if not gcc:
        pytest.skip("no host C compiler")
    src = os.path.join(HERE, "..", "..", "firmware", "screen", "app", "test", "rx_ring_host.c")
    exe = str(tmp_path / "rx_ring_host.exe")
    env = dict(os.environ, PATH=os.path.dirname(gcc) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([gcc, "-O1", "-Wall", "-Wextra", "-Werror", "-o", exe, src], check=True, env=env)
    r = subprocess.run([exe], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_result_for_the_ram_not_in_use():
    for word, want in ((4096, 0), (0, 0x11001000), (2047, 0x11002FFC), (2048, 0x1100C000), (4095, 0x1100DFFC)):
        link = FakeLink(lambda c, p, word=word: reply(0, word))
        assert oza.rest_ram(link, oza.REST_TEST) == want and link.asked == [(0x78, b"\x00\xf7")]
    assert oza.rest_ram(FakeLink(lambda c, p: None)) is None
    assert oza.rest_ram(FakeLink(lambda c, p: reply(1, 7))) is None      # an older screen firmware: not a command it knows


def test_self_test_report():
    asked = []

    def screen(value, status=0):
        return FakeLink(lambda c, p: asked.append((c, p)) or reply(status, value))
    good = oza.self_test(screen(0x1F | 96 << 8 | 96 << 16), oza.SELFTEST_RUN)
    assert asked == [(0x78, b"\x00\xfc")]
    assert good["ram_ok"] and good["speed_ok"] and good["flash_ok"] and good["measured_mhz"] == good["mhz"] == 96
    assert "good" in oza.self_test_text(good) and "WRONG" not in oza.self_test_text(good)
    bad = oza.self_test(screen(0x0F | 96 << 8 | 48 << 16))
    assert "checksum WRONG" in oza.self_test_text(bad) and "now at 48 MHz" in oza.self_test_text(bad)
    ram = oza.self_test(screen(0x01 | 48 << 16 | 3 << 24))
    assert "FAILED" in oza.self_test_text(ram) and "0x11006800" in oza.self_test_text(ram)
    assert "not run" in oza.self_test_text(oza.self_test(screen(48 << 16)))
    assert oza.self_test(screen(7, 1)) is None and oza.self_test(FakeLink(lambda c, p: None)) is None


def test_screen_ram_test_in_c(tmp_path):
    """firmware/screen/app/selftest.h built for the PC: good memory passes, bad and aliased memory is found."""
    import subprocess
    import pytest
    from test_screenbright import _gcc
    gcc = _gcc()
    if not gcc:
        pytest.skip("no host C compiler")
    src = os.path.join(HERE, "..", "..", "firmware", "screen", "app", "test", "selftest_host.c")
    exe = str(tmp_path / "selftest_host.exe")
    env = dict(os.environ, PATH=os.path.dirname(gcc) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([gcc, "-O1", "-Wall", "-Wextra", "-Werror", "-o", exe, src], check=True, env=env)
    r = subprocess.run([exe], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
