"""Runs slow keyboard reads one after another on a single background thread and hands the result to the UI thread.
Reading a page's settings takes ~30 ms per request, so doing it inside a Tk callback froze the window for seconds."""
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk

_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="hid-reload")


def run(widget, work, done, fail=None, every=25):
    """work() runs on the worker thread (no Tk calls in it). done(result) or fail(exception) runs later on the UI thread.
    Nothing runs if the widget is gone by then."""
    fut = _pool.submit(work)

    def poll():
        try:
            if not widget.winfo_exists():
                return
            if not fut.done():
                widget.after(every, poll)
                return
            err = fut.exception()
            if err is None:
                done(fut.result())
            elif fail is not None:
                fail(err)
        except tk.TclError:
            pass

    try:
        widget.after(every, poll)
    except tk.TclError:
        pass
    return fut


def settle(root, timeout=5.0):
    """For tests: wait until every queued read has finished and its result has been applied on the UI thread."""
    import time
    _pool.submit(lambda: None).result(timeout)           # the queue runs in order: when this is done, all earlier reads are
    for _ in range(6):
        root.update()
        time.sleep(0.03)
