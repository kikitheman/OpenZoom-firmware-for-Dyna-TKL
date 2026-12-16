"""Theme tab: colours, clock format, layout toggles and fonts for the keyboard screen's status page, a live preview that
draws what the screen will draw, and one click to send it (screen firmware v5, USB cable).

The picture comes from screentheme.render, which is tested pixel for pixel against the screen firmware's own drawing code.
"""
import json
import threading
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

from . import layout_card, screenflash as F, updater as U, brightness_card, designkit, designs, extras_card, nowplaying_card, oza, screenbright, screenfeed, screentheme as T, settings, spectrum_card, theme     # noqa: F401  (designs fills the list of presets)

BUILTIN = "Built-in pixel font"
SYS_UBUNTU, SYS_OWN, SYS_PIXEL = "Ubuntu (default)", "Each look's own font", "Old pixel letters"
TEXT_SIZES = ("Small", "Medium", "Large")      # option text_size, for the picture designs
NOTHING = "Nothing"
QUALITY = {"Smooth (4 bits, larger)": 4, "Medium (2 bits)": 2, "Sharp (1 bit, smallest)": 1}
CONN = {"USB": 5, "2.4G": 4, "Bluetooth 1": 1, "Bluetooth 2": 2, "Bluetooth 3": 3, "None": 0}
DATE_FORMATS = ("2026-12-14", "14.12.2026", "12/14/2026", "14 DEC")
COLOURS = (("bg", "Background"), ("clock", "Clock"), ("accent", "Connection"), ("text", "Battery and text"),
           ("dim", "Layer, system, date"), ("caps", "Caps Lock badge"), ("charging", "Charging"), ("low", "Low battery"))
EXTRA_COLOURS = (("back_c1", "Background colour 1"), ("back_c2", "Background colour 2"), ("clock_alt", "Clock pulse colour"),
                 ("bars_c1", "Edge bars colour 1"), ("bars_c2", "Edge bars colour 2"))
TOGGLES = (("show_conn", "Connection"), ("show_battery_text", "Battery %"), ("show_battery_icon", "Battery icon"),
           ("show_layer", "Layer"), ("show_os", "System (WIN / MAC)"), ("show_caps", "Caps Lock badge"),
           ("show_date", "Date"), ("show_weekday", "Weekday"))


class ThemeTab(ttk.Frame):
    def __init__(self, master, set_status, find_path=None, make_transport=None):
        super().__init__(master, padding=16)
        self.set_status = set_status
        self._find_path = find_path
        self._make_transport = make_transport
        self._job = None
        self._photo = None
        self._cache = {}
        self._busy = False
        self._fonts = None
        saved = settings.load().get("screen_theme")
        if saved and "opt_ver" not in saved:       # saved by a version whose page did not scroll: "Now playing" could not
            saved.pop("x_media", None)                 # be reached there, so its stored "off" was never a choice
        self.o = T.options(**{k: v for k, v in (saved or {}).items() if k in T.DEFAULT_OPTIONS})
        self.v = {}            # option name -> tk variable
        self.state_v = {"battery": tk.IntVar(value=87), "charging": tk.BooleanVar(value=False),
                        "caps": tk.BooleanVar(value=False), "conn": tk.StringVar(value="USB")}
        self.size_text = tk.StringVar(value="")
        self.preset = tk.StringVar(value="Classic" if not saved else "Custom")

        left = self._scroller()
        right = ttk.Frame(self)
        right.pack(side="left", fill="both", expand=True)
        self.page_v = tk.StringVar(value="Status page")
        self.play_v = tk.BooleanVar(value=False)       # play the animations in the preview
        self.preview_ms = 0
        self.feeder = None
        self._build_options(left)
        self._wheel_everywhere(left)
        self._build_preview(right)
        layout_card.build(self, right)
        self._refresh_now()
        if self.o.get("live_feed"):
            self._feed_toggled()

    # ------------------------------------------------------------ layout of the controls
    def _scroller(self):
        """The options column: much taller than the window, so it scrolls; the preview beside it stays in view."""
        col = ttk.Frame(self)
        col.pack(side="left", fill="y", padx=(0, 14))
        self._canvas = cv = tk.Canvas(col, highlightthickness=0, bd=0, bg=theme.colors()["bg"], height=300)
        bar = ttk.Scrollbar(col, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        cv.pack(side="left", fill="both", expand=True, padx=(0, 6))
        body = ttk.Frame(cv)
        cv.create_window(0, 0, window=body, anchor="nw")
        body.bind("<Configure>", lambda e: cv.configure(scrollregion=(0, 0, e.width, e.height), width=e.width))
        self._opt_body = body
        return body

    def _wheel(self, e):
        if self._opt_body.winfo_reqheight() > self._canvas.winfo_height():
            self._canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
        return "break"                                   # the wheel scrolls; it never changes a list or number it passes over

    def _wheel_everywhere(self, w):
        w.bind("<MouseWheel>", self._wheel)
        for c in w.winfo_children():
            self._wheel_everywhere(c)

    def _card(self, parent, title):
        c = ttk.Frame(parent, style="Card.TFrame", padding=12)
        c.pack(fill="x", pady=(0, 10))
        ttk.Label(c, text=title, font=theme.font(15, True)).pack(anchor="w", pady=(0, 6))
        return c

    def _var(self, key, kind):
        var = {"bool": tk.BooleanVar, "int": tk.IntVar, "str": tk.StringVar}[kind](value=self.o[key])
        var.trace_add("write", lambda *a, k=key, vv=var: self._changed(k, vv))
        self.v[key] = var
        return var

    def _build_options(self, parent):
        extras_card.build_pages(self, parent)
        c = self._card(parent, "Look")
        row = ttk.Frame(c)
        row.pack(fill="x")
        ttk.Label(row, text="Preset").pack(side="left")
        cb = ttk.Combobox(row, textvariable=self.preset, state="readonly", width=16,
                          values=list(designkit.DESIGNS) + [p for p in T.PRESETS if p not in designkit.DESIGNS] + ["Custom"])
        cb.pack(side="left", padx=8)
        cb.bind("<<ComboboxSelected>>", lambda e: self._apply_preset())
        ttk.Checkbutton(row, text="Motion", variable=self._var("motion", "bool")).pack(side="left")
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="Text size").pack(side="left")
        self.size_var = tk.StringVar(value=TEXT_SIZES[min(max(int(self.o["text_size"]), 0), 2)])
        scb = ttk.Combobox(row, textvariable=self.size_var, state="readonly", width=9, values=TEXT_SIZES)
        scb.pack(side="left", padx=8)
        scb.bind("<<ComboboxSelected>>", lambda e: self._set("text_size", TEXT_SIZES.index(self.size_var.get())))
        ttk.Checkbutton(row, text="Large clock", variable=self._var("big_clock", "bool")).pack(side="left")
        self.look_msg = tk.StringVar()
        ttk.Label(c, textvariable=self.look_msg, foreground="gray", wraplength=330, justify="left").pack(anchor="w", pady=(4, 0))
        grid = ttk.Frame(c)
        grid.pack(fill="x", pady=(8, 0))
        self.swatch = {}
        for i, (key, label) in enumerate(COLOURS):
            self._var(key, "str")
            b = tk.Button(grid, text=label, relief="flat", borderwidth=0, padx=6, pady=3, width=18,
                          command=lambda k=key: self._pick(k))
            b.grid(row=i // 2, column=i % 2, padx=2, pady=2, sticky="ew")
            self.swatch[key] = b
            self._paint(key)

        c = self._card(parent, "Background and animation")
        for label, key, names in (("Background", "back_kind", T.B_NAMES), ("Clock animation", "clock_anim", T.A_NAMES),
                                  ("Text animation", "text_anim", T.A_NAMES), ("Edge bars", "bars_anim", T.A_NAMES)):
            row = ttk.Frame(c)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, width=15).pack(side="left")
            var = tk.StringVar(value=names[int(self.o[key]) % len(names)])
            cbx = ttk.Combobox(row, textvariable=var, state="readonly", width=28, values=names)
            cbx.pack(side="left", padx=4)
            cbx.bind("<<ComboboxSelected>>", lambda e, k=key, v=var, n=names: self._set(k, n.index(v.get())))
            self.v[key + "_label"] = var
        ttk.Checkbutton(c, text="Coloured bars along the top and bottom edge", variable=self._var("bars", "bool")).pack(anchor="w", pady=(4, 0))
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(4, 0))
        for label, key in (("Pattern size (px)", "back_period"), ("Clock cycle (0.1 s)", "clock_anim_t"), ("Bars cycle (0.1 s)", "bars_anim_t")):
            ttk.Label(row, text=label).pack(side="left")
            ttk.Spinbox(row, from_=2, to=200, width=4, textvariable=self._var(key, "int")).pack(side="left", padx=(4, 10))
        grid = ttk.Frame(c)
        grid.pack(fill="x", pady=(8, 0))
        for i, (key, label) in enumerate(EXTRA_COLOURS):
            self._var(key, "str")
            b = tk.Button(grid, text=label, relief="flat", borderwidth=0, padx=6, pady=3, width=18, command=lambda k=key: self._pick(k))
            b.grid(row=i // 2, column=i % 2, padx=2, pady=2, sticky="ew")
            self.swatch[key] = b
            self._paint(key)
        ttk.Label(c, text="Animations run on the screen itself. Presets with their own fonts use them when they are installed on this PC "
                          "(otherwise the built-in font).", foreground="gray", wraplength=330, justify="left").pack(anchor="w", pady=(6, 0))

        c = self._card(parent, "Clock")
        row = ttk.Frame(c)
        row.pack(fill="x")
        for key, text in (("hour12", "12-hour"), ("ampm", "AM / PM"), ("seconds", "Seconds")):
            ttk.Checkbutton(row, text=text, variable=self._var(key, "bool")).pack(side="left", padx=(0, 12))
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="Size (built-in font)").pack(side="left")
        ttk.Spinbox(row, from_=1, to=8, width=4, textvariable=self._var("clock_scale", "int")).pack(side="left", padx=8)

        c = self._card(parent, "Show")
        grid = ttk.Frame(c)
        grid.pack(fill="x")
        for i, (key, label) in enumerate(TOGGLES):
            ttk.Checkbutton(grid, text=label, variable=self._var(key, "bool")).grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 14))
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="Date format").pack(side="left")
        self.date_var = tk.StringVar(value=DATE_FORMATS[int(self.o["date_format"]) & 3])
        dcb = ttk.Combobox(row, textvariable=self.date_var, state="readonly", width=12, values=DATE_FORMATS)
        dcb.pack(side="left", padx=8)
        dcb.bind("<<ComboboxSelected>>", lambda e: self._set("date_format", DATE_FORMATS.index(self.date_var.get())))
        ttk.Label(c, text="Also show on the main page").pack(anchor="w", pady=(8, 0))
        self.spot_var = {}
        for key, label in (("spot_top", "Top, by the battery"), ("spot_mid", "Below the clock"), ("spot_low", "Bottom middle")):
            row = ttk.Frame(c)
            row.pack(fill="x", pady=(2, 0))
            ttk.Label(row, text=label, width=15).pack(side="left")
            self.spot_var[key] = var = tk.StringVar(value=self.o[key] if self.o[key] in T.SPOTS else NOTHING)
            cbx = ttk.Combobox(row, textvariable=var, state="readonly", width=22, values=[NOTHING] + list(T.SPOTS))
            cbx.pack(side="left", padx=4)
            cbx.bind("<<ComboboxSelected>>", lambda e, k=key, v=var: self._spot_chosen(k, v.get()))
        self.spot_msg = tk.StringVar(value="")
        ttk.Label(c, textvariable=self.spot_msg, foreground="gray", wraplength=330, justify="left").pack(anchor="w")
        self._spot_note()
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="Own text instead of Layer").pack(side="left")
        ttk.Entry(row, textvariable=self._var("label", "str"), width=18).pack(side="left", padx=8)
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="Page after power-up").pack(side="left")
        self.start_var = tk.StringVar(value="Picture" if self.o["start_page"] else "Status")
        scb = ttk.Combobox(row, textvariable=self.start_var, state="readonly", width=9, values=("Status", "Picture"))
        scb.pack(side="left", padx=8)
        scb.bind("<<ComboboxSelected>>", lambda e: self._set("start_page", 1 if self.start_var.get() == "Picture" else 0))

        c = self._card(parent, "Fonts")
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(0, 2))
        ttk.Label(row, text="Screen font", width=10).pack(side="left")
        self.sysfont_var = tk.StringVar(value=self._sys_label(self.o.get("screen_font", "")))
        self.sysfont_cb = ttk.Combobox(row, textvariable=self.sysfont_var, width=24, values=[SYS_UBUNTU, SYS_OWN, SYS_PIXEL, "Browse for a font file..."])
        self.sysfont_cb.pack(side="left", padx=4)
        self.sysfont_cb.bind("<<ComboboxSelected>>", lambda e: self._sysfont_chosen())
        self.sysfont_cb.bind("<Button-1>", lambda e: self._load_fonts(), add="+")
        ttk.Label(c, text="The letters of every page on the screen: the main page, the built-in pages, the menu and the notifications. "
                          "Send the theme to put it on the screen. Ubuntu font by Canonical, under the Ubuntu Font Licence.",
                  foreground="gray", wraplength=330, justify="left").pack(anchor="w", pady=(0, 8))
        ttk.Label(c, text="Any font installed on this PC becomes a bitmap font on the screen.", foreground="gray",
                  wraplength=330).pack(anchor="w", pady=(0, 6))
        self.font_cb = {}
        for which, label in (("clock", "Clock font"), ("text", "Text font")):
            row = ttk.Frame(c)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=label, width=10).pack(side="left")
            var = tk.StringVar(value=self._font_label(self.o[which + "_font"]))
            self.v[which + "_font_label"] = var
            cb = ttk.Combobox(row, textvariable=var, width=24, values=[BUILTIN, "Browse for a font file..."])
            cb.pack(side="left", padx=4)
            cb.bind("<<ComboboxSelected>>", lambda e, w=which: self._font_chosen(w))
            cb.bind("<Button-1>", lambda e: self._load_fonts(), add="+")
            self.font_cb[which] = cb
            ttk.Label(row, text="height").pack(side="left", padx=(6, 2))
            ttk.Spinbox(row, from_=8, to=64, width=4, textvariable=self._var(which + "_font_px", "int")).pack(side="left")
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="Rounded", width=10).pack(side="left")
        ttk.Spinbox(row, from_=0, to=3, width=4, textvariable=self._var("font_soft", "int")).pack(side="left", padx=4)
        ttk.Label(row, text="0 = as the font is drawn, 1 = softer corners (best for text this size), 2 and 3 = rounder, blurrier").pack(side="left", padx=4)
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="Quality", width=10).pack(side="left")
        self.q_var = tk.StringVar(value=next((k for k, v in QUALITY.items() if v == int(self.o["font_bpp"])), "Smooth (4 bits, larger)"))
        qcb = ttk.Combobox(row, textvariable=self.q_var, state="readonly", width=24, values=list(QUALITY))
        qcb.pack(side="left", padx=4)
        qcb.bind("<<ComboboxSelected>>", lambda e: self._set("font_bpp", QUALITY[self.q_var.get()]))
        self._build_live(parent)
        extras_card.build(self, parent)
        nowplaying_card.build(self, parent)
        nowplaying_card.build_notifications(self, parent)
        spectrum_card.build(self, parent)
        brightness_card.build(self, parent)

    def _spot_chosen(self, key, name):
        self.page_v.set("Status page")
        self._set(key, "" if name == NOTHING else name)
        self._spot_note()

    def _spot_note(self):
        names = {"spot_top": "Top middle", "spot_mid": "Below the clock", "spot_low": "Bottom middle"}
        try:
            full = [names[k] for k in T.spots_without_room(self.o)]
        except T.ThemeError:
            full = []
        self.spot_msg.set("No room for: %s. Hide something in that row or use a smaller text font." % ", ".join(full) if full else
                          "The values need the live feed; press \"Send\" to put the page on the screen.")

    def _build_live(self, parent):
        c = self._card(parent, "Live PC data")
        ttk.Checkbutton(c, text="Add a system monitor page (temperatures, loads, memory, fans, network, ping)",
                        variable=self._var("page_system", "bool")).pack(anchor="w")
        ttk.Checkbutton(c, text="Send live values to the screen once a second (needs the USB cable)",
                        variable=self._var("live_feed", "bool"), command=self._feed_toggled).pack(anchor="w", pady=(4, 0))
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(4, 0))
        ttk.Label(row, text="Ping target").pack(side="left")
        ttk.Entry(row, textvariable=self._var("feed_host", "str"), width=22).pack(side="left", padx=8)
        self.feed_msg = tk.StringVar(value="Off.")
        ttk.Label(c, textvariable=self.feed_msg, foreground="gray", wraplength=330, justify="left").pack(anchor="w", pady=(6, 0))

    def _play_tick(self):
        if self.play_v.get():
            self.preview_ms += 500
            self._refresh_now()
            self.after(500, self._play_tick)

    def _feed_toggled(self):
        if self.o.get("live_feed"):
            if self.feeder is None:
                from . import sysinfo
                col = screenfeed.Collector(monitor=sysinfo.Monitor(), host=self.o.get("feed_host") or "1.1.1.1")
                extras_card.attach(self, col)
                self.feeder = screenfeed.Feeder(col, screenbright.sync().wrap(screenfeed.usb_sender()))
            self.feeder.collector.host = self.o.get("feed_host") or "1.1.1.1"
            self.feeder.start()
            self._feed_poll()
        elif self.feeder:
            self.feeder.stop()
            self.feed_msg.set("Off.")

    def _feed_poll(self):
        if self.feeder and self.o.get("live_feed"):
            self.feeder.collector.host = self.o.get("feed_host") or "1.1.1.1"
            self.feed_msg.set(self.feeder.note)
            self.after(1000, self._feed_poll)

    def destroy(self):
        spectrum_card.stop(self)
        if self.feeder:
            self.feeder.stop()
        extras_card.stop(self)
        super().destroy()

    def _build_preview(self, parent):
        c = self._card(parent, "Preview")
        prow = ttk.Frame(c)
        prow.pack(fill="x", pady=(0, 6))
        ttk.Label(prow, text="Page").pack(side="left")
        self.page_cb = ttk.Combobox(prow, textvariable=self.page_v, state="readonly", width=18, values=["Status page"])
        self.page_cb.pack(side="left", padx=8)
        self.page_cb.bind("<<ComboboxSelected>>", lambda e: self._schedule())
        ttk.Checkbutton(prow, text="Play animations", variable=self.play_v, command=self._play_tick).pack(side="left", padx=12)
        self.canvas = tk.Label(c, borderwidth=0)
        self.canvas.pack(anchor="w")
        ttk.Label(c, textvariable=self.size_text, foreground="gray").pack(anchor="w", pady=(6, 0))
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(8, 0))
        ttk.Label(row, text="Battery").pack(side="left")
        ttk.Scale(row, from_=0, to=100, variable=self.state_v["battery"], command=lambda v: self._schedule(), length=140).pack(side="left", padx=8)
        ttk.Checkbutton(row, text="Charging", variable=self.state_v["charging"], command=self._schedule).pack(side="left", padx=6)
        ttk.Checkbutton(row, text="Caps Lock on", variable=self.state_v["caps"], command=self._schedule).pack(side="left", padx=6)
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(6, 0))
        ttk.Label(row, text="Connection").pack(side="left")
        cb = ttk.Combobox(row, textvariable=self.state_v["conn"], state="readonly", width=12, values=list(CONN))
        cb.pack(side="left", padx=8)
        cb.bind("<<ComboboxSelected>>", lambda e: self._schedule())

        c = self._card(parent, "Keyboard screen")
        row = ttk.Frame(c)
        row.pack(fill="x")
        from .actionbutton import MorphButton
        self._p = 0.0
        self.send_btn = MorphButton(row, "Send theme to screen", command=self.send)       # becomes the progress bar while it sends
        self.send_btn.config(width=int(300 * theme._scale / 100.0))
        self.send_btn.pack(side="left")
        ttk.Button(row, text="Back to default", command=self.reset_default).pack(side="left", padx=8)
        ttk.Button(row, text="Update screen firmware...", command=self.update_screen_firmware).pack(side="left")
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(8, 0))
        ttk.Button(row, text="Save settings file...", command=self.save_file).pack(side="left")
        ttk.Button(row, text="Load settings file...", command=self.load_file).pack(side="left", padx=8)
        self.msg = tk.StringVar(value="Needs the USB cable and the OpenZoom screen firmware (v5).")
        ttk.Label(c, textvariable=self.msg, foreground="gray", wraplength=520, justify="left").pack(anchor="w", pady=(8, 0))
        row = ttk.Frame(c)
        row.pack(fill="x", pady=(8, 0))
        self.fw_msg = tk.StringVar(value="")
        ttk.Label(row, textvariable=self.fw_msg, wraplength=420, justify="left").pack(side="left")
        ttk.Button(row, text="Check now", command=lambda: self.check_fw(True)).pack(side="right")
        self.fw_check_v = tk.BooleanVar(value=settings.get("screen_update_check"))
        ttk.Checkbutton(c, text="Look on GitHub once a day for a newer screen firmware (only a notice; nothing is installed)",
                        variable=self.fw_check_v, command=lambda: settings.update(screen_update_check=bool(self.fw_check_v.get()))).pack(anchor="w", pady=(4, 0))
        self._fw_info = None
        self.show_fw_state()
        self.after(5000, self.check_fw)

    # ------------------------------------------------------------ screen firmware notice
    def show_fw_state(self):
        d = settings.load()
        sha, tag = d.get("screen_fw_sha", ""), d.get("screen_fw_tag", "")
        if self._fw_info:
            self.fw_msg.set(F.update_state(sha, tag, self._fw_info)[1])
        elif sha:
            self.fw_msg.set("Screen firmware: %s was installed by this app." % (tag or "a release"))
        else:
            self.fw_msg.set("Screen firmware: the app has not installed or checked it yet.")

    def check_fw(self, force=False):
        """Ask GitHub (in the background) what the newest screen firmware is; once a day unless forced or switched off."""
        import time
        if not force:
            if not settings.get("screen_update_check") or time.time() - float(settings.load().get("screen_check_at", 0) or 0) < 86400:
                return
        box = {}

        def work():
            try:
                box["r"] = F.release_info(U.latest_release())
            except Exception as e:
                box["e"] = e

        def poll():
            if "r" in box:
                self._fw_info = box["r"]
                settings.update(screen_check_at=time.time())
                self.show_fw_state()
            elif "e" in box:
                if force:
                    self.fw_msg.set("Could not check: %s" % box["e"])
            else:
                self.after(300, poll)
        threading.Thread(target=work, daemon=True, name="openzoom-screen-fwcheck").start()
        self.after(300, poll)

    # ------------------------------------------------------------ options
    def _font_label(self, path):
        return BUILTIN if not path else next((n for n, p in (self._fonts or {}).items() if p == path), path.replace("\\", "/").rsplit("/", 1)[-1])

    def _load_fonts(self):
        if self._fonts is None:
            self._fonts = T.installed_fonts()
            for cb in self.font_cb.values():
                cb.config(values=[BUILTIN] + list(self._fonts) + ["Browse for a font file..."])
            self.sysfont_cb.config(values=[SYS_UBUNTU, SYS_OWN, SYS_PIXEL] + list(self._fonts) + ["Browse for a font file..."])

    def _sys_label(self, want):
        return {"": SYS_UBUNTU, "own": SYS_OWN, "pixel": SYS_PIXEL}.get(want) or want.replace("\\", "/").rsplit("/", 1)[-1]

    def _sysfont_chosen(self):
        label = self.sysfont_var.get()
        self._load_fonts()
        if label == SYS_UBUNTU:
            self._set("screen_font", "")
        elif label == SYS_OWN:
            self._set("screen_font", "own")
        elif label == SYS_PIXEL:
            self._set("screen_font", "pixel")
        elif label.startswith("Browse"):
            path = filedialog.askopenfilename(title="Choose a font for the whole screen", filetypes=[("Fonts", "*.ttf *.otf"), ("All files", "*.*")])
            if not path:
                self.sysfont_var.set(self._sys_label(self.o.get("screen_font", "")))
                return
            self.sysfont_var.set(self._sys_label(path))
            self._set("screen_font", path)
        else:
            self._set("screen_font", (self._fonts or {}).get(label, ""))

    def _font_chosen(self, which):
        label = self.v[which + "_font_label"].get()
        self._load_fonts()
        self.o[which + "_font_try"] = ""                # choosing a font here replaces the preset's own choice
        if label == BUILTIN:
            self._set(which + "_font", "")
        elif label.startswith("Browse"):
            path = filedialog.askopenfilename(title="Choose a font", filetypes=[("Fonts", "*.ttf *.otf"), ("All files", "*.*")])
            if not path:
                self.v[which + "_font_label"].set(self._font_label(self.o[which + "_font"]))
                return
            self.v[which + "_font_label"].set(path.replace("\\", "/").rsplit("/", 1)[-1])
            self._set(which + "_font", path)
        else:
            self._set(which + "_font", (self._fonts or {}).get(label, ""))

    def _set(self, key, value):
        self.o[key] = value
        self.preset.set("Custom" if self.preset.get() != "Custom" and not getattr(self, "_applying", False) else self.preset.get())
        self._schedule()

    def _changed(self, key, var):
        try:
            value = var.get()
        except tk.TclError:
            return                                     # half-typed number
        if key == "clock_scale":
            value = max(1, min(8, int(value)))
        elif key.endswith("_font_px"):
            value = max(8, min(64, int(value)))
        self._set(key, value)

    def _paint(self, key):
        try:
            c = self.o[key]
            r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
            self.swatch[key].config(bg=c, activebackground=c, fg="black" if r * 0.3 + g * 0.6 + b * 0.1 > 120 else "white")
        except (ValueError, tk.TclError):
            pass

    def _pick(self, key):
        got = colorchooser.askcolor(color=self.o[key], title="Choose a colour")
        if got and got[1]:
            self.v[key].set(got[1])
            self._paint(key)

    def _apply_preset(self):
        name = self.preset.get()
        if name not in T.PRESETS:
            return
        keep = {k: self.o[k] for k in ("font_bpp", "start_page", "label", "spot_top", "spot_mid", "spot_low", "page_system", "live_feed", "feed_host")}
        keep.update({k: v for k, v in self.o.items() if k.startswith(("bp_", "x_", "toast_", "sp_", "np_", "nt_"))})   # not part of a look
        if not any(T.PRESETS[name].get(k) for k in ("clock_font_try", "text_font_try")):     # a preset with its own fonts brings them
            keep.update({k: self.o[k] for k in ("clock_font", "clock_font_px", "text_font", "text_font_px")})
        if T.PRESETS[name].get("design"):        # a picture design fits any form of the clock: keep the user's
            keep.update({k: self.o[k] for k in ("hour12", "ampm", "seconds", "date_format")})
        keep.update({k: self.o[k] for k in ("motion", "text_size", "big_clock", "screen_font")})
        self._applying = True
        try:
            self.o = T.options(name, **keep)
            for key, var in self.v.items():
                if key in self.o:
                    var.set(self.o[key])
            for key in self.swatch:
                self._paint(key)
            for key, names in (("back_kind", T.B_NAMES), ("clock_anim", T.A_NAMES), ("text_anim", T.A_NAMES), ("bars_anim", T.A_NAMES)):
                self.v[key + "_label"].set(names[int(self.o[key]) % len(names)])
            self.date_var.set(DATE_FORMATS[int(self.o["date_format"]) & 3])
        finally:
            self._applying = False
        self.preset.set(name)
        self._schedule()

    # ------------------------------------------------------------ preview
    def _schedule(self):
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(150, self._refresh_now)

    def _theme(self, o=None):
        """The Theme for the current options (or for o); fonts are rendered once per (file, height, quality)."""
        o = dict(self.o if o is None else o)
        key = tuple(o[k] for k in ("clock_font", "clock_font_px", "text_font", "text_font_px", "font_bpp", "font_soft", "clock_font_try", "text_font_try"))
        if self._cache.get("key") != key:
            self._cache = {"key": key}
        orig = T.font_from_file

        def cached(path, px, bpp=4, *a, **kw):
            k = (path, px, bpp, kw.get("soft", 0))
            if k not in self._cache:
                self._cache[k] = orig(path, px, bpp, *a, **kw)
            return self._cache[k]
        T.font_from_file = cached
        try:
            return T.theme_from_options(o)
        finally:
            T.font_from_file = orig

    def _state(self):
        sample = {"cpu_temp": 58, "gpu_temp": 71, "cpu_load": 34, "gpu_load": 82, "ram_pct": 61, "vram_pct": 47,
                  "cpu_fan": 1180, "gpu_fan": 1650, "net_down": 124, "net_up": 18, "ping": 23, "disk_pct": 72}
        return T.State(charge=2 if self.state_v["charging"].get() else 0, battery=int(self.state_v["battery"].get()),
                       conn=CONN.get(self.state_v["conn"].get(), 5), leds=2 if self.state_v["caps"].get() else 0,
                       values={T.SLOTS[k]: v for k, v in sample.items()}, ms=self.preview_ms)

    def _refresh_now(self):
        self._job = None
        try:
            th = self._theme()
            img = th.build()
            from PIL import ImageTk
            widgets = T.parse(img)[2]
            mask = extras_card.page_mask(self.o)                    # the pages the screen goes through
            names = ["Status page"] + ["Theme page %d" % i for i in range(1, len(T.split_pages(widgets, 0)))]
            names += [T.BUILTIN_NAMES[k] for k in T.builtin_indexes(widgets, mask)]
            self.page_cb.config(values=names)
            if self.page_v.get() not in names:
                self.page_v.set(names[0])
            page = self.page_v.get()
            if page == "Now playing":
                px = nowplaying_card.preview(self, img, names.index(page), mask)
            elif page == "Notifications":
                px = nowplaying_card.preview_notifications(self, img, names.index(page), mask)
            else:
                px = T.render(img, self._state(), names.index(page), mask)
            pic = T.to_image(px).resize((640, 344))
            pic = layout_card.mark(self, pic)
            self._photo = ImageTk.PhotoImage(pic)
            self.canvas.config(image=self._photo)
            self.size_text.set("Theme size %d KB of %d KB" % (max(1, len(img) // 1024), T.MAX_IMAGE // 1024))
            self.send_btn.config(state="disabled" if self._busy else "normal")
            self._img = img
            layout_card.refresh(self)
        except T.ThemeError as e:
            self._img = None
            self.size_text.set(str(e))
            self.send_btn.config(state="disabled")
        self.look_msg.set("%s is a picture design: it has its own colours and fonts, so the colour, background and font settings below do "
                          "not change it (the Screen font does). Text size, \"Show\" and \"Clock\" do. A row that would not fit gets smaller letters." % self.o["design"] if self.o.get("design") else "")
        self._spot_note()
        settings.update(screen_theme=self.o)

    # ------------------------------------------------------------ files
    def save_file(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Theme settings", "*.json")], title="Save theme settings")
        if path:
            T.save_options(self.o, path)
            self.msg.set("Saved " + path)

    def load_file(self):
        path = filedialog.askopenfilename(filetypes=[("Theme settings", "*.json")], title="Load theme settings")
        if not path:
            return
        try:
            o = T.load_options(path)
        except (OSError, ValueError, T.ThemeError) as e:
            messagebox.showerror("Theme", "Cannot read that file: %s" % e)
            return
        self.o = o
        self._applying = True
        try:
            for key, var in self.v.items():
                if key in o:
                    var.set(o[key])
            for key in ("clock", "text"):
                self.v[key + "_font_label"].set(self._font_label(o[key + "_font"]))
            for key in self.swatch:
                self._paint(key)
            for key, names in (("back_kind", T.B_NAMES), ("clock_anim", T.A_NAMES), ("text_anim", T.A_NAMES), ("bars_anim", T.A_NAMES)):
                self.v[key + "_label"].set(names[int(self.o[key]) % len(names)])
            self.date_var.set(DATE_FORMATS[int(o["date_format"]) & 3])
            self.size_var.set(TEXT_SIZES[min(max(int(o["text_size"]), 0), 2)])
            self.sysfont_var.set(self._sys_label(o.get("screen_font", "")))
            self.start_var.set("Picture" if o["start_page"] else "Status")
            self.q_var.set(next((k for k, v in QUALITY.items() if v == int(o["font_bpp"])), "Smooth (4 bits, larger)"))
        finally:
            self._applying = False
        self.preset.set("Custom")
        self._schedule()

    # ------------------------------------------------------------ the screen
    def _open(self):
        from . import hid as hidt
        path = (self._find_path or hidt.find_raw_path)()
        if not path:
            raise oza.OzaError("Keyboard not found (USB cable).")
        t = (self._make_transport or hidt.Transport)(path)
        link = oza.UsbLink(t)
        if not oza.is_openzoom_screen(link):
            t.close()
            raise oza.OzaError("The screen does not run the OpenZoom screen firmware.")
        return t, link

    def _work(self, job, start_text, done_text):
        if self._busy:
            return
        self._busy = True
        if self.feeder:
            self.feeder.paused.set()                    # the live values wait while the upload owns the link
        self.send_btn.config(state="disabled")
        self.send_btn.begin()
        self._p = 0.0
        self.set_status("Uploading", start_text)
        box = {}

        def run():
            try:
                with oza.exclusive_link():
                    t, link = self._open()
                    try:
                        box["r"] = job(link)
                    finally:
                        t.close()
            except Exception as e:                      # shown to the user
                box["e"] = e
            box["done"] = True
        threading.Thread(target=run, daemon=True, name="openzoom-theme").start()

        def poll():
            if not box.get("done"):
                self.send_btn.progress(self._p)
                self.after(100, poll)
                return
            self._busy = False
            if self.feeder:
                self.feeder.paused.clear()
            self.send_btn.finish("Sent" if "e" not in box else "Failed", "e" not in box)
            self.send_btn.config(state="normal" if self._img else "disabled")
            if "e" in box:
                self.msg.set(str(box["e"]))
                self.set_status("Error", str(box["e"]))
            else:
                self.msg.set(done_text)
                self.set_status("Done", done_text)
        self.after(100, poll)

    def send(self):
        if not self._img:
            return
        img = self._img
        self._work(lambda link: oza.upload(link, img, progress=lambda f: setattr(self, "_p", f), target=1, log=lambda m: None),
                   "Sending the theme (%d KB)" % max(1, len(img) // 1024), "Theme sent. The status page shows it now.")

    def update_screen_firmware(self):
        from .screenflash_dialog import ScreenUpdate
        ScreenUpdate(self).start()

    def reset_default(self):
        def job(link):
            if oza.theme_area(link) is None:
                raise oza.OzaError("The screen firmware does not support themes (it needs v5).")
            if not oza.delete_theme(link):
                raise oza.OzaError("The screen did not delete the theme.")
        self._work(job, "Removing the theme", "The screen shows its built-in look again.")
