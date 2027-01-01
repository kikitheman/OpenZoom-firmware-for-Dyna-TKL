"""System monitor for the keyboard screen: CPU temperature, GPU temperature, fan speed and network speed.

Clean reimplementation. The frame format was worked out from the screen's behaviour and the public zoom-sync
project; no vendor code is used here.

Screen command 0xFF (the "system info" page), payload 11 bytes:  00 | slot1 | slot2 | slot3 | slot4 | slot5   (each slot BE16)
  slot1 CPU temperature, deg C        slot2 GPU temperature, deg C       slot3 SSD temperature, deg C (unused here: 0)
  slot4 fan speed, RPM                slot5 network speed (see NET_UNIT_BYTES)
Carried in a Raw-HID report 0x1C, type 2, like the weather frame (weather.hid_report).
Slot order: Verified on the keyboard screen. How the screen scales slots 4 and 5
is NOT verified: the vendor sender only ever puts the low byte of each value on the wire.
Nothing here has been sent to a keyboard yet.

Sources (no driver needed), tried in this order; a metric that no source can provide is reported as unavailable
(value None) and is never invented:
  CPU temp   LibreHardwareMonitor / OpenHardwareMonitor WMI (if running) -> Windows ACPI thermal zone -> Linux psutil sensors
  GPU temp   nvidia-smi (if installed) -> LibreHardwareMonitor / OpenHardwareMonitor WMI -> Linux psutil sensors (amdgpu)
  Fan RPM    LibreHardwareMonitor / OpenHardwareMonitor WMI -> Linux psutil sensors_fans
  Net speed  psutil network counters (all interfaces, difference between two samples)
"""
import json
import subprocess
import sys
import time
from collections import namedtuple

from . import weather as W

CMD_SYSINFO = 0xFF
NET_UNIT_BYTES = 10000  # the vendor sender sends (bytes/s) / 10000; the screen's own scale is unverified

Metric = namedtuple("Metric", "value source note")  # value None = unavailable; note explains why


def unavailable(note):
    return Metric(None, None, note)


# ---------------------------------------------------------------- packet building
def _u16(v):
    if v is None:
        return 0
    return max(0, min(0xFFFF, int(round(v))))


def sysinfo_payload(cpu, gpu, ssd, fan, net):
    """11-byte payload. None (metric unavailable) is sent as 0: the report has fixed slots."""
    out = bytearray([0x00])
    for v in (cpu, gpu, ssd, fan, net):
        out += _u16(v).to_bytes(2, "big")
    return bytes(out)


def sysinfo_report(cpu, gpu, ssd, fan, net) -> bytes:
    return W.hid_report(W.screen_frame(CMD_SYSINFO, sysinfo_payload(cpu, gpu, ssd, fan, net)))


def net_value(bytes_per_s):
    """Network slot value from bytes per second (vendor scale: units of 10 kB/s)."""
    return None if bytes_per_s is None else bytes_per_s / NET_UNIT_BYTES


# ---------------------------------------------------------------- parsing (pure functions, unit-tested)
def parse_nvidia_smi(text):
    """Output of `nvidia-smi --query-gpu=temperature.gpu --format=csv,noheader,nounits`: one number per GPU. Returns the hottest."""
    vals = []
    for line in (text or "").splitlines():
        line = line.strip()
        if line.lstrip("-").isdigit():
            vals.append(int(line))
    return max(vals) if vals else None


def parse_hwmon_rows(rows):
    """Rows from the LibreHardwareMonitor / OpenHardwareMonitor WMI `Sensor` class (dicts with Identifier, SensorType,
    Name, Value). Returns {'cpu': degC|None, 'gpu': degC|None, 'fan': rpm|None}."""
    cpu_pref = ("CPU Package", "Core (Tctl/Tdie)", "CPU (Tctl/Tdie)", "Core Average", "CPU Total")
    cpu, gpu_core, gpu_any, fan = {}, None, None, None
    for r in rows or []:
        try:
            ident = str(r.get("Identifier", "")).lower()
            stype = str(r.get("SensorType", ""))
            name = str(r.get("Name", ""))
            val = r.get("Value")
            if val is None:
                continue
            val = float(val)
        except (TypeError, ValueError, AttributeError):
            continue
        if stype == "Temperature":
            if "cpu" in ident:
                cpu[name] = val
            elif "gpu" in ident:
                if name == "GPU Core":
                    gpu_core = val
                elif gpu_any is None or val > gpu_any:
                    gpu_any = val
        elif stype == "Fan" and val > 0:
            fan = val if fan is None else max(fan, val)
    cpu_val = next((cpu[n] for n in cpu_pref if n in cpu), None)
    if cpu_val is None and cpu:
        cpu_val = max(cpu.values())
    gpu_val = gpu_core if gpu_core is not None else gpu_any
    return {"cpu": cpu_val, "gpu": gpu_val, "fan": fan}


def parse_thermal_zone(rows):
    """Windows MSAcpi_ThermalZoneTemperature rows: CurrentTemperature is in tenths of a kelvin. Returns degC of the hottest zone, or None."""
    vals = []
    for r in rows or []:
        try:
            c = float(r["CurrentTemperature"]) / 10.0 - 273.15
        except (KeyError, TypeError, ValueError):
            continue
        if -20 < c < 150:  # firmware often reports junk constants
            vals.append(c)
    return max(vals) if vals else None


def parse_psutil_temps(temps):
    """psutil.sensors_temperatures() dict -> {'cpu': degC|None, 'gpu': degC|None}."""
    cpu = gpu = None
    for chip, entries in (temps or {}).items():
        for e in entries:
            cur = getattr(e, "current", None)
            if cur is None:
                continue
            label = (getattr(e, "label", "") or "").lower()
            if chip in ("coretemp", "k10temp", "zenpower", "cpu_thermal", "cpu-thermal"):
                if cpu is None or label.startswith(("package", "tctl", "tdie")):
                    cpu = cur
            elif chip in ("amdgpu", "nouveau", "radeon"):
                gpu = cur if gpu is None else max(gpu, cur)
    return {"cpu": cpu, "gpu": gpu}


def parse_psutil_fans(fans):
    """psutil.sensors_fans() dict -> highest RPM above 0, or None."""
    vals = [getattr(e, "current", 0) for entries in (fans or {}).values() for e in entries]
    vals = [v for v in vals if v and v > 0]
    return max(vals) if vals else None


_MAIN = {"at": -1e9, "name": None}


def main_adapter(ps=None, now=None):
    """The name of the network adapter the internet traffic goes through (the one Windows sends a packet to the outside
    world from: nothing is sent, a UDP socket is only connected), or None when it cannot be told. Looked up every 30 s."""
    now = time.monotonic() if now is None else now
    if now - _MAIN["at"] < 30.0:
        return _MAIN["name"]
    _MAIN["at"], _MAIN["name"] = now, None
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.0.2.1", 9))          # a documentation address: only the route is chosen, no packet goes out
            ip = s.getsockname()[0]
        finally:
            s.close()
        ps = ps or _psutil()
        for name, addrs in ps.net_if_addrs().items():
            if any(getattr(a, "address", None) == ip for a in addrs):
                _MAIN["name"] = name
                break
    except Exception:
        pass
    return _MAIN["name"]


def main_adapter_io(ps):
    """-> (bytes received, bytes sent) of the main adapter, or of all adapters together when it cannot be told."""
    name = main_adapter(ps)
    if name:
        try:
            c = ps.net_io_counters(pernic=True).get(name)
            if c:
                return c.bytes_recv, c.bytes_sent
        except Exception:
            pass
    c = ps.net_io_counters()
    return c.bytes_recv, c.bytes_sent


def net_down_per_s(prev, cur):
    """prev/cur = (time_s, bytes_recv, bytes_sent). Download speed in bytes/s, or None without a previous sample or on a counter reset."""
    if prev is None:
        return None
    dt, drx = cur[0] - prev[0], cur[1] - prev[1]
    return None if dt <= 0 or drx < 0 else drx / dt


def net_bytes_per_s(prev, cur):
    """prev/cur = (time_s, bytes_recv, bytes_sent). Returns the mean of download and upload speed in bytes/s (as the vendor
    software does), or None without a previous sample or on a counter reset."""
    if prev is None:
        return None
    dt = cur[0] - prev[0]
    drx, dtx = cur[1] - prev[1], cur[2] - prev[2]
    if dt <= 0 or drx < 0 or dtx < 0:
        return None
    return (drx + dtx) / 2.0 / dt


# ---------------------------------------------------------------- real sources (Windows-only parts are guarded)
_NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW


def _run(args, timeout=4):
    kw = {}
    if sys.platform == "win32":
        kw["creationflags"] = _NO_WINDOW
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, **kw)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout if p.returncode == 0 else None


def _ps_json(command):
    out = _run(["powershell", "-NoProfile", "-NonInteractive", "-Command", command + " | ConvertTo-Json -Compress"], timeout=6)
    if not out or not out.strip():
        return None
    try:
        d = json.loads(out)
    except ValueError:
        return None
    return d if isinstance(d, list) else [d]


def read_hwmon_wmi():
    """Sensors published by LibreHardwareMonitor or OpenHardwareMonitor, if one of them is running. Windows only."""
    if sys.platform != "win32":
        return None
    for ns in ("root/LibreHardwareMonitor", "root/OpenHardwareMonitor"):
        rows = _ps_json("Get-CimInstance -Namespace %s -ClassName Sensor -ErrorAction Stop | "
                        "Select-Object Identifier,SensorType,Name,Value" % ns)
        if rows:
            return rows
    return None


def read_thermal_zone():
    if sys.platform != "win32":
        return None
    return _ps_json("Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature -ErrorAction Stop | "
                    "Select-Object CurrentTemperature")


def parse_gpu_adapters(adapters):
    """[(temp_degC, fan_rpm), ...] from the Windows graphics kernel -> (hottest GPU degC | None, fastest GPU fan rpm | None)."""
    temps = [t for t, _ in adapters or [] if t is not None and 0 < t < 150]
    fans = [f for _, f in adapters or [] if f is not None and f > 0]
    return (max(temps) if temps else None), (max(fans) if fans else None)


def read_gpu_adapters():
    """GPU temperature and fan speed through the Windows graphics kernel (D3DKMTQueryAdapterInfo, ADAPTERPERFDATA):
    the same data Task Manager shows. No admin rights, no extra software; the driver must report it (most do).
    Returns [(degC, rpm)] per adapter, or None when not on Windows."""
    if sys.platform != "win32":
        return None
    import ctypes as C
    from ctypes import wintypes as W

    class LUID(C.Structure):
        _fields_ = [("lo", W.DWORD), ("hi", C.c_long)]

    class AINFO(C.Structure):
        _fields_ = [("h", W.UINT), ("luid", LUID), ("src", W.ULONG), ("pm", W.BOOL)]

    class ENUM2(C.Structure):
        _fields_ = [("n", W.ULONG), ("p", C.c_void_p)]

    class QAI(C.Structure):
        _fields_ = [("h", W.UINT), ("t", W.UINT), ("d", C.c_void_p), ("sz", W.UINT)]

    class PERF(C.Structure):
        _fields_ = [("idx", W.UINT), ("memf", C.c_ulonglong), ("maxf", C.c_ulonglong), ("maxfoc", C.c_ulonglong),
                    ("bw", C.c_ulonglong), ("pcie", C.c_ulonglong), ("fan", W.ULONG), ("power", W.ULONG),
                    ("temp", W.ULONG), ("pso", C.c_ubyte)]

    try:
        g = C.WinDLL("gdi32")
        e = ENUM2()
        if g.D3DKMTEnumAdapters2(C.byref(e)) != 0 or e.n == 0:  # first call: count
            return None
        arr = (AINFO * e.n)()
        e.p = C.addressof(arr)
        if g.D3DKMTEnumAdapters2(C.byref(e)) != 0:
            return None
        out = []
        for i in range(e.n):
            p = PERF()
            q = QAI(arr[i].h, 62, C.addressof(p), C.sizeof(p))  # KMTQAITYPE_ADAPTERPERFDATA
            if g.D3DKMTQueryAdapterInfo(C.byref(q)) == 0 and p.temp:
                out.append((p.temp / 10.0, p.fan))  # temperature is in tenths of a degree
        return out
    except (OSError, AttributeError):
        return None


def read_nvidia_smi():
    return _run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"])


def _psutil():
    try:
        import psutil
        return psutil
    except ImportError:
        return None


_helper = None


def read_helper():
    """Reading from the OpenZoom sensor helper (LibreHardwareMonitor), or None if not set up / not answering."""
    global _helper
    if sys.platform != "win32":
        return None
    from . import hwsensors
    if _helper is None:
        _helper = hwsensors.HelperClient()
    return _helper.query()


def helper_note():
    """Why CPU temperature / fan speed are missing, in words for the UI."""
    if sys.platform != "win32":
        return "No kernel sensor for this on this PC."
    from . import hwsensors
    if not hwsensors.is_installed():
        return "Full sensors are not set up (Settings > System monitor > Set up, needs administrator once)."
    if hwsensors.is_outdated():
        return "The sensor helper needs an update (Settings > System monitor > Update)."
    return "The sensor helper is not answering yet (it is being started)."


class Sources:
    """The real data sources; tests replace this with a fake object of the same methods."""
    helper = staticmethod(read_helper)
    hwmon = staticmethod(read_hwmon_wmi)
    thermal_zone = staticmethod(read_thermal_zone)
    nvidia_smi = staticmethod(read_nvidia_smi)
    gpu_adapters = staticmethod(read_gpu_adapters)

    @staticmethod
    def psutil_temps():
        ps = _psutil()
        return ps.sensors_temperatures() if ps and hasattr(ps, "sensors_temperatures") else None

    @staticmethod
    def psutil_fans():
        ps = _psutil()
        return ps.sensors_fans() if ps and hasattr(ps, "sensors_fans") else None

    @staticmethod
    def net_counters():
        ps = _psutil()
        if not ps:
            return None
        c = ps.net_io_counters()
        return (time.monotonic(), c.bytes_recv, c.bytes_sent)

    @staticmethod
    def net_counters_main():
        ps = _psutil()
        if not ps:
            return None
        rx, tx = main_adapter_io(ps)
        return (time.monotonic(), rx, tx)


class Monitor:
    """Reads all four metrics. One sample() call = one round of source queries (blocking: run it on a worker thread)."""

    def __init__(self, sources=None, download_only=False):
        self.src = sources or Sources()
        self.download_only = download_only      # the network metric is the download speed of the main adapter (Qt interface)
        self._net_prev = self._net_name = None
        self._skip_until = {}  # source name -> time before which a source that found nothing is not asked again

    def _slow(self, name, fn, retry_s=60.0):
        """Run a slow source (starts PowerShell). If it finds nothing, leave it alone for a minute."""
        if time.monotonic() < self._skip_until.get(name, 0):
            return None
        try:
            r = fn()
        except Exception:
            r = None
        if not r:
            self._skip_until[name] = time.monotonic() + retry_s
        return r

    def sample(self):
        """-> dict cpu/gpu/fan/net -> Metric. net.value is in bytes per second."""
        lhm = None
        try:
            lhm = getattr(self.src, "helper", lambda: None)()
        except Exception:
            lhm = None
        if lhm and not lhm.get("admin"):
            no_admin = "The sensor helper runs without administrator rights, so the CPU sensors cannot be read."
        else:
            no_admin = None
        rows = self._slow("hwmon", self.src.hwmon, 3600) if not lhm else None
        hw = parse_hwmon_rows(rows) if rows else {"cpu": None, "gpu": None, "fan": None}
        pt = {"cpu": None, "gpu": None}
        try:
            pt = parse_psutil_temps(self.src.psutil_temps())
        except Exception:
            pass

        cpu = self._pick(_num(lhm, "cpu"), "LibreHardwareMonitor")
        if cpu.value is None:
            cpu = self._pick(hw["cpu"], "LibreHardwareMonitor/OpenHardwareMonitor")
        if cpu.value is None and not lhm:
            z = parse_thermal_zone(self._slow("thermal", self.src.thermal_zone, 3600))
            cpu = self._pick(z, "Windows ACPI thermal zone")
        if cpu.value is None:
            cpu = self._pick(pt["cpu"], "psutil sensors")
        if cpu.value is None:
            cpu = unavailable(no_admin or (helper_note() if not lhm else "LibreHardwareMonitor found no CPU temperature sensor."))

        try:
            win_gpu, win_gpu_fan = parse_gpu_adapters(getattr(self.src, "gpu_adapters", lambda: None)())
        except Exception:
            win_gpu, win_gpu_fan = None, None
        gpu = self._pick(_num(lhm, "gpu"), "LibreHardwareMonitor")
        if gpu.value is None:
            gpu = self._pick(win_gpu, "Windows graphics driver")
        if gpu.value is None:
            g = parse_nvidia_smi(self._slow("nvidia", self.src.nvidia_smi))
            gpu = self._pick(g, "nvidia-smi")
        if gpu.value is None:
            gpu = self._pick(hw["gpu"], "LibreHardwareMonitor/OpenHardwareMonitor")
        if gpu.value is None:
            gpu = self._pick(pt["gpu"], "psutil sensors")
        if gpu.value is None:
            gpu = unavailable("The graphics driver does not report a temperature (and nvidia-smi was not found).")

        fan = self._pick(_num(lhm, "fan"), "LibreHardwareMonitor")
        if fan.value is None:
            fan = self._pick(hw["fan"], "LibreHardwareMonitor/OpenHardwareMonitor")
        if fan.value is None:
            f = None
            try:
                f = parse_psutil_fans(self.src.psutil_fans())
            except Exception:
                pass
            fan = self._pick(f, "psutil sensors")
        if fan.value is None:
            fan = self._pick(win_gpu_fan, "GPU fan (Windows graphics driver)")
        if fan.value is None:
            fan = unavailable(no_admin or (helper_note() if not lhm else "No fan speed sensor found (fans stopped or not readable)."))

        net = unavailable("Network speed needs the psutil package.")
        try:
            cur = (getattr(self.src, "net_counters_main", None) or self.src.net_counters)() if self.download_only else self.src.net_counters()
        except Exception:
            cur = None
        if cur is not None and self.download_only and isinstance(self.src, Sources):
            name = main_adapter()
            if name != self._net_name:          # another adapter (a VPN, Wi-Fi to cable) counts from somewhere else
                self._net_prev, self._net_name = None, name
        if cur is not None:
            rate = (net_down_per_s if self.download_only else net_bytes_per_s)(self._net_prev, cur)
            self._net_prev = cur
            net = Metric(rate, "psutil", "") if rate is not None else unavailable("Measuring (needs two samples).")
        return {"cpu": cpu, "gpu": gpu, "fan": fan, "net": net}

    @staticmethod
    def _pick(value, source):
        return Metric(value, source, "") if value is not None else unavailable("")


def _num(d, key):
    v = d.get(key) if isinstance(d, dict) else None
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def report_from_sample(s) -> bytes:
    """Raw HID report for a Monitor.sample() result. Unavailable metrics go out as 0 (fixed slots)."""
    return sysinfo_report(s["cpu"].value, s["gpu"].value, None, s["fan"].value, net_value(s["net"].value))


def describe(s, download_only=False):
    """One line per metric for the UI, never showing a number for an unavailable metric."""
    def line(label, m, unit, fmt="%d"):
        return "%s: %s" % (label, (fmt % m.value + " " + unit + "  (" + m.source + ")") if m.value is not None else "unavailable - " + m.note)
    net = s["net"]
    return [line("CPU temperature", s["cpu"], "C"), line("GPU temperature", s["gpu"], "C"), line("Fan speed", s["fan"], "RPM"),
            ((("Download speed: %.2f MB/s (%s)" if download_only else "Network speed: %.2f MB/s (average of download and upload, %s)") % (net.value / 1e6, net.source))
             if net.value is not None else ("Download speed" if download_only else "Network speed") + ": unavailable - " + net.note)]
