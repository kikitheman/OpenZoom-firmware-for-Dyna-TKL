"""Sends made-up live data to the keyboard screen over Bluetooth for three minutes: computer usage, weather, a song,
notifications and a moving spectrum. Turn through the screen pages while it runs. Needs a paired PC (tools/ble_pair.py).

    python tools/ble_send_test.py"""
import asyncio
import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pc-app"))

from openzoom_app import ble_link as B, ble_provision as P  # noqa: E402
from openzoom_app import screenextras as X, screenfeed as F, screentheme as T, spectrum as S  # noqa: E402
from openzoom_app.weather import screen_frame  # noqa: E402

PAGES = 0x4F            # system monitor, weather, notifications, now playing, audio spectrum


def message(frame: bytes) -> bytes:
    """An A5 cable frame as a radio message: the command byte and the payload."""
    return frame[1:2] + frame[4:-1]


async def main(seconds: float = 180.0):
    key = P.KeyStore().load_active()
    if key is None:
        print("Not paired yet.")
        return 2
    link = B.BleLink(B.BleakTransport(B.DEFAULT_NAME, None), key)
    started = time.monotonic()
    await link.connect()
    print("Connected in %.1f s" % (time.monotonic() - started))
    await link.negotiate()

    async def send(frame):
        m = message(frame)
        await link.request(m[0], m[1:])

    if "--theme" in sys.argv:              # replaces the theme stored on the screen
        image = T.theme_from_options(dict(T.DEFAULT_OPTIONS, **T.PRESETS["Terminal"])).build()
        print("Sending the Terminal theme, %d KB" % (len(image) // 1024))
        t0 = time.monotonic()
        await link.upload_theme(image)
        print("Theme sent in %.0f s" % (time.monotonic() - t0))

    async def update(frame, key=None, every=0.0, stream=False):
        return await link.update(message(frame), key, every, stream)

    async def values(group, every=0.0):
        """One 0x70 frame per run of neighbouring slots, so a group never blanks another group's values."""
        have = sorted((T.SLOTS[n], v) for n, v in group.items() if n in T.SLOTS)
        runs = []
        for slot, v in have:
            if runs and slot == runs[-1][-1][0] + 1:
                runs[-1].append((slot, v))
            else:
                runs.append([(slot, v)])
        for run in runs:
            body = bytes((0, run[0][0], len(run))) + b"".join(int(round(v)).to_bytes(2, "little", signed=True) for _, v in run)
            await update(screen_frame(0x70, body), bytes((0x70, run[0][0])), every)

    print("Connected. Turn through the screen pages now.")
    start = time.monotonic()
    frames = slow = 0
    while (t := time.monotonic() - start) < seconds:
        if t >= slow:                          # once a second: only what changed goes out
            await update(X.pages_frame(PAGES))
            for slot, text, every in ((T.STR_MEDIA, "Test Band - Bluetooth Song", 0), (T.STR_WEATHER, "Bucharest", 3600),
                                      (T.STR_NOTIF, "Test message", 0), (T.STR_NOTIF_SUM, "Sent over Bluetooth", 0),
                                      (T.STR_ARTIST, "Test Band", 0), (T.STR_TITLE, "Bluetooth Song", 0)):
                await update(F.string_frame(slot, text), bytes((0x71, slot)), every)
            await values({"wx_temp": 3, "wx_hi": 6, "wx_lo": -1, "wx_hum": 72, "wx_wind": 11, "wx_code": 1}, 3600)
            await values({"cpu_temp": 55 + 10 * math.sin(t / 7), "gpu_temp": 48 + 8 * math.sin(t / 9),
                          "cpu_load": 40 + 30 * math.sin(t / 3), "gpu_load": 30 + 25 * math.sin(t / 4), "ram": 61,
                          "notif_count": 1, "media_pos": int(t) % 200, "media_left": -(200 - int(t) % 200),
                          "media_progress": (int(t) % 200) // 2})
            slow = t + 1.0
        m = message(S.spectrum_frame([int(120 + 110 * math.sin(t * 5 + i * 0.6)) for i in range(16)]))
        await link.update(m, stream=True)      # nothing is waited for; silence sends nothing
        frames += 1
        await asyncio.sleep(max(0, start + frames / 30 - time.monotonic()))   # 30 a second
    print("Done. Spectrum frames per second: %.1f" % (frames / seconds))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
