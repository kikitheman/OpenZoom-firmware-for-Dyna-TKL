"""The "Update screen firmware" button: newest release from GitHub, a check of the file, the steps to disconnect the screen, and a
progress window. The work is in screenflash.py. `tab` is the Theme tab (its after(), set_status, feeder and _busy)."""
import os
import tempfile
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from . import hid_guard, oza, screenflash as F, settings, updater as U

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
        self._run(tag, path, digest)

    @staticmethod
    def open_folder(path):
        try:
            if os.name == "nt":
                os.startfile(path)                                            # noqa: S606
            else:
                import subprocess
                subprocess.Popen(["xdg-open", path])
        except OSError:
            pass

    # ------------------------------------------------------------ the write
    STEPS = ("Disconnect the screen: remove the top half of the keyboard, then put it back on",
             "Read the firmware on the screen module",
             "Write the changed parts and check them",
             "Start the screen")

    @staticmethod
    def step_of(frac):
        """Which of STEPS the progress (0..1 of screenflash.flash) belongs to."""
        return 0 if frac <= 0 else 1 if frac < 0.245 else 2 if frac < 0.98 else 3

    def _run(self, tag, path, digest=""):
        tab = self.tab
        with open(path, "rb") as f:
            image = f.read()
        top = tk.Toplevel(tab)
        top.title(TITLE)
        top.transient(tab.winfo_toplevel())
        top.resizable(False, False)
        frame = ttk.Frame(top, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Updating the screen firmware to %s" % tag, font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Keep the keyboard on its USB cable and do not close this window.", foreground="gray").pack(anchor="w", pady=(0, 10))
        marks = []
        for n, name in enumerate(self.STEPS):
            row = ttk.Frame(frame)
            row.pack(anchor="w", fill="x", pady=1)
            m = ttk.Label(row, text="\u25CB", width=2)
            m.pack(side="left")
            ttk.Label(row, text="%d. %s" % (n + 1, name), wraplength=440, justify="left").pack(side="left")
            marks.append(m)
        bar = ttk.Progressbar(frame, length=480, maximum=1000, mode="indeterminate")
        bar.pack(pady=(14, 2))
        percent = tk.StringVar(value="")
        ttk.Label(frame, textvariable=percent).pack(anchor="e")
        text = tk.StringVar(value="Connecting to the keyboard...")
        info = ttk.Label(frame, textvariable=text, wraplength=480, justify="left")
        info.pack(anchor="w", pady=(4, 8))
        cancel = threading.Event()
        btn = ttk.Button(frame, text="Cancel", command=lambda: (cancel.set(), btn.config(state="disabled")))
        btn.pack(anchor="e")
        state = {"text": "", "frac": 0.0, "done": False, "step": -1, "close": False}

        def on_close():
            """Closing the window mid-write: ask first. Yes asks the write to stop (it only can until the module is being written),
            hides the window and lets the work end properly in the background (the keyboard's session is ended there)."""
            if state["done"]:
                top.destroy()
            elif messagebox.askyesno(TITLE, "A screen write is running; stopping now leaves the screen unfinished until you write again.\n\n"
                                     "Stop and close the window?", icon="warning", parent=top):
                cancel.set()
                state["close"] = True
                top.withdraw()
        top.protocol("WM_DELETE_WINDOW", on_close)
        top.update_idletasks()
        top.geometry("+%d+%d" % (tab.winfo_rootx() + max(20, (tab.winfo_width() - top.winfo_reqwidth()) // 2),
                                 tab.winfo_rooty() + max(20, (tab.winfo_height() - top.winfo_reqheight()) // 3)))
        top.attributes("-topmost", True)                              # never behind the main window
        top.lift()
        top.focus_force()
        try:
            top.grab_set()                                                # the main window stays still meanwhile
        except tk.TclError:
            pass                                                      # a window that is not shown yet: not needed
        t0 = time.monotonic()
        tab._busy = True
        if tab.feeder:
            tab.feeder.paused.set()
        tab.set_status("Uploading", "Writing the screen firmware %s" % tag)

        def progress(frac, message):
            state["frac"], state["text"] = frac, message

        def job():
            from . import hid
            with oza.exclusive_link():
                p = hid.find_raw_path()
                if not p:
                    raise F.FlashError("Keyboard not found (USB cable).")
                t = hid_guard.open_transport(p)                  # also closed at exit if the program is killed
                try:
                    return F.flash(t, image, progress, cancel, F.backup_dir())
                finally:
                    hid_guard.close_transport(t)

        def show_step(n):
            for i, m in enumerate(marks):
                m.config(text="\u2713" if i < n else "\u25B6" if i == n else "\u25CB")

        def tick():
            if state["done"]:
                return
            step, frac = self.step_of(state["frac"]), state["frac"]
            if step != state["step"]:
                state["step"] = step
                show_step(step)
                if step == 0:
                    bar.configure(mode="indeterminate")
                    bar.start(12)
                else:
                    bar.stop()
                    bar.configure(mode="determinate")
                if step >= 2:
                    btn.config(state="disabled")                        # no cancelling once the module is being written
            if step > 0:
                bar["value"] = int(frac * 1000)
                percent.set("%d%%" % round(frac * 100))
            else:
                percent.set("")
            e = int(time.monotonic() - t0)
            text.set("%s\n(%d:%02d)" % (state["text"] or text.get().split("\n")[0], e // 60, e % 60))
            top.after(200, tick)
        tick()

        def finished(r, err):
            state["done"] = True
            tab._busy = False
            if tab.feeder:
                tab.feeder.paused.clear()
            bar.stop()
            bar.configure(mode="determinate")
            top.protocol("WM_DELETE_WINDOW", top.destroy)
            if state["close"]:                                                # the user closed the window meanwhile
                tab.set_status("Error" if err else "Done", "Screen update stopped" if err else "Screen firmware %s written" % tag)
                top.destroy()
                return
            btn.config(text="Close", state="normal", command=top.destroy)
            if err:
                bar["value"] = 0
                percent.set("Failed")
                show_step(max(0, state["step"]))
                text.set(str(err))
                tab.set_status("Error", "Screen update failed")
            else:
                bar["value"] = 1000
                percent.set("100%")
                show_step(len(self.STEPS))
                same = "already has" in r                                    # nothing was written: no restart, no theme to send again
                text.set(r if same else "%s\n\nThe screen restarts with the new firmware. Press \"Send theme to screen\" to put your look "
                         "on it again if the screen shows its built-in one." % r)
                tab.set_status("Done", "Screen firmware %s written" % tag)
                if digest:                                                    # the module now holds this file (written, or found identical)
                    settings.update(screen_fw_sha=digest, screen_fw_tag=tag)
                    if hasattr(tab, "show_fw_state"):
                        tab.show_fw_state()
                if "saved in" in r and os.path.isdir(F.backup_dir()):          # a copy of the old firmware was made: show where
                    ttk.Button(frame, text="Open backup folder", command=lambda: self.open_folder(F.backup_dir())).pack(anchor="w", before=btn)
            top.attributes("-topmost", False)
            top.lift()
        self._bg(job, finished)
