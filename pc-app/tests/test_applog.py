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
    assert out == ["screen_theme.x_city", "screen_theme.seconds=False"]
    assert settings._changes({"games": {"a.exe": 1}}, {"games": {"b.exe": 2}}) == ["games"]


def test_a_full_log_starts_a_new_file(tmp_path, monkeypatch):
    monkeypatch.setattr(applog, "path", lambda: str(tmp_path / "openzoom.log"))
    monkeypatch.setattr(applog, "MAX", 100)
    monkeypatch.setattr(applog, "_crash", None)
    for i in range(5):
        applog.write("x", "line %d %s" % (i, "-" * 80))
    assert (tmp_path / "openzoom.1.log").exists() and "line 4" in (tmp_path / "openzoom.log").read_text()


def test_nothing_personal_stays_in_a_line():
    for line, secret in (("Settings saved to D:\\Anna Smith\\kb.json.", "Anna"), ("Cannot read that file: '/home/anna/my diary.ozt'", "anna"),
                         ("Saved ~/OpenZoom themes/Anna.ozt. Others can import it on this page.", "Anna"), ("Imported Anna's cat. Send it.", "cat"),
                         ("GET https://x.example/s?name=Springfield failed", "Springfield"), ("\\\\?\\hid#dev_aabbccddeeff&x", "aabbccddeeff"),
                         ("open AA:BB:CC:DD:EE:FF", "EE:FF")):
        assert secret not in applog._clean(line), (line, applog._clean(line))
    assert "kbdbridge.py" in applog._clean('File "/home/anna/app/openzoom_qt/kbdbridge.py", line 3')
    health = V.pad(bytes([V.CUSTOM_GET, 0, 13, 1, 5]))
    assert hidlog.answer(health, health) == "08 <data left out>"


def test_auto_correct_words_never_reach_the_log(tmp_path, monkeypatch):
    """Value 15 (zd_autocorrect.h) carries the user's words as key strokes, and says when a password field is in front."""
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "settings.json"))

    class T(V.Reconnects):
        def __init__(self): self._xlock = __import__("threading").Lock()
        def _exchange(self, d):
            if d[3] == 3:
                raise V.TransportError("lost")
            return bytes(d)
    secret = bytes(range(0x41, 0x41 + 26))
    v = V.Via(T())
    v.custom_set(0, 15, 2, 0, 0, *secret)
    v.custom_get(0, 15, 0, *secret)
    v._many([V.pad(bytes((7, 0, 15, 2, 0, 0)) + secret)])
    with __import__("pytest").raises(V.TransportError):
        v.custom_set(0, 15, 3, *secret)
    v.autocorrect_pause(2)
    text = open(applog.path(), encoding="utf-8").read()
    assert text.count("auto-correct") >= 5 and secret[:3].hex(" ") not in text and "07 00 0f 06" not in text
    assert hidlog.line(V.pad(bytes((7, 0, 15, 6, 2)))) == "%-18s sent 07 00 0f <data left out>" % "set auto-correct"
