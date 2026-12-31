# SPDX-License-Identifier: GPL-3.0-or-later
"""The app's log file, openzoom.log beside the settings, in full detail: start, every command to the keyboard with its answer and time,
every job and its errors, connections, settings changed, pages opened, uploads, updates, game mode and crashes.
Never what is typed, macro texts, notification texts, radio keys or addresses, which programs run, the user's file paths or what
they named things (hidlog.py, _clean). Two files of at most MAX bytes:
openzoom.log and the older openzoom.1.log."""
import faulthandler
import os
import platform
import re
import sys
import threading
import time
import traceback

from . import __version__, settings

MAX = 5_000_000
_lock = threading.Lock()
_last, _again = "", 0
_crash = None


def path():
    return os.path.join(os.path.dirname(settings.path()), "openzoom.log")


# a path of the user's: from a drive, the home folder or a data folder to the end of the sentence or the line (names may hold spaces)
_PATH = re.compile(r"""(?:(?<![A-Za-z])[A-Za-z]:\\|(?<![A-Za-z])[A-Za-z]:/(?!/)|\\\\|~[\\/]|(?<![\w.~])/(?:home|Users|root|media|mnt|run/media|tmp)/)[^\n"']*?(?=["'\n]|\.\s|\.$|, |: |$)""", re.M)
_CODE = re.compile(r"\.(?:py|pyc|pyd|qml|dll|so)\b")          # the program's own files stay: they say where a fault is


def _clean(text):
    """What must not be in a log that gets shared: the user's name (in the home folder), their files' paths and theme names,
    radio addresses and what a web address asks for."""
    home = os.path.expanduser("~")
    if len(home) > 3:
        text = re.sub(re.escape(home), "~", text, flags=re.I)
    text = re.sub(r"(https?://[^\s\"'?]+)\?[^\s\"']*", r"\1?<left out>", text)
    text = _PATH.sub(lambda m: m.group(0) if _CODE.search(m.group(0)) else "<path>", text)
    text = re.sub(r"(Imported|My:) [^\n\"]*?(?=\.\s|\.$|\"|$)", r"\1 <name>", text, flags=re.M)
    text = re.sub(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b", "<address>", text)
    return re.sub(r"(?i)(dev_|&|#|_)[0-9a-f]{12}(?![0-9a-f])", r"\1<address>", text)          # as it stands in a device's path


def _now():
    t = time.time()
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)) + ".%03d " % (t * 1000 % 1000)


def _roll(p):
    try:
        if os.path.getsize(p) <= MAX or (_crash is not None and os.name == "nt"):      # Windows cannot rename a file that is open
            return
        os.replace(p, p[:-4] + ".1.log")
    except OSError:
        pass


def write(area, text, took=""):
    """One entry. The same one again and again is written once, with a count when something else comes. `took` (a time) is written with
    the first and does not make two entries differ. Never raises."""
    global _last, _again
    try:
        line = "%-9s %s" % (area, _clean(str(text)).strip()[:6000])
        with _lock:
            if line == _last:
                _again += 1
                return
            p, now = path(), _now()
            os.makedirs(os.path.dirname(p), exist_ok=True)
            _roll(p)
            with open(p, "a", encoding="utf-8") as f:
                if _again:
                    f.write(now + "          (the line before, %d more times)\n" % _again)
                thread = threading.current_thread().name
                f.write(now + line.replace("\n", "\n    ") + (" (%s)" % took if took else "") + ("" if thread == "MainThread" else " [%s]" % thread) + "\n")
            _last, _again = line, 0
    except Exception:
        pass


def error(area, e):
    write(area, "".join(traceback.format_exception(type(e), e, e.__traceback__)))


def start():
    """At the start of the app: a new file when the old one is full, and every crash from now on is written down."""
    global _crash
    try:
        p = path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if os.path.exists(p) and os.path.getsize(p) > MAX:
            os.replace(p, p[:-4] + ".1.log")
    except OSError:
        pass
    write("app", "---- start, version %s, %s, %s" % (__version__, platform.platform(), "packaged" if getattr(sys, "frozen", False) else "from source"))
    old, old_thread = sys.excepthook, threading.excepthook

    def hook(kind, e, tb):
        write("ERROR", "".join(traceback.format_exception(kind, e, tb)))
        old(kind, e, tb)

    def thread_hook(a):
        if a.exc_type is not SystemExit:
            write("ERROR", "in %s: %s" % (a.thread.name if a.thread else "a thread", "".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback))))
        if sys.stderr is not None:
            old_thread(a)
    sys.excepthook, threading.excepthook = hook, thread_hook
    try:                                            # a hard crash (a fault in a library): Python writes where it was, straight to the file
        _crash = open(path(), "a", encoding="utf-8")
        faulthandler.enable(_crash)
    except Exception:
        pass
