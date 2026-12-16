"""The animated controls: easing, the side menu pill, tab strip, morphing button, hold-to-confirm, skeleton and search field."""
import time

import pytest
import tkinter as tk
from tkinter import ttk


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    from openzoom_app import theme
    theme.apply(r, "dark", 13, 100, "#ff8a3d", "")
    yield r
    r.destroy()


def pump(root, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        root.update()
        time.sleep(0.008)


def test_easing_curves_start_and_end_exactly():
    from openzoom_app import motion as M
    for f in (M.out3, M.io3):
        assert f(0) == 0 and f(1) == 1 and 0 < f(.5) < 1
    assert M.seg(.1, .2, 1) == 0 and M.seg(1, .2, 1) == 1 and M.seg(.6, .2, 1) == pytest.approx(.5)


def test_animation_can_be_switched_off(root, monkeypatch):
    from openzoom_app import motion as M
    monkeypatch.setattr(M, "enabled", lambda: False)
    seen = []
    M.Anim(root).run(500, seen.append)
    assert seen == [1.0]


def test_side_menu_pill_glides_and_lands(root):
    from openzoom_app.navmenu import NavMenu
    got = []
    n = NavMenu(root, [("A", ""), ("B", ""), ("C", ""), ("D", "")], "1234", got.append)
    n.pack()
    root.update()
    n.select(3)
    seen = set()
    end = time.perf_counter() + .5
    while time.perf_counter() < end:
        root.update()
        seen.add(tuple(round(x) for x in n.edges))
        time.sleep(.008)
    assert len(seen) > 4                                              # it moved in steps
    assert n.edges == (n._y(3), n._y(3) + n.rh)
    n._row(n._y(2) + 3) == 2
    n.event_generate("<Button-1>", x=10, y=n._y(1) + 5)
    assert got == [1]


def test_tab_strip_follows_the_notebook_and_clicks_select(root):
    from openzoom_app import segtabs
    nb = ttk.Notebook(root)
    nb.pack(fill="both", expand=True)
    for t in ("One", "Two", "Three"):
        nb.add(ttk.Frame(nb), text=t)
    bar = segtabs.attach(nb)
    root.update()
    pump(root, .15)
    assert bar.titles == ["One", "Two", "Three"] and bar.sel == 0
    nb.select(2)
    pump(root, .5)
    assert bar.sel == 2 and tuple(round(x) for x in bar.edges) == tuple(round(x) for x in bar.spans[2])
    bar._click(type("E", (), {"x": bar.spans[1][0] + 4}))
    root.update()
    assert nb.index("current") == 1


def test_morph_button_runs_idle_busy_result_idle(root):
    from openzoom_app.actionbutton import MorphButton
    hits = []
    b = MorphButton(root, "Go", command=lambda: hits.append(1))
    b.pack(fill="x")
    root.update()
    b.invoke()
    assert hits == [1]
    b.config(state="disabled")
    b.invoke()
    assert hits == [1]
    b.config(state="normal")
    b.begin()
    b.progress(.5)
    pump(root, .4)
    assert b.mode == "busy" and b.k == 1.0 and b.frac == .5
    b.bar.configure(value=1.0)
    b.finish("Done", True, hold_ms=100)
    pump(root, .8)
    assert b.mode == "idle" and b.k == 0.0


def test_hold_button_needs_a_full_hold(root):
    from openzoom_app.holdbutton import HoldButton
    hit = []
    b = HoldButton(root, "Reset", lambda: hit.append(1), hold_s=.3)
    b.pack()
    root.update()
    b.event_generate("<ButtonPress-1>", x=4, y=4)
    pump(root, .12)
    b.event_generate("<ButtonRelease-1>", x=4, y=4)
    pump(root, .4)
    assert hit == [] and b.frac == 0.0                                # let go early: it drained back, nothing happened
    b.config(state="disabled")
    b.event_generate("<ButtonPress-1>", x=4, y=4)
    pump(root, .5)
    b.event_generate("<ButtonRelease-1>", x=4, y=4)
    assert hit == []
    b.config(state="normal")
    b.event_generate("<ButtonPress-1>", x=4, y=4)
    pump(root, .5)
    b.event_generate("<ButtonRelease-1>", x=4, y=4)
    assert hit == [1]


def test_skeleton_swaps_with_the_label_and_back(root):
    from openzoom_app.skeleton import Skeleton
    frame = ttk.Frame(root)
    frame.pack()
    lab = ttk.Label(frame, text="real text")
    lab.pack(anchor="w", pady=4)
    sk = Skeleton(frame)
    root.update()
    sk.begin(lab)
    pump(root, .2)
    assert sk.winfo_manager() == "pack" and lab.winfo_manager() == ""
    sk.end()
    pump(root, .6)
    assert lab.winfo_manager() == "pack" and sk.winfo_manager() == ""
    sk.begin(lab)
    sk.end()                                                          # repeated use keeps the label's own packing
    pump(root, .5)
    assert lab.winfo_manager() == "pack" and lab.pack_info()["anchor"] == "w"


def test_search_row_unrolls_and_rolls_back(root):
    from openzoom_app.searchrow import SearchRow
    var = tk.StringVar()
    s = SearchRow(root, "Key codes", var)
    s.pack(fill="x")
    root.geometry("300x80")
    root.update()
    s.toggle()
    pump(root, .5)
    assert s.k == 1.0
    var.set("ab")
    s.toggle()                                                        # text typed: it stays open
    pump(root, .4)
    assert s.k == 1.0
    var.set("")
    s.close()
    pump(root, .5)
    assert s.k == 0.0
