import pytest

from openzoom_app import macros as M
from openzoom_app import via as V


def test_encode_decode_roundtrip():
    s = "type Hello World!\ntap ENT\ndown LSFT\ntap A\nup LSFT\nwait 250\ntype done"
    b = M.encode(s)
    assert b[:12] == b"Hello World!"
    assert M.decode(b) == s


def test_bytes_match_qmk_send_string_format():
    assert M.encode("tap A") == bytes([1, 1, 4])
    assert M.encode("down LSFT") == bytes([1, 2, 225])
    assert M.encode("up 0xE1") == bytes([1, 3, 225])
    assert M.encode("wait 100") == b"\x01\x04100|"


def test_errors_point_at_the_line():
    for bad, part in (("tap", "missing"), ("tap NOPE", "Unknown key"), ("wait x", "milliseconds"), ("jump", "Unknown step"),
                      ("type café", "plain keyboard"), ("tap 0x01", "range")):
        with pytest.raises(M.MacroError) as e:
            M.encode("tap A\n" + bad)
        assert "Line 2" in str(e.value) and part in str(e.value)


def test_pack_unpack_and_stale_data():
    img = M.pack(["type ab", "", "tap ENT"], 64)
    assert len(img) == 64 and img[-1] == 0
    assert M.unpack(img, 4) == ["type ab", "", "tap ENT", ""]
    with pytest.raises(M.MacroError):
        M.pack(["type " + "x" * 70], 64)


class FakeKbd:
    def __init__(self, size):
        self.buf = bytearray(size)
        self.writes = []

    def exchange(self, data):
        d = bytes(data)
        r = bytearray(d)
        if d[0] == V.MACRO_SIZE:
            r[1], r[2] = len(self.buf) >> 8, len(self.buf) & 255
        elif d[0] == V.MACRO_GET:
            off, n = (d[1] << 8) | d[2], d[3]
            r[4:4 + n] = self.buf[off:off + n]
        elif d[0] == V.MACRO_SET:
            off, n = (d[1] << 8) | d[2], d[3]
            self.buf[off:off + n] = d[4:4 + n]
            self.writes.append((off, n))
        return bytes(r)


def test_macro_buffer_read_and_diff_write():
    kb = FakeKbd(200)
    via = V.Via(kb)
    old = via.macro_read()
    assert old == bytes(200)
    new = M.pack(["type hello", "tap A"], 200)
    via.macro_write(old, new)
    assert bytes(kb.buf) == new
    assert kb.writes == [(199, 1), (0, 28), (199, 1)]  # only the first block differs; the last byte guards the write
    kb.writes.clear()
    via.macro_write(new, new)
    assert kb.writes == []
    with pytest.raises(V.ViaError):
        via.macro_write(old, b"x" * 200)  # last byte not zero


def test_via_macro_and_extra_keycodes():
    names = dict((c, n) for cat in V.categories().values() for n, c in cat)
    assert names[0x7C73] == "Caps Word" and names[0x7E1A] == "SOCD on/off"
    assert V.keycode_name(0x7C79) == "Repeat key"


def test_macros_panel_load_edit_save(monkeypatch, tmp_path):
    tk = pytest.importorskip("tkinter")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    try:
        from openzoom_app import theme
        from openzoom_app.macros_tab import MacrosPanel
        theme.apply(root, "dark")
        fake = FakeKbd(300)
        fake.buf[:7] = b"hi\x00\x01\x01\x28\x00"[:7]

        class Kbd:
            via = V.Via(fake)
            listeners = []
            status = []

            def set_status(self, s, d=""):
                self.status.append((s, d))
        k = Kbd()
        p = MacrosPanel(root, k)
        from openzoom_app import bgio
        bgio.settle(root)                          # the keyboard is read on a background thread
        assert p.scripts[0] == "type hi" and p.scripts[1] == "tap ENT"   # loaded from the keyboard
        p.txt.insert("end", "\nwait 50\ntap A")
        p.lb.selection_clear(0, "end")
        p.lb.selection_set(2)
        p._select()
        p.txt.insert("1.0", "type bye")
        p.save()
        assert k.status[-1] == ("Done", "Macros saved")
        assert M.unpack(bytes(fake.buf), 16)[:3] == ["type hi\nwait 50\ntap A", "tap ENT", "type bye"]
        shown = []
        monkeypatch.setattr("openzoom_app.macros_tab.messagebox.showerror", lambda *a, **k: shown.append(a))
        p.txt.insert("1.0", "bogus")
        p.save()  # a bad line is reported, nothing is written
        assert shown and "Line" in shown[0][1] and bytes(fake.buf)[-1] == 0
    finally:
        root.destroy()
