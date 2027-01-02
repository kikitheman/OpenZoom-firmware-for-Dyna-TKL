"""The app's live screen data over Bluetooth when the keyboard cannot be reached over the cable (setting
"screen_bluetooth", on by default; needs pairing).

One authenticated link on a thread of its own, shared by the live feed, the spectrum and theme uploads. It takes the
same A5 frames as the cable senders. What the radio does not accept (album cover, PC pages, brightness, timers) is
left out. State is sent only when it changed; weather at most once an hour."""
from . import applog
import asyncio
import concurrent.futures
import os
import threading
import time

from . import ble_link as B, ble_provision as P, hid, oza, screenextras, screenfeed, screentheme as T, settings
from .via import TransportError, foreign
from .weather import screen_frame

RETRY_S = 10.0          # between connection attempts
REFRESH_S = 30.0        # unchanged values are repeated this often, in case the screen lost them (weather: not)
WEATHER_S = 3600.0
_WEATHER = frozenset(slot for name, slot in T.SLOTS.items() if name.startswith("wx_"))
_checked = (-1e9, False)


def _cable() -> bool:
    return bool(hid.find_raw_path())


def fallback() -> bool:
    """True: send over Bluetooth, because there is no cable, this PC is paired and the setting allows it."""
    global _checked
    if time.monotonic() - _checked[0] > 2.0:
        use = bool(settings.get("screen_bluetooth")) and not _cable() and P.KeyStore().load_active() is not None
        _checked = (time.monotonic(), use)
    return _checked[1]


def split_values(payload: bytes):
    """A 0x70 payload (00 first count values) -> [(frame, key, every)]: weather apart from the rest, so that a change
    of the processor load does not resend it."""
    first, count = payload[1], payload[2]
    runs = []
    for i in range(count):
        slot, v = first + i, payload[3 + 2 * i:5 + 2 * i]
        weather = slot in _WEATHER
        if not runs or runs[-1][0] != weather:
            runs.append((weather, slot, []))
        runs[-1][2].append(v)
    empty = screenfeed.NO_VALUE.to_bytes(2, "little", signed=True)
    out = []
    for weather, slot, vals in runs:
        frame = screen_frame(0x70, bytes((0, slot, len(vals))) + b"".join(vals))
        # no hour's wait while there is no weather yet: the first real values must not be held back
        out.append((frame, bytes((0x70, slot)), WEATHER_S if weather and any(v != empty for v in vals) else 0.0))
    return out


def _note(text: str, name: str = "bluetooth.log"):
    """Why a link had trouble: a short log beside the settings (no payloads, no key)."""
    applog.write("bluetooth" if name == "bluetooth.log" else "screen", applog._clean(text)[:300])
    try:
        p = os.path.join(os.path.dirname(settings.path()), name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "a" if not os.path.exists(p) or os.path.getsize(p) < 100000 else "w", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%H:%M:%S"), applog._clean(text)[:300]))
    except OSError:
        pass


class Radio:
    def __init__(self, make_link=None):
        self._make = make_link or self._paired_link
        self.link = None
        self._loop = None
        self._lock = None
        self._starting = threading.Lock()
        self._next_try = self._refreshed = self._timed = -1e9
        self._streaming = None
        self._missed = 0

    @staticmethod
    def _paired_link():
        key = P.KeyStore().load_active()
        if key is None:
            raise oza.OzaError("Not paired over Bluetooth yet (Pair over Bluetooth).")
        return B.BleLink(B.BleakTransport(B.DEFAULT_NAME, None), key)

    def _submit(self, coro):
        with self._starting:                         # the live feed, the spectrum and the settings begin on threads of their own
            if self._loop is None:
                self._lock, loop = asyncio.Lock(), asyncio.new_event_loop()
                threading.Thread(target=loop.run_forever, daemon=True, name="openzoom-radio").start()
                self._loop = loop
        return asyncio.run_coroutine_threadsafe(coro, self._loop)

    async def _drop(self):
        link, self.link = self.link, None
        if link is not None:
            try:
                await link.close()
            except Exception:
                pass

    async def _job(self, job):
        async with self._lock:
            try:
                if self.link is None:
                    if time.monotonic() < self._next_try:
                        raise oza.OzaError("Screen not reachable over Bluetooth, trying again shortly.")
                    self._next_try = time.monotonic() + RETRY_S
                    link = self._make()
                    try:
                        await link.connect()
                        await link.negotiate()
                    except BaseException:                   # the screen takes one connection only: a half-made one would keep the next away
                        try:
                            await link.close()
                        except Exception:
                            pass
                        raise
                    self.link, self._timed = link, -1e9
                if time.monotonic() - self._timed > WEATHER_S:
                    await self.link.set_time()
                    self._timed = time.monotonic()
                result = await job(self.link)
                self._missed = 0
                return result
            except oza.OzaError:
                raise
            except Exception as e:
                _note("%s: %s" % (type(e).__name__, e) + "".join("; " + x for x in getattr(self.link, "errors", [])[-3:]))
                self._missed += 1
                if isinstance(e, asyncio.TimeoutError) and self.link is not None and self._missed < 3:
                    raise oza.OzaError("Bluetooth: no answer")      # one lost answer is no reason to drop the link
                await self._drop()
                raise oza.OzaError("Bluetooth: %s" % (str(e) or type(e).__name__))

    def _wait(self, job, timeout=30):
        """Runs job(link) and waits for it. One that has not had its turn by then (a theme upload holds the link) is dropped: left in
        the queue it would run later, after its caller had given up or sent it again."""
        started = threading.Event()

        async def run(link):
            started.set()
            return await job(link)
        future = self._submit(self._job(run))
        try:
            return future.result(timeout)
        except concurrent.futures.TimeoutError:
            if not started.is_set():
                future.cancel()
            raise oza.OzaError("Bluetooth: busy, try again")

    async def _frames(self, link, frames):
        if time.monotonic() - self._refreshed > REFRESH_S:
            self._refreshed = time.monotonic()
            for key in [k for k in link._have if k[0] != 0x70 or k[1] not in _WEATHER]:
                del link._have[key]
        for f in frames:
            cmd, payload = f[1], f[4:-1]
            if cmd == 0x70:
                for frame, key, every in split_values(payload):
                    await link.update(frame[1:2] + frame[4:-1], key, every)
            elif cmd == 0x71:
                await link.update(f[1:2] + payload, f[1:2] + payload[1:2])
            elif cmd == 0x74:
                await link.update(f[1:2] + payload)
            elif cmd == 0x72:                      # a banner is an event, not a state: every one goes out
                await link.request(cmd, payload)

    def sync_time(self, dt):
        """Sets the screen's clock over the link already open (the screen takes one connection only)."""
        async def job(link):
            if await link.set_time(dt):
                raise oza.OzaError("The screen refused the time.")
        self._wait(job)

    def send_weather(self, city: str):
        """The weather for `city` to the screen now (no cable: the cable's weather report goes through the keyboard)."""
        w = screenextras.lookup_full(city)
        for k in [k for k in getattr(self.link, "_have", {}) if k[0] == 0x70 and k[1] in _WEATHER]:
            del self.link._have[k]                       # asked for by hand: no hour's wait
        frames = screenfeed.value_frames(screenextras.weather_slots(w))
        self.send(frames + [screenfeed.string_frame(T.STR_WEATHER, screenextras.screen_text(w["name"]))])

    def send(self, frames):
        self._wait(lambda link: self._frames(link, frames))

    def stream(self, frame: bytes):
        """The spectrum: not waited for. A frame is dropped while the one before it is still on its way."""
        last = self._streaming
        if last is not None and not last.done():
            return
        if last is not None and last.exception():
            self._streaming = None
            raise last.exception()
        self._streaming = self._submit(self._job(lambda link: link.update(frame[1:2] + frame[4:-1], stream=True)))
        try:
            self._streaming.result(0.1)
        except concurrent.futures.TimeoutError:
            pass

    def call(self, cmd: int, payload: bytes, timeout: float = 3.0):
        """One command and its answer -> (status, data)."""
        return self._wait(lambda link: link.request(cmd, payload, timeout=timeout))

    def upload_theme(self, image: bytes, progress=None):
        self._submit(self._job(lambda link: link.upload_theme(image, progress))).result(300 + len(image) // 1500)     # about 4 to 7 KB/s

    def close(self):
        if self._loop is not None:
            try:
                self._submit(self._drop()).result(5)
            except Exception:
                pass


radio = Radio()


class ScreenOverRadio:
    """What oza.put_cover / put_page / put_notifications need of a link, over the radio."""

    def request(self, cmd: int, payload: bytes, timeout: float = 1.2):
        status, data = radio.call(cmd, payload, max(timeout, 3.0))
        return b"\xfe" + data if not status and data else None      # as the cable's reply: FE status value(4)

    def send(self, frame: bytes):
        radio.call(frame[1], frame[4:-1])


screen = ScreenOverRadio()
Radio.screen_link = screen

VIA_CMD = 0x7D


class ViaOverRadio:
    """The keyboard's settings reports over the screen's Bluetooth, as a transport for via.Via (exchange, close).
    The keyboard refuses macros, EEPROM reset and the bootloader on this path (zd_btvia_core.h)."""

    def exchange(self, data: bytes) -> bytes:
        for again in (True, True, False):       # these reports may be repeated (the cable code does the same)
            try:
                status, reply = radio.call(VIA_CMD, b"\0" + bytes(data))
                if status or len(reply) != 32 or not foreign(bytes(data), bytes(reply)):
                    break
                if not again:                       # a late answer to an earlier question, three times
                    raise TransportError("The keyboard's answers over Bluetooth do not fit the questions.")
            except oza.OzaError as e:
                if not again:
                    raise TransportError(str(e))
        if status or len(reply) != 32:
            raise TransportError("The keyboard did not answer over Bluetooth (update the screen and keyboard firmware).")
        return bytes(reply)

    def close(self):
        pass                                        # the radio link is shared with the live data
