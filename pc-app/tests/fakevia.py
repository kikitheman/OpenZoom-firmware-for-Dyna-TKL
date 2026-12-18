"""A keyboard that answers like the firmware: enough of via.Via for the GUI tests (no USB)."""
from openzoom_app import via as V


class FakeTransport:
    def close(self):
        self.closed = True


class FakeVia:
    def __init__(self):
        self.t = FakeTransport()
        self.km = [[[4 + (r + c) % 20 for c in range(18)] for r in range(6)] for _ in range(4)]
        self.enc = {}
        self.rgb = {"brightness": 100, "effect": 1, "speed": 50, "hue": 10, "sat": 200}
        self.ll = [dict(on=False, effect=1, hue=0, sat=255, brightness=255) for _ in range(3)]
        self.opts = 0
        self.saved = []
        self.macro = bytearray(1024)
        self.log = []

    def firmware_version(self): return "0x00010000"
    def layer_count(self): return 4
    def read_keymap(self, n): return [[list(r) for r in l] for l in self.km[:n]]
    def get_encoder(self, layer, i, cw): return self.enc.get((layer, cw), 0)
    def set_encoder(self, layer, i, cw, code): self.enc[(layer, cw)] = code
    def layout_options(self): return self.opts
    def set_layout_options(self, v): self.opts = v; self.log.append(("opts", v))
    def rgb_get(self): return dict(self.rgb)
    def rgb_set(self, key, *vals):
        if key == "color":
            self.rgb["hue"], self.rgb["sat"] = vals
        else:
            self.rgb[key] = vals[0]
        self.log.append(("rgb", key, vals))
    def rgb_save(self): self.saved.append("rgb")
    def layerlight_get(self): return [dict(d) for d in self.ll]
    def layerlight_set(self, n, d): self.ll[n - 1] = dict(d); self.log.append(("ll", n, d))
    def themelight_get(self): return getattr(self, "_tl", (0, 0))
    def themelight_load(self, data, count, step_ms, crc): self._tl_next = (count, crc)
    def themelight_show(self): self._tl = self._tl_next; self.log.append(("tl", self._tl[0]))
    def tool_save(self): self.saved.append("tool")
    def get_keycode(self, l, r, c): return self.km[l][r][c]
    def set_keycode(self, l, r, c, code): self.km[l][r][c] = code; self.log.append(("key", l, r, c, code))
    def reset_keymap(self): self.log.append(("reset",))

    # macros, advanced keys, SOCD, keyboard settings
    def macro_read(self): return bytes(self.macro)
    def macro_write(self, old, new): self.macro = bytearray(new); self.log.append(("macro", len(new)))
    def extras_get(self, t, i): return getattr(self, "_ex", {}).get((t, i), bytes(__import__("openzoom_app.extras", fromlist=["x"]).SIZES[t]))
    def extras_set(self, t, i, d): self.__dict__.setdefault("_ex", {})[(t, i)] = bytes(d); self.log.append(("extras", t, i))
    def socd_get(self): return getattr(self, "_socd", {"mode": 1, "enabled": False, "pairs": [(0, 0)] * 4})
    def socd_set(self, mode, enabled, pairs): self._socd = {"mode": mode, "enabled": enabled, "pairs": list(pairs)}; self.log.append(("socd", mode, enabled))
    def tool_get(self):
        return getattr(self, "_tool", {"usb_rate": 1, "debounce_ms": 5, "debounce_mode": 1, "deep_sleep_min": 10, "lights_s": 60, "screen_min": 0, "dim_s": 20})
    def tool_set(self, sub, value): self.log.append(("tool", sub, value))
    def enter_dfu(self): self.log.append(("dfu",))


class FakePerKey:
    def __init__(self, t):
        self.colors = [(255, 255, 255)] * 100
        self.mode_on = False
        self.saved = False
        self.writes = []

    def info(self): return {"mode": 5 if self.mode_on else 0, "effect_id": 5, "saved": self.saved}
    def read_all(self): return list(self.colors)
    def mode(self, on): self.mode_on = on
    def write(self, colors, dirty): self.colors = list(colors); self.writes.append(sorted(dirty))
    def save(self): self.saved = True
