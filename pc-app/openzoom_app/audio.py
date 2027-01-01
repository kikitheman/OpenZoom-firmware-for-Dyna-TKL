"""Audio level for the audio-reactive RGB effects (raw-HID report 0x2B). Built, not hardware-tested.

Protocol source of truth: firmware/qmk/keyboards/meletrix/zoom_dyna/zd_audio.h.
  sub 0 info   -> [3]=protocol version, [4]=level timeout (100 ms steps)
  sub 1 level  [2]=level 0..255 -> status only; the keyboard forgets the level after its timeout.

Everything here works without sound capture. The meter needs the optional package `sounddevice`
(pip install sounddevice). Without it the app still runs; the checkbox in the Lighting tab says why it is off.
"""
import math
import threading
import time

from . import via as V

HID_ID = 0x2B
SUB_INFO, SUB_LEVEL = 0, 1
PROTOCOL = 1
DB_FLOOR = -50.0  # level 0 at or below this loudness (dBFS), level 255 at 0 dBFS


class AudioError(Exception):
    pass


def enc_info():
    return bytes([HID_ID, SUB_INFO])


def enc_level(level):
    level = int(level)
    if not 0 <= level <= 255:
        raise ValueError("level out of range")
    return bytes([HID_ID, SUB_LEVEL, level])


def dec_info(r):
    return {"version": r[3], "timeout_ms": r[4] * 100}


def level_from_samples(samples):
    """Loudness of one block of samples (floats in -1..1) on a 0..255 scale, from RMS in dBFS. Pure."""
    n = 0
    acc = 0.0
    for s in samples:
        acc += float(s) * float(s)
        n += 1
    if n == 0 or acc <= 0.0:
        return 0
    db = 20.0 * math.log10(math.sqrt(acc / n))
    lvl = (db - DB_FLOOR) * 255.0 / -DB_FLOOR
    return max(0, min(255, int(round(lvl))))


class AudioClient:
    """Talks to the keyboard over a transport with exchange(bytes32) -> bytes32 (same as via.Via)."""

    def __init__(self, transport):
        self.t = transport

    def _x(self, cmd):
        r = bytes(self.t.exchange(V.pad(cmd)))
        # Skip reports that are not the answer (screen-link reports 0x1C, a late reply), a few times.
        for _ in range(6):
            if len(r) == V.REPORT and not (r[0] == HID_ID and r[1] == cmd[1]) and r[0] != V.UNHANDLED:
                r = bytes(self.t.exchange(V.pad(cmd)))
            else:
                break
        if len(r) != V.REPORT:
            raise AudioError("short reply (%d bytes)" % len(r))
        if r[0] == V.UNHANDLED:
            raise AudioError("This firmware does not take audio levels (flash a build with zd_audio.c).")
        if r[0] != HID_ID or r[1] != cmd[1]:
            raise AudioError("unexpected reply %02X %02X" % (r[0], r[1]))
        if r[2] != 0:
            raise AudioError("the keyboard rejected the level (status %d)" % r[2])
        return r

    def info(self):
        return dec_info(self._x(enc_info()))

    def set_level(self, level):
        self._x(enc_level(level))


class LoopbackMeter:
    """Optional system-audio level meter (needs `sounddevice`, on Windows nothing extra). Level is read with level().

    On Windows it captures what the PC plays through the spectrum module's back ends (WASAPI loopback first). Elsewhere it opens the default
    input device, which on Linux is the monitor source if the system is set up that way. Not hardware-tested.
    """

    RETRY_S = 1.0

    def __init__(self):
        self._sd = None
        self._stream = None
        self._src = None
        self._stop = None
        self._level = 0
        self._lock = threading.Lock()

    @staticmethod
    def missing_reason():
        """None if the meter can be used, else a short reason for the UI."""
        import importlib.util
        if _is_windows() or importlib.util.find_spec("sounddevice"):      # Windows: built in (wasapi.py)
            return None
        return "install the optional package sounddevice to use audio effects"

    def start(self):
        if _is_windows():
            # The stock sounddevice has no WASAPI loopback (WasapiSettings(loopback=True) raises TypeError), so use the
            # capture back ends of the spectrum module (pyaudiowpatch, soundcard, Stereo Mix) and poll them.
            from . import spectrum
            src = spectrum.open_source()
            self._src = src
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._poll, args=(src,), daemon=True)
            self._thread.start()
            return
        import sounddevice as sd
        self._sd = sd
        self._stream = sd.InputStream(channels=2, dtype="float32", callback=self._callback)
        self._stream.start()

    def _poll(self, src):
        while not self._stop.is_set():
            try:
                samples = list(src.read())
            except Exception:                        # the PC plays through another device now: dark, then open that one
                src = self._open_again(src)
                continue
            if getattr(src, "paced", False) is False:
                self._stop.wait(0.05)
            if samples:
                lvl = level_from_samples(samples)
                with self._lock:
                    self._level = lvl

    def _open_again(self, src):
        from . import spectrum
        with self._lock:
            self._level = 0
        try:
            src.stop()
        except Exception:
            pass
        while not self._stop.wait(self.RETRY_S):
            try:
                new = spectrum.open_source()
            except Exception:
                continue
            self._src = new
            if self._stop.is_set():                  # stop() may have looked before it was there
                new.stop()
            return new
        return src

    def stop(self):
        ev = getattr(self, "_stop", None)
        src, self._src = getattr(self, "_src", None), None
        if ev is not None:
            ev.set()
        if src is not None:
            try:
                src.stop()
            except Exception:
                pass
            with self._lock:
                self._level = 0
        s, self._stream = self._stream, None
        if s is not None:
            try:
                s.stop()
                s.close()
            finally:
                with self._lock:
                    self._level = 0

    def level(self):
        with self._lock:
            return self._level

    def _callback(self, indata, frames, time_info, status):
        samples = indata.reshape(-1).tolist()
        lvl = level_from_samples(samples)
        with self._lock:
            self._level = lvl


def _is_windows():
    import sys
    return sys.platform.startswith("win")


class AudioSender:
    """Sends the meter's level to the keyboard about 20 times a second on a worker thread.

    Stops by itself after `max_errors` failures in a row (keyboard unplugged or old firmware) and keeps the reason
    in `error`. The keyboard forgets the level after its own timeout, so a stopped sender leaves the lights dark.
    """

    def __init__(self, client, meter, interval_s=0.05, max_errors=5):
        self.client = client
        self.meter = meter
        self.interval_s = interval_s
        self.max_errors = max_errors
        self.error = None
        self.sent = 0
        self._stop = threading.Event()
        self._thread = None

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if self.running:
            return
        self._stop.clear()
        self.error = None
        self._thread = threading.Thread(target=self._run, daemon=True, name="audio-level")
        self._thread.start()

    def stop(self):
        self._stop.set()
        t, self._thread = self._thread, None
        if t is not None and t is not threading.current_thread():
            t.join(timeout=2.0)

    def _run(self):
        errors = 0
        while not self._stop.is_set():
            try:
                self.client.set_level(self.meter.level())
                self.sent += 1
                errors = 0
            except (AudioError, V.TransportError, V.ViaError, ValueError) as e:
                errors += 1
                if errors >= self.max_errors:
                    self.error = str(e)
                    return
            self._stop.wait(self.interval_s)
