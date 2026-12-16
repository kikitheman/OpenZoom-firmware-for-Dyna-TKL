"""Keyboard > Macros: write short key sequences into the keyboard (16 slots). Put a macro on a key by choosing Macro 0 to 15 in the
Keymap list (category Macros). Shares the USB connection of the Keyboard page."""
import tkinter as tk
from . import bgio
from tkinter import messagebox, ttk

from . import macros as M
from . import settings
from . import theme
from . import via as V

HELP = ("One step per line:  type Hello   |   tap ENT   |   down LSFT   |   up LSFT   |   wait 100 (milliseconds).\n"
        "Key names are the QMK names without KC_ (A, ENT, F5, LCTL ...). Lines starting with # are notes. "
        "Only plain keyboard characters can be typed.")


class MacrosPanel(ttk.Frame):
    def __init__(self, master, kbd):
        super().__init__(master, padding=10)
        self.kbd = kbd
        self.image = b""
        self.scripts = [""] * V.MACRO_COUNT
        self.cur = 0
        self._job = None
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        ttk.Label(left, text="Macros", font=theme.font(15, True)).pack(anchor="w")
        self.lb = tk.Listbox(left, width=16, height=16, exportselection=False, activestyle="none", relief="flat", font=theme.font(13))
        self.lb.pack(fill="y", expand=True, pady=4)
        for i in range(V.MACRO_COUNT):
            self.lb.insert("end", "Macro %d" % i)
        self.lb.selection_set(0)
        self.lb.bind("<<ListboxSelect>>", lambda e: self._select())
        right = ttk.Frame(self)
        right.grid(row=0, column=1, sticky="nsew")
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        self.help = ttk.Label(right, text=HELP, foreground="gray", justify="left", wraplength=640)
        self.help.grid(row=0, column=0, sticky="w", pady=(0, 6))
        self.txt = tk.Text(right, height=14, width=60, wrap="none", font=("Consolas", 12), undo=True)
        self.txt.grid(row=1, column=0, sticky="nsew")
        self.txt.bind("<<Modified>>", self._modified)
        bar = ttk.Frame(right)
        bar.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.b_save = ttk.Button(bar, text="Save macros to keyboard", style="Accent.TButton", command=self.save)
        self.b_reload = ttk.Button(bar, text="Reload from keyboard", command=self.reload)
        self.b_save.pack(side="left")
        self.b_reload.pack(side="left", padx=8)
        self.used = ttk.Label(bar, text="", foreground="gray")
        self.used.pack(side="left", padx=8)
        self.bind("<Configure>", lambda e: self.help.config(wraplength=max(240, e.width - 220)))
        self._widgets = [self.txt, self.b_save, self.b_reload, self.lb]
        self._on = False
        self.set_connected(False)
        kbd.listeners.append(self.set_connected)
        if kbd.via is not None:
            self.set_connected(True)

    @property
    def via(self):
        return self.kbd.via

    def set_connected(self, on):
        self._on = False
        for w in self._widgets:
            try:
                w.config(state="normal" if on else "disabled")
            except tk.TclError:
                pass
        if on and self.via is not None:
            self.reload(quiet=True)

    # ------------------------------------------------------------------
    def _modified(self, _e=None):
        if not self.txt.edit_modified():
            return
        self.txt.edit_modified(False)
        if not settings.get("auto_save") or self.via is None or not self.image:
            return
        if self._job is not None:
            self.after_cancel(self._job)
        self._job = self.after(1500, lambda: self.save(auto=True))

    def _stash(self):
        self.scripts[self.cur] = self.txt.get("1.0", "end-1c")

    def _select(self):
        sel = self.lb.curselection()
        if not sel:
            return
        self._stash()
        self.cur = sel[0]
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", self.scripts[self.cur])
        self.txt.edit_modified(False)  # loading is not an edit
        self._count()

    def _count(self):
        try:
            need = M.used_bytes(self.scripts) + 1
            self.used.config(text="%d of %d bytes used" % (need, len(self.image) - 1 if self.image else 0))
        except M.MacroError:
            self.used.config(text="(fix the highlighted line first)")

    def reload(self, quiet=False):
        if self.via is None:
            return
        via = self.via
        bgio.run(self, via.macro_read, lambda image: self._loaded(image), lambda e: self._read_failed(e, quiet))

    def _read_failed(self, e, quiet):
        if not isinstance(e, (V.TransportError, V.ViaError)):
            raise e
        if not quiet:
            messagebox.showerror("Macros", "Reading the macros failed:\n%s" % e)
        else:
            for w in self._widgets:
                w.config(state="disabled")
            self.used.config(text="This firmware has no macro storage.")

    def _loaded(self, image):
        if self.via is None:
            return
        self.image = image
        self.scripts = M.unpack(self.image, V.MACRO_COUNT)
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", self.scripts[self.cur])
        self.txt.edit_modified(False)  # loading is not an edit
        self._count()

    def save(self, auto=False):
        self._job = None
        if self.via is None:
            return
        self._stash()
        try:
            new = M.pack(self.scripts, len(self.image))
        except M.MacroError as e:
            if auto:  # still typing: say what is wrong, save nothing
                self.used.config(text="Not saved: %s" % e)
            else:
                messagebox.showerror("Macros", str(e))
            return
        try:
            self.via.macro_write(self.image, new)
        except (V.TransportError, V.ViaError) as e:
            if auto:
                self.used.config(text="Saving failed: %s" % e)
            else:
                messagebox.showerror("Macros", "Saving failed:\n%s" % e)
            return
        self.image = new
        self._count()
        self.kbd.set_status("Done", "Macros saved")
