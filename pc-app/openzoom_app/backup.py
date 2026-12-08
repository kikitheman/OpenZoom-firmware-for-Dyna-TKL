# SPDX-License-Identifier: GPL-3.0-or-later
"""Settings backup and restore: keymap, encoder, layout options, lighting and Tool settings as one JSON file.
Per-key colours and the screen are not included. Restoring writes to the keyboard; nothing is flashed."""
import json

FORMAT = "openzoom-settings"
VERSION = 1


def make_backup(via, layers, lopts, enc):
    """via: connected Via. enc: {(layer, clockwise): code} as the keyboard tab holds it."""
    return {
        "format": FORMAT, "version": VERSION, "layers": layers,
        "keymap": via.read_keymap(layers),
        "encoder": {"%d,%d" % k: v for k, v in enc.items()},
        "layout_options": lopts,
        "rgb": via.rgb_get(),
        "tool": via.tool_get(),
    }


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
    if b.get("version") != VERSION:
        raise ValueError("Unsupported settings file version %r" % b.get("version"))
    km = b.get("keymap")
    if (not isinstance(km, list) or not 1 <= len(km) <= 8
            or any(not isinstance(l, list) or len(l) != rows or any(not isinstance(r, list) or len(r) != cols for r in l) for l in km)
            or any(not isinstance(c, int) or not 0 <= c <= 0xFFFF for l in km for r in l for c in r)):
        raise ValueError("The keymap in the file does not fit this keyboard")
    for k in ("rgb", "tool", "encoder"):
        if not isinstance(b.get(k), dict):
            raise ValueError("Missing section: %s" % k)
    if not isinstance(b.get("layout_options"), int):
        raise ValueError("Missing section: layout_options")
    return b


RGB_LABELS = {"brightness": "brightness", "effect": "lighting effect", "speed": "effect speed", "hue": "hue", "sat": "saturation"}
TOOL_LABELS = {"usb_rate": "USB rate", "debounce_mode": "debounce mode", "debounce_ms": "debounce time (ms)",
               "deep_sleep_min": "deep sleep (min)", "lights_s": "lights off (s)", "screen_min": "screen off (min)", "dim_s": "Bluetooth dim (s)"}


def apply_backup(via, b, current_keymap, layers, step=lambda: None):
    """Write a checked backup to the keyboard. Only keys that differ are written.
    Returns a list of readable changes, for example ["3 keys", "brightness 128 -> 100"]. Empty = nothing differed."""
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
            "screen_min": (V.TOOL_SCREEN, t.get("screen_min")), "dim_s": (V.TOOL_DIM, t.get("dim_s"))}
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
    via.tool_save()
    return changes
