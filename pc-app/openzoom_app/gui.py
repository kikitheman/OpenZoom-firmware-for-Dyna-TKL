"""Tkinter GUI. All BLE work runs in a worker thread with its own event loop."""
import asyncio
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import protocol as P, settings
from .imaging import Source, MODES, MAX_FPS, to_rgb565
from .ble import Uploader, UploadError, Cancelled


def _dpi_aware():
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
    _Base = TkinterDnD.Tk
except Exception:  # drag and drop is optional
    TkinterDnD, DND_FILES = None, None
    _Base = tk.Tk

CHIP = {  # status chip colours (background); white text on all
    "Idle": "#5b6470", "Ready": "#2563eb", "Connecting": "#b45309",
    "Uploading": "#7c3aed", "Done": "#15803d", "Error": "#b91c1c",
}
PREVIEW_SCALE = 2  # 640x344 preview of the 320x172 upload


class App(_Base):
    def __init__(self):
        super().__init__()
        from . import theme
        try:
            import darkdetect
            mode = (darkdetect.theme() or "Dark").lower()
        except Exception:
            mode = "dark"
        theme.apply(self, "light" if mode == "light" else "dark")
        self.title("OpenZoom - screen uploader")
        self.geometry("1280x720")  # default window size (720p); resizable
        self.minsize(860, 560)
        self.src, self.frames = None, []
        self.mode = tk.StringVar(value=MODES[0])
        self.photos, self.anim_i, self.anim_job = [], 0, None
        self.uploader = None
        self.path = tk.StringVar()
        cfg = settings.load()
        self.cfg = cfg
        lvl = cfg.get("speed_level", P.delay_to_speed(6))
        try:
            lvl = max(1, min(P.SPEED_LEVELS, int(lvl)))
        except (TypeError, ValueError):
            lvl = P.delay_to_speed(6)
        self.speed = tk.IntVar(value=lvl)
        self.slot = tk.IntVar(value=2)  # Slot 1 (experimental) is NOT exposed: it wiped slot 2, see pc-app/README.md "GIF slot"
        self.status = tk.StringVar(value="Idle")
        self.info = tk.StringVar(value="No file selected. Select a GIF/image or drop one here.")
        self.file_name = tk.StringVar(value="No file selected")
        self.log_open = False

        pad = 16
        self.statusbar = ttk.Frame(self, padding=(pad, 6))
        self.statusbar.pack(fill="x", side="bottom")
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True)
        self._nb = nb
        self._ph = tk.Frame(self, bg=theme.colors()["bg"])
        self._frozen, self._last_size, self._ready = False, None, False
        self.bind("<Configure>", self._on_root_configure)
        self.after(800, lambda: setattr(self, "_ready", True))
        root = ttk.Frame(nb, padding=pad)
        nb.add(root, text="Screen")
        root.columnconfigure(0, weight=3)
        root.columnconfigure(1, weight=2, minsize=360)
        root.rowconfigure(0, weight=1)

        # ---- left: preview card
        left = ttk.Frame(root, style="Card.TFrame", padding=pad)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, pad))
        ttk.Label(left, text="Preview", font=("Segoe UI Semibold", -17)).pack(anchor="w")
        ttk.Label(left, text="Exactly what will be uploaded (320 x 172)", foreground="gray").pack(anchor="w", pady=(0, 10))
        holder = ttk.Frame(left)
        holder.pack(fill="both", expand=True)
        holder.pack_propagate(False)
        self.prev_size = (P.WIDTH * PREVIEW_SCALE, P.HEIGHT * PREVIEW_SCALE)
        self._blank = tk.PhotoImage(width=1, height=1)
        self.canvas = tk.Label(holder, image=self._blank, bg="#000000", highlightthickness=2,
                               highlightbackground="#3a3f47", bd=0)
        self.canvas.place(relx=0.5, rely=0.5, anchor="center")
        holder.bind("<Configure>", lambda e: self._later("holder", self._fit_preview, 80))
        self._holder = holder
        ttk.Label(left, textvariable=self.file_name, font=("Segoe UI Semibold", -15)).pack(anchor="w", pady=(10, 0))
        self.info_lbl = ttk.Label(left, textvariable=self.info, justify="left", wraplength=500, foreground="gray")
        self.info_lbl.pack(anchor="w", fill="x")
        left.bind("<Configure>", lambda e: self._later("wrap", self._rewrap, 80))

        # ---- right: controls
        right = ttk.Frame(root)
        right.grid(row=0, column=1, sticky="nsew")
        c1 = ttk.Frame(right, style="Card.TFrame", padding=pad)
        c1.pack(fill="x", pady=(0, pad))
        ttk.Label(c1, text="Image", font=("Segoe UI Semibold", -17)).pack(anchor="w")
        ttk.Button(c1, text="Select GIF/Image...", command=self.browse).pack(fill="x", pady=(10, 8))
        mrow = ttk.Frame(c1)
        mrow.pack(fill="x")
        ttk.Label(mrow, text="Resize").pack(side="left")
        cb = ttk.Combobox(mrow, textvariable=self.mode, values=MODES, state="readonly", width=18)
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>", lambda e: self._rebuild())

        c2 = ttk.Frame(right, style="Card.TFrame", padding=pad)
        c2.pack(fill="x", pady=(0, pad))
        ttk.Label(c2, text="GIF speed", font=("Segoe UI Semibold", -17)).pack(anchor="w")
        r1 = ttk.Frame(c2)
        r1.pack(fill="x", pady=(10, 2))
        ttk.Label(r1, text="Slower").pack(side="left")
        ttk.Scale(r1, from_=1, to=P.SPEED_LEVELS, variable=self.speed, command=self._snap).pack(side="left", fill="x", expand=True, padx=10)
        ttk.Label(r1, text="Faster").pack(side="left")
        self.spin = ttk.Spinbox(r1, from_=1, to=P.SPEED_LEVELS, width=4, command=self._from_spin)
        self.spin.pack(side="left", padx=(12, 0))
        self.spin.bind("<Return>", lambda e: self._from_spin())
        self.spin.bind("<FocusOut>", lambda e: self._from_spin())
        self.speed_lbl = ttk.Label(c2, text="")
        self.speed_lbl.pack(anchor="w", pady=(4, 0))
        self.note_lbl = ttk.Label(c2, justify="left", wraplength=440, foreground="gray",
                  text=f"Speed {P.STOCK_SLOWEST_LEVEL} = slowest the phone app allows; lower is slower still. "
                       "The keyboard's real playback unit is unmeasured, so the preview timing is approximate.")
        self.note_lbl.pack(anchor="w", pady=(4, 0), fill="x")
        c2.bind("<Configure>", lambda e: self._later("wrap2", self._rewrap, 80))
        self._snap_ui_ready = True

        c3 = ttk.Frame(right, style="Card.TFrame", padding=pad)
        c3.pack(fill="x")
        self.up_btn = ttk.Button(c3, text="Upload to keyboard", style="Accent.TButton",
                                 command=self.upload, state="disabled")
        self.up_btn.pack(fill="x", ipady=10)
        self.cancel_btn = ttk.Button(c3, text="Cancel", command=self.cancel, state="disabled")
        self.cancel_btn.pack(fill="x", pady=(8, 0))
        self.bar = ttk.Progressbar(c3, maximum=1.0)
        self.bar.pack(fill="x", pady=(12, 0))

        # ---- log (collapsible, hidden by default)
        self.log_btn = ttk.Button(right, text="Show log", command=self.toggle_log)
        self.log_btn.pack(anchor="w", pady=(pad, 0))
        self.log_frame = ttk.Frame(right)
        self.logbox = tk.Text(self.log_frame, height=8, width=50, relief="flat", font=("Consolas", -12))
        self.logbox.pack(fill="both", expand=True)

        # ---- status bar
        bar = self.statusbar
        self.chip = tk.Label(bar, textvariable=self.status, fg="white", bg=CHIP["Idle"],
                             font=("Segoe UI Semibold", -13), padx=12, pady=2)
        self.chip.pack(side="left")
        self.detail = ttk.Label(bar, text="Not connected", foreground="gray")
        self.detail.pack(side="left", padx=10)
        ttk.Label(bar, text="OpenZoom " + __import__("openzoom_app").__version__, foreground="gray").pack(side="right")

        from .keyboard_tab import KeyboardTab
        nb.add(KeyboardTab(nb, self.set_status), text="Keyboard")
        from .weather_tab import WeatherTab
        nb.add(WeatherTab(nb, self.set_status), text="Weather")
        self._snap()
        if DND_FILES:
            try:
                self.drop_target_register(DND_FILES)
                self.dnd_bind("<<Drop>>", lambda e: self.load_path(self.tk.splitlist(e.data)[0]))
            except Exception:
                pass

    def _on_root_configure(self, e):
        """Resizing: every Tk widget is a Windows child window (~1.3 ms each to move), so ~100 widgets make
        a drag laggy. While the size keeps changing, swap the notebook for an empty frame; restore when idle."""
        if e.widget is not self or (e.width, e.height) == self._last_size:
            return
        first = self._last_size is None
        self._last_size = (e.width, e.height)
        if first or not self._ready:
            return
        if not self._frozen:
            self._frozen = True
            self._nb.pack_forget()
            self._ph.pack(fill="both", expand=True)
        self._later("unfreeze", self._unfreeze, 120)

    def _unfreeze(self):
        self._ph.pack_forget()
        self._nb.pack(fill="both", expand=True)
        self._frozen = False

    def _later(self, key, fn, ms):
        """Debounce: run fn once, ms after the last request with this key."""
        jobs = self.__dict__.setdefault("_jobs", {})
        if key in jobs:
            self.after_cancel(jobs[key])
        jobs[key] = self.after(ms, lambda: (jobs.pop(key, None), fn()))

    def _rewrap(self):
        self.info_lbl.config(wraplength=max(200, self._holder.winfo_width() - 8))
        self.note_lbl.config(wraplength=max(200, self.note_lbl.master.winfo_width() - 40))

    def _fit_preview(self):
        w, h = self._holder.winfo_width() - 12, self._holder.winfo_height() - 12
        if w < 100 or h < 60:
            return
        pw = int(max(160, min(w, h * P.WIDTH / P.HEIGHT)))
        size = (pw, int(pw * P.HEIGHT / P.WIDTH))
        if size != self.prev_size:
            self.prev_size = size
            if self.frames:
                self._make_photos()

    def _make_photos(self):
        from PIL import ImageTk
        self.photos = [ImageTk.PhotoImage(f.resize(self.prev_size)) for f in self.frames]
        self.anim_i = min(self.anim_i, max(0, len(self.photos) - 1))
        self.canvas.config(image=self.photos[self.anim_i])

    def set_status(self, state, detail=""):
        self.status.set(state)
        self.chip.config(bg=CHIP.get(state, CHIP["Idle"]))
        self.detail.config(text=detail)

    def toggle_log(self):
        self.log_open = not self.log_open
        if self.log_open:
            self.log_frame.pack(fill="both", expand=True, pady=(8, 0))
        else:
            self.log_frame.pack_forget()
        self.log_btn.config(text="Hide log" if self.log_open else "Show log")

    def _snap(self, _=None):
        lvl = max(1, min(P.SPEED_LEVELS, round(float(self.speed.get()))))
        self.speed.set(lvl)
        self.spin.set(lvl)
        d = P.speed_to_delay(lvl)
        extra = " (slower than phone app)" if d > P.STOCK_DELAY_MAX else ""
        self.speed_lbl.config(text=f"Speed {lvl} of {P.SPEED_LEVELS}  -  device delay byte {d}{extra}")
        self.cfg["speed_level"] = lvl
        self._later("save", lambda: settings.update(speed_level=self.speed.get()), 400)

    def _slot(self):
        settings.update(slot=self.slot.get())

    def _from_spin(self):
        try:
            self.speed.set(int(float(self.spin.get())))
        except ValueError:
            pass
        self._snap()

    def log(self, m):
        def go():
            self.logbox.insert("end", f"{m}\n")
            self.logbox.see("end")
            if m.startswith("Scanning"):
                self.set_status("Connecting", "Looking for the keyboard screen...")
            elif m.startswith("Connected"):
                self.set_status("Connecting", "Connected, preparing screen")
            elif m.startswith("Writing"):
                self.set_status("Uploading", "Sending image")
        self.after(0, go)

    def browse(self):
        p = filedialog.askopenfilename(filetypes=[("Images", "*.gif *.png *.jpg *.jpeg *.bmp *.webp")])
        if p:
            self.load_path(p)

    def load_path(self, p):
        try:
            self.src = Source(p)
        except Exception as e:
            messagebox.showerror("Cannot open file", f"Could not read this image:\n{e}")
            return
        self.path.set(p)
        self.file_name.set(os.path.basename(p))
        self.set_status("Ready", "Image loaded")
        self._rebuild()

    def _rebuild(self):
        if not self.src:
            return
        s = self.src
        self.frames = s.frames_for(self.mode.get())
        fps = f"{s.fps:.1f} FPS" if s.fps else "still"
        capnote = f" (capped to {MAX_FPS:.0f} FPS: {s.after_cap} frames)" if s.after_cap < s.count else ""
        self.info.set(f"Source {s.size[0]}x{s.size[1]}, {s.count} frame(s), {fps}{capnote}\n"
                      f"Will upload {len(self.frames)} frame(s). The keyboard stores at most {P.MAX_FRAMES} frames, "
                      f"so playback rate is set by the GIF speed control, not the source FPS.")
        self._fit_preview()
        self.anim_i = 0
        self._make_photos()
        if self.anim_job:
            self.after_cancel(self.anim_job)
        self._animate()
        self.up_btn.config(state="normal")

    def _animate(self):
        self.canvas.config(image=self.photos[self.anim_i])
        self.anim_i = (self.anim_i + 1) % len(self.photos)
        if len(self.photos) > 1:
            self.anim_job = self.after(100 * P.speed_to_delay(self.speed.get()), self._animate)

    def upload(self):
        blob = P.build_image_blob([to_rgb565(f) for f in self.frames], P.speed_to_delay(self.speed.get()), self.slot.get())
        self.uploader = Uploader(self.log, lambda f: self.after(0, lambda: self.bar.configure(value=f)))
        self.bar.configure(value=0)
        self.up_btn.config(state="disabled")
        self.cancel_btn.config(state="normal")
        self.set_status("Connecting", "Starting...")
        threading.Thread(target=self._run, args=(blob,), daemon=True).start()

    def _run(self, blob):
        try:
            asyncio.run(self.uploader.upload(blob))
            msg = "Upload finished"
        except Cancelled as e:
            msg = str(e)
        except UploadError as e:
            msg = f"Error: {e}"
            self.after(0, lambda m=str(e): messagebox.showerror("Upload failed", m))
        except Exception as e:
            msg = f"Unexpected error: {e!r}"
            self.after(0, lambda m=str(e): messagebox.showerror("Unexpected error", f"{m}\n\nIs Bluetooth turned on?"))
        self.log(msg)
        state = "Done" if msg == "Upload finished" else ("Idle" if msg.startswith("Cancel") else "Error")
        self.after(0, lambda: (self.set_status(state, msg), self.up_btn.config(state="normal"),
                               self.cancel_btn.config(state="disabled")))

    def cancel(self):
        if self.uploader:
            self.uploader.cancel()


def main():
    _dpi_aware()
    App().mainloop()
