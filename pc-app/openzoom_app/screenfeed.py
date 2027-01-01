"""Live data for the keyboard screen: the PC measures, the OpenZoom screen firmware (v5 and later) shows.

Values go out as command 0x70 (00, first slot, count, then count 16-bit little-endian values; 0x8000 = no value) and
strings as 0x71 (00, slot, length, text). Which slot appears where is up to the theme (screentheme.SLOTS lists what this
module fills). A value that no source can provide is sent as "no value" and shown as "--": nothing is invented.

Resource use: one frame of about 55 bytes a second; the sensors are read with psutil (cheap), the graphics card with
nvidia-smi every 3 seconds when it is installed, ping with one TCP connection every 5 seconds.
"""
import socket
import subprocess
import threading
import time

from . import looks, oza, screentheme as T
from .weather import screen_frame

NO_VALUE = -0x8000
GPU_EVERY_S = 3.0
PING_EVERY_S = 5.0
ART_EVERY_S = 6.0
COVER_CHECK_S = 3.0                          # ask the screen this often whether it still has the cover (it may have restarted)
GB = 1024.0 ** 3


def value_frames(values: dict):
    """{slot: int or None} -> the 0x70 frames that carry slots 0 to the highest given (one frame)."""
    if not values:
        return []
    last = max(values)
    first = 0
    count = last - first + 1
    payload = bytearray((0, first, count))
    for slot in range(first, last + 1):
        v = values.get(slot)
        v = NO_VALUE if v is None else max(-0x7FFF, min(0x7FFF, int(round(v))))
        payload += v.to_bytes(2, "little", signed=True)
    return [screen_frame(0x70, bytes(payload))]


def string_frame(slot: int, text: str) -> bytes:
    data = text.encode("latin-1", "replace")[:31]
    return screen_frame(0x71, bytes((0, slot, len(data))) + data)


def parse_nvidia_smi(text: str):
    """The csv line of `nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total,clocks.sm,power.draw
    --format=csv,noheader,nounits` -> dict or None."""
    def number(x):
        try:
            return float(x)
        except ValueError:                             # "[N/A]": many laptop cards do not tell their power
            return None
    try:
        util, used, total, clock, power = [number(x) for x in text.strip().splitlines()[0].split(",")[:5]]
    except (IndexError, ValueError):
        return None
    if util is None and total is None:
        return None
    return {"util": util, "mem_used": used, "mem_total": total, "clock": clock, "power": power}


class WindowsGpuLoad:
    """GPU usage of any graphics card (AMD, Intel, NVIDIA) from the Windows "GPU Engine" performance counters, the
    same source Task Manager uses. In-process (pdh.dll), no helper program. Windows 10 1709 or later.
    load() -> percent of the busiest engine type of the busiest adapter, or None if not available."""
    PATH = r"\GPU Engine(*)\Utilization Percentage"

    def __init__(self):
        self.q = self.c = None
        self.ok = False
        try:
            import ctypes
            from ctypes import wintypes
            self.ct, self.wt = ctypes, wintypes
            self.pdh = ctypes.WinDLL("pdh")
            self.q = ctypes.c_void_p()
            self.c = ctypes.c_void_p()
            if self.pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.q)) != 0:
                return
            if self.pdh.PdhAddEnglishCounterW(self.q, self.PATH, 0, ctypes.byref(self.c)) != 0:
                return
            self.pdh.PdhCollectQueryData(self.q)
            self.ok = True
        except (OSError, AttributeError):
            self.ok = False

    def load(self):
        if not self.ok:
            return None
        ct = self.ct

        class Val(ct.Structure):
            _fields_ = [("status", ct.c_ulong), ("value", ct.c_double)]

        class Item(ct.Structure):
            _fields_ = [("name", ct.c_wchar_p), ("val", Val)]
        if self.pdh.PdhCollectQueryData(self.q) != 0:
            return None
        size, count = ct.c_ulong(0), ct.c_ulong(0)
        self.pdh.PdhGetFormattedCounterArrayW(self.c, 0x200, ct.byref(size), ct.byref(count), None)   # PDH_FMT_DOUBLE
        if not size.value:
            return None
        buf = ct.create_string_buffer(size.value)
        if self.pdh.PdhGetFormattedCounterArrayW(self.c, 0x200, ct.byref(size), ct.byref(count), buf) != 0:
            return None
        items = ct.cast(buf, ct.POINTER(Item))
        return busiest_engine([(items[i].name, items[i].val.value) for i in range(count.value) if items[i].val.status in (0, 0x00000000)])


def busiest_engine(samples):
    """[(counter instance name, percent)] -> the load of the busiest engine, 0 to 100 (what Task Manager shows as the
    GPU's utilisation). Instances look like pid_123_luid_0x0_0x13e38_phys_0_eng_3_engtype_3D: the per-process values
    of one engine (luid + phys + eng number) add up, then the busiest engine of all adapters counts. Adding up
    engines of one type would double-count GPUs with several 3D queues."""
    totals = {}
    for name, v in samples:
        low = name.lower()
        if "_luid_" not in low or "_eng_" not in low:
            continue
        engine = low.split("_luid_", 1)[1].split("_engtype_", 1)[0]       # 0x0_0x13e38_phys_0_eng_3
        totals[engine] = totals.get(engine, 0.0) + v
    return min(100.0, max(totals.values())) if totals else None


def _run(args, timeout=2.0):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, creationflags=flags)
        return r.stdout if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def tcp_ping_ms(host: str, port: int = 443, timeout: float = 0.8):
    t0 = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
    except OSError:
        return None
    return (time.perf_counter() - t0) * 1000.0


class Collector:
    """Reads what the PC can provide. Every argument can be replaced in tests."""

    def __init__(self, monitor=None, ps=None, smi=None, ping=None, host="1.1.1.1", clock=time.monotonic, disk_path=None,
                 gpu_counter=None, main_adapter=False):
        import os
        self.gpu_counter = gpu_counter if gpu_counter is not None else (WindowsGpuLoad if os.name == "nt" else None)
        self.monitor, self.ps, self.smi, self.ping, self.clock = monitor, ps, smi, ping, clock
        self.host = host
        self.main_adapter = main_adapter       # net_down / net_up come from the adapter the internet goes through (Qt interface)
        self.disk_path = disk_path
        self._net = self._net_name = self._disk = None
        self._gpu_counter = None
        self.extras = []                 # screenextras sources: poll(), values(), strings()
        self._gpu = (-1e9, None)
        self._ping = (-1e9, None)

    def _psutil(self):
        if self.ps is None:
            try:
                import psutil
                self.ps = psutil
            except ImportError:
                self.ps = False
        return self.ps or None

    def _rates(self, prev, cur, now, fields):
        if prev is None:
            return None
        dt = now - prev[0]
        if dt <= 0:
            return None
        return [max(0.0, (cur[i] - prev[1][i]) / dt) for i in range(len(fields))]

    def values(self) -> dict:
        v = {slot: None for slot in T.SLOTS.values()}
        S = T.SLOTS
        now = self.clock()
        if self.monitor is not None:
            try:
                m = self.monitor.sample()
                v[S["cpu_temp"]] = m["cpu"].value
                v[S["gpu_temp"]] = m["gpu"].value
                v[S["cpu_fan"]] = m["fan"].value
            except Exception:
                pass
        ps = self._psutil()
        if ps:
            try:
                v[S["cpu_load"]] = ps.cpu_percent(interval=None)
                mem = ps.virtual_memory()
                v[S["ram_pct"]] = mem.percent
                v[S["ram_used"]] = (mem.total - mem.available) / GB * 10
                v[S["ram_total"]] = mem.total / GB * 10
                f = ps.cpu_freq()
                v[S["cpu_mhz"]] = f.current if f else None
            except Exception:
                pass
            try:
                if self.main_adapter:
                    from . import sysinfo
                    cur = tuple(sysinfo.main_adapter_io(ps))
                    name = sysinfo.main_adapter(ps)
                    if name != self._net_name:         # another adapter (a VPN, Wi-Fi to cable) counts from somewhere else
                        self._net, self._net_name = None, name
                else:
                    n = ps.net_io_counters()
                    cur = (n.bytes_recv, n.bytes_sent)
                r = self._rates(self._net, cur, now, cur)
                self._net = (now, cur)
                if r:
                    v[S["net_down"]], v[S["net_up"]] = r[0] / 1e6 * 10, r[1] / 1e6 * 10
            except Exception:
                pass
            try:
                d = ps.disk_io_counters()
                cur = (d.read_bytes, d.write_bytes)
                r = self._rates(self._disk, cur, now, cur)
                self._disk = (now, cur)
                if r:
                    v[S["disk_read"]], v[S["disk_write"]] = r[0] / 1e6 * 10, r[1] / 1e6 * 10
                path = self.disk_path or ("C:\\" if __import__("os").name == "nt" else "/")
                v[S["disk_pct"]] = ps.disk_usage(path).percent
            except Exception:
                pass
        if now - self._gpu[0] >= GPU_EVERY_S:
            text = (self.smi or (lambda: _run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total,"
                                               "clocks.sm,power.draw", "--format=csv,noheader,nounits"])))()
            self._gpu = (now, parse_nvidia_smi(text) if text else None)
        g = self._gpu[1]
        if g:
            v[S["gpu_load"]] = g["util"]
            v[S["vram_pct"]] = g["mem_used"] / g["mem_total"] * 100 if g["mem_total"] and g["mem_used"] is not None else None
            v[S["vram_used"]] = g["mem_used"] / 1024 * 10 if g["mem_used"] is not None else None
            v[S["vram_total"]] = g["mem_total"] / 1024 * 10 if g["mem_total"] is not None else None
            v[S["gpu_mhz"]] = g["clock"]
            v[S["power"]] = g["power"]
        if self.ping is not False and now - self._ping[0] >= PING_EVERY_S:      # ping=False: never measured (the Qt interface)
            self._ping = (now, (self.ping or tcp_ping_ms)(self.host))
        if v[S["gpu_load"]] is None:          # no nvidia-smi: the Windows counters cover AMD, Intel and NVIDIA
            if self._gpu_counter is None:
                self._gpu_counter = self.gpu_counter() if self.gpu_counter else False
            if self._gpu_counter:
                v[S["gpu_load"]] = self._gpu_counter.load()
        v[S["ping"]] = self._ping[1]
        out = {k: (None if x is None else int(round(x))) for k, x in v.items()}
        for src in self.extras:
            try:
                src.poll()
                out.update(src.values())
            except Exception:
                pass                                 # one broken source must not stop the others
        return out

    def banners(self) -> list:
        """Banner frames for things that just happened on the PC (a notification came in); sent at once, every second."""
        out = []
        for src in self.extras:
            try:
                out += getattr(src, "banners", lambda: [])()
            except Exception:
                pass
        return out

    def extra_frames(self) -> list:
        """Bulky frames (album art) from the sources; the feeder sends them now and then, not every second."""
        out = []
        for src in self.extras:
            try:
                out += getattr(src, "frames", lambda: [])()
            except Exception:
                pass
        return out

    def cover(self):
        """(sum, pixels) of the album cover to show, (0, b"") for none, or None when no source knows covers."""
        for src in self.extras:
            if hasattr(src, "cover"):
                return src.cover()
        return None

    def pages(self, plain=False) -> list:
        """[(command, image)]: the pages the sources design (now playing, notifications). plain: for a screen without the looks (looks.py)."""
        return [(src.page_cmd, src.page(True) if plain else src.page()) for src in self.extras if hasattr(src, "page_cmd")]

    def reading(self, plain=False):
        """The notifications to browse on the screen, or None when no source knows them."""
        return next((src.reading(True) if plain else src.reading() for src in self.extras if hasattr(src, "reading")), None)

    def strings(self) -> dict:
        out = {}
        for src in self.extras:
            try:
                out.update(src.strings())
            except Exception:
                pass
        return out


BURST_FRAMES = 8   # this many frames in one send (album art: 22) first switch the link to 921600 baud


def usb_sender():
    """-> send(frames): opens the keyboard's raw HID interface, checks that the screen runs the OpenZoom firmware
    (cached for 30 s), sends the frames. Raises oza.OzaError with a short reason."""
    from . import hid as hidt, weather
    state = {"checked": -1e9, "ok": False}
    fast = oza.FastLink()                        # bursts (album art) go at 921600 baud (docs/screen-speed.md)

    def radio():
        from . import ble_feed                   # late: ble_feed imports this module
        return ble_feed.radio if ble_feed.fallback() else None      # the Radio; its screen_link stands for the cable link

    def send(frames):
        r = radio()
        if r is not None:
            return r.send(frames)

        def job(link):
            if len(frames) >= BURST_FRAMES:
                fast.tick(link)
            for f in frames:
                link.send(f)
        connected(job)

    def connected(job):
        if not state["ok"] and time.monotonic() - state["checked"] < 30:
            raise oza.OzaError("The screen does not run the OpenZoom screen firmware (checked again every 30 s).")
        with weather._send_lock:
            path = hidt.find_raw_path()
            if not path:
                raise oza.OzaError("Keyboard not found (USB cable).")
            t = hidt.Transport(path)
            try:
                link = oza.UsbLink(t)
                if time.monotonic() - state["checked"] > 30:
                    state["ok"] = oza.is_openzoom_screen(link)
                    state["checked"] = time.monotonic()
                if not state["ok"]:
                    raise oza.OzaError("The screen does not run the OpenZoom screen firmware.")
                return job(link)
            finally:
                t.close()
    # over Bluetooth the same commands go over the radio (ble_feed.screen)
    send.ready = lambda: bool(hidt.find_raw_path()) or radio() is not None      # cheap: is there anything to send to?
    send.cover = lambda cover: (oza.put_cover(radio().screen_link, cover) if radio()
                                else connected(lambda link: oza.put_cover(link, cover, before=lambda: fast.tick(link))))
    send.page = lambda cmd, img: (oza.put_page(radio().screen_link, cmd, img) if radio()
                                  else connected(lambda link: oza.put_page(link, cmd, img)))
    send.read = lambda pages, new: (oza.put_notifications(radio().screen_link, pages, new) if radio()
                                    else connected(lambda link: oza.put_notifications(link, pages, new, before=lambda: fast.tick(link))))
    return send


class Feeder:
    """Sends the values to the screen on a background thread. status() says how it is going."""

    def __init__(self, collector, send, interval_s=1.0, sleep=None):
        self.collector, self.send, self.interval = collector, send, interval_s
        self._stop = threading.Event()
        self._thread = None
        self.note = "Off."
        self.sent = 0
        self._sleep = sleep or (lambda s: self._stop.wait(s))
        self.paused = threading.Event()      # set while an upload owns the link: nothing is sent
        self._strings, self._strings_at, self._periodic_at, self._art_at = {}, -1e9, -1e9, -1e9
        self._cover_id, self._cover_at, self._cover_kept = 0, -1e9, False
        self._read_sent = (None, -1e9)
        self._pages_sent = {}                       # command -> (image, when)
        self._failed = False                        # the last send did not get through
        self._plain_until = -1e9                    # the screen refused a page in a look: until then it gets the classic ones

    def start(self):
        before = self._thread
        if before and before.is_alive():
            if not self._stop.is_set():
                return
        else:
            before = None
        self._stop = threading.Event()               # its own: one that is still finishing after stop() must not go on, nor stop this one
        self._thread = threading.Thread(target=self._after, args=(before,), daemon=True, name="openzoom-feed")
        self._thread.start()

    def stop(self):
        self._stop.set()
        self.note = "Off."

    def _after(self, before):
        if before is not None:
            before.join()                            # one at a time reads the sensors
        self.run()

    def _designed(self, get):
        return get(True) if time.monotonic() < self._plain_until else get()

    def _refused(self, img) -> bool:
        """The screen did not take a page: if it was in a look, an older screen gets the classic ones for a while."""
        if not looks.of(img):
            return False
        self._plain_until = time.monotonic() + 120.0
        return True

    def _page(self):
        """Keep the pages the PC designs in place; asked again every few seconds, the screen may have restarted."""
        put, get = getattr(self.send, "page", None), getattr(self.collector, "pages", None)
        for cmd, img in (self._designed(get) if put and get else ()):
            now, (old, at) = time.monotonic(), self._pages_sent.get(cmd, (None, -1e9))
            if now < at or (img == old and now - at < COVER_CHECK_S):
                continue
            self._pages_sent[cmd] = (img, now)
            took = put(cmd, img)
            if took is None:
                self._pages_sent[cmd] = (img, now + 30.0)      # an older screen firmware: it has its own page only
            elif took is False and self._refused(img):
                self._pages_sent.pop(cmd)                      # the classic one with the next turn

    def _read(self):
        """The same for the notifications that can be browsed on the screen: [(key, image)]."""
        put, get = getattr(self.send, "read", None), getattr(self.collector, "reading", None)
        pages = self._designed(get) if put and get else None
        now, (old, at) = time.monotonic(), self._read_sent
        if pages is None or now < at or (pages == old and now - at < COVER_CHECK_S):
            return
        keys, new = [k for k, _ in pages], 0
        for i, (k, _) in enumerate(old or ()):               # the first old one that is still there
            if k in keys:
                new = keys.index(k) - i
                break
        self._read_sent = (pages, now)
        took = put([img for _, img in pages], new)
        if took is None:
            self._read_sent = (pages, now + 30.0)
        elif took is False and pages and self._refused(pages[0][1]):
            self._read_sent = (None, -1e9)

    def _cover(self):
        """Keep the screen's album cover right. Screens that cannot keep one get the small picture again and again."""
        put, get = getattr(self.send, "cover", None), getattr(self.collector, "cover", None)
        cover = get() if put and get else None
        now = time.monotonic()
        if cover is None or (cover[0] == self._cover_id and now - self._cover_at < COVER_CHECK_S):
            return
        self._cover_id, self._cover_at = cover[0], now
        try:
            self._cover_kept = put(cover)
        except oza.OzaError:
            self._cover_kept = True                        # it can, this one only got lost: not the small picture instead
            raise

    @staticmethod
    def _reachable(ready):
        try:
            return bool(ready())
        except Exception:
            return True                             # cannot tell: try as before

    def run(self):
        stop = self._stop
        while not stop.is_set():
            t0 = time.monotonic()
            if self.paused.is_set() or oza.UPLOAD_ACTIVE.is_set():
                self.note = "Paused during the upload."
                self._sleep(0.2)
                continue
            ready = getattr(self.send, "ready", None)
            if self._failed and ready is not None and not self._reachable(ready):
                # nothing to send to (keyboard unplugged): the sensors are not read and nvidia-smi is not started every
                # few seconds for nothing; the banners are only taken, so that old ones do not all come at the next plug-in
                try:
                    getattr(self.collector, "banners", lambda: [])()
                except Exception:
                    pass
                self._sleep(self.interval)
                continue
            try:
                frames = value_frames(self.collector.values())
                strs = self.collector.strings() if hasattr(self.collector, "strings") else {}
                again = time.monotonic() - self._strings_at >= 5.0           # every 5 s all of them, in case the screen lost them
                for slot, text in strs.items():
                    if self._strings.get(slot) != text or again:
                        frames.append(string_frame(slot, text))
                ex = getattr(self.collector, "extra_frames", None)
                if ex and not self._cover_kept and time.monotonic() - self._art_at >= ART_EVERY_S:   # the screen's page redraw wipes the art: send it again
                    self._art_at = time.monotonic()
                    frames += ex()
                frames += getattr(self.collector, "banners", lambda: [])()
                periodic = getattr(self.collector, "periodic", None)    # settings the screen forgets at power-off, resent
                if periodic and time.monotonic() - self._periodic_at >= 30.0:
                    frames += periodic()
                    self._periodic_at = time.monotonic()
                self.send(frames)
                self._failed = False
                if again and strs:          # (this was reset by every value frame, so the 5 s repeat never came)
                    self._strings_at = time.monotonic()
                self._strings = dict(strs)  # only once sent: a change that did not get through goes out again
                self._page()
                self._read()
                self._cover()
                self.sent += 1
                self.note = "Sending every %g s (%d sent)." % (self.interval, self.sent)
            except Exception as e:                     # the keyboard is often just not connected
                self._failed = True
                self.note = str(e)
                from . import ble_feed
                if ble_feed.fallback():
                    ble_feed._note("live data: %s" % e)
            self._sleep(max(0.05, self.interval - (time.monotonic() - t0)))
