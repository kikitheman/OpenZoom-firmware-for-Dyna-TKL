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
    if os.name != "nt":  # Linux distributions block pip in the system Python (PEP 668)
        messagebox.showerror("OpenZoomTKL Toolbox - missing packages",
                             "Install the requirements in a virtual environment:"+BS+"n"+BS+"n"
                             "python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"+BS+"n"+BS+"nSee docs/linux.md.")
        return False
    if not messagebox.askyesno("OpenZoomTKL Toolbox - first run",
                               "Required packages (bleak, pillow) are missing."+BS+"n"
                               "Install them now? (needs internet, takes a minute)"):
        return False
    exe = sys.executable
    if exe.lower().endswith("pythonw.exe"):
        exe = exe[:-11] + "python.exe"
    try:
        r = subprocess.run([exe, "-m", "pip", "install", "bleak>=0.22", "pillow>=10.0", "darkdetect>=0.8", "tkinterdnd2>=0.4"],
                           capture_output=True, text=True, creationflags=0x08000000 if os.name == "nt" else 0)
        ok = r.returncode == 0
        err = (r.stderr or r.stdout)[-800:]
    except Exception as e:
        ok, err = False, str(e)
    if ok:
        messagebox.showinfo("OpenZoomTKL Toolbox", "Installed. Starting the app.")
    else:
        messagebox.showerror("OpenZoomTKL Toolbox - install failed", err)
    return ok and not missing()
