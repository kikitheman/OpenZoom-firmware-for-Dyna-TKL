"""Settings > SOCD cleaning: what the keyboard sends when two opposite keys (A and D, W and S) are held together.
Shares the USB connection of the Keyboard page (app.kbd_tab), like the Keyboard section above it."""
import tkinter as tk
from . import bgio
from tkinter import messagebox, ttk

from . import keycodes as K
from . import settings
from . import theme
from . import via as V

NONE = "(none)"
_KEYS = sorted(((v, n[3:]) for n, v in K.BASIC.items() if 4 <= v <= 231), key=lambda t: t[0])
_BY_NAME = {n: v for v, n in _KEYS}
_BY_CODE = {v: n for v, n in _KEYS}
WASD = [(K.BASIC["KC_A"], K.BASIC["KC_D"]), (K.BASIC["KC_W"], K.BASIC["KC_S"])]


class SocdSection(ttk.Frame):
    def __init__(self, master, app):
        super().__init__(master, style="Card.TFrame", padding=14)
        self.app = app
        self.kbd = getattr(app, "kbd_tab", None)
        ttk.Label(self, text="SOCD cleaning", font=theme.font(16, True)).pack(anchor="w", pady=(0, 6))
        self.note = ttk.Label(self, foreground="gray", justify="left", wraplength=700,
                              text="For games: when both keys of a pair are held (left and right, up and down), the keyboard decides "
                                   "what the PC sees, so the game never gets both. Needs the USB cable. A key for switching it on "
                                   "and off is in the Keymap list under OpenZoom (SOCD on/off). Built, not yet tested on hardware.")
        self.note.pack(anchor="w", pady=(0, 8))
        self.en = tk.BooleanVar(value=False)
        self.mode = tk.StringVar(value=V.SOCD["modes"][1][1])
        top = ttk.Frame(self)
        top.pack(anchor="w", fill="x")
        self.chk = ttk.Checkbutton(top, text="SOCD cleaning on", variable=self.en)
        self.chk.pack(side="left")
        self.cb = ttk.Combobox(top, textvariable=self.mode, values=[n for i, n in V.SOCD["modes"] if i], state="readonly", width=26)
        self.cb.pack(side="left", padx=12)
        self.rows = []
        self._loading = False
        self._job = None
        names = [NONE] + [n for v, n in _KEYS]
        for i in range(V.SOCD["pairs"]):
            r = ttk.Frame(self)
            r.pack(anchor="w", pady=3)
            ttk.Label(r, text="Pair %d" % (i + 1), width=8).pack(side="left")
            a, b = tk.StringVar(value=NONE), tk.StringVar(value=NONE)
            ca = ttk.Combobox(r, textvariable=a, values=names, width=9)
            cb = ttk.Combobox(r, textvariable=b, values=names, width=9)
            ca.pack(side="left")
            ttk.Label(r, text="  and  ").pack(side="left")
            cb.pack(side="left")
            self.rows.append((a, b, ca, cb))
        bt = ttk.Frame(self)
        bt.pack(anchor="w", pady=(8, 0))
        self.b_preset = ttk.Button(bt, text="Use A/D and W/S", command=self.preset)
        self.b_apply = ttk.Button(bt, text="Apply and save", style="Accent.TButton", command=self.apply)
        self.b_preset.pack(side="left", padx=(0, 8))
        self.b_apply.pack(side="left")
        for v in [self.en, self.mode] + [x for r in self.rows for x in r[:2]]:
            v.trace_add("write", self._edited)
        self._widgets = [self.chk, self.cb, self.b_preset, self.b_apply] + [c for r in self.rows for c in r[2:]]
        self.supported = False
        self.set_connected(False)
        if self.kbd is not None:
            self.kbd.listeners.append(self.set_connected)
            if self.kbd.via is not None:
                self.set_connected(True)

    @property
    def via(self):
        return self.kbd.via if self.kbd is not None else None

    def _edited(self, *_):
        if self._loading or not self.supported or not settings.get("auto_save") or self.via is None:
            return
        if self._job is not None:
            self.after_cancel(self._job)
        self._job = self.after(1200, lambda: self.apply(auto=True))

    def set_connected(self, on):
        if on and self.via is not None:
            via = self.via
            bgio.run(self, via.socd_get, self._connected_with, lambda e: self._connected_with(None))
            return
        self._connected_with(None)

    def _connected_with(self, cfg):
        self.supported = cfg is not None
        for w in self._widgets:
            try:
                w.config(state="normal" if self.supported else "disabled")
            except tk.TclError:
                pass
        if cfg:
            self._loading = True
            try:
                self.en.set(cfg["enabled"])
                self.mode.set(dict(V.SOCD["modes"]).get(cfg["mode"] or 1, V.SOCD["modes"][1][1]))
                for (a, b, _, _), (ka, kb) in zip(self.rows, cfg["pairs"]):
                    a.set(_BY_CODE.get(ka, NONE))
                    b.set(_BY_CODE.get(kb, NONE))
            finally:
                self._loading = False

    def preset(self):
        for (a, b, _, _), (ka, kb) in zip(self.rows, WASD + [(0, 0)] * V.SOCD["pairs"]):
            a.set(_BY_CODE.get(ka, NONE))
            b.set(_BY_CODE.get(kb, NONE))
        self.en.set(True)

    def collect(self):
        """(mode, enabled, pairs) from the form; raises ValueError for a name we do not know."""
        mode = {n: i for i, n in V.SOCD["modes"]}[self.mode.get()]
        pairs = []
        for a, b, _, _ in self.rows:
            ka, kb = [0 if s.get() in ("", NONE) else _BY_NAME[s.get().strip().upper()] for s in (a, b)]
            if bool(ka) != bool(kb) or ka == kb and ka:
                raise ValueError("Each pair needs two different keys (or leave both empty).")
            pairs.append((ka, kb))
        return mode, self.en.get(), pairs

    def apply(self, auto=False):
        self._job = None
        if self.via is None:
            return
        try:
            mode, enabled, pairs = self.collect()
        except (KeyError, ValueError) as e:
            if auto:
                return
            messagebox.showerror("SOCD cleaning", str(e) if isinstance(e, ValueError) else "Choose keys from the list.")
            return
        try:
            self.via.socd_set(mode, enabled, pairs)
            self.via.tool_save()
        except (V.TransportError, V.ViaError) as e:
            if not auto:
                messagebox.showerror("SOCD cleaning", "Saving failed:\n%s" % e)
            return
        self.app.set_status("Done", "SOCD settings saved")
