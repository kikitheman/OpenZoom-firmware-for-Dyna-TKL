# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings backup and restore: everything the keyboard stores for its owner, as one JSON file: keymap, knob, layout options, lighting,
Tool settings and the PARTS below. Not included: the screen, the words of auto-correct, what switch health and Mod-Tap measured, the battery log.
Restoring writes to the keyboard; nothing is flashed. Version 1 files (without the PARTS) can still be restored."""
import json
import os
import time

FORMAT = "openzoom-settings"
VERSION = 2

# Parts that older firmware lacks, or that the keyboard keeps to itself over Bluetooth (macros). File key -> name for the user.
PARTS = {"macros": "macros", "socd": "SOCD", "advanced": "advanced keys", "layer_lights": "lights per layer", "perkey": "per-key colours",
         "game": "game mode", "smart": "smart keys", "autocorrect": "auto-correct switches", "steering": "steering"}


def _tables():
    from . import extras as X
    return [(t, i) for t in X.SIZES for i in range(X.COUNT)]


def _read_part(via, key):
    """The part as it goes into the file, None when the keyboard does not give it. A lost connection raises."""
    from . import perkey as P, via as V
    try:
        if key == "macros":
            return via.macro_read().rstrip(b"\0").hex()
        if key == "socd":
            d = via.socd_get()
            return d and {**d, "pairs": [list(p) for p in d["pairs"]]}
        if key == "advanced":
            d = {}
            for t, i in _tables():
                e = via.extras_get(t, i)
                if e is None:
                    return None
                d["%d,%d" % (t, i)] = e.hex()
            return d
        if key == "layer_lights":
            return via.layerlight_get()
        if key == "perkey":
            c = P.PerKeyClient(via.t)
            try:
                c.info()
            except P.PerKeyError:
                return None
            try:
                return [bytes(x).hex() for x in c.read_all()]
            except P.PerKeyError as e:
                raise V.TransportError("reading the per-key colours: %s" % e)
        if key == "game":
            d = via.game_get()
            return d and {"options": d["options"]}
        if key == "autocorrect":                # the words are not given back by the keyboard; the app exports them
            d = via.autocorrect_get()
            return d and {"on": d["on"], "enter": d["enter"]}
        return via.smart_get() if key == "smart" else via.steer_get()
    except V.ViaError:
        return None


def _write_part(via, key, new, old):
    """Only what differs is written; tool_save (and the per-key save here) keeps it."""
    from . import perkey as P
    if key == "macros":
        size = via.macro_size()
        img = [bytes.fromhex(x).ljust(size, b"\0") for x in (old, new)]
        if len(img[1]) > size or img[1][-1]:
            raise ValueError("no room for them on this keyboard")
        via.macro_write(*img)
    elif key == "socd":
        via.socd_set(new["mode"], new["enabled"], [tuple(p) for p in new["pairs"]])
    elif key == "advanced":
        for k, v in new.items():
            if old.get(k) != v:
                via.extras_set(*(int(x) for x in k.split(",")), bytes.fromhex(v))
    elif key == "layer_lights":
        for n, (a, b) in enumerate(zip(old, new), 1):
            if a != b:
                via.layerlight_set(n, b)
    elif key == "perkey":
        c = P.PerKeyClient(via.t)
        c.write([tuple(bytes.fromhex(x)) for x in new], {i for i, (a, b) in enumerate(zip(old, new)) if a != b})
        c.save()
    elif key == "game":
        via.game_options(new["options"])
    elif key == "autocorrect":
        via.autocorrect_set(new["on"], new["enter"])
    elif key == "smart":
        via.smart_set(new)
    else:
        via.steer_set(new)


def _byte(v, top=255):
    return type(v) is int and 0 <= v <= top


def _good_part(key, d):
    from . import extras as X, perkey as P, via as V
    try:
        if key == "macros":
            return len(bytes.fromhex(d)) < 0x10000
        if key == "socd":
            return _byte(d["mode"], 3) and type(d["enabled"]) is bool and len(d["pairs"]) == V.SOCD["pairs"] and all(len(p) == 2 and all(map(_byte, p)) for p in d["pairs"])
        if key == "advanced":
            return set(d) <= {"%d,%d" % x for x in _tables()} and all(len(bytes.fromhex(v)) == X.SIZES[int(k.split(",")[0])] for k, v in d.items())
        if key == "layer_lights":
            return len(d) == V.LAYERLIGHT_LAYERS and all(type(x["on"]) is bool and all(_byte(x[k]) for k in ("effect", "hue", "sat", "brightness")) for x in d)
        if key == "perkey":
            return len(d) == P.LED_COUNT and all(len(bytes.fromhex(x)) == 3 for x in d)
        if key == "game":
            return _byte(d["options"])
        if key == "autocorrect":
            return type(d["on"]) is bool and type(d["enter"]) is bool
        if key == "smart":
            return all(_byte(d[k]) for k in V.SMART_FIELDS)
        return all(_byte(d[k]) for k in V.STEER_FIELDS) and len(d["buttons"]) == len(V.STEER_BUTTONS) and all(map(_byte, d["buttons"]))
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def make_backup(via, layers, lopts, enc):
    """via: connected Via. enc: {(layer, clockwise): code} as the keyboard tab holds it."""
    return {
        "format": FORMAT, "version": VERSION, "layers": layers,
        "keymap": via.read_keymap(layers),
        "encoder": {"%d,%d" % k: v for k, v in enc.items()},
        "layout_options": lopts,
        "rgb": via.rgb_get(),
        "tool": via.tool_get(),
        **{k: d for k, d in ((k, _read_part(via, k)) for k in PARTS) if d is not None},
    }


def read(via):
    """make_backup with everything read from the keyboard now."""
    from . import via as V
    n = max(1, min(8, via.layer_count()))
    try:
        enc = {(l, c): via.get_encoder(l, 0, c) for l in range(n) for c in (0, 1)}
    except V.ViaError:
        enc = {}
    return make_backup(via, n, via.layout_options(), enc)


def missing(b):
    """Names of the parts that are not in this backup."""
    return [name for k, name in PARTS.items() if k not in b]


def save(b, path):
    """Written beside the target first: a full disk never leaves half a file under the real name."""
    with open(path + ".tmp", "w", encoding="utf-8") as fh:
        fh.write(dumps(b))
    os.replace(path + ".tmp", path)


def save_auto(via, folder):
    """The settings into a new file with the date in its name. -> (path, names of missing parts)"""
    b = read(via)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, time.strftime("keyboard-settings-%Y%m%d-%H%M%S"))
    n = 1
    while os.path.exists(path + ("" if n == 1 else "-%d" % n) + ".json"):
        n += 1
    path += ("" if n == 1 else "-%d" % n) + ".json"
    save(b, path)
    return path, missing(b)


def dumps(b):
    return json.dumps(b, indent=1)


def loads(text, rows, cols):
    """Parse and check a backup. Raises ValueError with a readable message."""
    try:
        b = json.loads(text)
    except ValueError as e:
        raise ValueError("Not a settings file (%s)" % e)
    if not isinstance(b, dict) or b.get("format") != FORMAT:
        raise ValueError("Not a OpenZoomTKL Toolbox settings file")
    if b.get("version") not in (1, VERSION):
        raise ValueError("Unsupported settings file version %r" % b.get("version"))
    km = b.get("keymap")
    if (not isinstance(km, list) or not 1 <= len(km) <= 8
            or any(not isinstance(l, list) or len(l) != rows or any(not isinstance(r, list) or len(r) != cols for r in l) for l in km)
            or any(not isinstance(c, int) or not 0 <= c <= 0xFFFF for l in km for r in l for c in r)):
        raise ValueError("The keymap in the file does not fit this keyboard")
    for k in ("rgb", "tool", "encoder"):
        if not isinstance(b.get(k), dict):
            raise ValueError("Missing section: %s" % k)
    if any(isinstance(b["rgb"].get(k), int) and not _byte(b["rgb"][k]) for k in RGB_LABELS):
        raise ValueError("The lighting in the file is damaged")
    if any(v is not None and not (isinstance(v, int) and 0 <= v <= 0xFFFF) for v in (b["tool"].get(k) for k in TOOL_LABELS)):
        raise ValueError("The keyboard settings in the file are damaged")   # found here, before anything is written
    if not isinstance(b.get("layout_options"), int):
        raise ValueError("Missing section: layout_options")
    if b["version"] == 1:
        return {k: v for k, v in b.items() if k not in PARTS}
    for k, name in PARTS.items():
        if k in b and not _good_part(k, b[k]):
            raise ValueError("The %s in the file are damaged" % name)
    return b


RECONNECT = "Xbox controller on/off (the keyboard reconnects)"
RGB_LABELS = {"brightness": "brightness", "effect": "lighting effect", "speed": "effect speed", "hue": "hue", "sat": "saturation"}
TOOL_LABELS = {"usb_rate": "USB rate", "debounce_mode": "debounce mode", "debounce_ms": "debounce time (ms)",
               "deep_sleep_min": "deep sleep (min)", "lights_s": "lights off (s)", "screen_min": "screen off (min)", "charge_weak": "charge from weak USB ports", "dim_s": "Bluetooth dim (s)"}


def apply_backup(via, b, current_keymap, layers, step=lambda: None, skipped=None):
    """Write a checked backup to the keyboard. Only keys that differ are written.
    Returns a list of readable changes, for example ["3 keys", "brightness 128 -> 100"]. Empty = nothing differed.
    skipped: a list that gets the names of the parts this keyboard did not take."""
    from . import via as V
    changes = []
    n = 0
    for L in range(min(layers, len(b["keymap"]))):
        for r, row in enumerate(b["keymap"][L]):
            for c, code in enumerate(row):
                if current_keymap[L][r][c] != code:
                    via.set_keycode(L, r, c, code)
                    n += 1
        step()
    if n:
        changes.append("%d key%s" % (n, "" if n == 1 else "s"))
    ne = 0
    for k, code in b["encoder"].items():
        try:
            layer, cw = (int(x) for x in k.split(","))
        except ValueError:
            continue
        if layer < layers and isinstance(code, int) and 0 <= code <= 0xFFFF:
            if via.get_encoder(layer, 0, bool(cw)) != code:
                via.set_encoder(layer, 0, bool(cw), code)
                ne += 1
    if ne:
        changes.append("knob (%d)" % ne)
    if via.layout_options() != b["layout_options"]:
        via.set_layout_options(b["layout_options"])
        changes.append("layout options")
    rg, cur = b["rgb"], via.rgb_get()
    for key in ("brightness", "effect", "speed"):
        if isinstance(rg.get(key), int):
            if cur.get(key) != rg[key]:
                changes.append("%s %s -> %s" % (RGB_LABELS[key], cur.get(key), rg[key]))
            via.rgb_set(key, rg[key])
    if isinstance(rg.get("hue"), int) and isinstance(rg.get("sat"), int):
        for key in ("hue", "sat"):
            if cur.get(key) != rg[key]:
                changes.append("%s %s -> %s" % (RGB_LABELS[key], cur.get(key), rg[key]))
        via.rgb_set("color", rg["hue"], rg["sat"])
    via.rgb_save()
    t, now = b["tool"], via.tool_get()
    st = V.TIMERS["lights_step_s"]
    vals = {"usb_rate": (V.TOOL_USB_RATE, t.get("usb_rate")), "debounce_mode": (V.TOOL_DEBOUNCE_MODE, t.get("debounce_mode")),
            "debounce_ms": (V.TOOL_DEBOUNCE_MS, t.get("debounce_ms")), "deep_sleep_min": (V.TOOL_DEEP_SLEEP, t.get("deep_sleep_min")),
            "lights_s": (V.TOOL_LIGHTS, None if t.get("lights_s") is None else t["lights_s"] // st),
            "screen_min": (V.TOOL_SCREEN, t.get("screen_min")), "dim_s": (V.TOOL_DIM, t.get("dim_s")),
            "charge_weak": (V.TOOL_CHARGE_WEAK, t.get("charge_weak"))}
    for key, (sub, v) in vals.items():
        if isinstance(v, int) and 0 <= v <= 255 and now.get(key) is not None:
            if key == "lights_s":
                differs = now[key] != v * st
            else:
                differs = now[key] != v
            try:
                via.tool_set(sub, v)
            except Exception:  # older firmware without that setting
                continue
            if differs:
                changes.append("%s %s -> %s" % (TOOL_LABELS[key], now[key], t[key]))
    for key, name in PARTS.items():         # steering last: with the controller switched on or off the keyboard reconnects 0.4 s later
        if key not in b:
            continue
        old = _read_part(via, key)
        if old == b[key]:
            continue
        try:
            if old is None:
                raise ValueError("not on this keyboard")
            _write_part(via, key, b[key], old)
        except (V.ViaError, ValueError):
            if skipped is not None:
                skipped.append(name)
            continue
        changes.append(name)
        if key == "steering" and old["pad"] != b[key]["pad"]:
            changes.append(RECONNECT)
    via.tool_save()
    return changes
