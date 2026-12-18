"""Audio spectrum for the keyboard screen's "Audio spectrum" page: capture the sound the PC plays, split it into
log-spaced bands and send the band levels to the screen about 20 times a second (screen command 0x75).

Nothing runs unless the page is wanted: `SpectrumFeed.start()` opens the capture and starts the single worker thread,
`stop()` closes the capture and ends the thread. The app starts it only while the setting is on (default: off).

Frame (screen firmware, docs/screen-spectrum.md):  A5 75 len(2) | 00 n b0 .. b(n-1) | checksum, n = 1..24 bytes of
0-255.  The screen sends no answer, raises a bar at once and lets it fall by itself, and redraws only the bars that
changed.  16 bands make a 23-byte frame, which fits one keyboard report (24 bytes); 24 bands need two.

Capture, tried in this order (whatever is installed): `pyaudiowpatch` (WASAPI loopback, no numpy needed), `soundcard`
(loopback, needs numpy), `sounddevice` (only if its PortAudio supports loopback, or the PC has a "Stereo Mix" input).
Analysis uses numpy's FFT when numpy is installed, else a small pure Python FFT (12 kHz sample rate, top band
about 5 kHz).

Status: the analysis, framing, smoothing and worker are unit tested with fake sources.  The capture back ends and the
keyboard path are NOT tested on hardware (no audio device or keyboard was used while writing this).
"""
import array
import math
import threading
import time

from . import oza
from .weather import screen_frame

CMD_SPECTRUM = 0x75
BANDS = 16                      # bars of the built-in page (screentheme.SPECTRUM_BARS)
MAX_BANDS = 24
RATE_HZ = 20.0
F_LO, F_HI = 40.0, 16000.0
DB_LO, DB_HI = -70.0, -20.0     # level 0 at -70 dBFS in a band, 255 at -20 dBFS (after the tilt below)
TILT_DB_PER_OCTAVE = 3.0        # music has less energy up high: lift the bands by this much per octave above 1 kHz
FFT_SIZE = 2048                 # numpy path: window of samples (43 ms at 48 kHz)
PYFFT_SIZE = 512                # Python path: window after decimation to about 12 kHz (43 ms)
KEEPALIVE_S = 1.0               # an unchanged picture is sent this often at most (silence: the screen lets the bars sink)


class SpectrumError(Exception):
    pass


def spectrum_frame(levels) -> bytes:
    """Levels 0-255 (1 to 24 of them) -> the 0x75 frame."""
    n = len(levels)
    if not 1 <= n <= MAX_BANDS:
        raise ValueError("1 to %d bands" % MAX_BANDS)
    return screen_frame(CMD_SPECTRUM, bytes((0, n)) + bytes(max(0, min(255, int(v))) for v in levels))


def band_edges(n: int, sample_rate: float, f_lo: float = F_LO, f_hi: float = F_HI):
    """n log-spaced (low, high) frequency pairs from f_lo up to f_hi (at most 45 % of the sample rate)."""
    f_hi = min(f_hi, 0.45 * sample_rate)
    r = (f_hi / f_lo) ** (1.0 / n)
    return [(f_lo * r ** i, f_lo * r ** (i + 1)) for i in range(n)]


def to_level(amplitude: float, f_centre: float, gain_db: float = 0.0) -> int:
    """Amplitude of a band (1.0 = a full-scale sine) -> 0-255, with the spectral tilt."""
    db = 20.0 * math.log10(max(amplitude, 1e-9)) + TILT_DB_PER_OCTAVE * math.log2(f_centre / 1000.0) + gain_db
    return max(0, min(255, int(round((db - DB_LO) * 255.0 / (DB_HI - DB_LO)))))


def smooth(prev, new, attack=0.7, release=0.35):
    """Light smoothing on the PC (the screen adds its own fall-off): a rise follows quickly, a fall slowly."""
    return [int(round(p + (v - p) * (attack if v > p else release))) for p, v in zip(prev, new)]


# ------------------------------------------------------------------ analysis

class FftAnalyzer:
    """numpy path: Hann window, rfft, the strongest bin of each band."""

    def __init__(self, n, sample_rate, size=FFT_SIZE, gain_db=0.0):
        import numpy as np
        self.np, self.size, self.sample_rate, self.gain_db = np, size, sample_rate, gain_db
        self.window = np.hanning(size)
        self.norm = 2.0 / self.window.sum()
        edges = band_edges(n, sample_rate)
        hz = sample_rate / size
        self.bins = []
        for lo, hi in edges:
            a = int(round(lo / hz))
            b = max(a + 1, int(round(hi / hz)))
            self.bins.append((a, b))
        self.centres = [math.sqrt(lo * hi) for lo, hi in edges]

    def levels(self, samples):
        np = self.np
        x = np.asarray(samples, dtype=np.float32)[-self.size:]
        if len(x) < self.size:
            x = np.concatenate((np.zeros(self.size - len(x), dtype=np.float32), x))
        mag = np.abs(np.fft.rfft(x * self.window)) * self.norm
        return [to_level(float(mag[a:b].max()), c, self.gain_db) for (a, b), c in zip(self.bins, self.centres)]


class PyFftAnalyzer:
    """Pure Python path: average groups of samples down to about 12 kHz, then a small radix-2 FFT (512 points) over a
    Hann window.  The same band mapping as the numpy path, but the top band ends near 5.4 kHz."""

    def __init__(self, n, sample_rate, size=PYFFT_SIZE, gain_db=0.0):
        self.size, self.gain_db = size, gain_db
        self.decimate = max(1, int(sample_rate // 12000))
        self.rate = sample_rate / self.decimate
        bits = size.bit_length() - 1
        self.rev = [int(format(i, "0%db" % bits)[::-1], 2) for i in range(size)]
        self.cos = [math.cos(2.0 * math.pi * k / size) for k in range(size // 2)]
        self.sin = [-math.sin(2.0 * math.pi * k / size) for k in range(size // 2)]
        self.window = [0.5 - 0.5 * math.cos(2.0 * math.pi * i / (size - 1)) for i in range(size)]
        self.norm = 2.0 / sum(self.window)
        edges = band_edges(n, self.rate)
        hz = self.rate / size
        self.bins = []
        for lo, hi in edges:
            a = int(round(lo / hz))
            self.bins.append((a, max(a + 1, int(round(hi / hz)))))
        self.centres = [math.sqrt(lo * hi) for lo, hi in edges]

    def levels(self, samples):
        d, size = self.decimate, self.size
        need = size * d
        x = list(samples[-need:])
        if len(x) < need:
            x = [0.0] * (need - len(x)) + x
        if d > 1:
            x = [sum(x[i:i + d]) / d for i in range(0, need, d)]
        re = [x[r] * self.window[r] for r in self.rev]
        im = [0.0] * size
        cos, sin = self.cos, self.sin
        half = 1
        while half < size:
            step = size // (2 * half)
            for start in range(0, size, 2 * half):
                k = 0
                for j in range(start, start + half):
                    wr, wi, m = cos[k], sin[k], j + half
                    tr = re[m] * wr - im[m] * wi
                    ti = re[m] * wi + im[m] * wr
                    re[m], im[m] = re[j] - tr, im[j] - ti
                    re[j] += tr
                    im[j] += ti
                    k += step
            half *= 2
        out = []
        for (a, b), c in zip(self.bins, self.centres):
            peak = max(re[i] * re[i] + im[i] * im[i] for i in range(a, b))
            out.append(to_level(math.sqrt(peak) * self.norm, c, self.gain_db))
        return out


def make_analyzer(n, sample_rate, use_numpy=None, gain_db=0.0):
    """FftAnalyzer when numpy is installed (use_numpy None), else PyFftAnalyzer."""
    if use_numpy is None or use_numpy:
        try:
            return FftAnalyzer(n, sample_rate, gain_db=gain_db)
        except ImportError:
            if use_numpy:
                raise
    return PyFftAnalyzer(n, sample_rate, gain_db=gain_db)


# ------------------------------------------------------------------ capture back ends: start(), stop(), read(), sample_rate

class _CallbackSource:
    """Base for sources whose library calls us with blocks of interleaved float32 samples."""
    paced = False                      # False: the worker waits for its interval before read()

    def __init__(self):
        self.sample_rate = 48000
        self._chunks = []
        self._lock = threading.Lock()

    def _push(self, raw: bytes, channels: int):
        a = array.array("f")
        a.frombytes(raw[:len(raw) // 4 * 4])
        mono = [sum(a[i:i + channels]) / channels for i in range(0, len(a) - channels + 1, channels)] if channels > 1 else list(a)
        with self._lock:
            self._chunks.append(mono)
            if len(self._chunks) > 64:               # nobody reads: keep the memory bounded
                del self._chunks[:32]

    def read(self):
        with self._lock:
            chunks, self._chunks = self._chunks, []
        return [v for c in chunks for v in c]


class WpatchSource(_CallbackSource):
    """WASAPI loopback of the default output device through `pyaudiowpatch` (a PyAudio fork)."""

    def start(self):
        import pyaudiowpatch as pa
        self._pa = pa.PyAudio()
        try:
            api = self._pa.get_host_api_info_by_type(pa.paWASAPI)
            dev = self._pa.get_device_info_by_index(api["defaultOutputDevice"])
            if not dev.get("isLoopbackDevice"):
                for lb in self._pa.get_loopback_device_info_generator():
                    if dev["name"] in lb["name"]:
                        dev = lb
                        break
                else:
                    raise SpectrumError("No loopback device for %s." % dev["name"])
            ch = int(dev["maxInputChannels"])
            self.sample_rate = int(dev["defaultSampleRate"])

            def cb(data, frames, info, status):
                self._push(data, ch)
                return (None, pa.paContinue)
            self._stream = self._pa.open(format=pa.paFloat32, channels=ch, rate=self.sample_rate, input=True,
                                         input_device_index=dev["index"], frames_per_buffer=1024, stream_callback=cb)
        except Exception:
            self._pa.terminate()
            raise

    def stop(self):
        try:
            self._stream.stop_stream()
            self._stream.close()
        finally:
            self._pa.terminate()


class SoundcardSource:
    """Loopback of the default speaker through `soundcard` (needs numpy).  Blocking reads pace the worker."""
    paced = True

    def start(self):
        import soundcard as sc
        spk = sc.default_speaker()
        mic = sc.get_microphone(id=str(spk.name), include_loopback=True)
        self.sample_rate = 48000
        self._rec = mic.recorder(samplerate=self.sample_rate, channels=2)
        self._rec.__enter__()
        self._hop = int(self.sample_rate / RATE_HZ)

    def read(self):
        return self._rec.record(numframes=self._hop).mean(axis=1)

    def stop(self):
        self._rec.__exit__(None, None, None)


class SoundDeviceSource(_CallbackSource):
    """`sounddevice`: WASAPI loopback if this PortAudio build has it (the stock one does not), else an input device named
    like "Stereo Mix" (a recording device some sound cards offer; it has to be enabled in Windows)."""

    def start(self):
        import sounddevice as sd
        kw = {"dtype": "float32"}
        dev = None
        if audio_is_windows():
            try:
                info = sd.query_devices(kind="output")
                kw["extra_settings"] = sd.WasapiSettings(loopback=True)      # not in the stock sounddevice: TypeError
                dev = info["index"]
                kw["channels"] = max(1, min(2, int(info["max_output_channels"])))
            except TypeError:
                kw.pop("extra_settings", None)
        if dev is None:
            for i, d in enumerate(sd.query_devices()):
                if d["max_input_channels"] > 0 and any(k in d["name"].lower() for k in ("stereo mix", "loopback", "what u hear")):
                    dev, kw["channels"] = i, min(2, int(d["max_input_channels"]))
                    break
        if dev is None:
            raise SpectrumError("sounddevice cannot capture what the PC plays. Install pyaudiowpatch (pip install pyaudiowpatch) "
                                "or enable a \"Stereo Mix\" recording device.")
        self.sample_rate = int(sd.query_devices(dev)["default_samplerate"])
        ch = kw["channels"]
        self._stream = sd.RawInputStream(device=dev, samplerate=self.sample_rate,
                                         callback=lambda data, frames, t, status: self._push(bytes(data), ch), **kw)
        self._stream.start()

    def stop(self):
        self._stream.stop()
        self._stream.close()


def audio_is_windows():
    import sys
    return sys.platform.startswith("win")


def _wasapi():
    from .wasapi import WasapiSource
    return WasapiSource()


BACKENDS = ((("Windows audio", _wasapi),) if audio_is_windows() else ()) + (("pyaudiowpatch", WpatchSource), ("soundcard", SoundcardSource), ("sounddevice", SoundDeviceSource))


def open_source(backends=BACKENDS):
    """-> a started capture source of the first back end that works. Raises SpectrumError with the reasons."""
    errors = []
    for name, cls in backends:
        src = cls()
        try:
            src.start()
            src.name = name
            return src
        except ImportError:
            errors.append("%s is not installed" % name)
        except Exception as e:
            errors.append("%s: %s" % (name, e))
    raise SpectrumError("No audio capture available (%s)." % "; ".join(errors))


# ------------------------------------------------------------------ sending

class UsbSender:
    """send(frame): the frame to the screen over the keyboard's raw HID interface.  Keeps the device open between frames
    (the 1 s feed opens it every time, too slow for 20 a second) and takes the app's shared send lock per frame."""

    def __init__(self, fast=True):
        self.t = self.link = None
        self.checked = False
        self.fast = oza.FastLink() if fast else None      # 921600 baud while the spectrum runs (docs/screen-speed.md)

    def close(self):
        t, self.t, self.link, self.checked = self.t, None, None, False
        if self.fast is not None:
            self.fast.reset()
        if t is not None:
            t.close()

    def _open(self):
        from . import hid as hidt
        path = hidt.find_raw_path()
        if not path:
            raise oza.OzaError("Keyboard not found (USB cable).")
        self.t = hidt.Transport(path)
        self.link = oza.UsbLink(self.t)
        if not oza.is_openzoom_screen(self.link):
            self.close()
            raise oza.OzaError("The screen does not run the OpenZoom screen firmware.")
        self.checked = True

    def send(self, frame: bytes):
        from . import ble_feed, weather
        if ble_feed.fallback():
            self.close()
            ble_feed.radio.stream(frame)
            return
        if oza.UPLOAD_ACTIVE.is_set():
            self.close()                               # an upload needs the keyboard alone; its answers must not pile up here
            return
        with weather._send_lock:
            try:
                if self.t is None:
                    self._open()
                for _ in range(8):                     # reports the keyboard sent on its own (other handles' ACKs, screen replies)
                    if not self.t.read(0.0005):
                        break
                if self.fast is not None:
                    self.fast.tick(self.link)
                self.link.replies.clear()
                self.link.send(frame)
            except Exception:
                self.close()
                raise


class SpectrumFeed:
    """One worker thread: read the capture, analyse, smooth, send.  Use start()/stop(); status in `note`."""

    def __init__(self, send, open_source=open_source, n=BANDS, rate_hz=RATE_HZ, use_numpy=None, gain_db=0.0,
                 clock=time.monotonic, retry_s=2.0):
        self.send, self.open_source, self.n, self.interval = send, open_source, n, 1.0 / rate_hz
        self.use_numpy, self.gain_db, self.clock, self.retry_s = use_numpy, gain_db, clock, retry_s
        self.note = "Off."
        self.sent = self.skipped = self.errors = 0
        self.cpu_s = 0.0                                 # CPU time of the worker thread
        self.started_at = 0.0
        self._stop = threading.Event()
        self._thread = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if self.running:
            return
        self._stop.clear()
        self.sent = self.skipped = self.errors = 0
        self.cpu_s = 0.0
        self.started_at = self.clock()
        self._thread = threading.Thread(target=self._run, daemon=True, name="openzoom-spectrum")
        self._thread.start()

    def stop(self):
        self._stop.set()
        t, self._thread = self._thread, None
        if t is not None and t is not threading.current_thread():
            t.join(timeout=3.0)
        self.note = "Off."

    def cpu_percent(self):
        """Worker CPU as a share of one core since start()."""
        wall = self.clock() - self.started_at
        return 100.0 * self.cpu_s / wall if wall > 0 else 0.0

    def _run(self):
        src = None
        try:
            while not self._stop.is_set():
                try:
                    src = self.open_source()
                except Exception as e:                   # no capture library yet: say so, try again later
                    self.note = str(e)
                    self._stop.wait(self.retry_s)
                    continue
                self._loop(src)
                try:
                    src.stop()
                except Exception:
                    pass
                src = None
                self._stop.wait(self.retry_s)                # the capture ended by itself (device change): open it again
        finally:
            if src is not None:
                try:
                    src.stop()
                except Exception:
                    pass

    def _loop(self, src):
        an = make_analyzer(self.n, src.sample_rate, self.use_numpy, self.gain_db)
        keep = an.size * getattr(an, "decimate", 1)
        ring = []
        prev, last_sent, last_at, fail_at = [0] * self.n, None, -1e9, -1e9
        cpu0 = time.thread_time()
        next_at = self.clock()
        while not self._stop.is_set():
            if not getattr(src, "paced", False):
                next_at += self.interval
                wait = next_at - self.clock()
                if wait > 0:
                    self._stop.wait(wait)
                elif wait < -1.0:
                    next_at = self.clock()                  # fell far behind (PC asleep): do not rush to catch up
            if self._stop.is_set():
                break
            try:
                new = src.read()
            except Exception as e:
                self.note = "Capture stopped: %s" % e
                return
            ring = (list(ring) + list(new))[-keep:] if not hasattr(new, "dtype") else _np_tail(ring, new, keep)
            if not len(ring):
                continue
            levels = smooth(prev, an.levels(ring))
            prev = levels
            now = self.clock()
            if levels == last_sent and now - last_at < KEEPALIVE_S:
                self.skipped += 1
            elif now - fail_at >= self.retry_s:
                try:
                    self.send(spectrum_frame(levels))
                    last_sent, last_at = levels, now
                    self.sent += 1
                    self.note = "Sending %g frames a second (%d sent)." % (1.0 / self.interval, self.sent)
                except Exception as e:                      # keyboard unplugged, other firmware: try again shortly
                    self.errors += 1
                    fail_at = now
                    self.note = str(e)
            self.cpu_s = time.thread_time() - cpu0


def _np_tail(ring, new, keep):
    import numpy as np
    return np.concatenate((np.asarray(ring, dtype=np.float32), np.asarray(new, dtype=np.float32)))[-keep:]
