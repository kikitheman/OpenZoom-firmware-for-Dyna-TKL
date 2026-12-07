"""First-run helper: install missing requirements with a message window."""
import importlib.util
import os
import subprocess
import sys

REQS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "requirements.txt")


def missing():
    return [m for m in ("bleak", "PIL", "darkdetect", "tkinterdnd2") if importlib.util.find_spec(m) is None]


def ensure():
    if not missing():
        return True
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    if not messagebox.askyesno("OpenZoom - first run",
                               "Required packages (bleak, pillow) are missing.\n"
                               "Install them now? (needs internet, takes a minute)"):
        return False
    exe = sys.executable
    if exe.lower().endswith("pythonw.exe"):
        exe = exe[:-11] + "python.exe"
    try:
        r = subprocess.run([exe, "-m", "pip", "install", "bleak>=0.22", "pillow>=10.0", "darkdetect>=0.8", "tkinterdnd2>=0.4"],
                           capture_output=True, text=True, creationflags=0x08000000)  # CREATE_NO_WINDOW (Windows process flag)
        ok = r.returncode == 0
        err = (r.stderr or r.stdout)[-800:]
    except Exception as e:
        ok, err = False, str(e)
    if ok:
        messagebox.showinfo("OpenZoom", "Installed. Starting the app.")
    else:
        messagebox.showerror("OpenZoom - install failed", err)
    return ok and not missing()
