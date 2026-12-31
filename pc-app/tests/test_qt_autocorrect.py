# SPDX-License-Identifier: GPL-3.0-or-later
"""Auto-correct in the app: the commands to the keyboard, the page with a stand-in keyboard, resting, and that no word, typo or
program name reaches openzoom.log. OZ_SHOTS=<folder> saves pictures."""
import zlib

import pytest

pytest.importorskip("PySide6")
from test_qt_preview import app, window                            # noqa: E402,F401
from test_qt_games import shot, wait                               # noqa: E402
from test_qt_smart import keyboard                                 # noqa: E402
from test_qt_ux import item                                        # noqa: E402
from openzoom_app import applog, autocorrect as A, backup, passwordfield, settings, via as V  # noqa: E402
from openzoom_qt.autocorrectbridge import AutoCorrect              # noqa: E402


class Chip:
    """Answers value 15 as zd_autocorrect.c does: stores a sector late, refuses while busy or with a wrong checksum."""
    def __init__(self):
        self.flash, self.staged, self.busy, self.out, self.good = {}, bytearray(2048), 0, [], [None, None]

    def answer(self, d):
        r = bytearray(d)
        area, sub = d[4], d[3]
        ok = d[:3] in (b"\x07\x00\x0f", b"\x08\x00\x0f")
        if d[0] == 0x08:
            self.busy = max(0, self.busy - 1)
            r[4:] = bytes(28)
            r[4], r[7], r[20], r[21] = 1, self.busy > 0, 28, 4
            for i, at in enumerate((8, 14)):
                if self.good[i]:
                    r[at:at + 2], r[at + 2:at + 6] = self.good[i][16:18], self.good[i][12:16]
        elif sub == 1:
            self.good[area] = None
        elif sub == 2:
            self.staged[d[5] * 26:d[5] * 26 + 26] = d[6:32]
            del self.staged[2048:]
        elif sub == 3:
            ok = not self.busy and self.good[area] is None and zlib.crc32(self.staged) == int.from_bytes(d[6:10], "little")
            self.flash[area, d[5]], self.busy = bytes(self.staged), 3
        elif sub == 4:
            whole = b"".join(v for (a, _), v in sorted(self.flash.items()) if a == area)
            n = int.from_bytes(whole[8:12], "little")
            ok = whole[:4] == b"OZAC" and zlib.crc32(whole[16:n], zlib.crc32(whole[4:12])) == int.from_bytes(whole[12:16], "little")
            self.good[area] = whole[:n]
        elif sub == 5:
            self.good[area], self.busy = None, 3
        return bytes(r) if ok else b"\xff" + bytes(r[1:])

    def exchange(self, d): return self.answer(bytes(d))
    def write(self, d): self.out.append(self.answer(bytes(d))); return True
    def read(self, t): return self.out.pop(0) if self.out else None


def test_words_arrive_whole():
    chip = Chip()
    v = V.Via(chip)
    us = A.Layout("us")
    blob = A.build_lists(us, [("x", [("qz%s%s" % (a, b), "good") for a in "abcdefghijklmnopqrstuvwxyz" for b in "abcdefghijklmnopqrstuvwxyz"])])[0]
    parts = []
    v.autocorrect_load(A.LISTS, blob, parts.append)
    assert chip.good[0] == blob and parts[-1] == 1 and len(parts) == (len(blob) + 2047) // 2048 > 1
    i = v.autocorrect_get()
    assert i["entries"] == (676, 0) and i["crc"] == (A.crc_of(blob), 0) and i["room"] == (57344, 8192)
    v.autocorrect_clear(A.LISTS)
    assert v.autocorrect_get()["entries"] == (0, 0)

    class Old(Chip):
        def answer(self, d): return b"\xff" + bytes(31)
    assert V.Via(Old()).autocorrect_get() is None


def test_page(app, window, monkeypatch, tmp_path):                 # noqa: F811
    win, backend, warnings = window
    log = []
    monkeypatch.setattr(applog, "write", lambda *a: log.append(" ".join(map(str, a))))
    sv, kb, via = backend.services, backend.kbdb, keyboard()
    ac = sv.autocorrect
    said = []
    ac.said.connect(lambda t, g: said.append((t, g)))
    kb.open_fn = lambda: (via.t, via)
    kb.connect()
    wait(app, lambda: kb.connected and ac.supported)
    win.resize(1240, 1500)
    backend.nav.go("autocorrect")
    wait(app, lambda: item(win, "page_autocorrect").property("item") is not None and ac.built is not None)
    assert not ac.state()["differs"] and ac.state()["count"] == 3

    # own words, words to leave alone, a list from a file, a download
    assert ac.addOwn("brbx", "be right backx") == "" and ac.addOwn("two words", "x") and ac.addOwn("xn", "né")
    assert ac.addKeep("adnx") == "" and ac.addKeep("a b")
    f = tmp_path / "secretlist.txt"
    f.write_text("tehx\tthex\nformx\tfromx\nnotyp\tnaïve\n", encoding="utf-8")
    ac.addFile(f.as_uri())
    ac.addFile((tmp_path / "missing.txt").as_uri())
    assert not said[-1][1]
    monkeypatch.setattr(A, "fetch", lambda s: {"kind": "typos", "pairs": [("recievex", "receivex")], "unclear": 7})
    n = len(ac.state()["sources"])
    ac.addSource("English, the large list (codespell)")
    wait(app, lambda: not ac.busy and len(ac.d["lists"]) == 2)
    assert len(ac.state()["sources"]) == n - 1
    wait(app, lambda: not ac.state()["counting"])
    lists = ac.state()["lists"]
    assert lists[0]["text"].startswith("2 corrections taken; 1 cannot be typed") and "7 have more than one" in lists[1]["text"] and "BY-SA" in lists[1]["from"]
    assert ac.state()["differs"]
    shot(win, app, "autocorrect")

    ac.send()
    wait(app, lambda: not ac.busy and not ac.state()["differs"])
    assert [x[:2] for x in via.log if x[0] == "acload"] == [("acload", 1), ("acload", 0)] and ac.state()["entries"] == 5
    ac.setList("codespell", False)
    wait(app, lambda: not ac.state()["counting"])
    ac.send()
    wait(app, lambda: not ac.busy and not ac.state()["differs"])
    assert [x[1] for x in via.log if x[0] == "acload"] == [1, 0, 0]                       # only what changed

    ac.set("on", True)
    wait(app, lambda: ("ac", True, False) in via.log and "tool" in via.saved)

    # over Bluetooth nothing is sent
    ac.addOwn("abx", "cdx")
    wait(app, lambda: not ac.state()["counting"])
    with monkeypatch.context() as m:
        m.setattr(type(kb), "overRadio", property(lambda s: True))
        ac.send()
        ac.eraseKeyboard()
        assert not ac.busy and not ac.state()["cable"]

    # resting: said once, again before the keyboard forgets it, and ended
    front = ["code.exe"]
    ac._foreground = lambda: front[0]
    ac.addProgram(" Code.exe ")
    pauses = lambda: [x[1] for x in via.log if x[0] == "acpause"]
    ac.tick(), ac.tick()
    assert pauses() == [1]
    ac._sent_at -= 60
    ac.tick()
    front[0] = "other.exe"
    ac.tick(), ac.tick()
    assert pauses() == [1, 1, 0]
    ac._watch.now = True
    ac.tick()
    ac.setPasswords(False)
    ac.tick()
    assert pauses()[3:] == [2, 0]
    front[0] = "code.exe"
    ac.tick()
    ac.quit(via)
    assert pauses()[-1] == 0

    # to a file and back
    out = tmp_path / "words.json"
    ac.exportWords(out.as_uri())
    ac.removeOwn("brbx"), ac.removeKeep("adnx")
    ac.importWords(out.as_uri())
    assert ["brbx", "be right backx"] in ac.d["own"] and ac.d["keep"] == ["adnx"]
    ac.eraseKeyboard()
    wait(app, lambda: ac.state()["entries"] == 0)
    assert A.load() == ac.d                                                              # the PC keeps everything
    text = "\n".join(log) + "\n".join(t for t, _ in said)
    assert "auto-correct" in text
    for private in ("brbx", "backx", "adnx", "tehx", "thex", "recievex", "secretlist", "code.exe", "abx", "cdx"):
        assert private not in text.lower(), private
    assert not warnings, "\n".join(sorted(set(warnings))[:20])


def test_failed_sending_says_so(app, window, monkeypatch):          # noqa: F811
    _, backend, _ = window
    kb, via, ac, said = backend.kbdb, keyboard(), backend.services.autocorrect, []
    ac.said.connect(lambda t, g: said.append(g))

    def fail(*a):
        raise V.ViaError("no")
    via.autocorrect_load = fail
    kb.open_fn = lambda: (via.t, via)
    kb.connect()
    wait(app, lambda: kb.connected and ac.supported)
    ac.addOwn("ab", "cd")
    wait(app, lambda: not ac.state()["counting"])
    ac.send()
    wait(app, lambda: said and not ac.busy)
    assert said == [False] and ac.state()["differs"]


def test_old_firmware_is_told(app, window):                         # noqa: F811
    _, backend, _ = window
    kb, via, ac = backend.kbdb, keyboard(), backend.services.autocorrect
    via.new = False
    kb.open_fn = lambda: (via.t, via)
    kb.connect()
    wait(app, lambda: kb.connected and ac.supported is False)
    assert "Update it" in ac.state()["note"]
    ac.set("on", True), ac.send(), ac.tick()
    assert not [x for x in via.log if x[0].startswith("ac")]


def test_the_backup_holds_the_switches_but_no_words():
    a, b = keyboard(), keyboard()
    a.autocorrect_set(True, True)
    data = backup.read(a)
    assert data["autocorrect"] == {"on": True, "enter": True}
    assert "auto-correct switches" in backup.apply_backup(b, backup.loads(backup.dumps(data), V.ROWS, V.COLS), b.read_keymap(4), 4)
    assert b.autocorrect_get()["on"]


def test_password_watch():
    import time
    answers = [False, True, True, OSError()]

    def ask():
        a = answers.pop(0) if len(answers) > 1 else answers[0]
        if isinstance(a, Exception):
            raise a
        return a
    w = passwordfield.Watch(lambda: ask)
    w.EVERY_S = .01
    w.run(True)
    seen = set()
    end = time.monotonic() + 2
    while time.monotonic() < end and (True not in seen or w.now):
        seen.add(w.now)
    assert True in seen and w.now is False                          # an error counts as no
    w.run(False)
    assert w._thread is None and settings and AutoCorrect
