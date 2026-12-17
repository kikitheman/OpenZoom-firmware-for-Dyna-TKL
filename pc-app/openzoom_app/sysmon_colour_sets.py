"""Colour sets of the system monitor page (no tkinter, shared with the GPU interface).
Order of every set: background, row names, numbers, normal, getting high, too high, empty part of the bars."""
KEYS = ("sys_bg", "sys_label", "sys_text", "sys_good", "sys_warn", "sys_bad", "sys_track")
SETS = {"Classic": ("#000000", "#808080", "#ffffff", "#00ff00", "#ffff00", "#ff0000", "#202428"),
        "Ocean": ("#08131f", "#4aa3ff", "#d8f2ff", "#00c8ff", "#ffd24a", "#ff5a6e", "#16293d"),
        "Fire": ("#140600", "#c86a20", "#ffe9c8", "#ff9a20", "#ffe040", "#ff3010", "#2e1608"),
        "Purple": ("#0f0a1f", "#9a7cff", "#f0e6ff", "#b030ff", "#ff60d0", "#ff2050", "#241a40"),
        "Mint": ("#04120e", "#3fbf9a", "#e0ffe8", "#00e0a0", "#e8e060", "#ff6060", "#12302a"),
        "Terminal": ("#000000", "#20a020", "#60ff60", "#40ff40", "#c8ff40", "#ff4040", "#0c2a0c"),
        "Amber": ("#0a0600", "#a07020", "#ffd080", "#ffb000", "#ff7a00", "#ff2a00", "#2a1c04"),
        "Mono": ("#000000", "#707070", "#ffffff", "#d0d0d0", "#ffffff", "#909090", "#202020")}


def which(options: dict) -> str:
    """The name of the set the options match, else "Custom"."""
    now = tuple(str(options.get(k, "")).lower() for k in KEYS)
    return next((n for n, c in SETS.items() if c == now), "Custom")
