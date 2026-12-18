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
