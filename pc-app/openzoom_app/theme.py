"""Fast dark/light theme on ttk 'clam'.

sv-ttk looked nicer but its image-based widgets cost 60-170 ms per widget per resize step, which made
the window resize very laggy (measured, see README). 'clam' with plain colours resizes at ~20 ms/step.
"""
from tkinter import ttk

DARK = dict(bg="#1c1c1c", panel="#262626", field="#2b2b2b", border="#444444", btn="#333333", btn_hi="#3f3f3f",
            btn_dn="#2a2a2a", fg="#f2f2f2", dim="#9a9a9a", accent="#4cc2ff", accent_hi="#7ad3ff", accent_fg="#001018",
            accent_off="#2c4a5a", trough="#3a3a3a", tab="#242424", tab_sel="#333333")
LIGHT = dict(bg="#f3f3f3", panel="#ffffff", field="#ffffff", border="#c4c4c4", btn="#e6e6e6", btn_hi="#dcdcdc",
             btn_dn="#cfcfcf", fg="#1b1b1b", dim="#6a6a6a", accent="#0a74c9", accent_hi="#2b8ee0", accent_fg="#ffffff",
             accent_off="#9ec4e6", trough="#c9c9c9", tab="#e9e9e9", tab_sel="#ffffff")
_current = "dark"


def get_theme():
    return _current


def colors():
    return LIGHT if _current == "light" else DARK


def apply(root, mode="dark"):
    global _current
    _current = "light" if mode == "light" else "dark"
    c = colors()
    st = ttk.Style(root)
    st.theme_use("clam")
    F = ("Segoe UI", -13)  # pixel sizes: stay legible and proportional at any Windows scaling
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
    st.configure("Card.TFrame", background=c["bg"], relief="solid", borderwidth=1, bordercolor=c["border"])
    st.configure("TLabel", background=c["bg"], foreground=c["fg"])
    st.configure("TLabelframe", background=c["bg"], bordercolor=c["border"])
    st.configure("TLabelframe.Label", background=c["bg"], foreground=c["fg"])
    st.configure("TButton", background=c["btn"], foreground=c["fg"], padding=(12, 6), relief="flat", borderwidth=1,
                 bordercolor=c["border"], lightcolor=c["btn"], darkcolor=c["btn"], anchor="center")
    st.map("TButton", background=[("disabled", c["bg"]), ("pressed", c["btn_dn"]), ("active", c["btn_hi"])],
           foreground=[("disabled", c["dim"])], bordercolor=[("disabled", c["trough"])])
    st.configure("Accent.TButton", background=c["accent"], foreground=c["accent_fg"], lightcolor=c["accent"],
                 darkcolor=c["accent"], bordercolor=c["accent"], font=("Segoe UI Semibold", -14))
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
                 font=("Segoe UI Semibold", -13))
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
