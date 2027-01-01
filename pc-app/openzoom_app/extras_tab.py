"""Keyboard > Advanced keys: tap dance, combos and key overrides, stored in the keyboard (8 of each).
Put a tap dance on a key by choosing "Tap dance n" (Extras in the Keymap list). Shares the USB
connection of the Keyboard page."""
import tkinter as tk
from . import bgio
from tkinter import messagebox, ttk

from . import extras as X
from . import settings
from . import segtabs, theme
from . import via as V

SECTIONS = [
    (X.TAPDANCE, "Tap dance",
     "Put 'Tap dance n' on a key. What it sends depends on how you press it.",
     ["Tap", "Hold", "Double tap", "Tap, then hold"], 11),
    (X.COMBO, "Combos",
     "Press two keys together (within 30 ms) to get something else. The keys are normal keys.",
     ["Key 1", "Key 2", "Result"], 12),
    (X.OVERRIDE, "Key overrides",
     "While the modifier is held, the key sends the replacement instead (Shift+BSPC gives DEL). Modifiers: Ctrl, Shift, Alt, GUI.",
     ["Modifier", "Key", "Sends"], 12),
]
HELP = ("Write keys as their QMK names without KC_ (A, ENT, F5), with modifiers (Ctrl+Shift+A), Macro 3, TD 0, or a hex "
        "code (0x1234). Leave a row empty to switch it off. Tap dance and combo results work best with normal keys and "
        "modifier combinations.")


class ExtrasPanel(ttk.Frame):
    def __init__(self, master, kbd):
        super().__init__(master, padding=10)
        self.kbd = kbd
        self.fields = {t: [] for t, *_ in SECTIONS}  # table -> [[StringVar]] per row
        self.help = ttk.Label(self, text=HELP, foreground="gray", justify="left", wraplength=700)
        self.help.pack(anchor="w", pady=(0, 6))
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True)
        segtabs.attach(nb)
        self._entries = []
        self._loading = False
        self._have = False  # the keyboard's own rows are in the fields; before that, saving would erase them
        self._job = None
        for table, title, note, cols, width in SECTIONS:
            page = ttk.Frame(nb, padding=8)
            nb.add(page, text=title)
            ttk.Label(page, text=note, foreground="gray").grid(row=0, column=0, columnspan=len(cols) + 1, sticky="w", pady=(0, 6))
            for c, name in enumerate(cols):
                ttk.Label(page, text=name).grid(row=1, column=c + 1, sticky="w", padx=3)
            for i in range(X.COUNT):
                ttk.Label(page, text="%d" % i, width=3).grid(row=2 + i, column=0)
                row = []
                for c in range(len(cols)):
                    v = tk.StringVar()
                    e = ttk.Entry(page, textvariable=v, width=width)
                    e.grid(row=2 + i, column=c + 1, padx=3, pady=2)
                    row.append(v)
                    v.trace_add("write", self._edited)
                    self._entries.append(e)
                self.fields[table].append(row)
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(8, 0))
        self.b_save = ttk.Button(bar, text="Save to keyboard", style="Accent.TButton", command=self.save)
        self.b_reload = ttk.Button(bar, text="Reload from keyboard", command=self.reload)
        self.b_save.pack(side="left")
        self.b_reload.pack(side="left", padx=8)
        self.msg = ttk.Label(bar, text="", foreground="gray")
        self.msg.pack(side="left", padx=8)
        self.bind("<Configure>", lambda e: self.help.config(wraplength=max(240, e.width - 40)))
        self._widgets = self._entries + [self.b_save, self.b_reload]
        self.set_connected(False)
        kbd.listeners.append(self.set_connected)
        if kbd.via is not None:
            self.set_connected(True)

    @property
    def via(self):
        return self.kbd.via

    def set_connected(self, on):
        self._have = False
        for w in self._widgets:
            try:
                w.config(state="normal" if on else "disabled")
            except tk.TclError:
                pass
        if on and self.via is not None:
            self.reload(quiet=True)

    def _edited(self, *_):
        if self._loading or not self._have or not settings.get("auto_save") or self.via is None:
            return
        if self._job is not None:
            self.after_cancel(self._job)
        self._job = self.after(1200, lambda: self.save(auto=True))

    def reload(self, quiet=False):
        if self.via is None:
            return
        via = self.via
        bgio.run(self, lambda: {(t, i): via.extras_get(t, i) for t, *_ in SECTIONS for i in range(X.COUNT)},
                 self._loaded, lambda e: self._read_failed(e, quiet))

    def _read_failed(self, e, quiet):
        if not isinstance(e, (V.TransportError, V.ViaError)):
            raise e
        if not quiet:
            messagebox.showerror("Advanced keys", "Reading failed:\n%s" % e)

    def _loaded(self, data):
        if any(v is None for v in data.values()):
            for w in self._widgets:
                w.config(state="disabled")
            self.msg.config(text="This firmware has no advanced keys.")
            return
        self._loading = True
        try:
            for (t, i), d in data.items():
                for var, text in zip(self.fields[t][i], X.decode(t, d)):
                    var.set(text)
        finally:
            self._loading = False
        self._have = True
        self.msg.config(text="")

    def save(self, auto=False):
        self._job = None
        if self.via is None:
            return
        if not self._have:
            self.msg.config(text="Not saved: the keyboard's advanced keys were not read yet. Press Reload from keyboard.")
            return
        out = []
        for t, title, *_ in SECTIONS:
            for i, row in enumerate(self.fields[t]):
                try:
                    out.append((t, i, X.encode(t, [v.get() for v in row])))
                except (X.ExtrasError, ValueError) as e:
                    if auto:  # still typing: say what is wrong, save nothing
                        self.msg.config(text="Not saved: %s, row %d: %s" % (title, i, e))
                    else:
                        messagebox.showerror("Advanced keys", "%s, row %d: %s" % (title, i, e))
                    return
        try:
            for t, i, d in out:
                self.via.extras_set(t, i, d)
            self.via.tool_save()
        except (V.TransportError, V.ViaError) as e:
            if auto:
                self.msg.config(text="Saving failed: %s" % e)
            else:
                messagebox.showerror("Advanced keys", "Saving failed:\n%s" % e)
            return
        self.msg.config(text="Saved automatically" if auto else "")
        self.kbd.set_status("Done", "Advanced keys saved")
