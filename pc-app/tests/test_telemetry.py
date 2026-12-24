# SPDX-License-Identifier: GPL-3.0-or-later
"""The car's speed from games (openzoom_app/telemetry.py). Made-up packets only."""
import socket
import struct
import time

from openzoom_app import telemetry as T


def packet(size, at, *values):
    d = bytearray(size)
    struct.pack_into("<%df" % len(values), d, at, *values)
    return d


def test_formats():
    assert round(T.parse(packet(96, 12, 50.0))) == 180 == round(T.parse(packet(92, 12, -50.0)))
    assert round(T.parse(packet(264, 28, 10.0))) == 36
    for n in T.FORZA:
        d = packet(n, 32, 30.0, 0.0, -40.0)
        assert T.parse(d) is None                                # in a menu
        d[0] = 1
        assert round(T.parse(d)) == 180
    for bad in (b"", b"x" * 50, packet(96, 12, float("nan")), packet(264, 28, float("inf"))):
        assert T.parse(bad) is None


def test_limit():
    assert [T.limit(v, 40) for v in (0, 60, 130, 200, 400)] == [100, 100, 70, 40, 40]
    assert T.limit(300, 5) == 10


def test_reads_udp_and_forgets():
    now = [0.0]
    s = T.Speed(port=0, memory=lambda name: None, clock=lambda: now[0])
    s.start()
    port = s.sock.getsockname()[1]
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    out.sendto(packet(96, 12, 10.0), ("127.0.0.1", port))
    out.sendto(packet(96, 12, 20.0), ("127.0.0.1", port))
    end = time.time() + 3
    while s.read() != 72 and time.time() < end:
        time.sleep(0.01)
    assert s.read() == 72
    now[0] = 1.5
    assert s.read() is None
    second = T.Speed(port=port, memory=lambda name: None)
    second.start()
    assert second.sock is None and str(port) in second.problem and second.read() is None
    s.stop()
    out.close()


def test_shared_memory():
    now, page = [0.0], [None]
    s = T.Speed(port=0, memory=lambda name: page[0] if "acpmf" in name else None, clock=lambda: now[0])
    s.start()
    assert s.read() is None
    page[0] = struct.pack("<i3f2i2f", 7, 0, 0, 0, 3, 5000, 0, 123.0)
    assert s.read() == 123
    now[0] = 1.5                                                 # the same packet number: paused
    assert s.read() is None
    page[0] = struct.pack("<i3f2i2f", 8, 0, 0, 0, 3, 5000, 0, 120.0)
    assert s.read() == 120
    s.stop()


def test_real_windows_call_without_a_game():
    import os
    if os.name == "nt":
        assert T._Memory().read("Local\\openzoom_test_nothing_here") is None
