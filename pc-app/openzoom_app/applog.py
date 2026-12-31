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


# the start of a path of the user's: a drive, the home folder or a data folder
_START = r"""(?:(?<![A-Za-z])[A-Za-z]:\\|(?<![A-Za-z])[A-Za-z]:/(?!/)|\\\\|~[\\/]|(?<![\w.~])/(?:home|Users|root|media|mnt|run/media|tmp)/)"""
_ANY = r"""(?:[^\n"']|'(?=\w))"""                                # an apostrophe inside a word belongs to a name
_CODE = r"\.(?:pyc?|pyd|qml|js|dll|so)\b(?![\\/])"             # the program's own files stay, without the folder it lies in: they say where a fault is
_QUOTED = re.compile(r"""(["'])(%s(?:(?!\1)[^\n])*)\1""" % _START)
_CODE_PATH = re.compile(_START + _ANY + "*?" + _CODE)
_OWN = re.compile(r"(?:openzoom_app|openzoom_qt|_internal|site-packages|PySide6)[\\/].*|[^\\/]*$")
# without quotes: past the last folder of the line, then to the end of the sentence (names may hold spaces, dots and commas)
_PATH = re.compile(_START + _ANY + r"""*?(?=["'\n]|(?:\.\s|\.$|, |: )(?![^\n"]*[\\/])|$)""", re.M)


def _short(m):
    return _OWN.search(m.group(0)).group(0)


def _clean(text):
    """What must not be in a log that gets shared: the user's name (in the home folder), their files' paths and theme names,
    radio addresses and what a web address asks for."""
    home = os.path.expanduser("~")
    if len(home) > 3:
        slashes = home.replace("\\", "/")
        for h in {home, home.replace("\\", "\\\\"), slashes, slashes.replace(" ", "%20")}:     # as it is, in a repr, in a file:/// address
            text = re.sub(re.escape(h) + r"(?![\w-])", "~", text, flags=re.I)
    text = re.sub(r"(https?://[^\s\"'?]+)\?[^\s\"']*", r"\1?<left out>", text)
    text = _QUOTED.sub(lambda m: m.group(1) + (_OWN.search(m.group(2)).group(0) if re.search(_CODE + "$", m.group(2)) else "<path>") + m.group(1), text)
    text = _CODE_PATH.sub(_short, text)
    text = _PATH.sub("<path>", text)
    text = re.sub(r"(Imported|My:) [^\n\"]*", r"\1 <name>", text)
    text = re.sub(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b", "<address>", text)
    return re.sub(r"(?i)(dev_|&|#|_)[0-9a-f]{12}(?![0-9a-f])", r"\1<address>", text)          # as it stands in a device's path


def _now():
    t = time.time()
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)) + ".%03d " % (t * 1000 % 1000)


def _roll(p):
    """A full file becomes the older one. The crash writer keeps the file open, and Windows cannot rename an open file: it lets go meanwhile."""
    global _crash
    try:
        if os.path.getsize(p) <= MAX:
            return
        held = _crash is not None
        if held:
            faulthandler.disable()
            _crash.close()
            _crash = None
        try:
            os.replace(p, p[:-4] + ".1.log")
        finally:
            if held:
                _crash = open(p, "a", encoding="utf-8")
                faulthandler.enable(_crash)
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
        with _lock:
            _roll(p)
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
