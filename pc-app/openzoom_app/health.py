# SPDX-License-Identifier: GPL-3.0-or-later
"""Switch health: what the counts of the keyboard (zd_health.c) say about each key. Counts per key only, never what was typed."""

UNUSED, GOOD, WATCH, WORN = "unused", "good", "watch", "worn"
# First guesses, no long-term data yet: a quarter of the last presses with a long bounce, once there are enough of them to say so.
WATCH_RECENT, WATCH_PRESSES = 64, 100


def key(cells, raw):
    """One drawn key (it may cover several places in the matrix) from the raw 8 bytes of each: zh_pack in zd_health_core.h."""
    n = [raw.get(tuple(c), bytes(8)) for c in cells]
    k = {"presses": sum(b[0] | b[1] << 8 | b[2] << 16 for b in n), "slow": sum(b[3] | b[4] << 8 for b in n), "doubles": sum(b[5] for b in n),
         "recent": max(b[6] for b in n), "filter": max(b[7] for b in n)}
    if k["doubles"] >= 2:
        k["state"] = WORN
    elif k["filter"] or k["doubles"] or (k["recent"] >= WATCH_RECENT and k["presses"] >= WATCH_PRESSES):
        k["state"] = WATCH
    else:
        k["state"] = GOOD if k["presses"] else UNUSED
    return k


def count(n):
    return "{:,}".format(n).replace(",", " ")


def describe(name, k):
    if k["state"] == UNUSED:
        return "%s: never pressed since counting began." % name
    s = "%s: %s press%s" % (name, count(k["presses"]), "" if k["presses"] == 1 else "es")
    if k["doubles"]:
        s += ", typed double %d time%s" % (k["doubles"], "" if k["doubles"] == 1 else "s")
    s += ", long bounce in %d %% of the last presses." % round(k["recent"] * 100 / 255)
    if k["filter"]:
        s += " The keyboard now filters it (%d ms on the release, none on the press)." % k["filter"]
    return s + {GOOD: " The switch is fine.", WATCH: " The contact is getting dirty or worn: keep an eye on it.",
                WORN: " The contact breaks while the key is down: clean or replace this switch."}[k["state"]]
