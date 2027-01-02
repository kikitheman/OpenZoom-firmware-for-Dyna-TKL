"""ble_feed against a fake link: nothing is resent unchanged, weather waits an hour, other commands are left out."""
from openzoom_app import ble_feed as F, ble_link as B, screenfeed, screenextras as X, screentheme as T


class Fake(B.BleLink):
    def __init__(self):
        self._have, self.out = {}, []

    async def connect(self):
        pass

    async def negotiate(self):
        pass

    async def close(self):
        pass

    async def set_time(self, dt=None):
        pass

    async def request(self, cmd, payload=b"", timeout=3.0):
        self.out.append((cmd, payload))
        return 0, b""


def slots(sent):
    return [s for cmd, p in sent if cmd == 0x70 for s in range(p[1], p[1] + p[2])]


def test_only_changes_go_out_and_weather_hourly():
    link = Fake()
    radio = F.Radio(lambda: link)
    cpu, wx = T.SLOTS["cpu_load"], T.SLOTS["wx_temp"]
    radio.send(screenfeed.value_frames({cpu: 10, wx: 3}))
    assert cpu in slots(link.out) and wx in slots(link.out)
    link.out.clear()
    radio.send(screenfeed.value_frames({cpu: 10, wx: 3}))
    assert link.out == []
    radio.send(screenfeed.value_frames({cpu: 20, wx: 4}))
    assert cpu in slots(link.out) and wx not in slots(link.out)


def test_banners_always_go_and_what_the_radio_refuses_stays_home():
    link = Fake()
    radio = F.Radio(lambda: link)
    radio.send([X.toast_frame("hi"), X.toast_frame("hi"), X.countdown_frame(60)])
    assert [c for c, _ in link.out] == [0x72, 0x72]


def test_live_feed_cover_and_pages_go_over_the_radio(monkeypatch):
    """The sender's cover / page / read must reach the radio link when there is no cable (they once raised NameError)."""
    from openzoom_app import ble_feed, oza, screenfeed
    monkeypatch.setattr(ble_feed, "fallback", lambda: True)
    seen = []
    for name in ("put_cover", "put_page", "put_notifications"):
        monkeypatch.setattr(oza, name, lambda link, *a, **k: seen.append(link) or True)
    send = screenfeed.usb_sender()
    assert send.cover((1, b"x")) and send.page(0x7A, b"x") and send.read([b"x"], 0)
    assert seen == [ble_feed.screen] * 3


def test_time_sync_uses_the_open_link():
    from openzoom_app import ble_feed
    import datetime
    seen = []

    class Link:
        async def set_time(self, dt=None):
            seen.append(dt)
            return 0

        async def close(self):
            pass

    r = ble_feed.Radio(make_link=lambda: None)
    r.link, r._timed = Link(), 1e12
    now = datetime.datetime(2026, 1, 2, 3, 4, 5)
    r.sync_time(now)
    assert seen == [now]
    r.close()


def test_a_connection_that_was_not_finished_is_closed():
    """The screen takes one connection only: one left open by a failed handshake kept every later try away."""
    import pytest
    from openzoom_app import oza
    closed = []

    class Half(Fake):
        async def negotiate(self):
            raise B.LinkError("no answer")

        async def close(self):
            closed.append(1)
    radio = F.Radio(Half)
    with pytest.raises(oza.OzaError):
        radio.send(screenfeed.value_frames({0: 1}))
    assert closed == [1] and radio.link is None


def test_an_answer_to_another_question_is_asked_for_again(monkeypatch):
    from openzoom_app import via as V
    answers = []

    def call(cmd, payload, timeout=3.0):
        answers.append(payload)
        d = bytearray(payload[1:])
        if len(answers) == 1:
            d[2] = 9                                        # the answer for another key, late
        d[4:6] = b"\x00\x04"
        return 0, bytes(d)
    monkeypatch.setattr(F.radio, "call", call)
    assert V.Via(F.ViaOverRadio()).get_keycode(1, 2, 3) == 4 and len(answers) == 2


def test_threads_that_start_together_share_one_loop(monkeypatch):
    import asyncio
    import threading
    import time
    made, real = [], asyncio.new_event_loop

    def slow():
        time.sleep(0.05)
        made.append(real())
        return made[-1]
    monkeypatch.setattr(asyncio, "new_event_loop", slow)
    radio = F.Radio(Fake)
    ts = [threading.Thread(target=lambda: radio.send(screenfeed.value_frames({0: 1}))) for _ in range(4)]
    [t.start() for t in ts], [t.join(10) for t in ts]
    assert len(made) == 1


def test_a_command_that_never_got_its_turn_is_dropped():
    import asyncio, threading, time
    from openzoom_app import ble_feed, oza
    ran = []

    class Link:
        errors = []

        async def connect(self): pass
        async def negotiate(self): pass
        async def set_time(self, dt=None): return 0
        async def close(self): pass

    r, hold = ble_feed.Radio(Link), threading.Event()

    async def long_upload(link):
        while not hold.is_set():
            await asyncio.sleep(0.01)

    async def command(link):
        ran.append(1)
    first = r._submit(r._job(long_upload))
    try:
        r._wait(command, 0.2)
        assert False, "no error"
    except oza.OzaError:
        pass
    hold.set()
    first.result(5)
    time.sleep(0.2)
    assert not ran
    r.close()
