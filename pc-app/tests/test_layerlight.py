"""Lighting per layer: the HID calls (via.py) and the Layers page (layerlight_card.py), against a recording fake of the keyboard."""
import tkinter as tk

import pytest

from openzoom_app import layerlight_card as L, via as V


class Rec(V.Via):
    """Via with a fake keyboard behind custom_get/custom_set: 3 layer entries like zd_layerlight.c keeps."""
    def __init__(self):
        self.ent = {n: [0, 1, 0, 255, 255] for n in (1, 2, 3)}
        self.sent, self.saved = [], False

    def custom_get(self, channel, vid, *extra):
        assert (channel, vid) == (V.CH_TOOL, V.LAYERLIGHT_VALUE_ID)
        return bytes([0, channel, vid, extra[0]] + self.ent[extra[0]])

    def custom_set(self, channel, vid, *vals):
        assert (channel, vid) == (V.CH_TOOL, V.LAYERLIGHT_VALUE_ID)
        self.sent.append(vals)
        self.ent[vals[0]] = list(vals[1:])

    def custom_save(self, channel):
        self.saved = True


def test_set_then_get_round_trips_and_old_firmware_gives_none():
    v = Rec()
    v.layerlight_set(2, {"on": True, "effect": 3, "hue": 120, "sat": 200, "brightness": 90})
    assert v.sent == [(2, 1, 3, 120, 200, 90)]
    got = v.layerlight_get()
    assert got[1] == {"on": True, "effect": 3, "hue": 120, "sat": 200, "brightness": 90} and got[0]["on"] is False and len(got) == 3

    class Old(Rec):
        def custom_get(self, *a):
            raise V.ViaError("unhandled")
    assert Old().layerlight_get() is None


def test_card_reads_edits_sends_and_saves():
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    try:
        from tkinter import ttk

        class Tab:
            via = Rec()

            def _do(self, fn, what):
                return fn()
        tab = Tab()
        nb = ttk.Notebook(root)
        L.build(tab, nb)
        tab.via.ent[3] = [1, 2, 50, 100, 150]
        L.read(tab)
        assert tab.ll_rows[3]["on"].get() is True and tab.ll_rows[3]["effect"].get() == dict(V.EFFECTS)[2] and tab.ll_rows[3]["hue"].get() == 50
        tab.ll_rows[1]["on"].set(True)
        tab.ll_rows[1]["effect"].set(dict(V.EFFECTS)[3])
        tab.ll_rows[1]["hue"].set(300.7)                       # out of range: clamped
        L.send(tab, 1)
        assert tab.via.sent[-1] == (1, 1, 3, 255, 255, 255)
        L.save(tab)
        assert tab.via.saved
    finally:
        root.destroy()
