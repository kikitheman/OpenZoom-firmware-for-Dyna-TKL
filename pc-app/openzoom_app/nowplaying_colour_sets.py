"""Colour sets of the now playing page (no tkinter, shared with the GPU interface).
Order of every set: artist, song name, elapsed time, time bar, time left, empty part of the bar, background."""
KEYS = ("np_c1", "np_c2", "np_c3", "np_c4", "np_c5", "np_c6", "np_bg")
SETS = {"Classic": ("#00ffff", "#ffffff", "#ffffff", "#00ff00", "#ffffff", "#202428", "#000000"),
        "Ocean": ("#4aa3ff", "#d8f2ff", "#9ad8ff", "#00c8ff", "#9ad8ff", "#16293d", "#08131f"),
        "Fire": ("#ff9a20", "#ffe9c8", "#ffd0a0", "#ff6a10", "#ffd0a0", "#2e1608", "#140600"),
        "Purple": ("#b890ff", "#f0e6ff", "#d0b8ff", "#b030ff", "#d0b8ff", "#241a40", "#0f0a1f"),
        "Mint": ("#3fe0b0", "#e0ffe8", "#a0f0d0", "#00e0a0", "#a0f0d0", "#12302a", "#04120e"),
        "Terminal": ("#40ff40", "#a0ffa0", "#60ff60", "#20c020", "#60ff60", "#0c2a0c", "#000000"),
        "Amber": ("#ffb000", "#ffd080", "#e0a040", "#ff7a00", "#e0a040", "#2a1c04", "#0a0600"),
        "Mono": ("#d0d0d0", "#ffffff", "#b0b0b0", "#ffffff", "#b0b0b0", "#202020", "#000000")}


def which(options: dict) -> str:
    """The name of the set the options match, else "Custom"."""
    now = tuple(str(options.get(k, "")).lower() for k in KEYS)
    return next((n for n, c in SETS.items() if c == now), "Custom")
