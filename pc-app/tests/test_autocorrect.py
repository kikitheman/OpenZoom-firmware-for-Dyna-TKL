# SPDX-License-Identifier: GPL-3.0-or-later
"""Auto-correct: file formats, choosing, and the app's lists in the keyboard's own code, built on the PC (tests/autocorrect)."""
import io
import json
import os
import random
import shutil
import subprocess
import unicodedata
import zipfile
from pathlib import Path

import pytest

from openzoom_app import autocorrect as A

ROOT = Path(__file__).resolve().parents[2]
FW = ROOT / "firmware/qmk/keyboards/meletrix/zoom_dyna"
XML = ('<?xml version="1.0" encoding="UTF-8"?><block-list:block-list xmlns:block-list="http://openoffice.org/2001/block-list">'
       '<block-list:block block-list:abbreviated-name="teh" block-list:name="the"/><block-list:block block-list:abbreviated-name="(c)" block-list:name="©"/>'
       '</block-list:block-list>').encode()


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(A.settings, "path", lambda: str(tmp_path / "cfg" / "settings.json"))


def gcc(tmp_path_factory, src, name):
    cc = shutil.which("gcc") or shutil.which("gcc", path=r"C:\QMK_MSYS\mingw64\bin")
    if not cc:
        pytest.skip("no C compiler")
    out = tmp_path_factory.mktemp("c") / name
    env = {**os.environ, "PATH": str(Path(cc).parent) + os.pathsep + os.environ["PATH"]}
    safe = [] if os.name == "nt" else ["-fsanitize=address,undefined"]
    subprocess.run([cc, "-Wall", "-Werror", "-g", *safe, "-I" + str(ROOT / "tests/autocorrect/inc"), "-I" + str(FW), "-o", str(out), str(ROOT / "tests/autocorrect" / src)], check=True, env=env)
    return str(out)


@pytest.fixture(scope="module")
def cli(tmp_path_factory):
    return gcc(tmp_path_factory, "core_cli.c", "core.exe")


class Typist:
    """Types text on a layout; the screen is what the PC would show."""
    def __init__(self, cli, tmp, layout, pairs=(), own=(), keep=()):
        self.l = A.Layout(layout)
        (tmp / "l.bin").write_bytes(A.build_lists(self.l, [("x", list(pairs))])[0])
        (tmp / "o.bin").write_bytes(A.build_own(self.l, own, keep)[0])
        self.cmd = [cli, str(tmp / "l.bin"), str(tmp / "o.bin")]
        self.glyph = {}
        for c, s in sorted(self.l.chars.items()):
            self.glyph.setdefault(s, c)
        for c in list(self.l.chars):                             # capitals the table only knows as Shift + small
            s = self.l.chars[c]
            if s | 64 not in self.glyph and self.l.table[s | 64] == s:
                self.glyph[s | 64] = self.l.upper(c)
        self.marks = {s: m for m, (s, _) in self.l.dead.items()}

    def show(self, screen, stroke):
        if stroke in self.marks:
            return screen + [self.marks[stroke]]                 # waits for its letter
        if screen and screen[-1] in self.l.dead:
            mark = screen[-1]
            if stroke == A.SPACE:
                return screen[:-1] + [{"\u0301": "'", "\u0308": '"'}.get(mark, "?")]
            c = "ç" if self.l.key == "us_intl" and mark == "\u0301" and self.glyph[stroke] == "c" else unicodedata.normalize("NFC", self.glyph[stroke] + mark)
            return screen[:-1] + list(c)
        return screen + [self.glyph[stroke]]

    def run(self, text, enter=False, strokes=None):
        """text: "<" is Backspace, "\\n" Enter."""
        keys = []
        for c in text:
            keys += ["b"] if c == "<" else ["e"] if c == "\n" else list(self.l.strokes(c))
        lines = ["%s %d" % (k, 1000 + 50 * i) + (" %d" % enter if k == "e" else "") if isinstance(k, str) else "k %d %d 0" % (1000 + 50 * i, k) for i, k in enumerate(keys)]
        out = subprocess.run(self.cmd, input="\n".join(lines) + "\n", capture_output=True, text=True, check=True).stdout.splitlines()[1:]
        screen = []
        for k, a in zip(keys, out):
            what, back, new = (a.split(" ") + [""])[:3]
            if what != "0":
                screen = screen[:len(screen) - int(back)]
                for s in bytes.fromhex(new):
                    screen = self.show(screen, s)
            if what == "2":
                continue
            screen = screen[:-1] if k == "b" else screen + ["\n"] if k == "e" else self.show(screen, k)
        return "".join(screen)


EN = [("teh", "the"), ("adn", "and"), ("alot", "a lot"), ("dont", "don't"), ("monday", "Monday"), ("recieve", "receive"), ("i", "I"), ("jsut", "just")]


def test_english(cli, tmp_path):
    t = Typist(cli, tmp_path, "us", EN, own=[("brb", "be right back"), ("adn", "ADN"), ("i", "I")], keep=["jsut"])
    for typed, want in {
        "teh ": "the ", "Teh ": "The ", "TEH ": "THE ", "tEh ": "tEh ", "TeH ": "TeH ", "teh, teh. teh! ": "the, the. the! ", "(teh) \"teh\" teh-teh ": "(the) \"the\" the-the ",
        "alot ": "a lot ", "Alot ": "A lot ", "dont ": "don't ", "Dont ": "Don't ", "DONT ": "DON'T ", "monday ": "Monday ", "MONDAY ": "MONDAY ", "Monday ": "Monday ",
        "adn ": "ADN ", "jsut ": "jsut ", "brb ": "be right back ", "Brb ": "Be right back ", "i am ": "I am ", "I ": "I ",
        "teh2 2teh teh ": "teh2 2teh the ", "www.teh.com ": "www.teh.com ", "a@teh.x teh ": "a@teh.x the ", "teh/teh ": "teh/teh ", "xteh tehx ": "xteh tehx ", "teh": "teh",
        "tehx< ": "the ", "te hx<< ": "te  ", "ab<<<teh teh ": "teh the ", "teh <": "teh ", "teh << ": "teh ", "Alot <": "Alot ", "teh\n": "teh\n", "isn't teh ": "isn't the ",
    }.items():
        assert t.run(typed) == want, typed
    assert t.run("teh\nTeh\n", enter=True) == "the\nThe\n"
    assert t.run("teh\n<", enter=True) == "the\n"[:-1]            # no undo over Enter: a plain Backspace


@pytest.mark.parametrize("layout, pairs, cases", [
    ("de", [("fuer", "für"), ("dei", "die"), ("ueber", "über")], {"fuer ": "für ", "Ueber ": "Über ", "UEBER ": "ÜBER ", "dei ": "die ", "ueber <": "ueber "}),
    ("fr", [("tres", "très"), ("etait", "était"), ("meme", "même"), ("ca", "ça"), ("qeu", "que"), ("mêem", "même")],
     {"tres ": "très ", "meme ": "même ", "etait ": "était ", "Etait ": "Etait ", "Qeu ": "Que ", "ca ": "ça ", "mêem ": "même ", "meme <": "meme ", "tres2 ": "tres2 "}),
    ("es", [("tambien", "también"), ("manana", "mañana"), ("tabmién", "también")], {"tambien ": "también ", "Tabmién ": "También ", "TAMBIEN ": "TAMBIÉN ", "tambien <": "tambien "}),
    ("pl", [("zeby", "żeby"), ("napewno", "na pewno"), ("wogóle", "w ogóle")], {"zeby ": "żeby ", "Zeby ": "Żeby ", "ZEBY ": "ŻEBY ", "wogóle ": "w ogóle "}),
    ("tr", [("degil", "değil"), ("hic", "hiç"), ("ıcın", "için")], {"degil ": "değil ", "Icın ": "İçin ", "HİC ": "HİÇ "}),
    ("us_intl", [("dont", "don't"), ("facade", "façade"), ("cafe", "café"), ("caéf", "café")], {"dont ": "don't ", "facade ": "façade ", "cafe ": "café ", "caéf ": "café ", "DONT ": "DON'T "}),
    ("br", [("nao", "não"), ("voce", "você")], {"nao ": "não ", "Voce ": "Você ", "NAO ": "NÃO "}),
    ("cs", [("ze", "že"), ("dekuji", "děkuji")], {"dekuji ": "děkuji ", "ze ": "že "}),
    ("ru", [("привт", "привет")], {"привт ": "привет ", "Привт ": "Привет ", "ПРИВТ. ": "ПРИВЕТ. "}),
])
def test_other_layouts(cli, tmp_path, layout, pairs, cases):
    t = Typist(cli, tmp_path, layout, own=pairs)
    for typed, want in cases.items():
        assert t.run(typed) == want, typed


def test_accent_key_that_did_not_join(cli, tmp_path):
    t = Typist(cli, tmp_path, "us_intl", own=[("ont", "not"), ("t", "T")])
    acute, s = t.l.dead["\u0301"][0], t.l.strokes
    out = subprocess.run(t.cmd, input="".join("k 1 %d 0\n" % k for k in s("don") + bytes((acute,)) + s("t ont ")), capture_output=True, text=True, check=True).stdout.splitlines()[1:]
    assert [x[0] for x in out] == list("000000" + "0001")        # "don't" is not touched, the next word is


def test_every_entry_is_found_and_nothing_else(cli, tmp_path):
    rnd = random.Random(4)
    word = lambda: "".join(rnd.choice("abcdefghij") for _ in range(rnd.randint(2, 9)))
    pairs = {word(): "z" + word() for _ in range(3000)}
    t = Typist(cli, tmp_path, "us", pairs.items())
    assert t.run(" ".join(pairs) + " ") == " ".join(pairs.values()) + " "
    others = [w for w in (word() for _ in range(2000)) if w not in pairs]
    assert t.run(" ".join(others) + " ") == " ".join(others) + " "


def test_damaged_lists_never_harm(cli, tmp_path):
    """Even with a right checksum: no read outside the list (address checker) and no hang."""
    good = A.build_lists(A.Layout("us"), [("x", EN * 1 + [("x%sy" % c, "z%s" % c) for c in "abcdefghijklmnopqrstuvw"])])[0]
    rnd = random.Random(1)
    keys = "".join("k %d %d 0\n" % (i, k) for i, k in enumerate(A.Layout("us").strokes("teh adn xay xwy recieve alot ")))
    (tmp_path / "o.bin").write_bytes(b"")
    for n in range(60):
        b = bytearray(good)
        for _ in range(rnd.randint(1, 6)):
            b[rnd.choice((7, 16, 18, *range(A.HEAD, len(b))))] = rnd.randrange(256)
        b[12:16] = A.zlib.crc32(bytes(b[16:]), A.zlib.crc32(bytes(b[4:12]))).to_bytes(4, "little")
        (tmp_path / "l.bin").write_bytes(b if n % 10 else b[:n * 7])
        subprocess.run([cli, str(tmp_path / "l.bin"), str(tmp_path / "o.bin")], input=keys, capture_output=True, text=True, check=True, timeout=10)


def test_keyboard_side(tmp_path, tmp_path_factory):
    exe = gcc(tmp_path_factory, "test_autocorrect.c", "module.exe")
    us = A.Layout("us")
    (tmp_path / "l.bin").write_bytes(A.build_lists(us, [("x", EN[:2])])[0])
    (tmp_path / "o.bin").write_bytes(A.build_own(us, [("brb", "be right back")])[0])
    r = subprocess.run([exe, str(tmp_path / "l.bin"), str(tmp_path / "o.bin")], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout == "ok\n", r.stdout + r.stderr


# ---------------------------------------------------------------- files

def test_formats():
    assert A.parse("DocumentList.xml", XML)["pairs"] == [("teh", "the"), ("(c)", "©")]
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("DocumentList.xml", XML)
        f.writestr("META-INF/manifest.xml", "<x/>")
    assert A.parse("acor_en-US.dat", z.getvalue())["pairs"][0] == ("teh", "the")
    found = A.parse("dictionary.txt", b"abandonned->abandoned\naas->ass, as,\nclas->class, disabled because of name clash in c++\n")
    assert found["pairs"] == [("abandonned", "abandoned")] and found["unclear"] == 2
    for text in ("# mine\nteh\tthe\nalot\ta lot\n", "teh,the\nalot,a lot", "\ufeffteh;the\r\nalot;a lot\r\n", "teh=the\nalot = a lot"):
        assert A.parse("my.txt", text.encode("utf-8"))["pairs"] == [("teh", "the"), ("alot", "a lot")]
    assert A.parse("my.txt", "teh\tthe\nfuer\tfür".encode("utf-16"))["pairs"][1] == ("fuer", "für")
    assert A.parse("en.dic", b"3\nteh/AB\nword\nthing/X\tpo:noun\n") == {"kind": "words", "words": ["teh", "word", "thing"]}


@pytest.mark.parametrize("name, data", [("a.txt", b""), ("a.txt", b"only words\nhere"), ("a.dat", b"PK\x03\x04broken"), ("a.xml", b"<x/>"), ("a.xml", b"<x"),
                                        ("a.xml", b'<!DOCTYPE x [<!ENTITY a "secret">]><x/>'), ("a.bin", b"\x7fELF\0\0\0")])
def test_bad_files_are_refused_without_quoting_them(name, data):
    with pytest.raises(A.ListError) as e:
        A.parse(name, data)
    assert "secret" not in str(e.value) and "only words" not in str(e.value)


def test_choosing_and_counts():
    us = A.Layout("us")
    small = [("teh", "the"), ("form", "from"), ("(c)", "©"), ("smae", "same"), ("naive", "naïve")]
    big = [("w%05dx".replace("%05d", "".join(chr(97 + int(d)) for d in "%05d" % i)), "word") for i in range(9000)] + [("teh", "ten"), ("the", "then")]
    blob, st = A.build_lists(us, [("s", small), ("b", big)], real=["form"], room=6000)
    assert len(blob) <= 6000 and A.build_lists(us, [("s", small), ("b", big)], real=["form"], room=6000)[0] == blob
    assert st["s"] == {"taken": 2, "room": 0, "typing": 1, "words": 2}                  # form is a word, (c) is none, ï cannot be typed
    assert st["b"]["words"] == 2 and st["b"]["room"] > 7000 and st["b"]["taken"] + st["b"]["room"] == 9000
    assert int.from_bytes(blob[16:18], "little") == st["s"]["taken"] + st["b"]["taken"]


def test_own_words_have_limits():
    us = A.Layout("us")
    assert A.check_own(us, "two words", "x") and A.check_own(us, "a", "né") and A.check_own(us, "a", "x" * 121) and not A.check_own(us, "a", "x" * 120)
    with pytest.raises(A.ListError):
        A.build_own(us, [("a" + chr(98 + i // 20) + chr(98 + i % 20), "long text " * 10) for i in range(200)])


def test_kept_on_this_pc_and_exported():
    d = A.load()
    assert d["layout"] == "us" and d["own"] == []
    d.update(layout="de", own=[["fuer", "für"]], keep=["dei"], programs=["code.exe"])
    A.list_add(d, "mine-1", "my list", {"kind": "typos", "pairs": [("teh", "the")], "unclear": 3})
    A.save(d)
    e = A.load()
    assert e == A._good(d) and A.list_read("mine-1") == [("teh", "the")] and e["lists"][0]["unclear"] == 3
    text = A.export_own(e)
    assert "code.exe" not in text and "teh" not in text                                  # own words only
    f = A.load()
    f["own"], f["keep"] = [["Fuer", "x"], ["a", "b"]], []
    assert A.import_own(f, "x.json", text.encode()) == 2 and f["own"] == [["a", "b"], ["fuer", "für"]] and f["keep"] == ["dei"]
    assert A.import_own(f, "x.txt", b"teh\tthe") == 1
    for bad in (b"{}", b"{nope", b'{"format": "openzoom-autocorrect", "version": 2}'):
        with pytest.raises(A.ListError):
            A.import_own(f, "x.json", bad)
    A.list_remove(e, "mine-1")
    assert e["lists"] == [] and A.list_read("mine-1") == []
    (Path(A.folder()) / "words.json").write_text(json.dumps({"layout": "../x", "own": [1, ["a"], ["a", 2]], "keep": 4, "lists": [{"id": "../../etc"}, 5], "programs": [None]}))
    assert A.load() == dict(A._BLANK)


def test_own_words_that_cannot_be_read_are_kept_aside():
    A.save(dict(A._BLANK, own=[["a", "b"]]))
    p = Path(A.folder()) / "words.json"
    broken = p.read_text()[:-9]
    p.write_text(broken)
    d = A.load()
    assert d["own"] == []
    A.save(dict(d, own=[["c", "d"]]))
    A.save(dict(d, own=[["e", "f"]]))                                                    # not a second time
    assert (p.parent / "words-old.json").read_text() == broken and A.load()["own"] == [["e", "f"]]


def test_every_layout_is_whole():
    for key in A.LAYOUTS:
        n, head = A.Layout(key).head()
        assert len(head) == A.HEAD - 20 and n <= 8
    assert len({v[0] for v in A.LAYOUTS.values()}) == len(A.LAYOUTS)
