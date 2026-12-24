"""A new screen firmware sent while the screen runs (fwup.py), against a model of the keyboard and the screen."""
import os
import struct
import sys
import threading

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

from openzoom_app import fwup, oza, radiowords as R, screenflash as F  # noqa: E402
from test_oza import FakeKeyboardScreen  # noqa: E402

BLANK = b"\xff" * R.BLOCK_SIZE


def image(seed, size=R.FW_BIG + 0x3000):
    d = bytearray((i * seed + (i >> 8)) & 0xFF for i in range(size))
    d[0x1234:0x1234 + len(F.TAG)] = F.TAG
    d[fwup.WORDS:fwup.WORDS + R.BLOCK_SIZE] = BLANK
    return bytes(d)


OLD, NEW = image(3), image(5)
WORDS = R.block_from_words([1000 + n for n in range(len(R.RADIO_INDICES))])      # made up


class Screen(FakeKeyboardScreen):
    """fwup.h: it takes target 2, installs, is away for a moment, and runs the new one."""

    def __init__(self, knows=True, words=WORDS, away=2, accept=0, installs=True, back=True, **k):
        super().__init__(**k)
        self.runs, self.knows, self.away, self.accept, self.installs, self.back = bytearray(OLD), knows, away, accept, installs, back
        self.runs[fwup.WORDS:fwup.WORDS + R.BLOCK_SIZE] = words
        self.gone, self.seen, self.targets = 0, [], []
        self.lost_install = False

    def screen(self, f):
        cmd, p = f[1], f[4:4 + (f[2] << 8 | f[3])]
        self.seen.append(cmd)
        if self.gone:
            if cmd == 0xFB and self.back:
                self.gone -= 1
            return
        if cmd == 0x60:
            self.targets.append(p[5] if len(p) > 5 else 0)
            if self.targets[-1] == 2 and not self.knows:
                return self.reply(cmd, 1, 0)
        if cmd == 0x63 and p[1] in (8, 9, 10):
            if not self.knows:
                return self.reply(cmd, 1, 0)
            if p[1] == 10:
                return self.reply(cmd, 0, int(self.runs[fwup.WORDS] != 0xFF))
            if p[1] == 9:
                return self.reply(cmd, 0, fwup.checksum(bytes(self.runs[:struct.unpack_from("<I", p, 2)[0]])))
            assert p[2:6] == b"INST" and struct.unpack_from("<I", p, 6)[0] == len(NEW) and self.flash[4:8] == p[6:10]
            if self.accept == 0:
                if self.installs:
                    new = bytearray(self.flash[0x1000:0x1000 + len(NEW)])
                    new[fwup.WORDS:fwup.WORDS + R.BLOCK_SIZE] = self.runs[fwup.WORDS:fwup.WORDS + R.BLOCK_SIZE]
                    self.runs = new
                self.gone = self.away
                if self.lost_install:
                    return
            return self.reply(cmd, self.accept, 0)
        return super().screen(f)


class Time:
    t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


@pytest.fixture(autouse=True)
def quick(monkeypatch):                              # the model answers at once or not at all
    real = oza.UsbLink.request
    monkeypatch.setattr(oza.UsbLink, "request", lambda self, cmd, payload, timeout=1.2: real(self, cmd, payload, 0.02))
    monkeypatch.setattr(oza.UsbLink, "settle", lambda self, *a: None)


def send(s, img=NEW, **k):
    log, c = [], Time()
    return fwup.write(s, img, lambda f, t: log.append((f, t)), clock=c, sleep=c.sleep, **k), log


def test_the_new_version_is_sent_installed_and_checked():
    s = Screen()
    said, log = send(s)
    assert "on the screen and checked" in said and s.targets == [2]
    got = bytes(s.runs)
    assert got[:fwup.WORDS] == NEW[:fwup.WORDS] and got[fwup.WORDS:fwup.WORDS + R.BLOCK_SIZE] == WORDS and got[R.FW_BIG:] == NEW[R.FW_BIG:]
    f = [x for x, _ in log]
    assert f == sorted(f) and f[0] == 0.25 and f[-1] == 1.0
    assert 0x7E not in s.seen                          # no way through the boot ROM


def test_flash_takes_this_way_and_never_arms_the_keyboard():
    s, c = Screen(), Time()
    assert "checked" in F.flash(s, NEW, clock=c, sleep=c.sleep) and s.runs[:0x100] == NEW[:0x100]


def test_the_same_version_is_not_sent():
    s = Screen()
    said, _ = send(s, OLD)
    assert "already has" in said and 0x60 not in s.seen


@pytest.mark.parametrize("kind", [dict(knows=False), dict(words=BLANK)])
def test_other_screens_take_the_older_way(kind):
    s = Screen(**kind)
    assert send(s)[0] is None and 0x60 not in s.seen and s.runs[:0x100] == OLD[:0x100]
    assert send(Screen(), NEW[:F.FW_END])[0] is None      # the small firmware without the radio


def test_a_lost_answer_to_install_does_not_matter():
    s = Screen()
    s.lost_install = True
    assert "checked" in send(s)[0]


def test_what_can_go_wrong_is_said_and_the_old_version_stays():
    with pytest.raises(F.FlashError, match="did not accept the new version"):
        send(Screen(accept=4))
    with pytest.raises(F.FlashError, match="still has the version it had"):
        send(Screen(installs=False))
    with pytest.raises(F.FlashError, match="did not come back"):
        send(Screen(back=False))


def test_cancelling_during_the_upload_leaves_the_old_version():
    s, stop = Screen(), threading.Event()
    log = []

    def progress(f, t):
        log.append(f)
        if f > 0.4:
            stop.set()
    with pytest.raises(F.Cancelled):
        fwup.write(s, NEW, progress, stop.is_set, stop)
    assert s.runs[:0x100] == OLD[:0x100] and max(log) < 0.8


def test_the_real_image_fits_the_screens_rules():
    """What fwup.h asks of an image: the mark, the entry in the first 4 KB, nothing between the header and it."""
    p = os.path.join(HERE, "..", "..", "firmware", "screen", "app", "screen_menu_local.bin")
    if not os.path.exists(p):
        pytest.skip("not built here")
    d = open(p, "rb").read()
    F.check_image(d)
    assert struct.unpack_from("<I", d, 0x60)[0] == 0x51525251 and 0x10000100 <= struct.unpack_from("<I", d, 0x0C)[0] < 0x10001000
    assert set(d[0x64:0x100]) == {255} and len(fwup.package(d)) == len(d) + 0x1000 and fwup.package(d)[4:8] == struct.pack("<I", len(d))
