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
    """Fetches the weather for a city at most every 15 minutes on a background thread; for another city at once, after a failure in a minute."""

    def __init__(self, city_fn, fetch=None, clock=time.monotonic, every=WEATHER_EVERY_S):
        self.city_fn, self.fetch, self.clock, self.every = city_fn, fetch, clock, every
        self.data = None
        self.error = ""
        self._at = -1e9
        self._busy = False
        self._city = self._seen = None                 # the one last asked for, and the one at the last look

    def _work(self, city):
        try:
            self.data, self.error = lookup_full(city, self.fetch), ""
        except WeatherError as e:
            self.error = str(e)
        finally:
            self._busy = False

    def poll(self, sync=False):
        city = (self.city_fn() or "").strip()
        still, self._seen = self._seen in (None, city), city           # not while the name is being typed
        due = self.clock() - self._at >= (min(60, self.every) if self.error else self.every)
        if not city or self._busy or not still or not (due or city != self._city):
            return
        self._at, self._busy, self._city = self.clock(), True, city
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


def _powershell(script: str):
    """Starts a hidden PowerShell helper; it ends by itself when the app is gone ($parent)."""
    import base64
    import os
    enc = base64.b64encode(("$parent=%d\n" % os.getpid() + script).encode("utf-16-le")).decode()
    return subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-EncodedCommand", enc],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


_NOTIF_PS = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=New-Object System.Text.UTF8Encoding $false
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.UI.Notifications.Management.UserNotificationListener,Windows.UI.Notifications.Management,ContentType=WindowsRuntime]
$null=[Windows.UI.Notifications.UserNotification,Windows.UI.Notifications,ContentType=WindowsRuntime]
$aw=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
$m=$aw.MakeGenericMethod([System.Collections.Generic.IReadOnlyList[Windows.UI.Notifications.UserNotification]])
$l=[Windows.UI.Notifications.Management.UserNotificationListener]::Current
while($true){
  if($parent -and -not (Get-Process -Id $parent -ErrorAction SilentlyContinue)){break}
  $o=@{access=[string]$l.GetAccessStatus()}
  try{
    $k=$m.Invoke($null,@($l.GetNotificationsAsync([Windows.UI.Notifications.NotificationKinds]::Toast)))
    if($k.Wait(5000)){
      $o['items']=@(@($k.Result)|Sort-Object CreationTime -Descending|Select-Object -First 99|%{
        $n=$_;$a='';try{$a=$n.AppInfo.DisplayInfo.DisplayName}catch{}
        $x=@()
        if($texts){try{$x=@($n.Notification.Visual.GetBinding('ToastGeneric').GetTextElements()|%{[string]$_.Text})}catch{}}
        @{app=[string]$a;text=$x}
      })
    }
  }catch{$o['error']=$_.Exception.GetType().Name}
  [Console]::Out.WriteLine(($o|ConvertTo-Json -Compress -Depth 4));[Console]::Out.Flush()
  Start-Sleep -Seconds 2
}
"""


def parse_notifications(line: str):
    """One JSON line of the helper -> [(app, title, text)] newest first, or None (Windows gave no list)."""
    try:
        items = json.loads(line).get("items")
    except (ValueError, AttributeError):
        return None
    if items is None:
        return None
    out = []
    for it in items if isinstance(items, list) else [items]:
        if not isinstance(it, dict):
            continue
        text = it.get("text") or []
        text = [str(t) for t in (text if isinstance(text, list) else [text]) if t]
        out.append((screen_text(str(it.get("app") or "")) or "App", screen_text(text[0]) if text else "", screen_text(" ".join(text[1:]))))
    return out


class PaneSource:
    """The notifications in the Windows notification pane (UserNotificationListener), read by a small PowerShell helper that
    runs only while this source is on. The helper reads the texts only if the option asks for them (nt_show); they go to
    the screen and nowhere else. If Windows does not allow it, the unread badges in window titles count (NotificationSource)."""
    page_cmd = 0x7B                           # the screen's command for page()

    def __init__(self, spawn=None, badges=None):
        self.spawn, self.badges = spawn, badges or NotificationSource()
        self.options = lambda: T.DEFAULT_OPTIONS
        self.list, self.note = None, "Starting."
        self._proc, self._texts = None, None
        self._closed = False
        self._tried = -1e9
        self._page = (None, None)
        self._reading = (None, [])
        self._base = None                   # the notifications there were at the last look (banners tell what is new since)

    def show(self) -> int:
        return int(self.options().get("nt_show", T.NOTIF_MESSAGE))

    def start(self):
        import os
        texts = self.show() > T.NOTIF_APP
        p = self._proc
        if p is not None and texts != self._texts:              # the option changed: a helper that reads more, or less
            self.stop()
            p = None
        if self._closed or (p is not None and getattr(p, "poll", lambda: None)() is None):
            return
        if time.monotonic() - self._tried < 10:                 # it ended or could not start: not again at once
            return
        self._tried, self._texts = time.monotonic(), texts
        if self.spawn is None and os.name != "nt":
            return
        try:
            self._proc = (self.spawn or (lambda: _powershell("$texts=$%s\n" % str(texts).lower() + _NOTIF_PS)))()
        except Exception:
            self._proc = None
        if self._proc is not None:
            threading.Thread(target=self._read, args=(self._proc,), daemon=True, name="openzoom-notifications").start()

    def _read(self, p):
        try:
            for line in p.stdout:
                if p is self._proc:
                    self.take(line)
        except Exception:
            pass

    def take(self, line):
        self.list = parse_notifications(line)
        self.note = ("Reading the Windows notification pane." if self.list is not None else
                     "Windows does not let the app read the pane (Settings, Privacy & security, Notifications). Counting window titles.")

    def stop(self):
        p, self._proc = self._proc, None
        if p is not None:
            try:
                p.terminate()
            except Exception:
                pass
        self.list, self.note = None, "Off."
        self._tried = -1e9

    def close(self):
        self._closed = True
        self.stop()

    def poll(self, **_):
        self.start()
        if self.list is None:
            self.badges.poll()

    def items(self) -> list:
        """[(app, title, text)] newest first, without the apps to leave out; only as much as the option shows."""
        got, show = self.list, self.show()
        if got is None:
            got = [(a, "", "") for a, n in self.badges.counts.items() for _ in range(n)]
        hide = [h.strip().lower() for h in str(self.options().get("nt_hide", "")).split(",") if h.strip()]
        return [(a, t if show >= T.NOTIF_SENDER else "", x if show >= T.NOTIF_MESSAGE else "") for a, t, x in got
                if not any(h in a.lower() for h in hide)]

    def banners(self) -> list:
        """The banner frame for a notification that just came in, when the option x_notif_banner is on: the screen shows it over its
        page whichever one that is. The notifications already there when this is switched on are not announced."""
        if not self.options().get("x_notif_banner"):
            self._base = None
            return []
        items = self.items()
        kind = (self.list is None, self.show(), str(self.options().get("nt_hide", "")))     # a change of any of these: only remember
        now = {}
        for it in items:
            now[it] = now.get(it, 0) + 1
        base, self._base = self._base, (kind, now)
        if base is None or base[0] != kind:                  # first look, or the source changed: only remember
            return []
        new = [it for it in items if now[it] > base[1].get(it, 0)]
        if not new:
            return []
        app, title, text = new[0]
        say = "%s: %s" % (title, text) if title and text else (text or title or app)
        return [toast_frame(say, 5)]

    def look(self, plain=False) -> dict:
        """The options of the page. plain: for a screen without the looks Glass and Calm."""
        o = self.options()
        return {k: 0 if plain and k == "bp_look" else o[k] for k in T.NOTIF_KEYS if k in o}

    def page(self, plain=False) -> bytes:
        look = self.look(plain)
        key = (self.items(), look)
        if key != self._page[0]:
            self._page = (key, T.notifications_page(look, key[0]))
        return self._page[1]

    def reading(self, plain=False) -> list:
        """[(which notification and part, page)] for browsing on the screen."""
        items, look = self.items(), self.look(plain)
        if (items, look) != self._reading[0]:
            pages, keys = [], []
            for i, img in T.notification_pages(look, items):
                part = sum(k[0] == items[i] for k in keys)
                keys.append((items[i], part))
                pages.append((keys[-1], img))
            self._reading = ((items, look), pages)
        return self._reading[1]

    def values(self):
        return {S["notif_count"]: len(self.items())}

    def strings(self):
        """For themes that show the strings on pages of their own."""
        items, counts = self.items(), {}
        for a, _, _ in items:
            counts[a] = counts.get(a, 0) + 1
        latest = (items[0][0] + (": " + items[0][1] if items[0][1] else "")) if items else ""
        return {T.STR_NOTIF: latest, T.STR_NOTIF_SUM: "  ".join("%d %s" % (n, a) for a, n in sorted(counts.items(), key=lambda kv: -kv[1])[:3])}


class NotificationSource:
    """Counts the unread badges that chat and mail programs put in their window titles: the way that needs no help from
    Windows. PaneSource uses it when the notification pane cannot be read."""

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
    page_cmd = 0x7A                           # the screen's command for page()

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
        return _powershell(_MEDIA_PS)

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

    def page(self, plain=False) -> bytes:
        """The now-playing page for this track and the options (made again only when one of them changed). plain: for a screen without the looks."""
        with self._lock:
            m = self.info
        names = (screen_text(m["artist"]), screen_text(m["title"])) if m else ("", "")
        o = {k: v for k, v in dict(self.options()).items() if k.startswith("np_") or k in ("screen_font", "bp_look")}
        if plain:
            o["bp_look"] = 0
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


def pages_frame(mask: int, toast_flags: int = 0x02, spectrum=None, menu=None, look=None) -> bytes:
    """Command 0x74: which built-in pages exist (bit 0 system, 1 weather, 2 notifications, 3 now playing, 4 timer, 5 typing pet, 6 audio spectrum, 7 calendar, 8 layers, 9 links) and the
    automatic banners (bit 0 layer change, bit 1 low battery).  spectrum: three '#rrggbb' colours of the spectrum page
    (low, middle, top); all black would mean "the screen's own colours", so it is sent as almost black.
    menu: the page menu's look (0 list or 1 knob, signs 0 to 4: screentheme bp_icons); it goes with the colours only, and screens without the menu ignore it.
    look: of these pages, 0 classic, 1 glass, 2 calm (looks.py); one more byte after the menu's."""
    tail = b""
    if spectrum:
        cols = [T.hex565(c) for c in spectrum]
        if not any(cols):
            cols = [0x0001] * 3
        tail = b"".join(bytes((c >> 8, c & 0xFF)) for c in cols)
    high = (mask >> 7) & 0x07                  # pages 7 to 9 (calendar, layers, links): after the colours, or alone as byte 3
    if tail and menu is not None:
        high |= 0x08 | (int(menu[0]) & 1) << 4 | (int(menu[1]) & 7) << 5     # bit 3: a look is given, bit 4: the knob, bits 5 to 7: the signs
    last = bytes((0x80 | int(look) & 3,)) if tail and look is not None else b""
    return screen_frame(0x74, bytes((0, mask & 0x7F, toast_flags & 0xFF)) + tail + (bytes((high,)) if tail or high else b"") + last)
