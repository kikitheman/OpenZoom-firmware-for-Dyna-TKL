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
    def tool_save(self): self.saved.append("tool")
    def get_keycode(self, l, r, c): return self.km[l][r][c]
    def set_keycode(self, l, r, c, code): self.km[l][r][c] = code; self.log.append(("key", l, r, c, code))
    def reset_keymap(self): self.log.append(("reset",))
