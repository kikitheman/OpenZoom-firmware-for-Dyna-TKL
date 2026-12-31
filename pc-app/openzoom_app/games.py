# SPDX-License-Identifier: GPL-3.0-or-later
"""Game mode by itself: is the program in front a game, and what does the keyboard do for it (game mode, SOCD, steering)?

The user's own list comes first. For everything else two hints are used, both on this PC only: the list of games Windows keeps for
its Game Bar, and the folders of the game shops. The keyboard keeps the choice in RAM (zd_game.c), nothing is written to its memory."""
from . import applog
import ntpath
import os
import time

from . import settings
from .appprofiles import foreground_path

SOCD = ("own", "on", "off")                     # the index is what the firmware takes
SOCD_NAMES = {"own": "The keyboard's own setting", "on": "On in this game", "off": "Off in this game"}
FOLDERS = ("\\steamapps\\common\\", "\\epic games\\", "\\riot games\\", "\\gog galaxy\\games\\", "\\gog games\\", "\\ubisoft game launcher\\games\\",
           "\\ea games\\", "\\origin games\\", "\\xboxgames\\", "\\battle.net games\\", "\\rockstar games\\")
NOT_FOLDERS = ("\\launcher\\", "\\riot client\\", "\\steamapps\\common\\steamvr\\", "\\steamapps\\common\\wallpaper_engine\\", "\\steamapps\\common\\blender\\")
NOT_GAMES = {"obs64.exe", "soundpad.exe", "livesplit.exe", "unitycrashhandler64.exe", "crashreportclient.exe"}
# Games whose rules forbid SOCD help. Counter-Strike 2 removes players from official matches for it (Valve, August 2024).
PRESETS = {"cs2.exe": {"socd": "off"}}
KEY_FIELDS = ("left", "right", "gas", "brake", "precise", "full")
# The firmware's own defaults (zd_steer.c), and two settings only the app knows: turn less at high speed, down to `fast` percent.
STEER_DEFAULT = {"pad": 0, "left": 4, "right": 7, "gas": 26, "brake": 22, "precise": 225, "full": 224, "turn": 25, "back": 15, "catch": 10, "pedal": 10,
                 "max": 100, "precise_max": 50, "curve": 50, "skip": 0, "skip_pedal": 0, "buttons": [44, 8, 20, 21, 9, 6, 43, 41, 0, 0, 82, 81, 80, 79]}
SPEED_DEFAULT = {"speed": False, "fast": 40}
_RANGE = {**dict.fromkeys(("turn", "back", "catch", "pedal"), (1, 200)), "max": (10, 100), "precise_max": (10, 100), "curve": (0, 100),
          "skip": (0, 50), "skip_pedal": (0, 50), "fast": (10, 100)}


def clean_number(key, v):
    lo, hi = _RANGE[key]
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return {**STEER_DEFAULT, **SPEED_DEFAULT}[key]


def clean_steer(d):
    """A game's own steering settings; what is missing or wrong becomes the default. Each key has one job."""
    out, used = {"pad": 1, "speed": bool(d.get("speed"))}, set()

    def take(v):
        v = v if isinstance(v, int) and 4 <= v <= 231 and v not in used else 0
        used.add(v)
        return v
    for k in KEY_FIELDS:
        out[k] = take(d.get(k, STEER_DEFAULT[k]))
    if not out["left"] or not out["right"]:
        used.clear()
        out.update({k: take(STEER_DEFAULT[k]) for k in KEY_FIELDS})
    b = d.get("buttons")
    b = b if isinstance(b, list) and len(b) == len(STEER_DEFAULT["buttons"]) else STEER_DEFAULT["buttons"]
    out["buttons"] = [take(v) for v in b]
    out.update({k: clean_number(k, d.get(k, {**STEER_DEFAULT, **SPEED_DEFAULT}[k])) for k in _RANGE})
    return out


def clean(d):
    """One entry of the list."""
    exe = ntpath.basename(str(d.get("exe", "")).strip().lower())
    s = d.get("socd")
    return {"exe": exe, "game": d.get("game", True) is not False, "socd": s if s in SOCD else "own", "steer": bool(d.get("steer")),
            "set": clean_steer(d["set"]) if isinstance(d.get("set"), dict) else None}     # None = the keyboard's own steering settings


def load():
    d = settings.load().get("games")
    d = d if isinstance(d, dict) else {}
    seen, out = set(), []
    for g in d.get("list", []) if isinstance(d.get("list"), list) else []:
        g = clean(g) if isinstance(g, dict) else {"exe": ""}
        if g["exe"] and g["exe"] not in seen:
            seen.add(g["exe"])
            out.append(g)
    return {"auto": d.get("auto", False) is True, "find": d.get("find", True) is not False, "list": out,
            "speed": bool(d.get("speed")), "fast": clean_number("fast", d.get("fast", SPEED_DEFAULT["fast"]))}


def save(cfg):
    settings.update(games=cfg)


def new_entry(exe):
    exe = ntpath.basename(exe.strip().lower())
    return clean({"exe": exe, **PRESETS.get(exe, {})})


def windows_games():
    """Full paths (lower case) of the programs Windows itself takes for games. Empty elsewhere."""
    out = set()
    if os.name != "nt":
        return out
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore\Children") as top:
            for i in range(winreg.QueryInfoKey(top)[0]):
                try:
                    with winreg.OpenKey(top, winreg.EnumKey(top, i)) as k:
                        out.add(str(winreg.QueryValueEx(k, "MatchedExeFullPath")[0]).lower())
                except OSError:
                    continue
    except OSError:
        pass
    return out


class Finder:
    """Is this program a game? Reads Windows' list again every few minutes."""

    def __init__(self, listed=windows_games, clock=time.monotonic):
        self.listed, self.clock = listed, clock
        self.at, self.paths = None, set()

    def __call__(self, path):
        exe = ntpath.basename(path)
        if exe in NOT_GAMES or any(f in path for f in NOT_FOLDERS):
            return False
        if exe in PRESETS or any(f in path for f in FOLDERS):
            return True
        if self.at is None or self.clock() - self.at > 180:
            self.at, self.paths = self.clock(), self.listed()
        return path in self.paths


OFF = (False, 0, False)


class Engine:
    """Polls the program in front and tells the keyboard when that changes. get_via() -> Via or None."""

    def __init__(self, get_via, foreground=foreground_path, finder=None):
        self.get_via, self.foreground = get_via, foreground
        self.finder = finder or Finder()
        self.cfg = load()
        self.applied = None        # last sent, None = the keyboard may hold anything
        self.supported = None      # None = not asked yet
        self.testing = False       # the steering test in the app: as if a game with steering were in front
        self.test_set = None       # with these settings
        self.applied_set = None    # the settings the keyboard has for the game in front (None = its own)
        self.current, self.found = "", False

    def reset(self):
        self.applied = self.supported = None

    def entry(self, path):
        exe = ntpath.basename(path)
        for g in self.cfg["list"]:
            if g["exe"] == exe:
                return g, False
        return (new_entry(exe), True) if exe and self.cfg["find"] and self.finder(path) else (None, False)

    def wanted(self, path):
        g, self.found = self.entry(path) if self.cfg["auto"] else (None, False)
        want = (g["game"], SOCD.index(g["socd"]), g["steer"]) if g else OFF
        if self.testing:
            return (want[0], want[1], True), self.test_set
        return want, g["set"] if g and g["steer"] else None

    def speed(self):
        """The angle percent for high speed while steering is on for the game in front and that is wanted, else None."""
        if self.testing or not self.applied or not self.applied[2]:
            return None
        s = self.applied_set or self.cfg
        return s["fast"] if s["speed"] else None

    def tick(self):
        """One poll. True when something was sent."""
        path = self.foreground() if self.cfg["auto"] else ""
        if path or not self.cfg["auto"]:
            self.current = ntpath.basename(path)
        elif self.applied is not None and not self.testing:
            return False                # nothing readable in front (lock screen): keep what is set
        want, setup = self.wanted(path)
        via = self.get_via()
        if via is None:
            self.applied = self.supported = None
            return False
        if (want == self.applied and setup == self.applied_set) or self.supported is False:
            return False
        if self.supported is None:
            self.supported = via.game_get() is not None
            if not self.supported:
                return False
        try:
            if setup is None and (self.applied is None or self.applied_set is not None):
                via.steer_own()
            elif setup is not None and (self.applied is None or setup != self.applied_set):
                via.steer_set(setup, game=True)
            if want != self.applied:
                via.game_set(*want)
                applog.write("games", "game mode %s, steering %s%s" % ("on" if want[0] else "off", "on" if want[2] else "off", ", a game was found by itself" if self.found else ""))
        except Exception as e:
            applog.write("games", "the keyboard did not take the game mode: %r" % (e,))
            self.applied = None
            return False
        self.applied, self.applied_set = want, setup
        return True
