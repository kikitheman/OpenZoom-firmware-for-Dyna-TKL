"""More live data for the OpenZoom screen firmware's built-in pages: weather, notification counts, now playing, timers.

Everything here is read-only on the PC (a public weather web service, the titles of open windows, the Windows media
session) and ends up as value slots (command 0x70) and strings (0x71) via screenfeed.Collector.  Sources that are not
available give no value: the screen shows "--" and nothing is invented.

Not tested against real hardware or real players yet (see docs/screen-features.md): the parsing and the frames are
covered by unit tests with fakes.
"""
import json
import re
import subprocess
import threading
import time

from . import screentheme as T
from .weather import WMO_TEXT, WeatherError, _get_json, GEO_URL, FORECAST_URL, screen_frame
import urllib.parse

S = T.SLOTS
WEATHER_EVERY_S = 15 * 60
MEDIA_EVERY_S = 2.0
NOTIF_EVERY_S = 3.0


# ------------------------------------------------------------------ weather

def lookup_full(city: str, fetch=None) -> dict:
    """-> {name, text, temp, feels, hi, lo, humidity, wind_kmh, wmo}. Raises weather.WeatherError."""
    city = city.strip()
    if not city:
        raise WeatherError("Enter a city name first.")
    g = _get_json(GEO_URL + urllib.parse.urlencode({"name": city, "count": 1, "language": "en", "format": "json"}), fetch)
    res = (g or {}).get("results") or []
    if not res:
        raise WeatherError("City not found: %s" % city)
    p = res[0]
    f = _get_json(FORECAST_URL + urllib.parse.urlencode({
        "latitude": p["latitude"], "longitude": p["longitude"], "timezone": "auto", "forecast_days": 1,
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code,is_day",
        "daily": "temperature_2m_max,temperature_2m_min"}), fetch)
    try:
        cur, day = f["current"], f["daily"]
        wmo = int(cur["weather_code"])
        return {"name": p.get("name", city), "text": WMO_TEXT.get(wmo, "Code %d" % wmo), "wmo": wmo,
                "day": bool(int(cur.get("is_day", 1))),
                "temp": float(cur["temperature_2m"]), "feels": float(cur["apparent_temperature"]),
                "humidity": float(cur["relative_humidity_2m"]), "wind_kmh": float(cur["wind_speed_10m"]),
                "hi": float(day["temperature_2m_max"][0]), "lo": float(day["temperature_2m_min"][0])}
    except (KeyError, IndexError, TypeError, ValueError):
        raise WeatherError("The weather service returned unexpected data.")


def weather_slots(w: dict) -> dict:
    """Whole degrees, per cent and km/h: what the screen page shows."""
    return {S["wx_temp"]: round(w["temp"]), S["wx_hi"]: round(w["hi"]), S["wx_lo"]: round(w["lo"]),
            S["wx_hum"]: round(w["humidity"]), S["wx_wind"]: round(w["wind_kmh"]), S["wx_feels"]: round(w["feels"]),
            S["wx_code"]: T.weather_icon(w["wmo"], w["day"])}


class WeatherSource:
    """Fetches the weather for a city at most every 15 minutes on a background thread."""

    def __init__(self, city_fn, fetch=None, clock=time.monotonic, every=WEATHER_EVERY_S):
        self.city_fn, self.fetch, self.clock, self.every = city_fn, fetch, clock, every
        self.data = None
        self.error = ""
        self._at = -1e9
        self._busy = False

    def _work(self, city):
        try:
            self.data, self.error = lookup_full(city, self.fetch), ""
        except WeatherError as e:
            self.error = str(e)
        finally:
            self._busy = False

    def poll(self, sync=False):
        city = (self.city_fn() or "").strip()
        if not city or self._busy or self.clock() - self._at < self.every:
            return
        self._at, self._busy = self.clock(), True
        if sync:
            self._work(city)
        else:
            threading.Thread(target=self._work, args=(city,), daemon=True, name="openzoom-weather").start()

    def values(self):
        return weather_slots(self.data) if self.data else {}

    def strings(self):
        return {T.STR_WEATHER: screen_text(self.data["name"])} if self.data else {}


# ------------------------------------------------------------------ notification counts

_BADGE = re.compile(r"^\s*[\(\[](\d{1,3})\+?[\)\]]\s*(.*)$")
_TAIL = re.compile(r"^(.*?)\s*[-–|]\s*\(?(\d{1,3})\+?\)?\s*$")
_APPS = ("Discord", "Slack", "Teams", "WhatsApp", "Telegram", "Signal", "Gmail", "Outlook", "Mail", "Inbox", "Messenger", "Skype")


def parse_badge(title: str):
    """A window title such as "(3) Discord | General" or "Inbox (12) - Gmail" -> (count, app) or None."""
    m = _BADGE.match(title)
    count, rest = (int(m.group(1)), m.group(2)) if m else (None, title)
    if count is None:
        m = re.search(r"\((\d{1,3})\+?\)", title)
        if not m or not any(a.lower() in title.lower() for a in _APPS):
            return None
        count, rest = int(m.group(1)), title
    for a in _APPS:
        if a.lower() in rest.lower():
            return count, a
    return count, (rest.split("|")[-1].split(" - ")[-1].strip() or "App")[:10]


def window_titles():
    """The titles of the visible top-level windows (Windows only; [] elsewhere)."""
    import os
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    out = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                out.append(buf.value)
        return True
    user32.EnumWindows(cb, 0)
    return out


class NotificationSource:
    """Counts the unread badges that chat and mail programs put in their window titles.  This is what can be read from a
    normal program without a special Windows permission; it does not see the text of toasts."""

    def __init__(self, titles=window_titles, clock=time.monotonic):
        self.titles, self.clock = titles, clock
        self.counts = {}
        self.latest = ""
        self._at = -1e9

    def poll(self, **_):
        if self.clock() - self._at < NOTIF_EVERY_S:
            return
        self._at = self.clock()
        try:
            titles = list(self.titles())
        except Exception:
            return
        counts = {}
        for t in titles:
            b = parse_badge(t)
            if b:
                counts[b[1]] = max(counts.get(b[1], 0), b[0])
        grew = [(a, n - self.counts.get(a, 0)) for a, n in counts.items() if n > self.counts.get(a, 0)]
        if grew and self.counts is not None:
            a, d = grew[0]
            self.latest = "%s +%d" % (a, d)
        self.counts = counts

    def total(self):
        return sum(self.counts.values())

    def values(self):
        return {S["notif_count"]: self.total()}

    def strings(self):
        summary = "  ".join("%d %s" % (n, a) for a, n in sorted(self.counts.items(), key=lambda kv: -kv[1])[:3])
        return {T.STR_NOTIF: self.latest, T.STR_NOTIF_SUM: summary}


# ------------------------------------------------------------------ now playing

_MEDIA_PS = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding $false
$lastKey='';$lastArt='';$tries=0
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
$aw=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function W($op,$t){$m=$aw.MakeGenericMethod($t);$k=$m.Invoke($null,@($op));$k.Wait(-1)|Out-Null;$k.Result}
function Art($p){try{$th=$p.Thumbnail;if(!$th){return $null}
 $st=W ($th.OpenReadAsync()) ([Windows.Storage.Streams.IRandomAccessStreamWithContentType])
 $m=[System.IO.WindowsRuntimeStreamExtensions].GetMethods()|?{$_.Name -eq 'AsStreamForRead' -and $_.GetParameters().Count -eq 1}
 $r=$m.Invoke($null,@($st));$ms=New-Object IO.MemoryStream;$b=New-Object byte[] 65536
 while(($n=$r.Read($b,0,$b.Length)) -gt 0){$ms.Write($b,0,$n);if($ms.Length -gt 3000000){$r.Dispose();return $null}}
 $r.Dispose();[Convert]::ToBase64String($ms.ToArray())}catch{$null}}
$mgr=W ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
while($true){
  if($parent -and -not (Get-Process -Id $parent -ErrorAction SilentlyContinue)){break}
  $o=@{}
  try{
    $s=$mgr.GetCurrentSession()
    if(-not $s -or [int]$s.GetPlaybackInfo().PlaybackStatus -ne 4){foreach($x in $mgr.GetSessions()){if([int]$x.GetPlaybackInfo().PlaybackStatus -eq 4){$s=$x;break}}}
    if($s){
      $p=W ($s.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
      $t=$s.GetTimelineProperties();$i=$s.GetPlaybackInfo()
      $u=0;try{$u=$t.LastUpdatedTime.ToUnixTimeMilliseconds()/1000.0}catch{}
      $o=@{upd=$u;rate=$i.PlaybackRate;artist=$p.Artist;title=$p.Title;pos=[int]$t.Position.TotalSeconds;len=[int]$t.EndTime.TotalSeconds;playing=([int]$i.PlaybackStatus -eq 4)}
      $key=$p.Artist+'|'+$p.Title
      if($key -ne $lastKey){$lastKey=$key;$lastArt='';$tries=8;$o['art']=''}
      if($tries -gt 0){$tries--;$a=Art $p;if($a -and $a -ne $lastArt){$lastArt=$a;$o['art']=$a}}
    }
  }catch{}
  [Console]::Out.WriteLine(($o|ConvertTo-Json -Compress));[Console]::Out.Flush()
  Start-Sleep -Seconds 1
}
"""


_CYRILLIC = dict(zip("абвгґдеєёжзиіїйклмнопрстуфхцчшщъыьэюя",
                     "a b v h g d e ye yo zh z y i yi y k l m n o p r s t u f kh ts ch sh shch  y  e yu ya".split(" ")))


def screen_text(s: str) -> str:
    """The text in the letters the screen's font has: accents dropped, Cyrillic spelled in Latin letters. Words in other
    scripts are left out (the screen would show blanks), with the brackets around them."""
    import unicodedata
    out = []
    for ch in s:
        low = ch.lower()
        if low in _CYRILLIC:
            t = _CYRILLIC[low]
            out.append(t[:1].upper() + t[1:] if ch != low else t)
            continue
        ch = {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "…": "...", "ß": "ss", "ø": "o", "Ø": "O",
              "æ": "ae", "Æ": "AE", "œ": "oe", "đ": "d", "ł": "l", "Ł": "L", "ð": "d", "þ": "th"}.get(ch, ch)
        out.append("".join(c for c in unicodedata.normalize("NFKD", ch) if 32 <= ord(c) < 127))
    return " ".join(re.sub(r"[(\[]\s*[)\]]", "", "".join(out)).split())


def parse_media(line: str):
    """One JSON line from the helper -> {artist, title, pos, len, playing} or None (nothing playing)."""
    try:
        d = json.loads(line)
    except (ValueError, TypeError):
        return None
    if not isinstance(d, dict) or not (d.get("title") or d.get("artist")):
        return None
    try:
        return {"artist": str(d.get("artist") or ""), "title": str(d.get("title") or ""), "pos": max(0, int(d.get("pos") or 0)),
                "len": max(0, int(d.get("len") or 0)), "playing": bool(d.get("playing")),
                "upd": float(d.get("upd") or 0), "rate": float(d.get("rate") or 1),
                "art": d.get("art") if isinstance(d.get("art"), str) else None}      # base64 picture, only sent when the track changes
    except (ValueError, TypeError):
        return None


class TrackClock:
    """The position of the track now. Windows only has the position of the player's last report (start, pause, seek) and
    the time of that report, so the clock runs on by itself while the track plays."""

    def __init__(self, clock=time.monotonic, wall=time.time):
        self.clock, self.wall = clock, wall
        self.key = self.track = None
        self.pos, self.at, self.playing, self.rate = 0.0, 0.0, False, 1.0

    def now(self) -> float:
        return self.pos + ((self.clock() - self.at) * self.rate if self.playing else 0.0)

    def feed(self, m):
        track, key = (m["artist"], m["title"]), (m["pos"], m["upd"])
        pos = self.now()                                     # nothing new from the player: run on
        if track != self.track and self.track is not None and key == self.key:
            pos = 0.0                                        # the next track, its position is not reported yet
        elif key != self.key or track != self.track:
            pos, age = float(m["pos"]), self.wall() - m["upd"]
            if m["playing"] and m["upd"] > 0 and 0 < age and (not m["len"] or pos + age * m["rate"] <= m["len"] + 2):
                pos += age * m["rate"]
        self.track, self.key = track, key
        self.pos, self.at, self.playing, self.rate = pos, self.clock(), m["playing"], m["rate"]


class MediaSource:
    """Reads the Windows media session (Spotify, browsers, players) through a small PowerShell helper that runs only while
    this source is on.  The player's own track title is shown as is."""

    def __init__(self, spawn=None):
        self.spawn, self.info = spawn, None
        self.art = ""                         # base64 of the current track's picture
        self._art_frames, self._art_src = [], None
        self._cover, self._cover_src = (0, b""), ""
        self.track = TrackClock()
        self.options = lambda: T.DEFAULT_OPTIONS        # the np_ options of the page
        self._page = (None, None)
        self._proc = None
        self._closed = False
        self._tried = -1e9
        self._lock = threading.Lock()

    def start(self):
        p = self._proc
        if self._closed or (p is not None and getattr(p, "poll", lambda: None)() is None):
            return
        if time.monotonic() - self._tried < 10:              # it ended or could not start: not again at once
            return
        self._tried = time.monotonic()
        import os
        if self.spawn is None and os.name != "nt":
            return
        try:
            self._proc = (self.spawn or self._spawn)()
        except Exception:
            self._proc = None
            return
        threading.Thread(target=self._read, daemon=True, name="openzoom-media").start()

    @staticmethod
    def _spawn():
        import base64
        import os
        script = "$parent=%d\n" % os.getpid() + _MEDIA_PS          # the helper ends by itself when the app is gone
        enc = base64.b64encode(script.encode("utf-16-le")).decode()
        return subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-EncodedCommand", enc],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def _read(self):
        p = self._proc
        try:
            for line in p.stdout:
                m = parse_media(line)
                with self._lock:
                    if m and m["art"] is not None:
                        self.art = m["art"]               # a new track: its picture, or "" for none
                    self.info = m
                    if m:
                        self.track.feed(m)
                    if m is None:
                        self.art = ""
        except Exception:
            pass

    def stop(self):
        p, self._proc = self._proc, None
        if p is not None:
            try:
                p.terminate()
            except Exception:
                pass
        self.info = None
        self._tried = -1e9

    def close(self):
        """For good: a feed thread that is just finishing must not start the helper again."""
        self._closed = True
        self.stop()

    def poll(self, **_):
        self.start()

    def values(self):
        with self._lock:
            m, pos = self.info, int(self.track.now())
        if not m:
            return {}
        if m["len"]:
            pos = min(pos, m["len"])
        v = {S["media_pos"]: min(pos, 32000), S["media_len"]: min(m["len"], 32000)}
        if m["len"]:
            v[S["media_progress"]] = min(100, round(100 * pos / m["len"]))
            v[S["media_left"]] = max(-32000, pos - m["len"])
        return v

    def cover(self):
        """(sum, pixels) for oza.put_cover: the current track's picture (made once), (0, b"") without one."""
        import base64
        from . import oza
        if not self.options().get("np_cover", True):
            return 0, b""
        with self._lock:
            art = self.art
        if art != self._cover_src:
            px = cover_data(base64.b64decode(art)) if art else b""
            self._cover, self._cover_src = (oza.cover_sum(px) if px else 0, px), art
        return self._cover

    def page(self) -> bytes:
        """The now-playing page for this track and the options (made again only when one of them changed)."""
        with self._lock:
            m = self.info
        names = (screen_text(m["artist"]), screen_text(m["title"])) if m else ("", "")
        o = {k: v for k, v in dict(self.options()).items() if k.startswith("np_")}
        key = (names, tuple(sorted(o.items())))
        if key != self._page[0]:
            self._page = (key, T.now_playing_page(o, *names))
        return self._page[1]

    def frames(self):
        """The album art frames of the current track (built once per picture)."""
        import base64
        with self._lock:
            art = self.art
        if art != self._art_src:
            self._art_src = art
            try:
                self._art_frames = art_frames(base64.b64decode(art)) if art else []
            except Exception:
                self._art_frames = []
        return self._art_frames

    def strings(self):
        with self._lock:
            m = self.info
        if not m:
            return {T.STR_MEDIA: "", T.STR_ARTIST: "", T.STR_TITLE: "Nothing playing"}
        artist, title = screen_text(m["artist"]), screen_text(m["title"])
        text = " - ".join(x for x in (artist, title) if x)
        return {T.STR_MEDIA: ("" if m["playing"] else "(paused) ") + text, T.STR_ARTIST: artist, T.STR_TITLE: title}


# ------------------------------------------------------------------ album art

ART_X, ART_Y, ART_SIZE, ART_ROWS = 248, 40, 64, 3      # the page of screen firmware before `cover1`; rows per frame


def _square(image_bytes: bytes, size: int):
    import io
    from PIL import Image
    im = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    w, h = im.size
    side = min(w, h)
    return im.crop(((w - side) // 2, (h - side) // 2, (w - side) // 2 + side, (h - side) // 2 + side)).resize((size, size), Image.LANCZOS)


def cover_data(image_bytes: bytes, size: int = T.COVER) -> bytes:
    """A picture file -> the cover as the screen keeps it: its own best 256 colours (RGB565, big endian), then one byte a
    pixel. b"" if it cannot be read."""
    try:
        from PIL import Image
        im = _square(image_bytes, size)
        im = im.quantize(palette=im.quantize(256), dither=Image.Dither.FLOYDSTEINBERG)
        pal = (im.getpalette() or [])[:768]
    except Exception:
        return b""
    pal += [0] * (768 - len(pal))
    out = bytearray()
    for i in range(0, 768, 3):
        v = T.rgb565(*pal[i:i + 3])
        out += bytes((v >> 8, v & 255))
    return bytes(out) + im.tobytes()


def art_pixels(image_bytes: bytes, size: int) -> bytes:
    """A picture file (PNG, JPEG...) -> size x size RGB565 pixels, big endian, cut square; b"" if it cannot be read."""
    try:
        im = _square(image_bytes, size)
    except Exception:
        return b""
    raw = im.tobytes()
    out = bytearray()
    for i in range(0, len(raw), 3):
        v = (raw[i] >> 3) << 11 | (raw[i + 1] >> 2) << 5 | raw[i + 2] >> 3
        out += bytes((v >> 8, v & 255))
    return bytes(out)


def art_frames(image_bytes: bytes, x: int = ART_X, y: int = ART_Y, size: int = ART_SIZE):
    """For screen firmware that cannot keep a cover: the 0x76 frames that draw the picture size x size at x, y (3 rows a
    frame). [] if it cannot be read."""
    px = art_pixels(image_bytes, size)
    frames = []
    if not px:
        return frames
    for r in range(0, size, ART_ROWS):
        rows = min(ART_ROWS, size - r)
        pay = bytes((0, x >> 8, x & 255, (y + r) >> 8, (y + r) & 255, size, rows))
        frames.append(screen_frame(0x76, pay + px[2 * r * size:2 * (r + rows) * size]))
    return frames


# ------------------------------------------------------------------ keyboard lighting from the theme

def colour_to_hs(colour: str):
    """'#rrggbb' -> (hue, saturation), both 0 to 255 as the keyboard's lighting (QMK / VIA) takes them."""
    import colorsys
    c = colour.strip().lstrip("#")
    if len(c) != 6:
        raise ValueError("colour must be #rrggbb")
    r, g, b = (int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    h, s, _v = colorsys.rgb_to_hsv(r, g, b)
    return min(255, round(h * 255)), min(255, round(s * 255))


# ------------------------------------------------------------------ the screen's timer, toasts, page selection

TIMER_RESET, TIMER_STOPWATCH, TIMER_PAUSE, TIMER_COUNTDOWN, TIMER_POMODORO = range(5)


def timer_frame(op: int, a: int = 0, b: int = 0) -> bytes:
    """Command 0x73: 00 op a b.  Countdown: a/b = seconds (big endian, up to 65535); Pomodoro: a/b = focus/break minutes."""
    return screen_frame(0x73, bytes((0, op, a & 0xFF, b & 0xFF)))


def countdown_frame(seconds: int) -> bytes:
    seconds = max(1, min(65535, int(seconds)))
    return timer_frame(TIMER_COUNTDOWN, seconds >> 8, seconds & 0xFF)


def toast_frame(text: str, seconds: int = 4) -> bytes:
    """Command 0x72: a banner over the bottom of the screen."""
    data = text.encode("latin-1", "replace")[:26]
    return screen_frame(0x72, bytes((0, max(1, min(30, int(seconds))))) + data)


def pages_frame(mask: int, toast_flags: int = 0x02, spectrum=None) -> bytes:
    """Command 0x74: which built-in pages exist (bit 0 system, 1 weather, 2 notifications, 3 now playing, 4 timer, 5 typing pet, 6 audio spectrum) and the
    automatic banners (bit 0 layer change, bit 1 low battery).  spectrum: three '#rrggbb' colours of the spectrum page
    (low, middle, top); all black would mean "the screen's own colours", so it is sent as almost black."""
    tail = b""
    if spectrum:
        cols = [T.hex565(c) for c in spectrum]
        if not any(cols):
            cols = [0x0001] * 3
        tail = b"".join(bytes((c >> 8, c & 0xFF)) for c in cols)
    return screen_frame(0x74, bytes((0, mask & 0x7F, toast_flags & 0xFF)) + tail)
