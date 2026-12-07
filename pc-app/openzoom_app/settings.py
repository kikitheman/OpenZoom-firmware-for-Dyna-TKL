"""Small per-user settings file (outside the repo)."""
import json
import os


def path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "OpenZoom", "settings.json")


def load() -> dict:
    try:
        with open(path(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save(d: dict):
    try:
        os.makedirs(os.path.dirname(path()), exist_ok=True)
        with open(path(), "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass


def update(**kv):
    """Read-modify-write so independent writers do not clobber each other's keys."""
    d = load()
    d.update(kv)
    save(d)
    return d
