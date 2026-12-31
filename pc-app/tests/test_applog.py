"""The detailed log: what is in it, and what never is."""
import threading

from openzoom_app import applog, hidlog, settings, via as V


def test_commands_are_written_and_private_data_is_not(tmp_path, monkeypatch):
    monkeypatch.setattr(applog, "path", lambda: str(tmp_path / "openzoom.log"))

    class Link(V.Reconnects):
        _xlock = threading.RLock()

        def _exchange(self, data):
            return data

    t = Link()
    t.exchange(V.pad(bytes([V.CUSTOM_SET, 0, 5, 1, 4, 7])))
    t.exchange(V.pad(bytes([V.MACRO_SET, 0, 0, 6]) + b"secret"))
    t.exchange(V.pad(bytes([0x1C, 1]) + b"a notification"))
    text = (tmp_path / "openzoom.log").read_text()
    assert "set key pairs" in text and "07 00 05 01 04 07" in text and "ms" in text
    assert hidlog.answer(V.pad(b"\x02\x03"), V.pad(b"\x02\x03\x00\x40")) == "02 <data left out>"
    for private in (b"secret", b"a notification"):
        assert private.hex(" ") not in text and private.decode() not in text
    assert hidlog.line(bytes([0x2C, 14]) + bytes(30), bytes([0xFF]) + bytes(31)).endswith("(not supported)")


def test_settings_changes_without_their_texts():
    out = settings._changes({"a": 1, "screen_theme": {"x_city": "", "seconds": True}}, {"a": 1, "screen_theme": {"x_city": "Berlin", "seconds": False}})
    assert out == ["screen_theme.x_city=<str>", "screen_theme.seconds=False"]


def test_a_full_log_starts_a_new_file(tmp_path, monkeypatch):
    monkeypatch.setattr(applog, "path", lambda: str(tmp_path / "openzoom.log"))
    monkeypatch.setattr(applog, "MAX", 100)
    monkeypatch.setattr(applog, "_crash", None)
    for i in range(5):
        applog.write("x", "line %d %s" % (i, "-" * 80))
    assert (tmp_path / "openzoom.1.log").exists() and "line 4" in (tmp_path / "openzoom.log").read_text()
