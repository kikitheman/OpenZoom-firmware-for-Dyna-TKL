"""Reading the notifications on the screen: the firmware's own code (notif_read.h, built for the PC) against the app's sender."""
import os
import struct
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))

from openzoom_app import oza, screenfeed, screentheme as T  # noqa: E402
from test_screentheme import SPECTRUM_PAGE, _plain_theme, c_picture, c_renderer  # noqa: E402,F401

ITEMS = [("WhatsApp", "Anna", "Are you coming tonight? We start at eight."), ("Slack", "Max", "word " * 90), ("Outlook", "", "")]


class Screen:
    """oza.UsbLink as far as put_notifications needs it, with the firmware's code behind it."""

    def __init__(self, exe, env):
        self.p = subprocess.Popen([exe], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.sent, self.lose = 0, set()

    def do(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()
        self.status, self.value, self.at, self.count, self.redraw, self.frozen = map(int, self.p.stdout.readline().split())
        return self.at

    def request(self, cmd, payload, timeout=1):
        assert cmd == 0x7C and len(payload) <= 453
        self.sent += len(payload) > 8
        if self.sent in self.lose and len(payload) > 8:
            self.lose.discard(self.sent)
            return None
        self.do("c " + payload.hex())
        return bytes((0xFE, self.status)) + struct.pack("<I", self.value)


@pytest.fixture(scope="module")
def build(tmp_path_factory):
    from test_screenbright import _gcc
    gcc = _gcc()
    if not gcc:
        pytest.skip("no host C compiler")
    exe = str(tmp_path_factory.mktemp("nt") / "notif_host.exe")
    env = dict(os.environ, PATH=os.path.dirname(gcc) + os.pathsep + os.environ.get("PATH", ""))
    src = os.path.join(HERE, "..", "..", "firmware", "screen", "app", "test", "notif_host.c")
    subprocess.run([gcc, "-O1", "-Wall", "-Wextra", "-Werror", "-o", exe, src], check=True, env=env)
    return exe, env


@pytest.fixture
def screen(build):
    s = Screen(*build)
    yield s
    s.p.stdin.close()
    s.p.wait(5)
    s.p.stdout.close()


def pages(items):
    return [img for _, img in T.notification_pages({"nt_show": 2}, items)]


def test_keys_go_through_the_notifications(screen):
    three = pages([("A", "", ""), ("B", "", ""), ("C", "", "")])
    assert screen.do("k 3") == 0                                # nothing to read yet
    assert oza.put_notifications(screen, three) and screen.count == 3 and screen.sent == 3
    assert oza.put_notifications(screen, three) and screen.sent == 3          # already there
    assert screen.do("k 2") == 0 and not screen.redraw          # not reading: the key changes the page
    assert [screen.do("k %d" % k) for k in (3, 2, 2, 2, 1, 1, 4)] == [1, 2, 3, 1, 3, 2, 0]
    screen.do("k 3")
    assert screen.do("t 59000") == 1 and screen.do("k 2") == 2 and screen.do("t 59000") == 2
    assert screen.do("t 1500") == 0 and screen.redraw           # a minute without a key


def test_a_new_message_does_not_move_the_reader(screen):
    old = [("B", "x", "1"), ("C", "x", "2")]
    oza.put_notifications(screen, pages(old))
    screen.do("k 3"), screen.do("k 2")
    assert oza.put_notifications(screen, pages([("A", "n", "0")] + old), new=1) and screen.at == 3 and screen.count == 3
    assert oza.put_notifications(screen, pages(old[1:]), new=-2) and screen.at == 1 and screen.count == 1
    assert oza.put_notifications(screen, []) and (screen.at, screen.count) == (0, 0) and screen.redraw


def test_lost_pages_and_a_set_that_never_completes(screen):
    screen.lose = {2}
    assert oza.put_notifications(screen, pages(ITEMS)) and screen.count == len(pages(ITEMS))
    screen.do("k 3")
    screen.request(0x7C, b"\0\0" + pages(ITEMS)[0])             # a new set starts, the PC goes away
    assert screen.frozen and screen.at == 0 and screen.count == 0
    assert screen.do("k 3") == 0
    screen.do("t 3100")
    assert not screen.frozen and screen.redraw
    screen.request(0x7C, b"\0\x05" + pages(ITEMS)[0])
    assert screen.status == 2                                   # not in order
    screen.request(0x7C, b"\0\xff\x01\0\0\0\0\1")
    assert screen.status == 4 and screen.count == 0


def test_pages_of_long_messages(c_renderer, tmp_path):  # noqa: F811
    got = T.notification_pages({"nt_show": 2}, ITEMS)
    which = [i for i, _ in got]
    assert which == [0] + [1] * (len(got) - 2) + [2] and which.count(1) >= 3
    text = " ".join(w.text.replace("\n", " ") for i, img in got if i == 1 for w in T.parse(img)[2] if w.type == T.T_PARA)
    assert text.split() == ["word"] * 90                        # nothing of it is missing
    many = T.notification_pages({"nt_show": 2}, [("An App With A Long Name", "Somebody with a long name", "x" * 4000)] * 40)
    assert len(many) == T.NOTIF_PAGES
    assert [i for i, _ in T.notification_pages({"nt_show": 2}, [ITEMS[1]] * 18)] == list(range(18))     # each gets a page
    assert T.notification_pages({"nt_show": 0}, ITEMS) == [] == T.notification_pages({"nt_show": 2}, [])
    for _, img in got + many[-2:]:
        assert len(img) <= T.PC_PAGE_MAX
        letters = T.system_font({})
        for w in T.parse(img)[2]:
            if w.type in (T.T_TEXT, T.T_PARA):
                rows = w.text.split("\n")
                assert all(letters.width(r, w.font, w.scale) <= (w.x if w.align == T.RIGHT else 320 - w.x) for r in rows)
                assert w.y + (len(rows) - 1) * (w.h if w.type == T.T_PARA else 0) + letters.height(w.font, w.scale, rows[0]) <= 172
        (tmp_path / "nt.ozt").write_bytes(img)
        page = SPECTRUM_PAGE - 4
        c = c_picture(c_renderer, tmp_path, _plain_theme(), T.State(), page, mask=0x7F, extra_env={"TH_NOTIF": str(tmp_path / "nt.ozt")})
        assert c == list(T.render(_plain_theme(), T.State(), page, mask=0x7F, notif=img))


def test_the_apps_own_chain_brings_the_messages_to_the_screen(screen, monkeypatch):
    """usb_sender, the brightness wrapper, the collector and the feeder as the Theme tab puts them together."""
    from types import SimpleNamespace
    from openzoom_app import hid, screenbright, screenextras as X
    o = {"nt_show": 2, "nt_hide": ""}
    src = X.PaneSource(spawn=lambda: None)
    src.options, src.list = (lambda: o), list(ITEMS)
    monkeypatch.setattr(hid, "find_raw_path", lambda: "x")
    monkeypatch.setattr(hid, "Transport", lambda p: SimpleNamespace(close=lambda: None))
    monkeypatch.setattr(oza, "UsbLink", lambda t: screen)
    monkeypatch.setattr(oza, "is_openzoom_screen", lambda link: True)
    monkeypatch.setattr(oza.FastLink, "tick", lambda self, link: True)
    collector = screenfeed.Collector.__new__(screenfeed.Collector)
    collector.extras = [src]
    f = screenfeed.Feeder(collector, screenbright.BrightnessSync().wrap(screenfeed.usb_sender()))
    f._read()
    assert screen.count == len(pages(ITEMS)) and screen.do("k 3") == 1


def test_feeder_tells_how_many_are_new():
    calls = []

    class Collector:
        def reading(self):
            return self.now
    c = Collector()
    send = lambda frames: None                                  # noqa: E731
    send.read = lambda imgs, new: calls.append((len(imgs), new)) or True
    f = screenfeed.Feeder(c, send)
    for c.now in ([("b", b"1"), ("c", b"2")], [("b", b"1"), ("c", b"2")], [("a", b"0"), ("b", b"1"), ("c", b"2")], [("c", b"2")], []):
        f._read()
    assert calls == [(2, 0), (3, 1), (1, -2), (0, 0)]


def test_notifications_show_sender_and_message_by_default():
    assert T.DEFAULT_OPTIONS["nt_show"] == T.NOTIF_MESSAGE
    assert T.notification_pages({}, ITEMS)                 # with no saved choice, Fn+Enter has pages to read


def test_a_new_notification_becomes_a_banner_only_when_asked_for():
    """x_notif_banner: the notifications already there are not announced; a new one is, with sender and message, once."""
    from openzoom_app import screenextras as X
    o = {"nt_show": 2, "nt_hide": "", "x_notif_banner": False}
    src = X.PaneSource(spawn=lambda: None)
    src.options = lambda: o
    src.list = [("Mail", "Ann", "Lunch?")]
    assert src.banners() == []                                    # option off
    o["x_notif_banner"] = True
    assert src.banners() == []                                    # switched on: what is there stays quiet
    src.list = [("Chat", "Bob", "Hello there")] + src.list
    got = src.banners()
    assert got == [X.toast_frame("Bob: Hello there", 5)]
    assert src.banners() == []                                    # once
    src.list = [("Chat", "Bob", "Hello there")] + src.list        # the same text arrives again: counts as new
    assert len(src.banners()) == 1
    o["nt_show"] = 0                                              # app only: nothing but the app name leaves the PC
    src.list = [("Files", "Cat", "Secret text")] + src.list
    assert src.banners() == []                                    # the option changed what an item is: just remembered
    src.list = [("News", "Dan", "Secret text 2")] + src.list
    assert src.banners() == [X.toast_frame("News", 5)]


def test_the_feeder_sends_banners_at_once():
    from openzoom_app import screenfeed as F
    class Collector:
        def values(self):
            return {}
        def banners(self):
            return [b"BANNER"]
    sent = []
    f = F.Feeder(Collector(), lambda frames: sent.append(list(frames)), sleep=lambda s: f.stop())
    f.run()
    assert any(b"BANNER" in fr for fr in sent)
