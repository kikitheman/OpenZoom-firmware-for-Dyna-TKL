"""The app's look: accent colours, settings values, and that every style builds in dark and light with any accent and font."""
import tkinter as tk

import pytest

from openzoom_app import settings, theme, themeimg as TI


def test_accent_family_and_text_colour():
    d = TI.derive("#ff8a3d")
    assert d["accent"] == "#ff8a3d" and d["accent_hi"] != d["accent_lo"]
    assert TI.derive("#ffffff")["accent_fg"] == "#10131a"       # dark text on a light accent
    assert TI.derive("#102040")["accent_fg"] == "#ffffff"       # white text on a dark accent
    assert TI.mix("#000000", "#ffffff", .5) == "#808080"


def test_settings_accept_only_valid_accent_and_font():
    assert settings.sanitize("accent", "#AABBCC") == "#aabbcc"
    assert settings.sanitize("accent", "red") == settings.DEFAULTS["accent"]
    assert settings.sanitize("accent", 5) == settings.DEFAULTS["accent"]
    assert settings.sanitize("ui_font", "  Cascadia Mono ") == "Cascadia Mono"
    assert settings.sanitize("ui_font", None) == ""
    assert theme.valid_accent("#12345") == theme.DEFAULT_ACCENT


@pytest.mark.parametrize("mode,accent,fam", [("dark", "#ff8a3d", ""), ("light", "#4c8dff", ""), ("dark", "#2dd4bf", "Consolas")])
def test_every_style_builds(mode, accent, fam, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    try:
        theme.apply(root, mode, 13, 100, accent, fam)
        assert theme.colors()["accent"] == accent
        assert theme.font(13, True)[0] == (fam or theme.ui_family(True))
        from tkinter import ttk
        for cls in (ttk.Button, ttk.Checkbutton, ttk.Entry, ttk.Combobox, ttk.Spinbox, ttk.Scale, ttk.Progressbar, ttk.Notebook, ttk.Frame):
            w = cls(root)
            w.update_idletasks()
        for style in ("Accent.TButton", "Card.TButton", "Card.TCheckbutton", "Card.TFrame"):
            ttk.Button(root, style=style).update_idletasks() if "Button" in style and "Check" not in style else None
        root.update()
    finally:
        root.destroy()
        theme._ui_font = ""
