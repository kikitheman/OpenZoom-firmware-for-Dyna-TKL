"""Screen brightness: the frame, the setting, resending after a failure, a model of the screen's command 0x77, and the
firmware's own brightness code (bright.h) built for the PC."""
import os
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
from test_oza import FakeKeyboardScreen  # noqa: E402

from openzoom_app import oza, screenbright, settings as S  # noqa: E402

HERE = os.path.dirname(__file__)


@pytest.fixture(autouse=True)
def tmp_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))


class BrightScreen(FakeKeyboardScreen):
    """The same rules as bright.h / screen.c: 00 level sets (below 5 -> 5, above 100 ignored), 00 FF asks (status 0, value)."""

    def __init__(self):
        super().__init__()
        self.level = 100
        self.sets = []

    def screen(self, f):
        if f[1] != 0x77:
            return super().screen(f)
        p = f[4:4 + (f[2] << 8 | f[3])]
        assert p[0] == 0 and len(p) == 2
        if p[1] == 0xFF:
            return self.reply(0x77, 0, self.level)
        if p[1] <= 100:
            self.level = max(5, p[1])
            self.sets.append(self.level)


def test_frame_layout_and_clamp():
    f = oza.brightness_frame(50)
    assert f[:4] == bytes([0xA5, 0x77, 0, 2]) and f[4:6] == bytes([0, 50])
    assert (sum(f[1:-1]) & 0xFF) ^ 0xFF == f[-1]
    assert oza.brightness_frame(0)[5] == 5 and oza.brightness_frame(-20)[5] == 5
    assert oza.brightness_frame(250)[5] == 100 and oza.brightness_frame(33.6)[5] == 34


def test_set_and_read_back_through_the_link():
    dev = BrightScreen()
    link = oza.UsbLink(dev)
    assert oza.get_brightness(link) == 100
    assert oza.set_brightness(link, 40) == 40
    assert dev.level == 40 and oza.get_brightness(link) == 40
    assert oza.set_brightness(link, 1) == 5 and dev.level == 5     # never black


def test_old_screen_firmware_does_not_answer_the_query():
    dev = FakeKeyboardScreen()                                      # no 0x77: ignores it
    link = oza.UsbLink(dev)
    assert oza.get_brightness(link) is None


def test_setting_default_and_range():
    assert S.get("screen_brightness") == 100
    S.update(screen_brightness=2)
    assert S.get("screen_brightness") == 5
    S.update(screen_brightness=500)
    assert S.get("screen_brightness") == 100
    S.update(screen_brightness="abc")
    assert S.get("screen_brightness") == 100


def test_set_saves_and_sends():
    sent = []
    b = screenbright.BrightnessSync(send=sent.append)
    assert b.set(60, background=False) == 60
    assert S.get("screen_brightness") == 60 and sent == [[oza.brightness_frame(60)]] and not b.pending


def test_failed_send_stays_pending_and_the_feed_resends_it():
    state = {"fail": True}
    got = []

    def send(frames):
        if state["fail"]:
            raise oza.OzaError("Keyboard not found (USB cable).")
        got.append(list(frames))

    b = screenbright.BrightnessSync(send=send)
    S.update(screen_brightness=25)
    assert b.push() is False and b.pending and "Keyboard" in b.note
    feed_got = []
    feed = b.wrap(lambda frames: feed_got.append(list(frames)))
    feed([b"x"])
    assert feed_got[0] == [oza.brightness_frame(25), b"x"] and not b.pending   # first frame carries the level
    feed([b"y"])
    assert feed_got[1] == [b"y"]                                            # then it is not repeated
    fail_feed = b.wrap(lambda frames: (_ for _ in ()).throw(oza.OzaError("gone")))
    with pytest.raises(oza.OzaError):
        fail_feed([b"z"])
    assert b.pending                                                        # lost link: sent again when it is back


def test_start_retries_until_the_keyboard_is_there():
    import threading
    tries = []
    done = threading.Event()

    def send(frames):
        tries.append(frames)
        if len(tries) < 3:
            raise oza.OzaError("no keyboard")
        done.set()

    b = screenbright.BrightnessSync(send=send, sleep=lambda s: None)
    b.start()
    assert done.wait(3) and len(tries) == 3


def _gcc():
    import shutil
    for c in (shutil.which("gcc"), r"C:\QMK_MSYS\mingw64\bin\gcc.exe"):
        if c and os.path.exists(c):
            return c
    return None


def test_firmware_brightness_code_in_c(tmp_path):
    gcc = _gcc()
    if not gcc:
        pytest.skip("no host C compiler")
    src = os.path.join(HERE, "..", "..", "firmware", "screen", "app", "test", "bright_host.c")
    exe = str(tmp_path / "bright_host.exe")
    env = dict(os.environ, PATH=os.path.dirname(gcc) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([gcc, "-O1", "-Wall", "-Wextra", "-Werror", "-o", exe, src], check=True, env=env)
    r = subprocess.run([exe], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_read_back_adopts_the_screens_level():
    b = screenbright.BrightnessSync(send=lambda f: None, read=lambda: 40)
    S.update(screen_brightness=100)
    assert b.read_back() == 40 and S.get("screen_brightness") == 40 and not b.pending


def test_read_back_keeps_the_level_when_the_screen_is_silent():
    S.update(screen_brightness=75)
    assert screenbright.BrightnessSync(read=lambda: None).read_back() is None and S.get("screen_brightness") == 75
    def boom():
        raise oza.OzaError("Keyboard not found (USB cable).")
    b = screenbright.BrightnessSync(read=boom)
    assert b.read_back() is None and "not found" in b.note and S.get("screen_brightness") == 75
