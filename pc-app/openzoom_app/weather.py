"""Weather for the keyboard screen: fetch (Open-Meteo, no key) and build the screen's weather frame.

Protocol (clean-room, from observing the screen and the zoom-sync docs):
  screen command 0xFE, payload 8 bytes: 00 | icon | current(2, BE) | max(2, BE) | min(2, BE)
  temperature = |degC| * 10, bit 15 set when negative            [verified: encoding only]
  carried in a Raw-HID report 0x1C (type 2) that the keyboard firmware forwards to the screen as an A5 frame
  (firmware/.../zd_screen_hid.c)                                   [read from firmware; NOT tested for 0xFE]
Screen icons, VERIFIED on the keyboard by the owner with the icon override (2026-12-07): 3 cloud, 4 cloud with
rain, 5 cloud with snow, 6 crescent moon, 7 moon with cloud. 8 draws an exclamation mark with an X (an error
symbol, not offered); 0 is not offered either. 1 sunny and 2 partly cloudy follow the original weather screen.
Thunderstorms have no icon of their own and use the rain icon.
Only the city name is sent to the geocoding service; the forecast request carries the resulting
coordinates (needed for the forecast).
"""
import json
import threading
import urllib.parse
import urllib.request

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search?"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast?"
UA = "OpenZoom-PC-App"

ICON_NAMES = {1: "sunny", 2: "partly cloudy", 3: "cloudy", 4: "rain", 5: "snow", 6: "clear night (moon)",
              7: "cloudy night (moon and cloud)"}
WMO_TEXT = {0: "Clear", 1: "Mostly clear", 2: "Partly cloudy", 3: "Overcast", 45: "Fog", 48: "Rime fog",
            51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle", 56: "Freezing drizzle", 57: "Freezing drizzle",
            61: "Light rain", 63: "Rain", 65: "Heavy rain", 66: "Freezing rain", 67: "Freezing rain",
            71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains", 80: "Rain showers",
            81: "Rain showers", 82: "Violent showers", 85: "Snow showers", 86: "Snow showers",
            95: "Thunderstorm", 96: "Thunderstorm, hail", 99: "Thunderstorm, hail"}


class WeatherError(Exception):
    pass


def encode_temp(celsius: float) -> int:
    tenths = min(abs(int(round(celsius * 10))), 0x7FFF)
    return tenths | (0x8000 if celsius < 0 and tenths else 0)


def icon_for(wmo: int, is_day: bool) -> int:
    """WMO code (Open-Meteo) -> screen icon (see ICON_NAMES)."""
    if wmo in (0, 1):
        return 1 if is_day else 6
    if wmo == 2:
        return 2 if is_day else 7
    if wmo in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99):
        return 4
    if wmo in (71, 73, 75, 77, 85, 86):
        return 5
    return 3  # overcast, fog and anything unknown: cloud


def weather_payload(icon: int, current: float, tmax: float, tmin: float) -> bytes:
    if not 0 <= icon <= 8:
        raise ValueError("icon must be 0..8")
    return (bytes([0x00, icon]) + encode_temp(current).to_bytes(2, "big")
            + encode_temp(tmax).to_bytes(2, "big") + encode_temp(tmin).to_bytes(2, "big"))


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else crc << 1
            crc &= 0xFFFF
    return crc


def screen_frame(cmd: int, payload: bytes) -> bytes:
    """A5 | cmd | len(2,BE) | payload | checksum, checksum = (sum(cmd..payload) & 255) ^ 255"""
    body = bytes([cmd]) + len(payload).to_bytes(2, "big") + payload
    return b"\xa5" + body + bytes([(sum(body) & 0xFF) ^ 0xFF])


def hid_report(frame: bytes, kind: int = 2) -> bytes:
    """32-byte Raw-HID report 0x1C (type 2; the date/time frame uses type 3), one fragment (frame <= 24 bytes)."""
    if len(frame) > 24:
        raise ValueError("frame does not fit one report")
    r = bytearray(32)
    r[0], r[1], r[5] = 0x1C, kind, len(frame)
    r[8:8 + len(frame)] = frame
    c = crc16(bytes(r))
    r[6], r[7] = c & 0xFF, c >> 8
    return bytes(r)


def weather_report(icon, current, tmax, tmin) -> bytes:
    return hid_report(screen_frame(0xFE, weather_payload(icon, current, tmax, tmin)))


def ack_ok(reply: bytes) -> bool:
    """Keyboard ACK to a host report: [0]=0x1C, [1] low bits = 1 on success (zd_screen_hid.c)."""
    return len(reply) >= 2 and reply[0] == 0x1C and (reply[1] & 0x3F) == 1


_send_lock = threading.Lock()


def send_report(report: bytes, open_transport=None):
    """Send one 0x1C report to the keyboard over USB and check the ACK. Blocking: call from a worker thread.
    open_transport() -> transport with exchange()/close(); injectable for tests. Raises WeatherError."""
    from . import hid as hid_win, via
    with _send_lock:
        try:
            if open_transport is None:
                path = hid_win.find_raw_path()
                if not path:
                    raise via.TransportError("Keyboard not found. Connect it with the USB cable.")
                t = hid_win.Transport(path)
            else:
                t = open_transport()
            try:
                ack = t.exchange(report)
                # A reply meant for another program (e.g. a keymap command from the Keyboard tab) can
                # arrive first: these frames are idempotent, so send again.
                for _ in range(3):
                    if ack_ok(ack) or (len(ack) and ack[0] == 0x1C):
                        break
                    ack = t.exchange(report)
            finally:
                t.close()
        except via.TransportError as e:
            raise WeatherError(str(e))
    if not ack_ok(ack):
        raise WeatherError("The keyboard did not accept the frame (reply %s)." % bytes(ack[:4]).hex(" "))


# ---------------------------------------------------------------- network
def _get_json(url, fetch=None):
    if fetch:
        return fetch(url)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as e:
        raise WeatherError("Could not reach the weather service: %s" % e)


def lookup(city: str, fetch=None) -> dict:
    """-> {name, country, temp, tmax, tmin, wmo, is_day, icon, text}. Raises WeatherError."""
    city = city.strip()
    if not city:
        raise WeatherError("Enter a city name first.")
    g = _get_json(GEO_URL + urllib.parse.urlencode({"name": city, "count": 1, "language": "en", "format": "json"}), fetch)
    res = (g or {}).get("results") or []
    if not res:
        raise WeatherError("City not found: %s" % city)
    p = res[0]
    f = _get_json(FORECAST_URL + urllib.parse.urlencode({
        "latitude": p["latitude"], "longitude": p["longitude"], "current": "temperature_2m,weather_code,is_day",
        "daily": "temperature_2m_max,temperature_2m_min", "timezone": "auto", "forecast_days": 1}), fetch)
    try:
        cur, day = f["current"], f["daily"]
        wmo, is_day = int(cur["weather_code"]), bool(cur["is_day"])
        return {"name": p.get("name", city), "country": p.get("country", ""), "temp": float(cur["temperature_2m"]),
                "tmax": float(day["temperature_2m_max"][0]), "tmin": float(day["temperature_2m_min"][0]),
                "wmo": wmo, "is_day": is_day, "icon": icon_for(wmo, is_day), "text": WMO_TEXT.get(wmo, "Code %d" % wmo)}
    except (KeyError, IndexError, TypeError, ValueError):
        raise WeatherError("The weather service returned unexpected data.")


if __name__ == "__main__":  # developer only: python -m openzoom_app.weather CITY  -> dry run, never touches the keyboard
    import sys
    w = lookup(" ".join(sys.argv[1:]) or "London")
    print(w)
    print("report:", weather_report(w["icon"], w["temp"], w["tmax"], w["tmin"]).hex(" "))
