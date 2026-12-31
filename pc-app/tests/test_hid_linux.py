import os
import sys
import threading

import pytest

from openzoom_app import hid_linux as H
from openzoom_app.via import TransportError


def _node(root, name, vid, pid, desc):
    d = root / name / "device"
    d.mkdir(parents=True)
    (d / "uevent").write_text("HID_ID=0003:%08X:%08X\nHID_NAME=x\n" % (vid, pid))
    (d / "report_descriptor").write_bytes(desc)


def test_find_picks_raw_interface(tmp_path):
    _node(tmp_path, "hidraw0", H.VID, H.PID, bytes([0x05, 0x01, 0x09, 0x06]))  # the keyboard interface
    _node(tmp_path, "hidraw1", 0x1234, 0x5678, H._DESC_MARK)                    # other device
    _node(tmp_path, "hidraw2", H.VID, H.PID, bytes([0x06, 0x60, 0xFF, 0x09, 0x61, 0xA1, 0x01]))
    assert H.find_raw_path(str(tmp_path)) == "/dev/hidraw2"


def test_find_none(tmp_path):
    assert H.find_raw_path(str(tmp_path)) is None


@pytest.mark.skipif(sys.platform == "win32", reason="needs POSIX pipes")
def test_exchange_roundtrip():
    t = H.Transport.__new__(H.Transport)
    t.timeout, t.fd, t._xlock = 0.5, None, threading.RLock()
    import socket
    s1, s2 = socket.socketpair()
    t.fd = s1.fileno()
    os.set_blocking(t.fd, False)
    s2.send(b"\x2a\x07" + bytes(30))          # stale report: must be drained
    s2.setblocking(True)
    def device():
        req = s2.recv(64)
        assert len(req) == 32
        s2.send(bytes([req[0], req[1]]) + bytes(30))
    th = threading.Thread(target=device)
    th.start()
    r = t.exchange(bytes([0x2A, 0x01]))
    th.join()
    assert r[:2] == bytes([0x2A, 0x01]) and len(r) == 32
    s1.close(); s2.close()


def test_timeout_raises():
    import socket
    if sys.platform == "win32":
        pytest.skip("needs POSIX")
    s1, s2 = socket.socketpair()
    t = H.Transport.__new__(H.Transport)
    t.timeout, t.fd, t._xlock = 0.1, s1.fileno(), threading.RLock()
    with pytest.raises(TransportError):
        t.exchange(b"\x2a\x00")


def test_find_accepts_pidcodes_id(tmp_path):
    _node(tmp_path, "hidraw0", 0x1209, 0xCA75, bytes([0x06, 0x60, 0xFF, 0x09, 0x61, 0xA1, 0x01]))
    assert H.find_raw_path(str(tmp_path)) == "/dev/hidraw0"
