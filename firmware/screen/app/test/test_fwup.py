"""A new screen firmware sent while the old one runs (fwup.h): the firmware's own code against a simulated flash."""
import os
import shutil
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))


@pytest.mark.parametrize("flags", (["-O2"], ["-O1", "-fsanitize=undefined", "-fsanitize-undefined-trap-on-error"]))
def test_a_new_firmware_goes_into_place_whatever_happens_to_the_power(tmp_path, flags):
    gcc = shutil.which("gcc") or shutil.which("cc")
    if not gcc:
        pytest.skip("no host C compiler")
    exe = str(tmp_path / "fwup_host.exe")
    subprocess.run([gcc, *flags, "-Wall", "-Wextra", "-Werror", "-Wno-clobbered", "-o", exe, os.path.join(HERE, "fwup_host.c")], check=True)
    r = subprocess.run([exe], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.startswith("ok"), r.stdout
    print(r.stdout)
