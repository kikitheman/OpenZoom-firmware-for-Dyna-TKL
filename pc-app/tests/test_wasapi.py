"""The Windows loopback capture's sample handling (no sound device needed)."""
import array
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from openzoom_app import wasapi  # noqa: E402


def test_to_mono_averages_left_and_right_and_skips_frames():
    raw = array.array("f", [0.0, 1.0, 9, 0.5, 0.5, 9, 1.0, 0.0, 9, -1.0, -1.0, 9]).tobytes()      # 3 channels
    assert wasapi.to_mono(raw, 3) == [0.5, 0.5, 0.5, -1.0]
    assert wasapi.to_mono(raw, 3, 2) == [0.5, 0.5]
    assert wasapi.to_mono(array.array("f", [1.0, 2.0, 3.0]).tobytes(), 1, 2) == [1.0, 3.0]


def test_stop_before_start_and_read_after_stop_are_harmless():
    s = wasapi.WasapiSource()
    s.stop()
    assert s.read() == []
