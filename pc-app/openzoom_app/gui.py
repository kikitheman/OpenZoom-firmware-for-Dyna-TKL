"""Tkinter GUI. All BLE work runs in a worker thread with its own event loop."""
import asyncio
import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import protocol as P, settings, theme, tray
from .imaging import Source, MODES, MAX_FPS, to_rgb565
from .ble import Uploader, UploadError, Cancelled
from . import oza


def _dpi_aware():
    if os.name != "nt":
        return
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

CHIP = {  # colour of the status dot
    "Idle": "#7b8494", "Ready": "#4c8dff", "Connecting": "#f5a524",
    "Uploading": "#8b7cf6", "Done": "#30d18c", "Error": "#f26d6d",
}
# OpenZoom screen firmware only: Auto loses detail step by step until the animation fits the screen's 4.8 MB.
COMPRESSION = ("Auto (fit the screen)", "Lossless only")
PREVIEW_SCALE = 2  # 640x344 preview of the 320x172 upload


class LazyPage(ttk.Frame):
    """An empty page that builds its content (factory(parent) -> widget) the first time it is shown. Widgets cost a few
    milliseconds each to lay out with the themed look, so the pages nobody has opened are not built at start-up."""

    def __init__(self, master, factory):
        super().__init__(master)
        self._factory, self.real = factory, None

    @property
    def built(self):
        return self.real is not None

    def build(self):
        if self.real is None:
            self.real = self._factory(self)
            self.real.pack(fill="both", expand=True)
        return self.real


class App(_Base):
    def __init__(self):
        super().__init__()
        self.cfg = cfg = settings.load()
        scale, fsize = settings.get("ui_scale"), settings.get("font_size")
        try:
            base = self.winfo_fpixels("1i") / 72.0
            self.tk.call("tk", "scaling", base * scale / 100.0)  # point-sized and "character" based sizes follow the UI scale
        except tk.TclError:
            pass
        theme.apply(self, theme.resolve_mode(settings.get("theme")), fsize, scale, settings.get("accent"), settings.get("ui_font"))
        self.title("OpenZoomTKL Toolbox")
        self.minsize(860, 560)
        geo = settings.fit_geometry(settings.get("geometry"), self.winfo_screenwidth(), self.winfo_screenheight()) \
            if settings.get("remember_window") else None
        k = max(1.0, scale / 125.0)  # bigger default window when the UI is scaled up
        dw, dh = min(int(1280 * k), self.winfo_screenwidth() - 80), min(int(720 * k), self.winfo_screenheight() - 120)
        self.geometry(geo or "%dx%d" % (dw, dh))  # resizable
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._start_tray()
        self.src, self.frames = None, []
        self.mode = tk.StringVar(value=MODES[0])
        self.photos, self.anim_i, self.anim_job = [], 0, None
        self.uploader = None
        self.path = tk.StringVar()
        lvl = settings.get("default_gif_speed") or cfg.get("speed_level", P.delay_to_speed(6))
        try:
            lvl = max(1, min(P.SPEED_LEVELS, int(lvl)))
        except (TypeError, ValueError):
            lvl = P.delay_to_speed(6)
        self.speed = tk.IntVar(value=lvl)
        self.slot = tk.IntVar(value=2)  # Slot 1 (experimental) is NOT exposed: it wiped slot 2, see docs/investigation-gif-slots.md
        self.status = tk.StringVar(value="Idle")
        self.info = tk.StringVar(value="No file selected. Select a GIF/image or drop one here.")
        self.file_name = tk.StringVar(value="No file selected")
        self.log_open = False

        pad = 16
        self.statusbar = ttk.Frame(self, padding=(pad, 6))
        self.statusbar.pack(fill="x", side="bottom")
        self.side = ttk.Frame(self, style="Side.TFrame", padding=(10, 22, 10, 14))
        self.side.pack(fill="y", side="left")
        content = ttk.Frame(self)
        content.pack(fill="both", expand=True, side="left")
        head = ttk.Frame(content, padding=(pad + 6, 12, pad, 8))
        head.pack(fill="x")
        tk.Frame(head, bg=theme.colors()["accent"], width=5).pack(side="left", fill="y", pady=2)      # the accent mark
        titles = ttk.Frame(head)
        titles.pack(side="left", padx=(14, 0))
        self.page_title = ttk.Label(titles, text="GIF Upload", style="Title.TLabel", font=theme.font(28, True))
        self.page_title.pack(anchor="w")
        self.page_sub = ttk.Label(titles, text="", style="Sub.TLabel", font=theme.font(12))
        self.page_sub.pack(anchor="w")
        nb = ttk.Notebook(content, style="Hidden.TNotebook")
        nb.pack(fill="both", expand=True)
        self._nb = nb
        self._ph = tk.Frame(content, bg=theme.colors()["bg"])
        self._frozen, self._last_size, self._ready = False, None, False
        self.bind("<Configure>", self._on_root_configure)
        self.after(800, lambda: setattr(self, "_ready", True))
        root = ttk.Frame(nb, padding=pad)
        nb.add(root, text="GIF Upload")
        root.columnconfigure(0, weight=3, uniform="screen")  # uniform: fixed 3:2 split at every window size
        root.columnconfigure(1, weight=2, minsize=360, uniform="screen")
        root.rowconfigure(0, weight=1)

        # ---- left: preview card
        left = ttk.Frame(root, style="Card.TFrame", padding=pad)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, pad))
        ttk.Label(left, text="Preview", font=theme.font(17, True)).pack(anchor="w")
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
        ttk.Label(left, textvariable=self.file_name, font=theme.font(15, True)).pack(anchor="w", pady=(10, 0))
        self.info_lbl = ttk.Label(left, textvariable=self.info, justify="left", wraplength=500, foreground="gray")
        self.info_lbl.pack(anchor="w", fill="x")
        left.bind("<Configure>", lambda e: self._later("wrap", self._rewrap, 80))

        # ---- right: controls
        right = ttk.Frame(root)
        right.grid(row=0, column=1, sticky="nsew")
        c1 = ttk.Frame(right, style="Card.TFrame", padding=pad)
        c1.pack(fill="x", pady=(0, pad))
        ttk.Label(c1, text="Image", font=theme.font(17, True)).pack(anchor="w")
        ttk.Button(c1, text="Select GIF/Image...", command=self.browse).pack(fill="x", pady=(10, 8))
        mrow = ttk.Frame(c1)
        mrow.pack(fill="x")
        ttk.Label(mrow, text="Resize").pack(side="left")
        cb = ttk.Combobox(mrow, textvariable=self.mode, values=MODES, state="readonly", width=18)
        cb.pack(side="right")
        cb.bind("<<ComboboxSelected>>", lambda e: self._rebuild())
        crow = ttk.Frame(c1)
        crow.pack(fill="x", pady=(8, 0))
        ttk.Label(crow, text="Compression").pack(side="left")
        self.compression = tk.StringVar(value=COMPRESSION[0])
        ttk.Combobox(crow, textvariable=self.compression, values=COMPRESSION, state="readonly",
                     width=18).pack(side="right")

        c2 = ttk.Frame(right, style="Card.TFrame", padding=pad)
        c2.pack(fill="x", pady=(0, pad))
        ttk.Label(c2, text="GIF speed", font=theme.font(17, True)).pack(anchor="w")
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
        c3.pack(fill="x", side="bottom")  # always visible, even in a small window
        self.up_btn = ttk.Button(c3, text="Upload to keyboard", style="Accent.TButton",
                                 command=self.upload, state="disabled")
        self.up_btn.pack(fill="x", ipady=8)
        self.cancel_btn = ttk.Button(c3, text="Cancel", command=self.cancel, state="disabled")
        self.cancel_btn.pack(fill="x", pady=(8, 0))
        self.bar = ttk.Progressbar(c3, maximum=1.0)
        self.bar.pack(fill="x", pady=(12, 0))

        # ---- log (collapsible, hidden by default)
        self.log_btn = ttk.Button(right, text="Show log", command=self.toggle_log)
        self.log_btn.pack(anchor="w", pady=(pad, 0), side="bottom")
        self.log_frame = ttk.Frame(right)
        self.logbox = tk.Text(self.log_frame, height=8, width=50, relief="flat", font=theme.font(12, family=theme.mono_family()))
        self.logbox.pack(fill="both", expand=True)

        # ---- status bar
        bar = self.statusbar
        d = int(12 * theme._scale / 100) + 2
        self.chip = tk.Canvas(bar, width=d, height=d, highlightthickness=0, bd=0, bg=theme.colors()["bg"])     # the status dot
        self.chip.pack(side="left", padx=(0, 8))
        self._dot = self.chip.create_oval(1, 1, d - 1, d - 1, fill=CHIP["Idle"], outline="")
        ttk.Label(bar, textvariable=self.status, font=theme.font(12, True)).pack(side="left")
        self.detail = ttk.Label(bar, text="Not connected", foreground="gray")
        self.detail.pack(side="left", padx=10)
        ttk.Label(bar, text="OpenZoomTKL Toolbox " + __import__("openzoom_app").__version__, foreground="gray").pack(side="right")

        from .keyboard_tab import KeyboardTab
        self.kbd_tab = KeyboardTab(nb, self.set_status)
        nb.add(self.kbd_tab, text="Keyboard")
        from .weather_tab import WeatherTab
        self.weather_tab = WeatherTab(nb, self.set_status)
        nb.add(self.weather_tab, text="Screen")
        self.kbd_tab.on_connected = self.weather_tab.keyboard_connected
        from .theme_tab import ThemeTab
        self.theme_tab = LazyPage(nb, lambda parent: ThemeTab(parent, self.set_status))
        nb.add(self.theme_tab, text="Theme")
        from .settings_tab import SettingsTab
        self.settings_tab = LazyPage(nb, lambda parent: SettingsTab(parent, self))
        nb.add(self.settings_tab, text="Settings")
        if settings.get("start_last_tab"):
            try:
                nb.select(max(0, min(len(nb.tabs()) - 1, settings.get("last_tab"))))
            except tk.TclError:
                pass
        self._build_nav(nb)
        nb.bind("<<NotebookTabChanged>>", lambda e: (self._build_current(), settings.update(last_tab=nb.index("current")),
                                                     self._nav_sync(), self._anim_resume()))
        self.bind("<Map>", lambda e: e.widget is self and self._anim_resume())
        self.bind("<Unmap>", lambda e: e.widget is self and self._later("trim", self._on_minimized, 1500))
        self._build_current()
        self._nav_sync()
        theme.skin_cards(self)
        self._snap()
        if DND_FILES:
            try:
                self.drop_target_register(DND_FILES)
                self.dnd_bind("<<Drop>>", lambda e: self.load_path(self.tk.splitlist(e.data)[0]))
            except Exception:
                pass

    PAGES = (("GIF Upload", "Upload a picture or GIF to the keyboard's display"),
             ("Keyboard", "Lighting, keymap and per-key colours"),
             ("Screen", "Weather, time and system info shown on the keyboard screen"),
             ("Theme", "Colours, clock and fonts of the keyboard screen's status page"),
             ("Settings", "How the app itself behaves"))

    ICONS = ("\u25a3", "\u2328", "\u25ad", "\u2726", "\u2699")          # one small symbol per page

    def _build_nav(self, nb):
        """The sidebar: a logo tile and the name, then one pill-shaped row per page (a filled pill on the chosen one)."""
        c = theme.colors()
        z = theme._scale / 100.0
        brand = tk.Frame(self.side, bg=c["side"])
        brand.pack(fill="x", padx=6, pady=(0, 26))
        tile = tk.Label(brand, text="OZ", bg=c["accent"], fg=c["accent_fg"], font=theme.font(14, True), width=3, pady=5)
        tile.pack(side="left")
        names = tk.Frame(brand, bg=c["side"])
        names.pack(side="left", padx=(10, 0))
        tk.Label(names, text="OpenZoom", bg=c["side"], fg=c["fg"], font=theme.font(16, True)).pack(anchor="w")
        tk.Label(names, text="Zoom TKL Dyna", bg=c["side"], fg=c["dim"], font=theme.font(11)).pack(anchor="w")
        ttk.Label(self.side, text="MENU", style="Section.TLabel").pack(anchor="w", padx=10, pady=(0, 6))
        self.nav_var = tk.IntVar(value=0)
        self._nav_rows = []
        w, h = int(200 * z), int(44 * z)
        pics = theme._pics[0]
        self._nav_img = {"on": pics.pill(w, h, "on"), "hover": pics.pill(w, h, "hover")}
        for i, (name, _) in enumerate(self.PAGES):
            cv = tk.Canvas(self.side, width=w, height=h, bg=c["side"], highlightthickness=0, bd=0, cursor="hand2")
            cv.pack(pady=3)
            bg = cv.create_image(0, 0, anchor="nw", image=self._nav_img["on"], state="hidden")
            icon = cv.create_text(int(26 * z), h // 2, text=self.ICONS[i % len(self.ICONS)], fill=c["dim"], font=theme.font(15))
            text = cv.create_text(int(48 * z), h // 2, text=name, fill=c["dim"], font=theme.font(14, True), anchor="w")
            cv.bind("<Button-1>", lambda e, i=i: nb.select(i))
            cv.bind("<Enter>", lambda e, i=i: self._nav_paint(i, hover=True))
            cv.bind("<Leave>", lambda e, i=i: self._nav_paint(i))
            self._nav_rows.append((cv, bg, icon, text))
        ttk.Frame(self.side, style="Side.TFrame").pack(fill="y", expand=True)
        ttk.Label(self.side, text="Open source - GPL-3.0", style="Tag.TLabel", font=theme.font(11)).pack(anchor="w", padx=10)
        self._nav_paint_all()

    def _nav_paint(self, i, hover=False):
        c = theme.colors()
        cv, bg, icon, text = self._nav_rows[i]
        on = self.nav_var.get() == i
        if on or hover:
            cv.itemconfigure(bg, image=self._nav_img["on" if on else "hover"], state="normal")
        else:
            cv.itemconfigure(bg, state="hidden")
        fg = c["accent_fg"] if on else c["fg"] if hover else c["dim"]
        cv.itemconfigure(icon, fill=fg)
        cv.itemconfigure(text, fill=fg)

    def _nav_paint_all(self):
        for i in range(len(self._nav_rows)):
            self._nav_paint(i)

    def _build_current(self):
        """Pages that are built on first use (LazyPage): building the page just opened keeps the start-up short."""
        try:
            page = self._nb.nametowidget(self._nb.select())
        except (tk.TclError, KeyError):
            return
        if isinstance(page, LazyPage) and not page.built:
            page.build()
            theme.skin_cards(page)

    def _nav_sync(self):
        try:
            i = self._nb.index("current")
        except tk.TclError:
            return
        self.nav_var.set(i)
        self._nav_paint_all()
        name, sub = self.PAGES[min(i, len(self.PAGES) - 1)]
        self.page_title.config(text=name)
        self.page_sub.config(text=sub)

    def pref_changed(self, key, val):
        """Called by the Settings tab after a value was saved; applies what can change live."""
        if key == "start_with_windows":
            if not tray.set_startup(val):
                messagebox.showwarning("Start with Windows", "Windows did not allow changing the startup entry.")
        elif key == "auto_connect":
            self.kbd_tab.set_auto_connect(val)
        elif key in ("weather_interval_min", "weather_units", "time_autosync", "time_interval_min",
                     "sysinfo_enabled", "sysinfo_interval_s"):
            self.weather_tab.prefs_changed()

    # ---- tray (Windows): the app keeps running with the window hidden
    def _start_tray(self):
        self.tray = None
        try:
            self.iconbitmap(default=tray.asset("openzoom.ico"))
        except tk.TclError:
            pass
        if os.name != "nt":
            return
        t = tray.Tray("OpenZoomTKL Toolbox", lambda: self.after(0, self.show_window), lambda: self.after(0, self.quit_app))
        if t.start():
            self.tray = t
            if "--minimized" in sys.argv[1:]:
                self.after(0, self._hide_window)

    def show_window(self):
        self.deiconify()
        self.state("normal")
        self.lift()
        self.focus_force()

    def _hide_window(self):
        self._save_geometry()
        self.withdraw()
        self._later("trim", self._trim_memory, 1500)

    def _save_geometry(self):
        if settings.get("remember_window") and self.state() == "normal":
            settings.update(geometry=self.geometry())

    def _on_close(self):
        """The window's X button: hide to the tray when there is one, otherwise quit."""
        if self.tray is not None and settings.get("close_to_tray"):
            self._hide_window()
        else:
            self.quit_app()

    def quit_app(self):
        self._save_geometry()
        try:
            if self.settings_tab.built:
                self.settings_tab.real.appprofiles_section.stop()
        except Exception:
            pass
        if self.tray is not None:
            self.tray.stop()
        self.destroy()

    def restart(self):
        import subprocess
        from .settings_tab import restart_command
        tray.release_single_instance()  # the new copy must not see this one as "already running"
        self.quit_app()
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        try:
            subprocess.Popen(restart_command(), env=env, close_fds=True)
        except OSError:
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
        self.chip.itemconfigure(self._dot, fill=CHIP.get(state, CHIP["Idle"]))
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
                      f"OpenZoom screen firmware: uploads all {s.after_cap} frame(s) over USB, compressed, at the "
                      f"source speed.\nStock screen firmware: uploads {len(self.frames)} frame(s) over Bluetooth "
                      f"(it stores at most {P.MAX_FRAMES}); the GIF speed control sets the rate.")
        self._fit_preview()
        self.anim_i = 0
        self._make_photos()
        if self.anim_job:
            self.after_cancel(self.anim_job)
        self._animate()
        self.up_btn.config(state="normal")

    def _preview_visible(self):
        try:
            return self.state() != "iconic" and self.winfo_ismapped() and self._nb.index("current") == 0
        except tk.TclError:
            return False

    def _anim_resume(self):
        """Window shown again or Screen page selected: restart the preview animation if it was paused."""
        if self.anim_job is None and len(self.photos) > 1 and self._preview_visible():
            self._animate()

    def _on_minimized(self):
        if self.state() == "iconic":
            self._trim_memory()

    def _trim_memory(self):
        """Hidden or minimized: hand unused memory pages back to Windows (they come back on demand)."""
        if os.name == "nt" and self.state() in ("iconic", "withdrawn"):
            try:
                import ctypes
                k32 = ctypes.WinDLL("kernel32")
                k32.SetProcessWorkingSetSize(k32.GetCurrentProcess(), ctypes.c_size_t(-1), ctypes.c_size_t(-1))
            except (OSError, AttributeError):
                pass

    def _animate(self):
        self.anim_job = None
        if not self._preview_visible():
            return  # paused: no timer while minimized or on another page; _anim_resume restarts it
        self.canvas.config(image=self.photos[self.anim_i])
        self.anim_i = (self.anim_i + 1) % len(self.photos)
        if len(self.photos) > 1:
            self.anim_job = self.after(100 * P.speed_to_delay(self.speed.get()), self._animate)

    def upload(self):
        self.usb_cancel = threading.Event()
        self.bar.configure(value=0)
        self.up_btn.config(state="disabled")
        self.cancel_btn.config(state="normal")
        self.set_status("Connecting", "Starting...")
        threading.Thread(target=self._run, args=(self.mode.get(), self.speed.get(), self.slot.get(),
                                                 self.compression.get() == COMPRESSION[0]), daemon=True).start()

    def _usb_openzoom_upload(self, mode, auto_fit=True):
        """Upload over USB if the screen runs the OpenZoom screen firmware. Returns False if it does not.
        The upload takes the keyboard from the live values and the spectrum; while the frames are compressed they go on."""
        if not self._with_screen(lambda link: True):
            return False
        self.log("OpenZoom screen firmware found (USB)")
        self.after(0, lambda: self.set_status("Uploading", "Compressing frames"))
        frames, delays = self.src.all_frames_for(mode), self.src.all_delays_ms()
        if auto_fit:
            img, how = oza.build_fit(frames, delays, log=self.log)
        else:
            img, how = oza.build(frames, delays), "lossless"
        raw = len(self.src.keep) * P.WIDTH * P.HEIGHT * 2
        self.log(f"Writing: {len(self.src.keep)} frame(s), {len(img) // 1024} KB compressed "
                 f"(raw {raw // 1024} KB), {how}")

        def job(link):
            oza.upload(link, img, lambda f: self.after(0, lambda: self.bar.configure(value=f)), self.usb_cancel, self.log)
            return True
        if not self._with_screen(job):
            raise oza.OzaError("The keyboard or the screen is no longer connected.")
        return True

    def _with_screen(self, job):
        """-> job(link) with the keyboard for us alone, or False: no keyboard, or another screen firmware."""
        from . import hid as hidt, via
        with oza.exclusive_link():
            path = hidt.find_raw_path()
            if not path:
                return False
            try:
                t = hidt.Transport(path)
            except via.TransportError as e:
                self.log(f"USB: {e}")
                return False
            try:
                link = oza.UsbLink(t)
                return job(link) if oza.is_openzoom_screen(link) else False
            finally:
                t.close()

    def _run(self, mode, speed, slot, auto_fit=True):
        try:
            try:
                done_usb = self._usb_openzoom_upload(mode, auto_fit)
            except oza.Cancelled as e:
                raise Cancelled(str(e))
            except oza.OzaError as e:
                raise UploadError(str(e))
            if not done_usb:
                blob = P.build_image_blob([to_rgb565(f) for f in self.frames], P.speed_to_delay(speed), slot)
                self.uploader = Uploader(self.log, lambda f: self.after(0, lambda: self.bar.configure(value=f)))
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
        if getattr(self, "usb_cancel", None):
            self.usb_cancel.set()
        if self.uploader:
            self.uploader.cancel()


def main():
    if not tray.acquire_single_instance():
        return  # another copy is running; it was brought to the front
    _dpi_aware()
    App().mainloop()
