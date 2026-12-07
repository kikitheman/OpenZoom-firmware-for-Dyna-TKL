"""Fast dark/light theme on ttk 'clam'.

sv-ttk looked nicer but its image-based widgets cost 60-170 ms per widget per resize step, which made
the window resize very laggy (measured, see README). 'clam' with plain colours resizes at ~20 ms/step.
"""
import os
from tkinter import ttk

DARK = dict(bg="#0d0f13", panel="#151921", field="#0f1218", border="#262c38", btn="#1f2530", btn_hi="#2a3240",
            btn_dn="#181d26", fg="#eceff4", dim="#8a93a3", accent="#2dd4bf", accent_hi="#5eead4", accent_fg="#04201c",
            accent_off="#1f4a47", trough="#232a36", tab="#151921", tab_sel="#1f2530", side="#10131a", nav_sel="#1b2230")
LIGHT = dict(bg="#eef0f4", panel="#ffffff", field="#f6f7f9", border="#d3d7df", btn="#e4e7ed", btn_hi="#d8dce5",
             btn_dn="#cdd2dc", fg="#171a21", dim="#667085", accent="#0d9488", accent_hi="#14b8a6", accent_fg="#ffffff",
             accent_off="#a7d8d3", trough="#d3d7df", tab="#ffffff", tab_sel="#e4e7ed", side="#e3e6ec", nav_sel="#ffffff")
_current = "dark"
_fs, _scale = 13, 100


def ui_family(bold=False):
    if os.name == "nt":
        return "Segoe UI Semibold" if bold else "Segoe UI"
    return "DejaVu Sans Bold" if bold else "DejaVu Sans"  # shipped with practically every Linux desktop


def mono_family():
    return "Consolas" if os.name == "nt" else "DejaVu Sans Mono"


def font(px, bold=False, family=None):
    """Tk font tuple in pixels, scaled by the user's font size (base 13) and UI scale settings."""
    n = -max(8, int(round(px * _fs / 13.0 * _scale / 100.0)))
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
    return LIGHT if _current == "light" else DARK


_CARD_MAP = {"TLabel": "Card.TLabel", "TFrame": "CardIn.TFrame", "TCheckbutton": "Card.TCheckbutton",
             "TRadiobutton": "Card.TRadiobutton", "TScale": "Card.Horizontal.TScale"}


def skin_cards(widget, in_card=False):
    """Widgets inside a card use the card's background (ttk children do not inherit it): restyle them."""
    cls = widget.winfo_class()
    is_card = cls == "TFrame" and str(widget.cget("style")) == "Card.TFrame"
    if in_card and not is_card and cls in _CARD_MAP and not str(widget.cget("style")):
        widget.configure(style=_CARD_MAP[cls])
    for ch in widget.winfo_children():
        skin_cards(ch, in_card or is_card)


def apply(root, mode="dark", font_size=13, scale=100):
    global _current, _fs, _scale
    _fs, _scale = int(font_size), int(scale)
    _current = "light" if mode == "light" else "dark"
    c = colors()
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
    st.configure("Card.TFrame", background=c["panel"], relief="solid", borderwidth=1, bordercolor=c["border"])
    st.configure("CardIn.TFrame", background=c["panel"])
    st.configure("Side.TFrame", background=c["side"])
    st.configure("Side.TLabel", background=c["side"], foreground=c["fg"])
    st.configure("Brand.TLabel", background=c["side"], foreground=c["fg"], font=font(20, True))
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
    st.configure("TButton", background=c["btn"], foreground=c["fg"], padding=(12, 6), relief="flat", borderwidth=1,
                 bordercolor=c["border"], lightcolor=c["btn"], darkcolor=c["btn"], anchor="center")
    st.map("TButton", background=[("disabled", c["bg"]), ("pressed", c["btn_dn"]), ("active", c["btn_hi"])],
           foreground=[("disabled", c["dim"])], bordercolor=[("disabled", c["trough"])])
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
    st.configure("TNotebook", background=c["bg"], borderwidth=0, tabmargins=(0, 4, 0, 0))
    st.configure("TNotebook.Tab", background=c["tab"], foreground=c["dim"], padding=(18, 8), borderwidth=0,
                 font=font(13, True))
    st.map("TNotebook.Tab", background=[("selected", c["tab_sel"])], foreground=[("selected", c["fg"])])
    st.configure("Horizontal.TScale", background=c["accent"], troughcolor=c["trough"], bordercolor=c["trough"],
                 lightcolor=c["accent"], darkcolor=c["accent"], sliderlength=18, sliderrelief="flat", troughrelief="flat", borderwidth=0)
    st.configure("Horizontal.TProgressbar", background=c["accent"], troughcolor=c["trough"], bordercolor=c["trough"],
                 lightcolor=c["accent"], darkcolor=c["accent"], thickness=10)
    st.configure("TScrollbar", background=c["btn"], troughcolor=c["bg"], bordercolor=c["bg"], arrowcolor=c["fg"],
                 lightcolor=c["btn"], darkcolor=c["btn"])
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
    return c
