# SPDX-License-Identifier: GPL-3.0-or-later
"""The keyboard's battery log on this PC: takes over the new records (zd_batlog.c), keeps them all, and works out how long a charge lasts.

Times are the keyboard's own clock (local time, seconds since 2000-01-01). The history stays in a file next to the settings."""
import json
import os
from datetime import datetime, timedelta

from . import settings

EPOCH = datetime(2000, 1, 1)
CABLE, CHARGING, WIRELESS, G24, LIGHTS, GAME, START = 1, 2, 4, 8, 16, 32, 64
MIN_DROP, MIN_HOURS = 3, 3                      # less than this says nothing about the days to come
RADIO_MAX = 60                                  # records per visit over Bluetooth, where each request takes a while


def path():
    return os.path.join(os.path.dirname(settings.path()), "battery-log.json")


def when(secs):
    return EPOCH + timedelta(seconds=secs)


def unpack(raw):
    """An 8-byte record as [time, mv, percent, flags], or None for an empty or damaged one."""
    t, mv, pct, fl = int.from_bytes(raw[:4], "little"), int.from_bytes(raw[4:6], "little"), raw[6], raw[7]
    return [t, mv, pct, fl] if t not in (0, 0xFFFFFFFF) and pct <= 100 else None


class Store:
    def __init__(self, file=None):
        self.file = file or path()
        self.next, self.records = 0, []
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            self.records = sorted(r for r in d["records"] if len(r) == 4 and all(isinstance(x, int) for x in r))
            self.next = int(d["next"])
        except (OSError, ValueError, KeyError, TypeError):
            self.next, self.records = 0, []

    def save(self):
        os.makedirs(os.path.dirname(self.file), exist_ok=True)
        tmp = self.file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"next": self.next, "records": self.records}, f)
        os.replace(tmp, self.file)

    def fetch(self, via, limit=None):
        """The records this PC does not have yet. -> the keyboard's present state (Via.batlog_info), or None without a battery log."""
        info = via.batlog_info()
        if info is None:
            return None
        start = self.next if info["first"] <= self.next <= info["next"] else info["first"]   # beyond the end: the keyboard's log began anew
        end = info["next"] if limit is None else min(info["next"], start + limit)
        if end > start:
            new = [r for r in map(unpack, via.batlog_read(start, end)) if r]
            have = {tuple(r) for r in self.records}
            self.records = sorted(self.records + [r for r in new if tuple(r) not in have])
        if end != self.next:
            self.next = end
            self.save()
        return info


def runs(records):
    """Stretches on battery: [[record, ...], ...]. The cable or a rising level ends one."""
    out, cur = [], []
    for r in records:
        if r[3] & (CABLE | CHARGING) or (cur and r[2] > cur[-1][2] + 3):      # charged while nobody was looking
            if len(cur) > 1:
                out.append(cur)
            cur = []
        if not r[3] & (CABLE | CHARGING):
            cur.append(r)
    if len(cur) > 1:
        out.append(cur)
    return out


def use(run):
    """(percent used, hours, percent per day) of a stretch; the last is None when it is too short to tell."""
    drop, hours = run[0][2] - run[-1][2], (run[-1][0] - run[0][0]) / 3600
    return drop, hours, drop / hours * 24 if drop >= MIN_DROP and hours >= MIN_HOURS else None


def per_day(records):
    """Average use in percent per day over the last 14 days on battery, or None."""
    rs = runs(records)
    if not rs:
        return None
    since = rs[-1][-1][0] - 14 * 86400
    good = [use(r)[:2] for r in rs if r[-1][0] >= since]
    drop, hours = sum(d for d, _ in good), sum(h for _, h in good)
    return drop / hours * 24 if drop >= MIN_DROP and hours >= MIN_HOURS else None


def span(hours):
    if hours < 48:
        n = max(1, round(hours))
        return "%d hour%s" % (n, "" if n == 1 else "s")
    return "%d days" % round(hours / 24)


def summary(records, info=None):
    """What the page shows: level now, time left, average use, the last stretches (newest first)."""
    last = records[-1] if records else None
    pct = info["percent"] if info and info["percent"] <= 100 else last[2] if last else None
    flags = info["flags"] if info else last[3] if last else 0
    rate = per_day(records)
    left = span(pct / rate * 24) if rate and pct is not None else ""
    rows = []
    for r in reversed(runs(records)[-6:]):
        d, h, day = use(r)
        if d < 1:
            continue
        fl = [x[3] for x in r]
        how = "2.4 GHz" if sum(bool(f & G24) for f in fl) * 2 > len(fl) else "Bluetooth"
        rows.append({"from": when(r[0][0]).strftime("%d %b"), "to": when(r[-1][0]).strftime("%d %b"), "how": how, "time": span(h), "used": "%d %%" % d,
                     "day": "%.1f %%" % day if day else "too short", "lights": "on" if sum(bool(f & LIGHTS) for f in fl) * 2 > len(fl) else "off",
                     "full": span(100 / day * 24) if day else ""})
    return {"percent": pct if pct is not None else -1, "charging": bool(flags & CHARGING), "cable": bool(flags & CABLE), "left": left,
            "rate": "%.1f %%" % rate if rate else "", "calibrated": bool(info and info.get("calibrated")), "adjusting": bool(info and info.get("adjusting")), "runs": rows, "count": len(records)}


def points(records, days):
    """[[hours before the newest record (<= 0), percent, on the cable, 'Mon 21 Dec 14:05'], ...] for the graph."""
    if not records:
        return []
    end = records[-1][0]
    return [[(r[0] - end) / 3600, r[2], bool(r[3] & (CABLE | CHARGING)), when(r[0]).strftime("%a %d %b %H:%M")] for r in records if r[0] >= end - days * 86400]
