"""A keyboard that answers like the firmware: enough of via.Via for the GUI tests (no USB)."""
from openzoom_app import via as V


class FakeTransport:
    """Answers the per-key colour reports (zd_perkey.c); everything else as "not supported"."""
    def __init__(self):
        self.leds, self.pk_saved = bytearray(b"\xff" * 300), 0

    def close(self):
        self.closed = True

    def exchange(self, d):
        r = bytearray(32)
        if d[0] != 0x2A:
            return bytes([V.UNHANDLED]) + bytes(31)
        r[:2] = d[:2]
        if d[1] == 0:
            r[3:9] = bytes((1, 100, 5, 5, 1, 92))
        elif d[1] == 2:
            self.leds[d[2] * 3:(d[2] + d[3]) * 3] = d[4:4 + d[3] * 3]
        elif d[1] == 3:
            r[3:5] = d[2:4]
            r[5:5 + d[3] * 3] = self.leds[d[2] * 3:(d[2] + d[3]) * 3]
        elif d[1] == 4:
            self.pk_saved += 1
        return bytes(r)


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
    def rgb_save(self):
        self.saved.append("rgb")
        self.stored_rgb = dict(self.rgb)
    lent = None
    def light_lend(self, own): self.lent = dict(own) if own else None; return True
    def light_lent(self): return self.lent is not None
    def press_light_key(self, step):                  # as zd_proglight.c: the user's own comes back, then the key changes and saves it
        if self.lent:
            self.rgb.update(self.lent)
            self.lent = None
        self.rgb["hue"] = (self.rgb["hue"] + step) % 256
        self.stored_rgb = dict(self.rgb)
    def layerlight_get(self): return [dict(d) for d in self.ll]
    def layerlight_set(self, n, d): self.ll[n - 1] = dict(d); self.log.append(("ll", n, d))
    def themelight_get(self): return getattr(self, "_tl", (0, 0))
    def themelight_load(self, data, count, step_ms, crc): self._tl_next = (count, crc)
    def themelight_show(self): self._tl = self._tl_next; self.log.append(("tl", self._tl[0]))
    def tool_save(self): self.saved.append("tool")
    def lamps(self, what): self.__dict__.setdefault("lamp_log", []).append(what)
    def get_keycode(self, l, r, c): return self.km[l][r][c]
    def set_keycode(self, l, r, c, code): self.km[l][r][c] = code; self.log.append(("key", l, r, c, code))
    def reset_keymap(self): self.log.append(("reset",))

    # macros, advanced keys, SOCD, keyboard settings
    def macro_size(self): return len(self.macro)
    def macro_read(self): return bytes(self.macro)
    def macro_write(self, old, new): self.macro = bytearray(new); self.log.append(("macro", len(new)))
    def extras_get(self, t, i): return getattr(self, "_ex", {}).get((t, i), bytes(__import__("openzoom_app.extras", fromlist=["x"]).SIZES[t]))
    def extras_set(self, t, i, d): self.__dict__.setdefault("_ex", {})[(t, i)] = bytes(d); self.log.append(("extras", t, i))
    def socd_get(self): return getattr(self, "_socd", {"mode": 1, "enabled": False, "pairs": [(0, 0)] * 4})
    def socd_set(self, mode, enabled, pairs): self._socd = {"mode": mode, "enabled": enabled, "pairs": list(pairs)}; self.log.append(("socd", mode, enabled))
    def tool_get(self):
        return getattr(self, "_tool", {"usb_rate": 1, "debounce_ms": 5, "debounce_mode": 1, "deep_sleep_min": 10, "lights_s": 60, "screen_min": 0, "dim_s": 20})
    def tool_set(self, sub, value):
        self.log.append(("tool", sub, value))
        name = {V.TOOL_USB_RATE: "usb_rate", V.TOOL_DEBOUNCE_MS: "debounce_ms", V.TOOL_DEBOUNCE_MODE: "debounce_mode", V.TOOL_DEEP_SLEEP: "deep_sleep_min",
                V.TOOL_LIGHTS: "lights_s", V.TOOL_SCREEN: "screen_min", V.TOOL_DIM: "dim_s"}.get(sub)
        if name:
            self._tool = {**self.tool_get(), name: value * (5 if sub == V.TOOL_LIGHTS else 1)}

    # game mode, steering, battery log (off = a firmware without them)
    new = True
    def game_get(self): return {"on": False, "app": False, "user": 0, "socd": 0, "steer": False, "pad": True, "options": self.__dict__.setdefault("_go", 7)} if self.new else None
    def game_set(self, game, socd, steer): self.log.append(("game", game, socd, steer))
    def game_options(self, mask): self._go = mask; self.log.append(("gameopt", mask))
    def steer_get(self):
        first = dict(zip(V.STEER_FIELDS, (1, 4, 7, 26, 22, 225, 224, 25, 15, 10, 10, 100, 50, 50, 0, 0)), buttons=[44, 8, 20, 21, 9, 6, 43, 41, 0, 0, 82, 81, 80, 79])
        return dict(self.__dict__.setdefault("_steer", first)) if self.new else None
    def steer_set(self, d, game=False):
        if not game:
            self._steer = dict(d)
        self.log.append(("steergame" if game else "steer", dict(d)))
    def steer_own(self): self.log.append(("steerown",))
    def steer_limit(self, p): self.log.append(("limit", p))
    def steer_live(self): return {"wheel": -.5, "gas": 1.0, "brake": 0.0, "buttons": ["A"], "on": True, "present": True}
    batlog = ()                    # raw 8-byte records, numbered from bat_first
    bat_first = 0
    def batlog_info(self):
        return {"first": self.bat_first, "next": self.bat_first + len(self.batlog), "now": 1, "percent": 64, "mv": 3850, "flags": 5} if self.new else None
    def batlog_read(self, a, b): self.log.append(("bat", a, b)); return list(self.batlog[a - self.bat_first:b - self.bat_first])
    def enter_dfu(self): self.log.append(("dfu",))

    # switch health, macros after the fact, cat mode, Mod-Tap
    health, taps, cat = {}, (), False
    def smart_get(self): return dict(self.__dict__.setdefault("_smart", {"health": 3, "retro_s": 0, "retro_slot": 15, "cat": 0, "tap": 1})) if self.new else None
    def smart_set(self, d): self._smart = dict(d); self.log.append(("smart", dict(d)))
    def health_read(self): return dict(self.health)
    def health_reset(self, r=None, c=None):
        self.health = {k: v for k, v in self.health.items() if r is not None and k != (r, c)}      # as the keyboard: a read after it no longer has them
        self.log.append(("healthreset", r, c))
    def cat_state(self): return self.cat, False
    def cat_lock(self, on): self.cat = on; self.log.append(("lock", on))
    def taphold_read(self): return [dict(t) for t in self.taps]
    def taphold_forget(self): self.log.append(("tapforget",))

    # auto-correct
    def autocorrect_get(self): return dict(self.__dict__.setdefault("_ac", {"on": False, "enter": False, "rests": 0, "store": 0, "entries": (0, 0), "crc": (0, 0), "room": (57344, 8192), "count": 3})) if self.new else None
    def autocorrect_set(self, on, enter): self._ac = {**self.autocorrect_get(), "on": on, "enter": enter}; self.log.append(("ac", on, enter))
    def autocorrect_pause(self, why): self.log.append(("acpause", why))
    def autocorrect_count_reset(self): self._ac = {**self.autocorrect_get(), "count": 0}
    def _ac_put(self, area, n, crc):
        a = self.autocorrect_get()
        pair = lambda t, v: tuple(v if i == area else x for i, x in enumerate(t))
        self._ac = {**a, "entries": pair(a["entries"], n), "crc": pair(a["crc"], crc)}
    def autocorrect_clear(self, area): self._ac_put(area, 0, 0); self.log.append(("acclear", area))
    def autocorrect_load(self, area, blob, progress=None):
        progress(1.0)
        self._ac_put(area, blob[16] | blob[17] << 8, int.from_bytes(blob[12:16], "little"))
        self.log.append(("acload", area, len(blob)))


class FakeHeVia(FakeVia):
    """The Hall Effect board: of the Tool settings it has only the charging one."""
    def __init__(self):
        super().__init__()
        self._tool = {**dict.fromkeys(("usb_rate", "debounce_ms", "debounce_mode", "deep_sleep_min", "lights_s", "screen_min", "dim_s")), "charge_weak": 1}

    def tool_set(self, sub, value):
        assert sub == V.TOOL_CHARGE_WEAK, "the board refuses this setting"
        super().tool_set(sub, value)
        self._tool = {**self._tool, "charge_weak": value}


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
