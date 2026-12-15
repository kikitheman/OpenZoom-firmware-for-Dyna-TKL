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


def test_media_parse_and_source():
    assert X.parse_media('{"artist":"A","title":"B","pos":5,"len":100,"playing":true}')["len"] == 100
    assert X.parse_media("{}") is None and X.parse_media("garbage") is None
    m = X.MediaSource(spawn=lambda: None)
    m.info = X.parse_media('{"artist":"A","title":"B","pos":25,"len":100,"playing":false}')
    assert m.values()[S["media_progress"]] == 25
    assert m.strings()[T.STR_MEDIA] == "(paused) A - B"
    m.info = None
    assert m.values() == {} and m.strings() == {T.STR_MEDIA: ""}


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
    assert f == screen_frame(0x74, bytes((0, 0x7F, 2, 0x00, 0x1F, 0x07, 0xFF, 0xFF, 0xFF)))
    assert X.pages_frame(1, 0, ("#000000",) * 3) == screen_frame(0x74, bytes((0, 1, 0)) + b"\0\1" * 3)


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
