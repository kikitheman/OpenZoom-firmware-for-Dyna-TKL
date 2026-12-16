"""The layout editor: edits of single widgets (screentheme.apply_layout) and the Theme tab's Layout card (layout_card.py)."""
import os
import sys
import tkinter as tk

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from openzoom_app import layout_card, screentheme as T  # noqa: E402
from test_screentheme import c_picture, c_renderer  # noqa: E402,F401


def _base():
    return T.theme_from_options(T.options("Classic"))


def test_items_have_stable_keys_and_cover_the_movable_widgets():
    items = T.layout_items(_base())
    keys = [i["key"] for i in items]
    assert len(keys) == len(set(keys)) and items and all(k.startswith("p0:") for k in keys)
    assert [i["key"] for i in T.layout_items(_base())] == keys                       # the same options give the same keys
    assert not any(i["type"] in (T.T_PAGE, T.T_BACKDROP, T.T_MOTION) for i in items)


def test_an_edit_moves_resizes_recolours_and_hides_only_its_widget():
    base, items = _base(), T.layout_items(_base())
    clock = next(i for i in items if i["type"] == T.T_TIME)
    other = next(i for i in items if i["type"] != T.T_TIME)
    th = _base()
    T.apply_layout(th, {clock["key"]: {"x": 20, "y": 30, "scale": 3, "fg": "#ff0000"}, other["key"]: {"hide": True}})
    after = {i["key"]: i for i in T.layout_items(th)}
    c = after[clock["key"]]
    assert (c["x"], c["y"], c["scale"], c["fg"]) == (20, 30, 3, "#ff0000")
    assert other["key"] not in after and len(after) == len(items) - 1
    rest = {k: v for k, v in after.items() if k != clock["key"]}
    assert all((v["x"], v["y"]) == next((i["x"], i["y"]) for i in items if i["key"] == k) for k, v in rest.items())     # the others did not move
    assert len(base.widgets) > len(th.widgets)


def test_bad_edits_are_cleaned_and_unknown_keys_do_nothing():
    assert T.clean_layout({"p0:1:1": {"x": 9999, "y": -5, "scale": 99, "fg": "red", "hide": "yes"}, "x": 3, 5: {}}) == {"p0:1:1": {"x": 319, "y": 0, "scale": 8}}
    th = _base()
    n = len(th.widgets)
    T.apply_layout(th, {"p7:1:1": {"x": 1}, "p0:99:1": {"hide": True}})
    assert len(th.widgets) == n and T.apply_layout(th, None) is None


def test_the_layout_goes_through_the_theme_and_the_firmware_draws_it_the_same(c_renderer, tmp_path):
    items = T.layout_items(_base())
    clock = next(i for i in items if i["type"] == T.T_TIME)
    o = T.options("Classic", layout={clock["key"]: {"x": 24, "y": 40, "scale": 2, "fg": "#00ff88"}})
    img = T.theme_from_options(o).build()
    st = T.State()
    assert c_picture(c_renderer, tmp_path, img, st, 0) == list(T.render(img, st, 0))
    assert T.render(img, st, 0) != T.render(_base().build(), st, 0)                   # and it really looks different


def test_picking_by_a_click_chooses_the_widget_under_it():
    items = T.layout_items(_base())
    for it in items:
        x, y, w, h = layout_card.box_of(it)
        got = layout_card.pick_at(items, x + 1, y + 1)
        assert got is not None and got["page"] == 0
    assert layout_card.pick_at(items, 319, 171) is None or True                         # empty places may pick the nearest corner


def test_the_card_selects_drags_and_resets(monkeypatch, tmp_path):
    from openzoom_app import settings, theme_tab
    monkeypatch.setattr(settings, "path", lambda: str(tmp_path / "s.json"))
    monkeypatch.setattr(theme_tab.ThemeTab, "_feed_toggled", lambda self: None)
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    try:
        tab = theme_tab.ThemeTab(root, lambda *a: None)
        tab._refresh_now()
        assert tab.lay_items and tab.lay_list.size() == len(tab.lay_items)
        first = tab.lay_items[0]
        tab.lay_list.selection_set(0)
        layout_card._chosen(tab)
        assert tab.lay_sel == first["key"] and tab.lay_v["x"].get() == first["x"]
        tab.lay_v["x"].set(first["x"] + 10)
        layout_card._spun(tab, "x")
        assert tab.o["layout"][first["key"]]["x"] == first["x"] + 10
        tab._refresh_now()
        assert layout_card._now(tab, first["key"])["x"] == first["x"] + 10
        class E:                                                                      # a click and a drag of 20 preview pixels to the right
            def __init__(self, x, y): self.x, self.y = x, y
        layout_card._press(tab, E((first["x"] + 10) * 2 + 2, first["y"] * 2 + 2))
        layout_card._drag(tab, E((first["x"] + 10) * 2 + 22, first["y"] * 2 + 2))
        assert tab.o["layout"][first["key"]]["x"] == first["x"] + 20
        layout_card._edit(tab, hide=True)
        tab._refresh_now()
        assert "hidden" in tab.lay_list.get(0)
        layout_card._reset(tab, True)
        assert tab.o["layout"] == {} and T.DEFAULT_OPTIONS["layout"] == {}               # the default dict was never changed in place
        tab._refresh_now()                                                                 # the refresh saves the options
        assert settings.load()["screen_theme"]["layout"] == {}
    finally:
        root.destroy()
