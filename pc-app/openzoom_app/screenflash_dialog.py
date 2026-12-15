"""The "Update screen firmware" button: newest release from GitHub, a check of the file, the steps to disconnect the screen, and a
progress window. The work is in screenflash.py. `tab` is the Theme tab (its after(), set_status, feeder and _busy)."""
import os
import tempfile
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from . import oza, screenflash as F, updater as U

TITLE = "Update screen firmware"


class ScreenUpdate:
    def __init__(self, tab):
        self.tab = tab
        self.box = None

    # ------------------------------------------------------------ steps
    def _bg(self, fn, done):
        box = {}

        def work():
            try:
                box["r"] = fn()
            except Exception as e:                      # shown to the user
                box["e"] = e

        def poll():
            if "r" in box or "e" in box:
                done(box.get("r"), box.get("e"))
            else:
                self.tab.after(150, poll)
        threading.Thread(target=work, daemon=True, name="openzoom-screen-update").start()
        self.tab.after(150, poll)

    def start(self):
        tab = self.tab
        if tab._busy:
            return
        tab.set_status("Connecting", "Looking for the newest release...")
        self._bg(U.latest_release, self._found)

    def _found(self, rel, err):
        tab = self.tab
        try:
            if err:
                raise U.UpdateError(str(err))
            asset, _ = F.find_screen_assets(rel)
        except U.UpdateError as e:
            tab.set_status("Idle", "Screen update check failed")
            messagebox.showerror(TITLE, str(e))
            return
        tag = rel.get("tag_name", "?")
        kind = " (pre-release)" if rel.get("prerelease") else ""
        if not messagebox.askyesno(TITLE, "Newest release: %s%s\nFile: %s\n\nDownload it and check its checksum?\n"
                                   "Nothing is changed on the keyboard or the screen yet." % (tag, kind, asset["name"])):
            tab.set_status("Idle", "Update cancelled")
            return
        tab.set_status("Connecting", "Downloading the screen firmware...")
        work = tempfile.mkdtemp(prefix="openzoom_screen_")

        def prog(a, b):
            tab.after(0, lambda: tab.set_status("Connecting", "Downloading the screen firmware... %d%%" % (100 * a // b)))
        self._bg(lambda: F.prepare(rel, work, prog), lambda r, e: self._ready(tag, r, e))

    def _ready(self, tag, r, err):
        tab = self.tab
        if err:
            tab.set_status("Idle", "Screen update failed")
            messagebox.showerror(TITLE, str(err))
            return
        path, digest = r
        tab.set_status("Idle", "Downloaded and checked the screen firmware %s" % tag)
        if not messagebox.askyesno(
                TITLE,
                "Downloaded and checked %s.\nSHA-256: %s\n\nThis replaces the firmware of the screen module. It takes about 3 minutes.\n\n"
                "What you do:\n 1. Keep the keyboard on its USB cable and close other programs that use the screen.\n"
                " 2. Remove the top half of the keyboard so the screen is disconnected.\n 3. Press Yes. When the window asks, put the top half "
                "back on within 2 minutes and wait until it says Done.\n\n"
                "If the screen module has firmware that is not OpenZoom (the original one), the app first saves a copy of it in "
                "your user folder, OpenZoom\\backups. Keep that file: it is the only way back to the original look.\n\n"
                "If something goes wrong halfway the screen stays dark, but nothing is broken for good: do the same steps again. "
                "Use at your own risk, see the disclaimer." % (tag, digest), icon="warning"):
            tab.set_status("Idle", "Screen update cancelled; nothing was changed")
            return
        self._run(tag, path)

    # ------------------------------------------------------------ the write
    def _run(self, tag, path):
        tab = self.tab
        with open(path, "rb") as f:
            image = f.read()
        top = tk.Toplevel(tab)
        top.title(TITLE)
        top.transient(tab.winfo_toplevel())
        top.resizable(False, False)
        frame = ttk.Frame(top, padding=16)
        frame.pack(fill="both", expand=True)
        text = tk.StringVar(value="Connecting to the keyboard...")
        ttk.Label(frame, textvariable=text, wraplength=460, justify="left").pack(anchor="w")
        bar = ttk.Progressbar(frame, length=460, maximum=1000)
        bar.pack(pady=12)
        cancel = threading.Event()
        btn = ttk.Button(frame, text="Cancel", command=lambda: (cancel.set(), btn.config(state="disabled")))
        btn.pack(anchor="e")
        top.protocol("WM_DELETE_WINDOW", lambda: None)               # closing it mid-write would help nobody
        state = {"text": "", "frac": 0.0, "done": False}
        tab._busy = True
        if tab.feeder:
            tab.feeder.paused.set()
        tab.set_status("Uploading", "Writing the screen firmware %s" % tag)

        def progress(frac, message):
            state["frac"], state["text"] = frac, message
            if frac >= 0.25:
                tab.after(0, lambda: btn.config(state="disabled"))   # no cancelling once the module is being written

        def job():
            from . import hid
            with oza.exclusive_link():
                p = hid.find_raw_path()
                if not p:
                    raise F.FlashError("Keyboard not found (USB cable).")
                t = hid.Transport(p)
                try:
                    return F.flash(t, image, progress, cancel, os.path.join(os.path.expanduser("~"), "OpenZoom", "backups"))
                finally:
                    t.close()

        def tick():
            text.set(state["text"] or text.get())
            bar["value"] = int(state["frac"] * 1000)
            if not state["done"]:
                top.after(200, tick)
        tick()

        def finished(r, err):
            state["done"] = True
            tab._busy = False
            if tab.feeder:
                tab.feeder.paused.clear()
            top.destroy()
            if err:
                tab.set_status("Error", "Screen update failed")
                messagebox.showerror(TITLE, str(err))
            else:
                tab.set_status("Done", "Screen firmware %s written" % tag)
                messagebox.showinfo(TITLE, "%s\n\nThe screen restarts with the new firmware. Press \"Send theme to screen\" to put your look "
                                    "on it again if the screen shows its built-in one." % r)
        self._bg(job, finished)
