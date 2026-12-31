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


def test_paths_with_difficult_names_and_program_paths():
    c = applog._clean
    for line, keeps in (
            ("PyInstaller file:///C:/Users/Anna%20Smith/App/_internal/openzoom_qt/qml/Bench.qml:15: TypeError: x is null", "openzoom_qt/qml/Bench.qml:15: TypeError: x is null"),
            ("file:///D:/Anna/openzoom_qt/qml/A.qml:3: Cannot open: file:///D:/Anna/cat.png", "openzoom_qt/qml/A.qml:3"),
            ("File \"C:\\Users\\Anna\\x\\openzoom_app\\via.py\", line 3, in work", "\"openzoom_app\\via.py\", line 3"),
            ("OSError(2, 'No such file', 'C:\\\\Users\\\\Anna\\\\my. cat, 2.ozt')", "No such file"),
            ("FileNotFoundError: \"C:\\Users\\O'Anna\\a: b.ozt\"", "FileNotFoundError"),
            ("Saved to C:\\Users\\Dr. Anna\\x, y\\kb.json. Done", "Saved to"),
            ("cannot load D:\\O'Anna\\lib\\hidapi.dll now", "hidapi.dll now"),
            ("/home/anna/a dir/openzoom_app/via.py", "openzoom_app/via.py"),
            ("Imported My cat. Anna. Send it to the screen below.", "Imported")):
        got = c(line)
        assert keeps in got and "nna" not in got.replace("Cannot", "") and "cat" not in got and "Smith" not in got, (line, got)


def test_the_steering_test_does_not_tell_which_keys_are_down():
    d = V.pad(bytes([V.CUSTOM_GET, 0, V.STEER_VALUE_ID, 1]))
    assert hidlog.answer(d, d) == "08 <data left out>"


def test_a_full_log_starts_a_new_file_while_the_crash_writer_has_it_open(tmp_path, monkeypatch):
    import faulthandler
    monkeypatch.setattr(applog, "path", lambda: str(tmp_path / "openzoom.log"))
    monkeypatch.setattr(applog, "MAX", 100)
    first = open(tmp_path / "openzoom.log", "a")
    monkeypatch.setattr(applog, "_crash", first)
    was = faulthandler.is_enabled()
    try:
        for i in range(3):
            applog.write("x", "line %d %s" % (i, "-" * 80))
        assert first.closed and not applog._crash.closed and faulthandler.is_enabled()
        assert (tmp_path / "openzoom.1.log").exists() and "line 2" in (tmp_path / "openzoom.log").read_text()
    finally:
        faulthandler.disable()
        applog._crash.close()
        if was:
            faulthandler.enable()


def test_what_the_user_typed_is_shown_but_not_logged(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "settings.json"))
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])
    from openzoom_qt.kbdbridge import KeyboardBridge
    k = KeyboardBridge()
    said = []
    k.message.connect(lambda t, ok: said.append(t))
    k.via, k.macro_image, k.scripts = object(), bytes(200), ["hunter2 abc"]
    k.macroSave()
    assert "hunter2" in said[0]
    k.message.emit("Next.", True)
    text = open(applog.path(), encoding="utf-8").read()
    assert "not understood" in text and "hunter2" not in text and "Next." in text
    k._ex.shutdown()
