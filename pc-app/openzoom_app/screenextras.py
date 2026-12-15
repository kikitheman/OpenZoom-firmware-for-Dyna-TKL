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
        "current": "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min"}), fetch)
    try:
        cur, day = f["current"], f["daily"]
        wmo = int(cur["weather_code"])
        return {"name": p.get("name", city), "text": WMO_TEXT.get(wmo, "Code %d" % wmo), "wmo": wmo,
                "temp": float(cur["temperature_2m"]), "feels": float(cur["apparent_temperature"]),
                "humidity": float(cur["relative_humidity_2m"]), "wind_kmh": float(cur["wind_speed_10m"]),
                "hi": float(day["temperature_2m_max"][0]), "lo": float(day["temperature_2m_min"][0])}
    except (KeyError, IndexError, TypeError, ValueError):
        raise WeatherError("The weather service returned unexpected data.")


def weather_slots(w: dict) -> dict:
    """Whole degrees, per cent and km/h: what the screen page shows."""
    return {S["wx_temp"]: round(w["temp"]), S["wx_hi"]: round(w["hi"]), S["wx_lo"]: round(w["lo"]),
            S["wx_hum"]: round(w["humidity"]), S["wx_wind"]: round(w["wind_kmh"]), S["wx_feels"]: round(w["feels"])}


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
        return {T.STR_WEATHER: "%s  %s" % (self.data["name"], self.data["text"])} if self.data else {}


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
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager,Windows.Media.Control,ContentType=WindowsRuntime]
$aw=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function W($op,$t){$m=$aw.MakeGenericMethod($t);$k=$m.Invoke($null,@($op));$k.Wait(-1)|Out-Null;$k.Result}
$mgr=W ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager]::RequestAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager])
while($true){
  $o=@{}
  try{
    $s=$mgr.GetCurrentSession()
    if($s){
      $p=W ($s.TryGetMediaPropertiesAsync()) ([Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties])
      $t=$s.GetTimelineProperties();$i=$s.GetPlaybackInfo()
      $o=@{artist=$p.Artist;title=$p.Title;pos=[int]$t.Position.TotalSeconds;len=[int]$t.EndTime.TotalSeconds;playing=([int]$i.PlaybackStatus -eq 4)}
    }
  }catch{}
  [Console]::Out.WriteLine(($o|ConvertTo-Json -Compress));[Console]::Out.Flush()
  Start-Sleep -Seconds 2
}
"""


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
                "len": max(0, int(d.get("len") or 0)), "playing": bool(d.get("playing"))}
    except (ValueError, TypeError):
        return None


class MediaSource:
    """Reads the Windows media session (Spotify, browsers, players) through a small PowerShell helper that runs only while
    this source is on.  The player's own track title is shown as is."""

    def __init__(self, spawn=None):
        self.spawn, self.info = spawn, None
        self._proc = None
        self._lock = threading.Lock()

    def start(self):
        if self._proc is not None:
            return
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
        enc = base64.b64encode(_MEDIA_PS.encode("utf-16-le")).decode()
        return subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-EncodedCommand", enc],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def _read(self):
        p = self._proc
        try:
            for line in p.stdout:
                with self._lock:
                    self.info = parse_media(line)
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

    def poll(self, **_):
        self.start()

    def values(self):
        with self._lock:
            m = self.info
        if not m:
            return {}
        v = {S["media_pos"]: min(m["pos"], 32000), S["media_len"]: min(m["len"], 32000)}
        if m["len"]:
            v[S["media_progress"]] = min(100, round(100 * m["pos"] / m["len"]))
        return v

    def strings(self):
        with self._lock:
            m = self.info
        if not m:
            return {T.STR_MEDIA: ""}
        text = " - ".join(x for x in (m["artist"], m["title"]) if x)
        return {T.STR_MEDIA: ("" if m["playing"] else "(paused) ") + text}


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


def pages_frame(mask: int, toast_flags: int = 0x02) -> bytes:
    """Command 0x74: which built-in pages exist (bit 0 system, 1 weather, 2 notifications, 3 now playing, 4 timer, 5 typing pet, 6 audio spectrum) and the
    automatic banners (bit 0 layer change, bit 1 low battery)."""
    return screen_frame(0x74, bytes((0, mask & 0x7F, toast_flags & 0xFF)))
