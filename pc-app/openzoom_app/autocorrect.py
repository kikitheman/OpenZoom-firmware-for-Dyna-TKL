# SPDX-License-Identifier: GPL-3.0-or-later
"""Auto-correct: reading typo lists, choosing what fits, and turning words into the key strokes the keyboard looks for. No Qt here.

The keyboard (zd_autocorrect_core.h) knows only keys, so everything is made for one keyboard layout. The words stay on this PC, in the
folder autocorrect next to settings.json, and in the keyboard; nothing here writes words to the log, and no error message holds one."""
import collections
import io
import json
import os
import re
import struct
import threading
import time
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
import zlib

from . import settings
from .aclayouts import LAYOUTS

SHIFT, ALTGR, SPACE = 0x40, 0x80, 0x2C
NOT, END, STOP, APOS = range(4)
WORD, NEW, BLOCK, HEAD, SECTOR = 24, 120, 16, 348, 2048
MAX_FILE = 20_000_000
LISTS, OWN = 0, 1               # the two areas in the keyboard

ENDS = " -\"()[]{}«»„“”‘–—¿¡"
STOPS = ".,;:!?…"
# dead key: the accent it makes, and the letters it is used with (what a layout really joins differs a little; these are safe)
DEAD = {"´": ("\u0301", "aeiouy"), "΄": ("\u0301", "αεηιουω"), "`": ("\u0300", "aeiou"), "^": ("\u0302", "aeiou"), "¨": ("\u0308", "aeiouyιυ"), "~": ("\u0303", "ano"),
        "ˇ": ("\u030c", "cdenrstz"), "°": ("\u030a", "au")}

LO = "https://raw.githubusercontent.com/LibreOffice/core/master/extras/source/autocorr/lang/%s/DocumentList.xml"
LO_LICENCE = "Mozilla Public License 2.0"
SOURCES = [dict(id="lo-" + code.lower(), name=name, url=LO % code, by="LibreOffice", licence=LO_LICENCE) for code, name in (
    ("en-US", "English (US)"), ("en-GB", "English (UK)"), ("es", "Spanish"), ("de", "German"), ("fr", "French"), ("it", "Italian"), ("pt", "Portuguese"),
    ("pt-BR", "Portuguese (Brazil)"), ("nl", "Dutch"), ("pl", "Polish"), ("sv", "Swedish"), ("da", "Danish"), ("cs", "Czech"), ("hu", "Hungarian"),
    ("tr", "Turkish"), ("ca", "Catalan"), ("ro", "Romanian"), ("ru", "Russian"))]
SOURCES.insert(1, dict(id="codespell", name="English, the large list", by="codespell", licence="Creative Commons BY-SA 3.0",
                       url="https://raw.githubusercontent.com/codespell-project/codespell/main/codespell_lib/data/dictionary.txt"))


class ListError(ValueError):
    """Says what is wrong with a file, never what is in it."""


# ---------------------------------------------------------------- reading files

def _text(data):
    for enc in ("utf-16",) if data[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            pass
    return data.decode("latin-1")


def _xml(data):
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data or b"\0" in data[:200]:
        raise ListError("This XML file is not a LibreOffice list.")
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise ListError("This XML file is damaged.")
    pairs = []
    for e in root:
        a = {k.rsplit("}", 1)[-1]: v for k, v in e.attrib.items()}
        if "abbreviated-name" in a and "name" in a:
            pairs.append((a["abbreviated-name"], a["name"]))
    if not pairs:
        raise ListError("There is no typo list in this XML file.")
    return pairs


def parse(name, data):
    """A file as {"kind": "typos", "pairs": [(typo, correction)], "unclear": how many have more than one correction}, or
    {"kind": "words", "words": [...]} for a Hunspell .dic. Raises ListError."""
    if len(data) > MAX_FILE:
        raise ListError("This file is too large for a typo list.")
    if data[:2] == b"PK":                                       # acor_*.dat of LibreOffice and OpenOffice
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                info = next((i for i in z.infolist() if i.filename.rsplit("/", 1)[-1] == "DocumentList.xml"), None)
                if info is None or info.file_size > MAX_FILE:
                    raise ListError("There is no typo list in this file.")
                data = z.read(info)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, zlib.error):
            raise ListError("This file is damaged.")
        return {"kind": "typos", "pairs": _xml(data), "unclear": 0}
    if data.lstrip(b"\xef\xbb\xbf \r\n\t")[:1] == b"<":
        return {"kind": "typos", "pairs": _xml(data), "unclear": 0}
    if b"\0" in data and data[:2] not in (b"\xff\xfe", b"\xfe\xff"):
        raise ListError("This is not a text file.")
    lines = [s for s in (s.strip() for s in _text(data).splitlines()) if s and not s.startswith("#")]
    if name.lower().endswith(".dic"):
        words = [re.split(r"[/\t]", s, maxsplit=1)[0].strip() for s in (lines[1:] if lines and lines[0].isdigit() else lines)]
        return {"kind": "words", "words": [w for w in words if w]}
    pairs, unclear = [], 0
    if sum("->" in s for s in lines[:200]) * 2 > min(len(lines), 200):           # codespell: typo->fix, or typo->fix, other fix, or typo->fix, reason
        for s in lines:
            typo, _, fix = s.partition("->")
            if "," in fix:
                unclear += 1
            elif fix.strip():
                pairs.append((typo.strip(), fix.strip()))
    else:
        sep = max(("\t", ";", ",", "="), key=lambda c: (sum(c in s for s in lines[:200]), c == "\t"))
        for s in lines:
            typo, found, fix = s.partition(sep)
            typo, fix = typo.strip().strip('"'), fix.strip().strip('"')
            if found and typo and fix:
                pairs.append((typo, fix))
    if not pairs:
        raise ListError("No typos found. Each line needs the typo, a tab or a comma, and the correction.")
    return {"kind": "typos", "pairs": pairs, "unclear": unclear}


def fetch(source):
    """Download a list of SOURCES from where its makers publish it. -> as parse()."""
    req = urllib.request.Request(source["url"], headers={"User-Agent": "OpenZoomTKL-Toolbox"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read(MAX_FILE + 1)
    except OSError as e:
        raise ListError("The list could not be downloaded (%s)." % type(e).__name__)
    return parse(source["url"].rsplit("/", 1)[-1], data)


# ---------------------------------------------------------------- keys

class Layout:
    """Characters to strokes and what each stroke means for the keyboard."""
    def __init__(self, key):
        self.key = key
        self.number, self.name, text, strokes, dead = LAYOUTS[key]
        self.chars = {}                                         # character -> its stroke
        table = bytearray(256)
        for c, s in zip(text, bytes.fromhex(strokes)):
            self.chars.setdefault(c, s)
        self.chars[" "] = SPACE
        self.dead = {}                                          # combining accent -> (stroke, letters)
        for c, s in dead.items():
            if c in DEAD:
                mark, letters = DEAD[c]
                self.dead[mark] = (s, "".join(x for x in letters if x in self.chars) + ("c" if key == "us_intl" and c == "´" else ""))
        turkish = "ı" in self.chars and "İ" in self.chars
        self.lower = lambda w: (w.replace("I", "ı").replace("İ", "i") if turkish else w).lower()
        self.upper = lambda c: {"i": "İ", "ı": "I"}[c] if turkish and c in "iı" else c.upper()
        for c, s in zip(text, bytes.fromhex(strokes)):
            table[s] = self._meaning(c, s)
        table[SPACE] = table[SPACE | SHIFT] = END
        for s, _ in self.dead.values():
            table[s] = s
        self.table = bytes(table)

    def _meaning(self, c, s):
        if c in "'’":
            return APOS
        if c in ENDS:
            return END
        if c in STOPS:
            return STOP
        if not c.isalpha():
            return NOT
        low = self.lower(c)
        if low == c:
            return self.chars[c]
        small = self.chars.get(low)
        return small if small is not None and s == small | SHIFT else NOT

    def head(self):
        out = bytearray(self.table)
        dead = list(self.dead.values())[:8]
        for s, letters in dead:
            mask = 0
            for c in letters:
                mask |= 1 << (self.chars[c] & 0x3F)
            out += bytes((s,)) + mask.to_bytes(8, "little")
        return len(dead), bytes(out) + bytes(9 * (8 - len(dead)))

    def strokes(self, text):
        """What to press for `text`, None when this layout cannot type it."""
        out = bytearray()
        for c in unicodedata.normalize("NFC", text).replace("’", "'") if "’" not in self.chars else unicodedata.normalize("NFC", text):
            if c in self.chars:
                out.append(self.chars[c])
                continue
            low = self.lower(c)
            if low != c and self.upper(low) == c and low in self.chars and self.table[self.chars[low] | SHIFT] == self.chars[low]:
                out.append(self.chars[low] | SHIFT)
                continue
            parts = unicodedata.normalize("NFD", c)
            if self.key == "us_intl" and c in "çÇ":
                parts = ("c" if c == "ç" else "C") + "\u0301"
            if len(parts) == 2 and parts[1] in self.dead and self.lower(parts[0]) in self.dead[parts[1]][1] and parts[0] in self.chars:
                out += bytes((self.dead[parts[1]][0], self.chars[parts[0]]))
            elif self.key == "us_intl" and c in "'\"":           # accent key, then Space
                out += bytes((self.dead["\u0301" if c == "'" else "\u0308"][0], SPACE))
            else:
                return None
        return bytes(out)

    def typo(self, word):
        """The strokes a word is looked up by, None when it is no single word or cannot be typed here."""
        s = self.strokes(self.lower(word))
        if not s or len(s) > WORD or self.table[s[0]] == APOS or any(self.table[x] in (NOT, END, STOP) for x in s):
            return None
        return s


def pack(kind, layout, pairs):
    """The list as the keyboard keeps it. pairs: {typo strokes: new strokes}."""
    dead, head = layout.head()
    index, body, last = [], bytearray(), b""
    for n, typo in enumerate(sorted(pairs)):
        fix = pairs[typo]
        same = 0
        if n % BLOCK == 0:
            index.append(len(body))
        else:
            while same < min(len(typo), len(last)) and typo[same] == last[same]:
                same += 1
        keep = 0
        while keep < min(len(typo), len(fix)) and typo[keep] == fix[keep]:
            keep += 1
        body += bytes((same, len(typo) - same, keep, len(fix) - keep)) + typo[same:] + fix[keep:]
        last = typo
    rest = struct.pack("<HH", len(pairs), len(index)) + head + struct.pack("<%dH" % len(index), *index) + body if len(body) < 65536 else b"\xff" * 100_000
    front = bytes((1, kind, layout.number, dead)) + struct.pack("<I", 16 + len(rest))
    return b"OZAC" + front + struct.pack("<I", zlib.crc32(rest, zlib.crc32(front))) + rest


def crc_of(blob):
    return struct.unpack_from("<I", blob, 12)[0] if blob else 0


# ---------------------------------------------------------------- choosing

def _score(typo, fix, variants):
    """Which entries to take when not all fit. Nobody publishes how often each typo is made, so this is a guess: words with many known
    misspellings, slips of the fingers (two letters swapped, one left out or doubled) and short words come first."""
    if len(typo) == len(fix):
        d = [i for i in range(len(fix)) if typo[i] != fix[i]]
        slip = 3 if len(d) == 2 and d[1] == d[0] + 1 and typo[d[0]] == fix[d[1]] and typo[d[1]] == fix[d[0]] else 1 if len(d) == 1 else 0
    else:
        slip = 2 if abs(len(typo) - len(fix)) == 1 else 0
    return 2 * min(variants, 12) + 4 * slip - 1.5 * len(fix)


def build_lists(layout, lists, real=(), room=28 * SECTOR):
    """The word lists together. lists: [(id, pairs)], the first wins when two disagree. real: words that must never be corrected.
    -> (blob, {id: {"taken", "room", "typing", "words"}}): taken, and left out because full / not typable on this layout / not a plain
    typo of one word, a real word, or in an earlier list."""
    real = {w for w in real if w == layout.lower(w)}              # "Monday" is a word, "monday" is not
    for _, pairs in lists:
        real.update(w for _, fix in pairs for w in fix.split() if w == layout.lower(w))
    seen, ranked, stats = set(), [], {}
    for key, pairs in lists:
        st = stats[key] = {"taken": 0, "room": 0, "typing": 0, "words": 0}
        variants = collections.Counter(layout.lower(f) for _, f in pairs)
        good = []
        for typo, fix in pairs:
            low = layout.lower(typo)
            if len(low) < 2 or not all(c.isalpha() or c in "'’" for c in low) or low[0] in "'’" or low in real or typo == fix:
                st["words"] += 1
                continue
            t, f = layout.typo(typo), layout.strokes(fix)
            if t is None or f is None or len(f) > NEW:
                st["typing"] += 1
            elif t in seen:
                st["words"] += 1
            else:
                seen.add(t)
                good.append((_score(low, layout.lower(fix), variants[layout.lower(fix)]), t, f))
        good.sort(key=lambda x: (-x[0], x[1]))
        ranked.append((key, good))
    order = []                                                  # one of each list in turn: a small list is taken whole
    for i in range(max((len(g) for _, g in ranked), default=0)):
        order += [(key, g[i][1], g[i][2]) for key, g in ranked if i < len(g)]
    lo, hi = 0, min(len(order), room // 5)
    fits = lambda n: len(pack(LISTS, layout, {t: f for _, t, f in order[:n]})) <= room
    if fits(hi):
        lo = hi
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if fits(mid) else (lo, mid)
    for i, (key, _, _) in enumerate(order):
        stats[key]["taken" if i < lo else "room"] += 1
    return pack(LISTS, layout, {t: f for _, t, f in order[:lo]}), stats


def check_own(layout, typo, fix):
    """"" when this own entry works on the layout, else why not."""
    if layout.typo(typo) is None:
        return "The left side must be one word of letters, at most %d, that this layout can type." % WORD
    s = layout.strokes(fix)
    if not s:
        return "This keyboard layout cannot type the right side."
    return "" if len(s) <= NEW else "The right side is too long: at most %d characters." % NEW


def build_own(layout, own, keep=(), room=4 * SECTOR):
    """Own words and words to leave alone. -> (blob, how many entries this layout cannot type). Raises ListError when they do not fit."""
    out, bad = {}, 0
    for typo, fix in own:
        if check_own(layout, typo, fix):
            bad += 1
        else:
            out[layout.typo(typo)] = layout.strokes(fix)
    for w in keep:
        t = layout.typo(w)
        if t is None:
            bad += 1
        else:
            out[t] = t
    blob = pack(OWN, layout, out)
    if len(blob) > room:
        raise ListError("Your own words do not fit into the keyboard. Remove some, or shorten the long ones.")
    return blob, bad


# ---------------------------------------------------------------- what this PC keeps

def folder():
    return os.path.join(os.path.dirname(settings.path()), "autocorrect")


_BLANK = {"layout": "us", "lists": [], "own": [], "keep": [], "programs": [], "passwords": True}
_LOCK = threading.RLock()


def _good(d):
    """Only what belongs there, whatever the file holds."""
    d = d if isinstance(d, dict) else {}
    words = lambda v: [w for w in v if isinstance(w, str) and 0 < len(w) <= 200] if isinstance(v, list) else []
    out = dict(_BLANK, layout=d.get("layout") if d.get("layout") in LAYOUTS else "us", keep=words(d.get("keep")), programs=words(d.get("programs")),
               passwords=d.get("passwords") is not False)
    out["own"] = [list(p) for p in d.get("own", []) if isinstance(p, (list, tuple)) and len(p) == 2 and len(words(list(p))) == 2] if isinstance(d.get("own"), list) else []
    out["lists"] = [{"id": e["id"], "name": str(e.get("name", ""))[:80], "licence": str(e.get("licence", ""))[:80], "by": str(e.get("by", ""))[:80], "kind": "words" if e.get("kind") == "words" else "typos",
                     "unclear": e["unclear"] if isinstance(e.get("unclear"), int) else 0, "on": e.get("on") is not False}
                    for e in (d.get("lists") if isinstance(d.get("lists"), list) else []) if isinstance(e, dict) and isinstance(e.get("id"), str) and re.fullmatch(r"[a-z0-9-]{1,40}", e["id"])]
    return out


def _read(name):
    """What is in a file of ours. Raises OSError or ValueError. Windows may refuse for a moment, while something else has the file."""
    with _LOCK:
        for n in range(settings.TRIES, 0, -1):
            try:
                with open(os.path.join(folder(), name), encoding="utf-8") as f:
                    return json.load(f)
            except FileNotFoundError:
                raise
            except OSError:
                if n == 1:
                    raise
                time.sleep(settings.WAIT_S)


_unread = False                                                 # words.json is there but could not be read: save() keeps it under another name


def load():
    global _unread
    _unread = False
    try:
        return _good(_read("words.json"))
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        _unread = True
    return _good({"layout": guess_layout()})


def _write(name, text):
    os.makedirs(folder(), exist_ok=True)
    p = os.path.join(folder(), name)
    with _LOCK:
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(p + ".tmp", p)


def save(d):
    global _unread
    if _unread:                                                 # own words typed over months are not thrown away for a new, empty list
        try:
            os.replace(os.path.join(folder(), "words.json"), os.path.join(folder(), "words-old.json"))
        except FileNotFoundError:
            pass
        _unread = False
    _write("words.json", json.dumps(_good(d), ensure_ascii=False, indent=1))


def list_read(key):
    """The pairs, or the words, of a list kept on this PC."""
    try:
        v = _read(key + ".json")
        return [tuple(x) if isinstance(x, list) else x for x in v] if isinstance(v, list) else []
    except (OSError, ValueError):
        return []


def list_add(d, key, name, found, by="", licence=""):
    """Keep a list that parse() or fetch() gave. The one with this id is replaced."""
    _write(key + ".json", json.dumps(found.get("pairs") or found.get("words"), ensure_ascii=False))
    entry = {"id": key, "name": name, "by": by, "licence": licence, "kind": found["kind"], "unclear": found.get("unclear", 0), "on": True}
    at = next((i for i, e in enumerate(d["lists"]) if e["id"] == key), None)
    if at is None:
        d["lists"].append(entry)
    else:
        d["lists"][at] = entry


def list_remove(d, key):
    d["lists"] = [e for e in d["lists"] if e["id"] != key]
    try:
        os.remove(os.path.join(folder(), key + ".json"))
    except OSError:
        pass


def build(d, list_room=28 * SECTOR, own_room=4 * SECTOR):
    """Everything for the keyboard. -> (lists blob, own blob, {list id: counts}, own entries this layout cannot type)"""
    layout = Layout(d["layout"])
    on = [e for e in d["lists"] if e["on"]]
    real = [w for e in on if e["kind"] == "words" for w in list_read(e["id"])]
    own, bad = build_own(layout, d["own"], d["keep"], own_room)
    lists, stats = build_lists(layout, [(e["id"], list_read(e["id"])) for e in on if e["kind"] == "typos"], real, list_room)
    return lists, own, stats, bad


# ---------------------------------------------------------------- own words as a file

def export_own(d):
    return json.dumps({"format": "openzoom-autocorrect", "version": 1, "layout": d["layout"], "own": d["own"], "keep": d["keep"]}, ensure_ascii=False, indent=1)


def import_own(d, name, data):
    """Add the words of an exported file, or of any typo list parse() reads. An entry for the same typo is replaced. -> how many."""
    new = None
    if data.lstrip(b"\xef\xbb\xbf \r\n\t")[:1] == b"{":
        try:
            new = json.loads(_text(data))
        except ValueError:
            pass
        if not isinstance(new, dict) or new.get("format") != "openzoom-autocorrect" or new.get("version") != 1:
            raise ListError("This file holds no words exported by OpenZoom.")
        new = _good(new)
        own, keep = new["own"], new["keep"]
    else:
        found = parse(name, data)
        if found["kind"] != "typos":
            raise ListError("This is a word list without corrections. Add it under Word lists instead.")
        own, keep = found["pairs"], []
        if len(own) > 1000:
            raise ListError("This list is too long for own words. Add it under Word lists instead.")
    have = {t.lower(): [t, f] for t, f in d["own"]}
    have.update({t.lower(): [t, f] for t, f in own})
    d["own"] = sorted(have.values(), key=lambda p: p[0].lower())
    d["keep"] = sorted(set(d["keep"]) | set(keep), key=str.lower)
    return len(own) + len(keep)


# ---------------------------------------------------------------- the layout Windows uses

_WINDOWS = {0x0409: "us", 0x0809: "uk", 0x0407: "de", 0x0C07: "de", 0x0807: "ch_de", 0x100C: "ch_fr", 0x040C: "fr", 0x080C: "be", 0x0813: "be", 0x0C0C: "ca_fr", 0x1009: "ca_fr", 0x040A: "es",
            0x0C0A: "es", 0x080A: "latam", 0x0816: "pt", 0x0416: "br", 0x0410: "it", 0x0406: "da", 0x0414: "no", 0x041D: "sv", 0x040B: "sv", 0x040F: "is", 0x0415: "pl", 0x0405: "cs",
            0x041B: "sk", 0x040E: "hu", 0x0418: "ro", 0x041A: "hr", 0x0424: "hr", 0x041F: "tr", 0x0425: "et", 0x0419: "ru", 0x0422: "uk_ua", 0x0408: "el"}


def guess_layout():
    """The layout this PC seems to use; the user can choose another."""
    if os.name != "nt":
        return "us"
    try:
        import ctypes
        get = ctypes.windll.user32.GetKeyboardLayout
        get.restype = ctypes.c_void_p
        h = (get(0) or 0) >> 16 & 0xFFFF                          # the layout itself; 0xF... are variants with a number of their own
        return "us_intl" if h == 0xF001 else _WINDOWS.get(h, "us")
    except Exception:
        return "us"
