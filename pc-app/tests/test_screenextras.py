from openzoom_app import screenextras as X, screenfeed as F, screentheme as T
from openzoom_app.weather import screen_frame

S = T.SLOTS


def test_badge_titles():
    assert X.parse_badge("(3) Discord | General") == (3, "Discord")
    assert X.parse_badge("Inbox (12) - Gmail") == (12, "Gmail")
    assert X.parse_badge("[5] Slack | team") == (5, "Slack")
    assert X.parse_badge("Notepad") is None
    assert X.parse_badge("Release notes (2020)") is None or X.parse_badge("Release notes (2020)")[0] < 1000


def test_notification_source_counts_and_latest():
    titles = [["(2) Discord", "Notepad"], ["(5) Discord", "Inbox (3) - Gmail"]]
    clock = [0.0]
    src = X.NotificationSource(titles=lambda: titles.pop(0), clock=lambda: clock[0])
    src.poll()
    assert src.values() == {S["notif_count"]: 2}
    clock[0] = 10
    src.poll()
    assert src.total() == 8 and src.latest in ("Discord +3", "Gmail +3")
    assert "5 Discord" in src.strings()[T.STR_NOTIF_SUM]


def test_weather_source_slots_and_strings():
    def fetch(url):
        if "geocoding" in url:
            return {"results": [{"name": "Paris", "latitude": 48.8, "longitude": 2.3}]}
        return {"current": {"temperature_2m": 12.4, "apparent_temperature": 10.1, "relative_humidity_2m": 71, "wind_speed_10m": 14.6, "weather_code": 61},
                "daily": {"temperature_2m_max": [15.2], "temperature_2m_min": [7.9]}}
    w = X.WeatherSource(lambda: "Paris", fetch=fetch)
    w.poll(sync=True)
    assert w.values() == {S["wx_temp"]: 12, S["wx_hi"]: 15, S["wx_lo"]: 8, S["wx_hum"]: 71, S["wx_wind"]: 15, S["wx_feels"]: 10,
                          S["wx_code"]: T.WX_ICONS.index("rain") + 1}
    assert w.strings()[T.STR_WEATHER] == "Paris"                # the icon shows the condition
    w.poll(sync=True)                                    # not again within 15 minutes
    assert w.error == ""


def test_weather_for_another_city_at_once_and_again_soon_after_a_failure():
    asked, now, city = [], [1000.0], ["Paris"]

    def fetch(url):
        asked.append(url)
        raise X.WeatherError("no network")
    w = X.WeatherSource(lambda: city[0], fetch=fetch, clock=lambda: now[0])
    w.poll(sync=True)
    now[0] += 30
    w.poll(sync=True)
    assert len(asked) == 1
    now[0] += 31
    w.poll(sync=True)
    assert len(asked) == 2
    w.error, city[0] = "", "Ro"
    w.poll(sync=True)                                    # still being typed
    city[0] = "Rome"
    w.poll(sync=True)
    assert len(asked) == 2
    w.poll(sync=True)
    assert len(asked) == 3 and "Rome" in asked[-1]


def test_media_parse_and_source():
    assert X.parse_media('{"artist":"A","title":"B","pos":5,"len":100,"playing":true}')["len"] == 100
    assert X.parse_media("{}") is None and X.parse_media("garbage") is None
    m = X.MediaSource(spawn=lambda: None)
    m.info = X.parse_media('{"artist":"A","title":"B","pos":25,"len":100,"playing":false}')
    m.track.feed(m.info)
    assert m.values()[S["media_progress"]] == 25
    assert m.strings() == {T.STR_MEDIA: "(paused) A - B", T.STR_ARTIST: "A", T.STR_TITLE: "B"}
    m.info = None
    assert m.values() == {} and m.strings() == {T.STR_MEDIA: "", T.STR_ARTIST: "", T.STR_TITLE: "Nothing playing"}


def test_command_frames():
    assert X.timer_frame(X.TIMER_POMODORO, 25, 5) == screen_frame(0x73, bytes((0, 4, 25, 5)))
    assert X.countdown_frame(300) == screen_frame(0x73, bytes((0, 3, 1, 44)))
    assert X.toast_frame("Hi", 5) == screen_frame(0x72, bytes((0, 5)) + b"Hi")
    assert X.pages_frame(0x1F, 2) == screen_frame(0x74, bytes((0, 0x1F, 2)))


def test_collector_merges_extras_and_survives_a_broken_one():
    class Bad:
        def poll(self): raise RuntimeError("x")
    class Good:
        def poll(self): pass
        def values(self): return {S["wx_temp"]: 3}
        def strings(self): return {1: "Hi"}
    c = F.Collector(monitor=None, ps=None, smi=lambda: None, ping=lambda h: None, gpu_counter=False)
    c.extras = [Bad(), Good()]
    assert c.values()[S["wx_temp"]] == 3 and c.strings() == {1: "Hi"}


def test_colour_to_lighting_hue_and_saturation():
    assert X.colour_to_hs("#ff0000") == (0, 255)
    assert X.colour_to_hs("#00ff00") == (85, 255)
    assert X.colour_to_hs("#0000ff") == (170, 255)
    assert X.colour_to_hs("#ffffff")[1] == 0


def test_album_art_frames():
    import io
    from PIL import Image
    im = Image.new("RGB", (200, 100), (255, 0, 0))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    fr = X.art_frames(buf.getvalue())
    assert len(fr) == 22                                     # 64 rows, 3 a frame
    assert fr[0][1] == 0x76
    n = (fr[0][2] << 8) | fr[0][3]
    assert n == 7 + 2 * 64 * 3
    assert fr[0][4:4 + 7] == bytes((0, 0, 248, 0, 40, 64, 3))
    assert fr[0][4 + 7:4 + 9] == bytes((0xF8, 0x00))         # red as RGB565
    assert X.art_frames(b"not a picture") == []


def test_media_source_hands_out_art_frames_once_per_picture():
    import base64
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (0, 255, 0)).save(buf, "PNG")
    m = X.MediaSource(spawn=lambda: None)
    m.art = base64.b64encode(buf.getvalue()).decode()
    first = m.frames()
    assert len(first) == 22 and m.frames() is first
    m.art = ""
    assert m.frames() == []


def test_screen_text_uses_letters_the_screen_has():
    assert X.screen_text("Sigur R\u00f3s \u2013 Sv\u00edtur") == "Sigur Ros - Svitur"
    assert X.screen_text("Furrows (\u0411\u043e\u0440\u043e\u0437\u043d\u0438)") == "Furrows (Borozny)"
    assert X.screen_text("Song (\u65e5\u672c)") == "Song"


def test_weather_icons_for_day_and_night():
    n = lambda code, day=True: (T.WX_ICONS[T.weather_icon(code, day) - 1] if T.weather_icon(code, day) else "")
    assert [n(0), n(0, False), n(3), n(48), n(61), n(86), n(81, False), n(96), n(42)] == \
        ["clear", "clear_night", "overcast", "fog", "rain", "snow", "showers_night", "thunder", ""]
    from openzoom_app.weather import WMO_TEXT
    assert all(T.weather_icon(c) for c in WMO_TEXT)                   # every condition the app knows has an icon


def test_pages_frame_with_spectrum_colours():
    f = X.pages_frame(0x7F, 2, ("#0000ff", "#00ffff", "#ffffff"))
    assert f == screen_frame(0x74, bytes((0, 0x7F, 2, 0x00, 0x1F, 0x07, 0xFF, 0xFF, 0xFF, 0)))       # the last byte: pages 7 to 9
    assert X.pages_frame(1, 0, ("#000000",) * 3) == screen_frame(0x74, bytes((0, 1, 0)) + b"\0\1" * 3 + b"\0")
    assert X.pages_frame(0x3FF, 0) == screen_frame(0x74, bytes((0, 0x7F, 0, 7)))               # pages 7 to 9 alone: byte 3
    for menu, high in ((None, 7), ((0, 0), 0x0F), ((1, 0), 0x1F), ((0, 1), 0x2F), ((1, 4), 0x9F)):                                       # the page menu: bit 3 it is given, bit 4 the knob, bits 5 to 7 the signs
        assert X.pages_frame(0x3FF, 0, ("#0000ff",) * 3, menu)[-2] == high
    for look in (0, 1, 2):                                                # the look of the pages: a byte more, only after the menu's
        f = X.pages_frame(0x3FF, 0, ("#0000ff",) * 3, (1, 4), look)
        assert f[-3:-1] == bytes((0x9F, 0x80 | look)) and X.pages_frame(0x3FF, 0, None, None, look) == X.pages_frame(0x3FF, 0)
    assert X.pages_frame(0x3FF, 0, ("#0000ff",) * 3) == screen_frame(0x74, bytes((0, 0x7F, 0)) + b"\x00\x1f" * 3 + b"\x07")


def test_media_helper_restarts_after_it_ended_but_not_after_close():
    class P:
        def __init__(self): self.stdout, self.code = iter(()), None
        def poll(self): return self.code
        def terminate(self): self.code = 1
    made = []
    m = X.MediaSource(spawn=lambda: made.append(P()) or made[-1])
    m.start(); m.start()
    assert len(made) == 1
    made[0].code = 1                                      # ended by itself
    m.start()
    assert len(made) == 1                                 # not at once
    m._tried = -1e9
    m.start()
    assert len(made) == 2
    m.close(); m.start()
    assert len(made) == 2


def _media(pos, upd, playing=True, title="B", length=200):
    import json
    return X.parse_media(json.dumps({"artist": "A", "title": title, "pos": pos, "len": length, "playing": playing, "upd": upd}))


def test_track_clock_runs_between_the_players_reports():
    t = [100.0]
    c = X.TrackClock(clock=lambda: t[0], wall=lambda: 1000.0 + t[0])
    c.feed(_media(10, 1095.0))                            # reported 5 s ago at 0:10
    assert c.now() == 15
    t[0] += 3
    c.feed(_media(10, 1095.0))                            # the same old report: runs on
    assert c.now() == 18
    c.feed(_media(10, 1095.0, playing=False))             # paused without a new report
    t[0] += 60
    c.feed(_media(10, 1095.0, playing=True))              # resumed: the pause does not count
    assert c.now() == 18
    t[0] += 1
    c.feed(_media(90, 1000.0 + t[0]))                     # seek
    assert c.now() == 90
    c.feed(_media(90, 1000.0 + t[0], title="C"))          # next track, position not reported yet
    t[0] += 2
    assert c.now() == 2


def test_track_clock_with_a_player_that_gives_no_report_time():
    t = [0.0]
    c = X.TrackClock(clock=lambda: t[0], wall=lambda: 5000.0)
    c.feed(_media(0, -11644473600))                       # year 1601
    t[0] += 7
    c.feed(_media(0, -11644473600))
    assert c.now() == 7


def test_media_values_have_the_time_left():
    m = X.MediaSource(spawn=lambda: None)
    m.info = _media(50, 0, playing=False)
    m.track.feed(m.info)
    S = T.SLOTS
    assert m.values() == {S["media_pos"]: 50, S["media_len"]: 200, S["media_progress"]: 25, S["media_left"]: -150}


class CoverScreen:
    """The screen's side of commands 0x78 F8-FA and 0x79 (screen.c), with frames that can get lost."""
    def __init__(self, can=True, lose=0):
        self.ram, self.id, self.can, self.lose, self.writes = bytearray(b"\xAA" * (512 + T.COVER ** 2)), 0, can, lose, 0

    def send(self, f):
        assert f[1] == 0x79
        self.writes += 1
        if self.lose:
            self.lose -= 1
            return
        p = f[4:-1]
        o = 2 * (p[1] << 8 | p[2])
        self.id = 0
        self.ram[o:o + len(p) - 3] = p[3:]

    def request(self, cmd, p, timeout=1):
        from openzoom_app import oza
        import struct
        status = 0 if self.can else 1
        if self.can and p[1] == 0xF8:
            self.id = 0
        if self.can and p[1] == 0xF9:
            want = struct.unpack(">I", p[2:])[0]
            if oza.cover_sum(bytes(self.ram)) == want:
                self.id = want
            else:
                status = 4
        return bytes((0xFE, status)) + struct.pack("<I", self.id if status == 0 else 0)


def test_cover_is_sent_once_and_again_after_a_loss_or_restart():
    import base64
    import io
    from PIL import Image
    from openzoom_app import oza
    buf = io.BytesIO()
    Image.linear_gradient("L").save(buf, "PNG")
    m = X.MediaSource(spawn=lambda: None)
    assert m.cover() == (0, b"")
    m.art = base64.b64encode(buf.getvalue()).decode()
    cover = m.cover()
    assert len(cover[1]) == 512 + T.COVER ** 2 and m.cover() is cover
    s = CoverScreen(lose=1)
    assert oza.put_cover(s, cover) and bytes(s.ram) == cover[1]
    assert s.writes == 2 * 55                                # one frame was lost: all sent again
    assert oza.put_cover(s, cover) and s.writes == 2 * 55    # already there
    s.id = 0                                                 # the screen restarted
    assert oza.put_cover(s, cover) and s.writes == 3 * 55
    assert oza.put_cover(s, (0, b"")) and s.id == 0
    assert oza.put_cover(CoverScreen(can=False), cover) is False


def test_feeder_uses_the_kept_cover_or_the_small_picture():
    from openzoom_app import screenfeed
    for can in (True, False):
        puts, sent = [], []
        send = lambda fr: sent.append(list(fr))
        send.cover = lambda c, can=can: puts.append(c[0]) or can

        class Col:
            id = 5
            def values(self): return {}
            def extra_frames(self): return [b"art"]
            def cover(self): return (self.id, b"x")
        col = Col()
        n = [0]

        def sleep(_s):
            n[0] += 1
            col.id = 5 if n[0] < 3 else 6
            f._art_at = -1e9                                 # as if 6 s had passed
            if n[0] == 5:
                f.stop()
        f = screenfeed.Feeder(col, send, sleep=sleep)
        f.run()
        assert puts == [5, 6]
        assert sum(b"art" in fr for fr in sent) == (1 if can else 5)


def test_cover_data_keeps_the_colours_close():
    """Decoded the way screen.c cover_paint does (word halves: first pixel in the high byte)."""
    import io
    from PIL import Image
    im = Image.merge("RGB", [Image.linear_gradient("L"), Image.linear_gradient("L").rotate(90), Image.radial_gradient("L")])
    buf = io.BytesIO()
    im.save(buf, "PNG")
    d, full = X.cover_data(buf.getvalue()), X.art_pixels(buf.getvalue(), T.COVER)
    words = [d[i] << 8 | d[i + 1] for i in range(0, len(d), 2)]
    worst = 0
    for i in range(T.COVER ** 2):
        two = words[256 + i // 2]
        c = words[two & 255 if i & 1 else two >> 8]
        want = full[2 * i] << 8 | full[2 * i + 1]
        worst += abs((c >> 11) - (want >> 11)) + abs((c >> 5 & 63) - (want >> 5 & 63)) / 2 + abs((c & 31) - (want & 31))
    assert worst / T.COVER ** 2 < 6                         # of 93: a picture with far more than 256 colours
    assert X.cover_data(b"no picture") == b""


def test_the_apps_own_feed_can_send_the_large_cover(monkeypatch):
    """Through the Theme tab's set-up: the brightness wrapper once dropped send.cover, so only the small picture went out."""
    from types import SimpleNamespace as NS
    from openzoom_app import extras_card, oza, screenbright
    monkeypatch.setattr(X.MediaSource, "start", lambda self: None)
    send = screenbright.Sync().wrap(F.usb_sender()) if hasattr(screenbright, "Sync") else screenbright.sync().wrap(F.usb_sender())
    assert callable(getattr(send, "cover", None))
    tab = NS(o=dict(T.DEFAULT_OPTIONS))
    col = F.Collector()
    extras_card.attach(tab, col)
    assert col.cover() == (0, b"")
    puts = []
    send.cover = lambda c: puts.append(c) or True
    f = F.Feeder(col, send)
    f._cover()
    assert puts == [(0, b"")] and f._cover_kept

    def lost(c):
        raise oza.OzaError("lost")
    send.cover, f._cover_at, f._cover_kept = lost, -1e9, False
    try:
        f._cover()
    except oza.OzaError:
        pass
    assert f._cover_kept                                     # no small picture just because one transfer failed


def test_the_feed_sends_the_page_when_the_song_or_an_option_changes(monkeypatch):
    from types import SimpleNamespace as NS
    from openzoom_app import extras_card, screenbright
    monkeypatch.setattr(X.MediaSource, "start", lambda self: None)
    send = screenbright.sync().wrap(F.usb_sender())
    assert callable(getattr(send, "page", None))
    tab = NS(o=dict(T.DEFAULT_OPTIONS))
    col = F.Collector()
    extras_card.attach(tab, col)
    sent, answer = [], [True]
    send.page = lambda cmd, img: cmd == 0x7B or sent.append(img) or answer[0]
    f = F.Feeder(col, send)
    f._page(); f._page()
    assert len(sent) == 1                                    # "Nothing playing"
    tab.x_sources["media"].info = _media(1, 0)
    f._page(); f._page()
    assert len(sent) == 2
    tab.o["np_left"] = True
    f._page()
    assert len(sent) == 3 and sent[2] == T.now_playing_page({"np_left": True, "bp_look": 1}, "A", "B")
    tab.o["np_cover"] = False
    tab.x_sources["media"].art = "abc"
    assert col.cover() == (0, b"")
    answer[0] = None                                         # an older screen firmware: left alone for a while
    f._page()
    tab.o["np_bar"] = False
    f._page()
    assert len(sent) == 4


def test_put_page_sends_only_when_needed():
    import struct
    from openzoom_app import oza

    class Link:
        def __init__(self, status=0): self.id, self.status, self.n = 0, status, 0
        def request(self, cmd, p, timeout=1):
            assert cmd == 0x7A
            if len(p) > 1 and not self.status:
                self.id, self.n = oza.page_sum(p[1:]), self.n + 1
            return None if self.status is None else bytes((0xFE, self.status)) + struct.pack("<I", self.id)
    l, img = Link(), T.now_playing_page({}, "A", "B")
    assert oza.put_page(l, 0x7A, img) and oza.put_page(l, 0x7A, img) and l.n == 1
    assert oza.put_page(Link(1), 0x7A, img) is False and oza.put_page(Link(None), 0x7A, img) is None


def _pane(*items):
    import json
    return json.dumps({"access": "Allowed", "items": [{"app": a, "text": list(t)} for a, *t in items]})


def test_pane_source_shows_only_what_the_option_allows():
    src, o = X.PaneSource(spawn=lambda: None), {"nt_show": 0, "nt_hide": ""}
    src.options = lambda: o
    src.take(_pane(("WhatsApp", "Anna", "Secret \u2764 plan"), ("Slack", "Team", "a", "b"), ("Claude", "done")))
    assert src.values() == {S["notif_count"]: 3}
    assert src.items()[0] == ("WhatsApp", "", "")
    assert b"Anna" not in src.page() and b"Secret" not in src.page()
    o["nt_show"] = 1
    assert b"Anna" in src.page() and b"Secret" not in src.page()
    o["nt_show"] = 2
    assert src.items()[:2] == [("WhatsApp", "Anna", "Secret plan"), ("Slack", "Team", "a b")] and b"Secret plan" in src.page()
    o["nt_hide"] = "claude, whats"
    assert [a for a, _, _ in src.items()] == ["Slack"] and src.values() == {S["notif_count"]: 1}
    src.take(_pane())
    assert src.items() == [] and b"notifications" in src.page() and b"Slack" not in src.page()


def test_pane_source_falls_back_to_window_titles():
    badges = X.NotificationSource(titles=lambda: ["(2) WhatsApp"], clock=lambda: 100.0)
    src = X.PaneSource(spawn=lambda: None, badges=badges)
    src.take('{"access":"Denied","error":"X"}')
    src.poll()
    assert src.values() == {S["notif_count"]: 2} and "does not let" in src.note


def test_pane_helper_reads_texts_only_when_asked(monkeypatch):
    class P:
        def __init__(self): self.stdout, self.code = iter(()), None
        def poll(self): return self.code
        def terminate(self): self.code = 1
    scripts, o = [], {"nt_show": 0}
    monkeypatch.setattr(X, "_powershell", lambda s: scripts.append(s) or P())
    src = X.PaneSource(spawn=None)
    src.options = lambda: o
    import os
    if os.name != "nt":
        return
    src.start(); src.start()
    assert len(scripts) == 1 and scripts[0].startswith("$texts=$false")
    o["nt_show"] = 2
    src.start()
    assert len(scripts) == 2 and scripts[1].startswith("$texts=$true")
    src.close(); src.start()
    assert len(scripts) == 2
