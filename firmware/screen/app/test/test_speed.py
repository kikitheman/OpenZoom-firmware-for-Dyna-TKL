"""The screen firmware's clock, receive ring, early end of an animation step and way into the boot ROM, compiled for the PC.

    python -m pytest firmware/screen/app/test/test_speed.py      (needs a gcc for the PC; the themes come from pc-app)"""
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "pc-app"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "tools"))


def gcc():
    for c in (shutil.which("gcc"), r"C:\QMK_MSYS\mingw64\bin\gcc.exe"):
        if c and os.path.exists(c):
            return c
    pytest.skip("no gcc for the PC")


def build(name, folder, *more):
    cc = gcc()
    exe = str(folder / (name + ".exe"))
    env = dict(os.environ, PATH=os.path.dirname(cc) + os.pathsep + os.environ.get("PATH", ""))
    r = subprocess.run([cc, "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", *more, "-o", exe, os.path.join(HERE, name + ".c")],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return exe


@pytest.mark.parametrize("name", ["tick_host", "rx_ring_host", "to_rom_host"])
def test_clock_and_ring(name, tmp_path):
    r = subprocess.run([build(name, tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0 and "FAIL" not in r.stdout, r.stdout


@pytest.fixture(scope="module")
def step(tmp_path_factory):
    return build("step_host", tmp_path_factory.mktemp("step"))


@pytest.mark.skipif(sys.platform != "win32", reason="the designs are laid out with the fonts of Windows")
@pytest.mark.parametrize("name", ["Cataclysm", "Black Hole", "Planetfall", "Rain Street", "Synthwave", "Sequoia"])
def test_page_key_during_a_step(name, step, tmp_path):
    import design_preview as preview
    from openzoom_app import screentheme as T
    path = tmp_path / "theme.ozt"
    path.write_bytes(T.theme_from_options(T.options(name, page_system=True, **preview.CASES[0])).build())
    r = subprocess.run([step, str(path), "2"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


class FakeRom:
    """The keyboard's side of to_rom_try: the steps it reports one after the other."""
    def __init__(self, steps, head=b""):
        self.steps, self.head, self.asked = list(steps), head, []

    def ask(self, sub, extra=b""):
        self.asked.append((sub, bytes(extra)))
        return bytes([0x2C, sub, 1]) + bytes(29)

    def step(self):
        s = self.steps.pop(0) if len(self.steps) > 1 else self.steps[0]
        return s[0], s[1], b""

    def fetch(self, n):
        return self.head


class FakeLink:
    def __init__(self, answer):
        self.answer = answer

    def request(self, cmd, payload, timeout):
        assert (cmd, payload) == (0x7E, b"\x00TOROM5A")
        return self.answer


def test_try_script():
    sys.path.insert(0, HERE)
    import to_rom_try as R
    from openzoom_app import screenflash as F
    now = [0.0]

    def run(answer, steps, head=b""):
        rom = FakeRom(steps, head)
        good, _ = R.attempt(FakeLink(answer), rom, F, lambda: now[0], lambda s: now.__setitem__(0, now[0] + s))
        assert all(sub in (0, 3) for sub, _ in rom.asked)            # arm and cancel only: nothing that writes
        assert all(extra[6] == 0 for sub, extra in rom.asked if sub == 0)   # a read, never a restore session
        return good, [sub for sub, _ in rom.asked]
    yes = bytes([0xFE, 0, 0, 0, 0, 0])
    head = bytes(0x60) + bytes.fromhex("51525251") + bytes(28)
    assert run(yes, [(F.ARMED, 0), (F.WAIT_DATA, 0), (F.DONE, 0x80)], head) == (True, [0])
    assert run(yes, [(F.DONE, 0x80)], bytes(128)) == (False, [0])
    assert run(yes, [(F.ARMED, 0)]) == (False, [0, 3])               # no greeting: the keyboard is released again
    assert run(yes, [(F.FAILED, 3)]) == (False, [0])
    assert run(bytes([0xFE, 1, 0, 0, 0, 0]), [(F.ARMED, 0)]) == (False, [])
    assert run(None, [(F.ARMED, 0)]) == (False, [])
