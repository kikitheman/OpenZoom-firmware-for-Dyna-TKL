# SPDX-License-Identifier: GPL-3.0-or-later
"""The battery log on the PC (openzoom_app/batlog.py). Synthetic data only."""
from fakevia import FakeVia
from openzoom_app import batlog as B

DAY = 86400
T0 = 850_000_000


def rec(t, pct, flags=B.WIRELESS | B.G24, mv=3900):
    return t.to_bytes(4, "little") + mv.to_bytes(2, "little") + bytes([pct, flags])


def drain(t, a, b, hours_per_percent, flags=B.WIRELESS | B.G24):
    return [rec(int(t + (a - p) * hours_per_percent * 3600), p, flags) for p in range(a, b - 1, -1)]


def test_takes_over_only_the_new_ones(tmp_path):
    v, f = FakeVia(), str(tmp_path / "b.json")
    v.batlog = drain(T0, 90, 80, 5)
    s = B.Store(f)
    assert s.fetch(v)["percent"] == 64 and len(s.records) == 11
    s.fetch(v)
    assert [x for x in v.log if x[0] == "bat"] == [("bat", 0, 11)]
    v.batlog += [rec(T0 + 3 * DAY, 79), b"\xff" * 8]                # an empty record is skipped
    s = B.Store(f)                                                 # the app started anew
    s.fetch(v)
    assert v.log[-1] == ("bat", 11, 13) and len(s.records) == 12 and s.next == 13
    v.batlog, v.bat_first = v.batlog[-2:], 11                      # the oldest are gone on the keyboard, not here
    s.fetch(v)
    assert len(s.records) == 12
    v.batlog, v.bat_first = [rec(T0 + 4 * DAY, 50), rec(T0 + 3 * DAY, 79)], 0       # the keyboard's log began anew
    s.fetch(v)
    assert len(s.records) == 13 and s.next == 2 and s.records == sorted(s.records)
    v.batlog = v.batlog + drain(T0 + 5 * DAY, 90, 10, 1)
    s.fetch(v, limit=30)
    assert s.next == 32 and len(s.records) == 43
    v.new = False
    assert s.fetch(v) is None
    (tmp_path / "b.json").write_text("{broken")
    assert B.Store(f).records == []


def recs(*parts):
    return sorted(B.unpack(r) for p in parts for r in p)


def test_time_left():
    r = recs(drain(T0, 100, 60, 6))                                # 4 % a day
    assert round(B.per_day(r), 2) == 4.0
    s = B.summary(r)
    assert s["percent"] == 60 and s["left"] == "15 days" and s["rate"] == "4.0 %" and s["runs"][0]["full"] == "25 days" and s["runs"][0]["how"] == "2.4 GHz"
    assert B.summary(recs(drain(T0, 80, 79, 5)))["left"] == ""      # too little to tell
    assert B.summary([])["percent"] == -1
    s = B.summary(r, {"percent": 10, "flags": B.CABLE | B.CHARGING})
    assert s["charging"] and s["left"] == "2 days"


def test_cable_and_missed_charging_end_a_stretch():
    cable = [rec(T0 + 11 * DAY, 60, B.CABLE | B.CHARGING), rec(T0 + 12 * DAY, 100, B.CABLE)]
    r = recs(drain(T0, 100, 60, 6), cable, drain(T0 + 13 * DAY, 100, 90, 12, B.WIRELESS | B.LIGHTS), drain(T0 + 20 * DAY, 100, 95, 24))
    runs = B.runs(r)
    assert [(x[0][2], x[-1][2]) for x in runs] == [(100, 60), (100, 90), (100, 95)]
    rows = B.summary(r)["runs"]
    assert [x["day"] for x in rows] == ["1.0 %", "2.0 %", "4.0 %"] and rows[1]["how"] == "Bluetooth" and rows[1]["lights"] == "on"
    p = B.points(r, 7)
    assert p[-1][0] == 0 and p[-1][1] == 95 and all(-7 * 24 <= x[0] <= 0 for x in p) and p[0][3]
