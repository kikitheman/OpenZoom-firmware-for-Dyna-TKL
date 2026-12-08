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
        raise ValueError("Not an OpenZoom settings file")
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


def apply_backup(via, b, current_keymap, layers, step=lambda: None):
    """Write a checked backup to the keyboard. Only keys that differ are written. Returns the number of keys changed."""
    n = 0
    for L in range(min(layers, len(b["keymap"]))):
        for r, row in enumerate(b["keymap"][L]):
            for c, code in enumerate(row):
                if current_keymap[L][r][c] != code:
                    via.set_keycode(L, r, c, code)
                    n += 1
        step()
    for k, code in b["encoder"].items():
        try:
            layer, cw = (int(x) for x in k.split(","))
        except ValueError:
            continue
        if layer < layers and isinstance(code, int) and 0 <= code <= 0xFFFF:
            via.set_encoder(layer, 0, bool(cw), code)
    via.set_layout_options(b["layout_options"])
    rg = b["rgb"]
    for key in ("brightness", "effect", "speed"):
        if isinstance(rg.get(key), int):
            via.rgb_set(key, rg[key])
    if isinstance(rg.get("hue"), int) and isinstance(rg.get("sat"), int):
        via.rgb_set("color", rg["hue"], rg["sat"])
    via.rgb_save()
    from . import via as V
    t = b["tool"]
    st = V.TIMERS["lights_step_s"]
    pairs = ((V.TOOL_USB_RATE, t.get("usb_rate")), (V.TOOL_DEBOUNCE_MODE, t.get("debounce_mode")),
             (V.TOOL_DEBOUNCE_MS, t.get("debounce_ms")), (V.TOOL_DEEP_SLEEP, t.get("deep_sleep_min")),
             (V.TOOL_LIGHTS, None if t.get("lights_s") is None else t["lights_s"] // st),
             (V.TOOL_SCREEN, t.get("screen_min")), (V.TOOL_DIM, t.get("dim_s")))
    for sub, v in pairs:
        if isinstance(v, int) and 0 <= v <= 255:
            try:
                via.tool_set(sub, v)
            except Exception:  # older firmware without that setting
                pass
    via.tool_save()
    return n
