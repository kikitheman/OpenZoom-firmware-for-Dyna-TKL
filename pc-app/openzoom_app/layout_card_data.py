"""Hit testing of the layout editor (no tkinter; shared with the GPU interface)."""
from . import screentheme as T


def box_of(it):
    """Where a widget is on the screen, about: its own width and height if it has them, else a guess from its text and size."""
    sc = max(1, it["scale"])
    w = it["w"] or max(30, 6 * sc * max(4, len((it["text"] or "").strip()) + (2 if it["type"] in (T.T_TIME, T.T_DATE) else 3)))
    h = it["h"] or 8 * sc + 4
    return it["x"], it["y"], w, h


def pick_at(items, x, y):
    """The widget under the point (screen pixels): the last drawn one that covers it, else the nearest corner within 24 pixels."""
    hit = None
    for it in items:
        bx, by, bw, bh = box_of(it)
        if bx <= x < bx + bw and by <= y < by + bh:
            hit = it
    if hit:
        return hit
    best = min(items, key=lambda it: abs(it["x"] - x) + abs(it["y"] - y), default=None)
    return best if best and abs(best["x"] - x) + abs(best["y"] - y) <= 24 else None
