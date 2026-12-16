"""Fast dark/light theme on ttk 'clam'.

sv-ttk looked nicer but its image-based widgets cost 60-170 ms per widget per resize step, which made
the window resize very laggy (measured, see README). 'clam' with plain colours resizes at ~20 ms/step.
"""
import os
from tkinter import ttk

# Graphite surfaces, glass cards (panel = the card's fill), soft fields, one accent colour chosen in Settings (default orange).
DARK = dict(bg="#13161c", panel="#1b1f28", field="#12151b", soft="#262c38", border="#2d3442", card_border="#2f3644", btn="#262c38", btn_hi="#343c4d",
            btn_dn="#1e232d", fg="#eceef2", dim="#8e96a6", trough="#2a303c", trough2="#323a4a", knob="#b4bccd", tab="#1b1f28", tab_sel="#262c38",
            side="#0f1217", nav_sel="#1c2029", violet="#8b7cf6", amber="#f5a524", good="#30d18c", bad="#f26d6d")
LIGHT = dict(bg="#eef1f6", panel="#ffffff", field="#f4f6fa", soft="#e9edf4", border="#dde2ec", card_border="#d3d9e6", btn="#e6eaf2", btn_hi="#d9dfeb",
             btn_dn="#cdd4e2", fg="#171a21", dim="#667085", trough="#d9dfeb", trough2="#c3cada", knob="#ffffff", tab="#ffffff", tab_sel="#e6eaf2",
             side="#e4e8f0", nav_sel="#ffffff", violet="#6d5ce0", amber="#c27c0e", good="#0f9d63", bad="#d64545")
DEFAULT_ACCENT = "#ff8a3d"
ACCENTS = (("Orange", "#ff8a3d"), ("Teal", "#2dd4bf"), ("Violet", "#8b7cf6"), ("Blue", "#4c8dff"), ("Green", "#30d18c"), ("Pink", "#ff5fa2"), ("Amber", "#f5a524"))
_ui_font = ""         # a family name chosen in Settings, "" = the system's default
_cur = None           # the colours in use (base palette + accent family), set by apply()
_pics = []            # pictures must stay referenced while the styles use them
_nav_pics = {}
_current = "dark"
_fs, _scale = 13, 100


def ui_family(bold=False):
    if _ui_font:
        return _ui_font                    # bold is drawn by the font option, not by another family
    if os.name == "nt":
        return "Segoe UI Semibold" if bold else "Segoe UI"
    return "DejaVu Sans Bold" if bold else "DejaVu Sans"  # shipped with practically every Linux desktop


def mono_family():
    return "Consolas" if os.name == "nt" else "DejaVu Sans Mono"


def font(px, bold=False, family=None):
    """Tk font tuple in pixels, scaled by the user's font size (base 13) and UI scale settings."""
    n = -max(8, int(round(px * _fs / 13.0 * _scale / 100.0)))
    if bold and not family and _ui_font:
        return (_ui_font, n, "bold")
    return (family or ui_family(bold), n)


def resolve_mode(pref):
    """'dark' / 'light' / 'system' -> 'dark' or 'light'."""
    if pref in ("dark", "light"):
        return pref
    try:
        import darkdetect
        return "light" if (darkdetect.theme() or "Dark").lower() == "light" else "dark"
    except Exception:
        return "dark"


def get_theme():
    return _current


def colors():
    return _cur or (LIGHT if _current == "light" else DARK)


_CARD_MAP = {"TLabel": "Card.TLabel", "TFrame": "CardIn.TFrame", "TCheckbutton": "Card.TCheckbutton",
             "TRadiobutton": "Card.TRadiobutton", "TScale": "Card.Horizontal.TScale"}


def skin_cards(widget, in_card=False):
    """Widgets inside a card use the card's background (ttk children do not inherit it): restyle them."""
    cls = widget.winfo_class()
    is_card = cls == "TFrame" and str(widget.cget("style")) == "Card.TFrame"
    if in_card and not is_card and cls in _CARD_MAP and not str(widget.cget("style")):
        widget.configure(style=_CARD_MAP[cls])
    elif in_card and cls == "TButton" and str(widget.cget("style")) in ("", "Accent.TButton"):
        widget.configure(style="Card." + (str(widget.cget("style")) or "TButton"))
    for ch in widget.winfo_children():
        skin_cards(ch, in_card or is_card)


def valid_accent(v):
    import re
    return v if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v) else DEFAULT_ACCENT


def apply(root, mode="dark", font_size=13, scale=100, accent=DEFAULT_ACCENT, ui_font=""):
    global _current, _fs, _scale, _cur, _ui_font, _pics
    from . import themeimg as TI
    _fs, _scale = int(font_size), int(scale)
    _current = "light" if mode == "light" else "dark"
    _ui_font = ui_font or ""
    base = dict(LIGHT if _current == "light" else DARK)
    acc = valid_accent(accent)
    base.update(TI.derive(acc))
    base["accent_off"] = TI.mix(acc, base["bg"], 0.62)
    _cur = c = base
    pics = TI.Pics(c, _scale / 100.0)
    _pics = [pics]
    st = ttk.Style(root)
    st.theme_use("clam")
    F = font(13)  # pixel sizes: stay legible and proportional at any Windows scaling
    root.configure(bg=c["bg"])
    root.option_add("*Font", F)
    for cls in ("Listbox", "Text"):
        root.option_add("*%s.background" % cls, c["field"])
        root.option_add("*%s.foreground" % cls, c["fg"])
        root.option_add("*%s.selectBackground" % cls, c["accent"])
        root.option_add("*%s.selectForeground" % cls, c["accent_fg"])
        root.option_add("*%s.relief" % cls, "flat")
        root.option_add("*%s.highlightThickness" % cls, 0)
    root.option_add("*TCombobox*Listbox.background", c["field"])
    root.option_add("*TCombobox*Listbox.foreground", c["fg"])
    root.option_add("*TCombobox*Listbox.selectBackground", c["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", c["accent_fg"])
    st.configure(".", background=c["bg"], foreground=c["fg"], fieldbackground=c["field"], bordercolor=c["border"],
                 lightcolor=c["border"], darkcolor=c["border"], troughcolor=c["trough"], focuscolor=c["bg"],
                 font=F, insertcolor=c["fg"], selectbackground=c["accent"], selectforeground=c["accent_fg"])
    st.configure("TFrame", background=c["bg"])
    st.configure("Card.TFrame", background=c["panel"], relief="flat", borderwidth=1, bordercolor=c["border"], lightcolor=c["panel"], darkcolor=c["panel"])
    st.configure("CardIn.TFrame", background=c["panel"])
    st.configure("Side.TFrame", background=c["side"])
    st.configure("Side.TLabel", background=c["side"], foreground=c["fg"])
    st.configure("Brand.TLabel", background=c["side"], foreground=c["fg"], font=font(20, True))
    st.configure("Section.TLabel", background=c["side"], foreground=c["dim"], font=font(10, True))
    st.configure("CardTitle.TLabel", background=c["panel"], foreground=c["fg"], font=font(15, True))
    st.configure("Chip.TLabel", background=c["btn"], foreground=c["dim"], font=font(11, True), padding=(8, 2))
    st.configure("Toolbar.TFrame", background=c["bg"])
    st.configure("Tag.TLabel", background=c["side"], foreground=c["dim"], font=font(11))
    st.configure("Title.TLabel", background=c["bg"], foreground=c["fg"], font=font(24, True))
    st.configure("Sub.TLabel", background=c["bg"], foreground=c["dim"], font=font(12))
    st.configure("Card.TLabel", background=c["panel"], foreground=c["fg"])
    st.configure("Card.TCheckbutton", background=c["panel"], foreground=c["fg"])
    st.configure("Card.TRadiobutton", background=c["panel"], foreground=c["fg"])
    st.configure("Card.Horizontal.TScale", background=c["accent"], troughcolor=c["trough"], bordercolor=c["trough"],
                 lightcolor=c["accent"], darkcolor=c["accent"], sliderlength=18, sliderrelief="flat", troughrelief="flat", borderwidth=0)
    st.layout("Hidden.TNotebook.Tab", [])
    st.configure("Hidden.TNotebook", background=c["bg"], borderwidth=0, tabmargins=0)
    st.layout("Nav.TRadiobutton", [("Radiobutton.border", {"sticky": "nswe", "children": [
        ("Radiobutton.padding", {"sticky": "nswe", "children": [("Radiobutton.label", {"sticky": "w"})]})]})])
    st.configure("Nav.TRadiobutton", background=c["side"], foreground=c["dim"], padding=(18, 11), anchor="w",
                 relief="flat", borderwidth=0, font=font(14, True), bordercolor=c["side"], lightcolor=c["side"], darkcolor=c["side"])
    st.map("Nav.TRadiobutton", background=[("selected", c["nav_sel"]), ("active", c["btn"])],
           foreground=[("selected", c["accent"]), ("active", c["fg"])])
    st.configure("TLabel", background=c["bg"], foreground=c["fg"])
    st.configure("TLabelframe", background=c["bg"], bordercolor=c["border"])
    st.configure("TLabelframe.Label", background=c["bg"], foreground=c["fg"])
    st.configure("TButton", background=c["btn"], foreground=c["fg"], padding=(14, 7), relief="flat", borderwidth=1,
                 bordercolor=c["btn"], lightcolor=c["btn"], darkcolor=c["btn"], anchor="center")
    st.map("TButton", background=[("disabled", c["bg"]), ("pressed", c["btn_dn"]), ("active", c["btn_hi"])],
           foreground=[("disabled", c["dim"])], bordercolor=[("disabled", c["bg"]), ("active", c["btn_hi"])],
           lightcolor=[("active", c["btn_hi"])], darkcolor=[("active", c["btn_hi"])])
    st.configure("Accent.TButton", background=c["accent"], foreground=c["accent_fg"], lightcolor=c["accent"],
                 darkcolor=c["accent"], bordercolor=c["accent"], font=font(14, True))
    st.map("Accent.TButton", background=[("disabled", c["accent_off"]), ("pressed", c["accent"]), ("active", c["accent_hi"])],
           foreground=[("disabled", c["dim"])], bordercolor=[("disabled", c["accent_off"])])
    for w in ("TEntry", "TCombobox", "TSpinbox"):
        st.configure(w, fieldbackground=c["field"], foreground=c["fg"], bordercolor=c["border"], lightcolor=c["field"],
                     darkcolor=c["field"], padding=4, insertcolor=c["fg"], arrowcolor=c["fg"], background=c["btn"])
    st.map("TCombobox", fieldbackground=[("readonly", c["field"]), ("disabled", c["bg"])],
           foreground=[("disabled", c["dim"])], selectbackground=[("readonly", c["field"])],
           selectforeground=[("readonly", c["fg"])], background=[("active", c["btn_hi"])])
    st.map("TSpinbox", fieldbackground=[("disabled", c["bg"])], foreground=[("disabled", c["dim"])])
    st.map("TEntry", fieldbackground=[("disabled", c["bg"])], foreground=[("disabled", c["dim"])])
    flat = dict(bordercolor=c["bg"], lightcolor=c["bg"], darkcolor=c["bg"])
    st.configure("TNotebook", background=c["bg"], borderwidth=0, tabmargins=(0, 4, 0, 0), **flat)
    st.configure("Hidden.TNotebook", **flat)
    st.configure("TNotebook.Tab", background=c["bg"], foreground=c["dim"], padding=(18, 9), borderwidth=0,
                 font=font(13, True), **flat)
    st.map("TNotebook.Tab", background=[("selected", c["panel"]), ("active", c["btn"])],
           foreground=[("selected", c["accent"]), ("active", c["fg"])],
           bordercolor=[("selected", c["panel"])], lightcolor=[("selected", c["accent"])], darkcolor=[("selected", c["panel"])])
    st.configure("Horizontal.TScale", background=c["accent"], troughcolor=c["trough"], bordercolor=c["trough"],
                 lightcolor=c["accent"], darkcolor=c["accent"], sliderlength=18, sliderrelief="flat", troughrelief="flat", borderwidth=0)
    st.configure("Horizontal.TProgressbar", background=c["accent"], troughcolor=c["trough"], bordercolor=c["trough"],
                 lightcolor=c["accent"], darkcolor=c["accent"], thickness=8)
    st.configure("TScrollbar", background=c["btn_hi"], troughcolor=c["bg"], bordercolor=c["bg"], arrowcolor=c["bg"],
                 lightcolor=c["btn_hi"], darkcolor=c["btn_hi"], arrowsize=10, gripcount=0, relief="flat")
    st.map("TScrollbar", background=[("active", c["dim"]), ("pressed", c["accent"])])
    for w in ("TCheckbutton", "TRadiobutton"):
        st.configure(w, background=c["bg"], foreground=c["fg"], indicatorbackground=c["field"],
                     indicatorforeground=c["accent"], indicatormargin=(0, 0, 6, 0), padding=4)
        st.map(w, background=[("active", c["bg"])], indicatorbackground=[("selected", c["accent"]), ("active", c["btn_hi"])],
               indicatorforeground=[("selected", c["accent_fg"])], foreground=[("disabled", c["dim"])])
    # pill-shaped toggle for layer selection (Radiobutton drawn as a button)
    st.layout("Pill.TRadiobutton", [("Radiobutton.border", {"sticky": "nswe", "children": [
        ("Radiobutton.padding", {"sticky": "nswe", "children": [("Radiobutton.label", {"sticky": "nswe"})]})]})])
    st.configure("Pill.TRadiobutton", background=c["btn"], foreground=c["fg"], padding=(12, 4), anchor="center",
                 bordercolor=c["border"], relief="flat", borderwidth=1)
    st.map("Pill.TRadiobutton", background=[("selected", c["accent"]), ("active", c["btn_hi"])],
           foreground=[("selected", c["accent_fg"])])
    _images(st, pics, c)
    return c


def _images(st, pics, c):
    """Rounded gradient buttons, filled switches, segmented tabs, gradient sliders and bars, soft fields, glass cards."""
    def img(name, *args, **kw):
        st.element_create(name, "image", *args, **kw)

    # buttons
    for style, primary, fg in (("TButton", False, c["fg"]), ("Accent.TButton", True, c["accent_fg"])):
        im, b = pics.button(primary)
        name = style.replace(".", "") + ".bg"
        img(name, im["normal"], ("disabled", im["disabled"]), ("pressed", im["pressed"]), ("active", im["active"]), border=b, padding=0, sticky="nswe")
        for sty, bgc in ((style, c["bg"]), ("Card." + style, c["panel"])):      # the picture's rounded corners show the widget's background
            st.layout(sty, [(name, {"sticky": "nswe", "children": [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})]})])
            st.configure(sty, foreground=fg, padding=(14, 7), anchor="center", borderwidth=0, background=bgc, bordercolor=bgc, lightcolor=bgc, darkcolor=bgc)
    st.configure("Card.Accent.TButton", font=font(14, True))
    # switches (check buttons)
    sw = pics.switch()
    img("Sw.indicator", sw["off"], ("disabled", "selected", sw["on_d"]), ("disabled", sw["off_d"]), ("selected", sw["on"]))
    for style in ("TCheckbutton", "Card.TCheckbutton"):
        st.layout(style, [("Checkbutton.padding", {"sticky": "nswe", "children": [("Sw.indicator", {"side": "left", "sticky": ""}),
                  ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [("Checkbutton.label", {"sticky": "nswe"})]})]})])
        st.configure(style, padding=(2, 5))
    # tabs: a segmented control
    t, b = pics.tab()
    img("Seg.tab", t["normal"], ("selected", t["selected"]), ("active", t["active"]), border=(b, b // 2, b, b // 2), padding=0, sticky="nswe")
    st.layout("TNotebook.Tab", [("Seg.tab", {"sticky": "nswe", "children": [("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [("Notebook.label", {"side": "top", "sticky": ""})]})]})])
    st.configure("TNotebook.Tab", padding=(20, 8), background=c["panel"], foreground=c["dim"])
    st.map("TNotebook.Tab", foreground=[("selected", c["fg"]), ("active", c["fg"])], expand=[("selected", (0, 0, 0, 0))])
    st.configure("TNotebook", tabmargins=(0, 0, 0, 8))
    # sliders and progress bars
    trough, knobs, b = pics.scale()
    img("Gr.Scale.trough", trough, border=(b, 8, b, 8), padding=0, sticky="ew")
    img("Gr.Scale.slider", knobs["normal"], ("disabled", knobs["disabled"]), ("active", knobs["active"]), sticky="")
    for style, bgc in (("Horizontal.TScale", c["bg"]), ("Card.Horizontal.TScale", c["panel"])):
        st.layout(style, [("Gr.Scale.trough", {"sticky": "nswe", "children": [("Gr.Scale.slider", {"side": "left", "sticky": ""})]})])
        st.configure(style, background=bgc)             # the transparent parts of the pictures show it
    ptrough, pbar, b = pics.progress()
    img("Gr.Progressbar.trough", ptrough, border=(b, b, b, b), padding=0, sticky="ew")
    img("Gr.Progressbar.pbar", pbar, border=(b, b, b, b), padding=0, sticky="ns")
    st.configure("Horizontal.TProgressbar", background=c["bg"])
    st.layout("Horizontal.TProgressbar", [("Gr.Progressbar.trough", {"sticky": "nswe", "children": [("Gr.Progressbar.pbar", {"side": "left", "sticky": "ns"})]})])
    # soft fields, no border
    f, b = pics.field()
    img("Soft.field", f["normal"], ("disabled", f["disabled"]), ("focus", f["focus"]), border=b, padding=(8, 3, 8, 3), sticky="nswe")
    st.layout("TEntry", [("Soft.field", {"sticky": "nswe", "children": [("Entry.padding", {"sticky": "nswe", "children": [("Entry.textarea", {"sticky": "nswe"})]})]})])
    st.layout("TCombobox", [("Soft.field", {"sticky": "nswe", "children": [("Combobox.downarrow", {"side": "right", "sticky": "ns"}),
              ("Combobox.padding", {"expand": "1", "sticky": "nswe", "children": [("Combobox.textarea", {"sticky": "nswe"})]})]})])
    st.layout("TSpinbox", [("Soft.field", {"sticky": "nswe", "children": [("Spinbox.uparrow", {"side": "right", "sticky": "ns"}),
              ("Spinbox.downarrow", {"side": "right", "sticky": "ns"}),
              ("Spinbox.padding", {"expand": "1", "sticky": "nswe", "children": [("Spinbox.textarea", {"sticky": "nswe"})]})]})])
    for w in ("TEntry", "TCombobox", "TSpinbox"):
        st.configure(w, fieldbackground=c["soft"], background=c["soft"], bordercolor=c["soft"], lightcolor=c["soft"], darkcolor=c["soft"],
                     arrowcolor=c["dim"], padding=(2, 3), borderwidth=0)
    st.map("TCombobox", fieldbackground=[("readonly", c["soft"]), ("disabled", c["bg"])], background=[("active", c["soft"])],
           foreground=[("disabled", c["dim"])], selectbackground=[("readonly", c["soft"])], selectforeground=[("readonly", c["fg"])])
    st.map("TEntry", fieldbackground=[("disabled", c["bg"])])
    st.map("TSpinbox", fieldbackground=[("disabled", c["bg"])])
    # glass cards
    cd, b = pics.card()
    img("Glass.card", cd, border=b, padding=0, sticky="nswe")
    st.layout("Card.TFrame", [("Glass.card", {"sticky": "nswe"})])
