"""What the PC plays, captured with Windows' own WASAPI loopback through ctypes: no extra package needed.

Interface identifiers, method order and constants are from the public Windows SDK documentation (mmdeviceapi, audioclient).
Nothing is recorded or stored: the caller gets short blocks of samples and throws them away."""
import array
import ctypes
import threading
import time
import uuid

CLSCTX_ALL = 0x17
SHARED, LOOPBACK = 0, 0x20000
FLAG_SILENT = 2
BUFFER_100NS = 2_000_000          # 0.2 s
DEVICE_CHECK_S = 2.0              # how often to look whether Windows plays through another device now
IDLE_S = 0.1                      # loopback gives no data at all while nothing plays: after this, read() makes silence


class WasapiError(Exception):
    pass


def _guid(s):
    return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)


CLSID_ENUM = "BCDE0395-E52F-467C-8E3D-C4579291692E"
IID_ENUM = "A95664D2-9614-4F35-A746-DE8DB63617E6"
IID_CLIENT = "1CB9AD4C-DBFA-4C32-B178-C2F568A703B2"
IID_CAPTURE = "C8ADBD64-E71E-48A0-A4DE-185C395CD317"


def _call(obj, index, types, *args, what="call"):
    """Method `index` of a COM object (its place in the interface). Raises on a failure code."""
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    hr = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *types)(vtbl[index])(obj, *args)
    if hr < 0:
        raise WasapiError("%s failed (0x%08X)" % (what, hr & 0xFFFFFFFF))
    return hr


def _release(obj):
    if obj:
        _call(obj, 2, ())


def to_mono(raw: bytes, channels: int, skip: int = 1):
    """Interleaved float32 -> the average of the first two channels (left and right), every `skip`-th frame."""
    a = array.array("f")
    a.frombytes(raw)
    if channels < 2:
        return list(a[::skip])
    step = channels * skip
    return [(x + y) * 0.5 for x, y in zip(a[0::step], a[1::step])]


class WasapiSource:
    """start(), read() -> mono samples since the last call, stop(); sample_rate. Same shape as spectrum.py's sources."""
    paced = False

    def __init__(self, clock=time.monotonic):
        self.sample_rate = 48000
        self.clock = clock
        self._lock = threading.Lock()
        self._enum = self._client = self._capture = None
        self._dev_id = ""

    def _default_device(self):
        dev = ctypes.c_void_p()
        _call(self._enum, 4, (ctypes.c_int, ctypes.c_int, ctypes.c_void_p), 0, 0, ctypes.byref(dev), what="No output device: query")
        pid = ctypes.c_void_p()
        try:
            _call(dev, 5, (ctypes.c_void_p,), ctypes.byref(pid), what="Device id")
            name = ctypes.wstring_at(pid.value)
            ctypes.windll.ole32.CoTaskMemFree(pid)
        except Exception:
            _release(dev)
            raise
        return dev, name

    def start(self):
        ole = ctypes.windll.ole32
        ole.CoTaskMemFree.argtypes = [ctypes.c_void_p]
        ole.CoTaskMemFree.restype = None
        ole.CoInitializeEx(None, 0)              # "already initialised another way" is fine too
        try:
            self._enum = ctypes.c_void_p()
            hr = ole.CoCreateInstance(_guid(CLSID_ENUM), None, CLSCTX_ALL, _guid(IID_ENUM), ctypes.byref(self._enum))
            if hr < 0:
                raise WasapiError("Windows audio is not available (0x%08X)" % (hr & 0xFFFFFFFF))
            dev, self._dev_id = self._default_device()
            try:
                self._client = ctypes.c_void_p()
                _call(dev, 3, (ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p),
                      _guid(IID_CLIENT), CLSCTX_ALL, None, ctypes.byref(self._client), what="Open output device")
            finally:
                _release(dev)
            fmt = ctypes.c_void_p()
            _call(self._client, 8, (ctypes.c_void_p,), ctypes.byref(fmt), what="Mix format")
            try:
                head = ctypes.string_at(fmt.value, 18)
                tag = int.from_bytes(head[0:2], "little")
                self._channels = int.from_bytes(head[2:4], "little")
                self.sample_rate = int.from_bytes(head[4:8], "little")
                # Sound cards set to 96 to 384 kHz: take every n-th sample. Music has next to nothing above 20 kHz that
                # could fold back, the bars end well below, and the work for Python stays the same as at 48 kHz.
                self._skip = max(1, self.sample_rate // 44100)
                self.sample_rate //= self._skip
                bits = int.from_bytes(head[14:16], "little")
                if tag == 0xFFFE:                # extensible: the real format leads the GUID at offset 24
                    tag = int.from_bytes(ctypes.string_at(fmt.value + 24, 2), "little")
                if tag != 3 or bits != 32 or not self._channels:
                    raise WasapiError("Windows mixes in a format this app does not read (%d, %d bit)" % (tag, bits))
                _call(self._client, 3, (ctypes.c_int, ctypes.c_ulong, ctypes.c_longlong, ctypes.c_longlong, ctypes.c_void_p, ctypes.c_void_p),
                      SHARED, LOOPBACK, BUFFER_100NS, 0, fmt, None, what="Loopback")
            finally:
                ole.CoTaskMemFree(fmt)
            self._capture = ctypes.c_void_p()
            _call(self._client, 14, (ctypes.c_void_p, ctypes.c_void_p), _guid(IID_CAPTURE), ctypes.byref(self._capture), what="Capture")
            _call(self._client, 10, (), what="Start")
        except Exception:
            self.stop()
            raise
        self._data_at = self._checked = self.clock()

    def read(self):
        with self._lock:
            if not self._capture:
                return []
            now = self.clock()
            if now - self._checked >= DEVICE_CHECK_S:
                self._checked = now
                dev, name = self._default_device()
                _release(dev)
                if name != self._dev_id:
                    raise WasapiError("the output device changed")
            out = []
            while True:
                n = ctypes.c_uint32()
                _call(self._capture, 5, (ctypes.c_void_p,), ctypes.byref(n), what="Capture")
                if not n.value:
                    break
                data, frames, flags = ctypes.c_void_p(), ctypes.c_uint32(), ctypes.c_ulong()
                _call(self._capture, 3, (ctypes.c_void_p,) * 5, ctypes.byref(data), ctypes.byref(frames), ctypes.byref(flags),
                      None, None, what="Capture")
                if flags.value & FLAG_SILENT or not data.value:
                    out += [0.0] * (frames.value // self._skip)
                else:
                    out += to_mono(ctypes.string_at(data.value, frames.value * 4 * self._channels), self._channels, self._skip)
                _call(self._capture, 4, (ctypes.c_uint32,), frames, what="Capture")
            if out:
                self._data_at = now
            elif now - self._data_at >= IDLE_S:      # nothing plays: silence for the time that passed
                out = [0.0] * int(min(1.0, now - self._data_at) * self.sample_rate)
                self._data_at = now - IDLE_S / 2
            return out

    def stop(self):
        with self._lock:
            client, capture, enum = self._client, self._capture, self._enum
            self._client = self._capture = self._enum = None
            if client:
                try:
                    _call(client, 11, ())
                except WasapiError:
                    pass
            for o in (capture, client, enum):
                _release(o)
