"""Start-up work: pages built on first use, keyboard reads off the UI thread, thread-safe transport."""
import threading
import time

import pytest
import tkinter as tk


def _root():
    try:
        return tk.Tk()
    except tk.TclError:
        pytest.skip("no display")


def test_bgio_runs_work_off_the_ui_thread_and_delivers_on_it():
    from openzoom_app import bgio
    root = _root()
    try:
        main = threading.get_ident()
        seen = {}
        bgio.run(root, lambda: threading.get_ident(), lambda r: seen.update(worker=r, done=threading.get_ident()))
        bgio.settle(root)
        assert seen["worker"] != main and seen["done"] == main
    finally:
        root.destroy()


def test_bgio_reads_run_one_after_another():
    from openzoom_app import bgio
    root = _root()
    try:
        order = []
        for i in range(4):
            bgio.run(root, lambda i=i: (time.sleep(0.02), order.append(i)), lambda r: None)
        bgio.settle(root)
        assert order == [0, 1, 2, 3]
    finally:
        root.destroy()


def test_bgio_reports_errors_and_skips_destroyed_widgets():
    from openzoom_app import bgio
    root = _root()
    try:
        got = []

        def boom():
            raise ValueError("x")
        bgio.run(root, boom, lambda r: got.append("done"), lambda e: got.append(type(e).__name__))
        frame = tk.Frame(root)
        bgio.run(frame, lambda: 1, lambda r: got.append("late"))
        frame.destroy()
        bgio.settle(root)
        assert got == ["ValueError"]
    finally:
        root.destroy()


def test_lazy_page_builds_once_when_first_shown(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from tkinter import ttk
    from openzoom_app.gui import LazyPage
    root = _root()
    try:
        made = []
        page = LazyPage(root, lambda parent: made.append(1) or ttk.Label(parent, text="x"))
        assert not page.built and made == []
        page.build()
        page.build()
        assert page.built and made == [1] and page.real.winfo_class() == "TLabel"
    finally:
        root.destroy()


def test_transport_serialises_requests():
    """Two threads asking at once must not interleave one request with the other's answer."""
    from openzoom_app import hid_win
    calls, order = [], []

    class T(hid_win.Transport):
        def __init__(self):
            self._xlock = threading.RLock()

        def _exchange(self, data):
            order.append(("in", data))
            time.sleep(0.02)
            order.append(("out", data))
            return data

    t = T()
    ths = [threading.Thread(target=lambda d=d: t.exchange(d)) for d in (b"a", b"b", b"c")]
    [x.start() for x in ths]
    [x.join() for x in ths]
    assert [o[0] for o in order] == ["in", "out"] * 3
    assert all(order[i][1] == order[i + 1][1] for i in range(0, 6, 2))
