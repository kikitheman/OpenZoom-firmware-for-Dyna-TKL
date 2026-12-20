"""The colour sets of the now playing page."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from openzoom_app import nowplaying_colour_sets as D, screentheme as T  # noqa: E402


def test_every_set_has_a_colour_for_every_key_and_classic_is_the_default():
    assert all(len(c) == len(D.KEYS) and all(len(x) == 7 and x[0] == "#" for x in c) for c in D.SETS.values())
    assert all(k in T.DEFAULT_OPTIONS for k in D.KEYS)
    assert D.which(T.DEFAULT_OPTIONS) == "Classic"


def test_a_set_is_recognised_and_a_changed_colour_makes_it_custom():
    o = dict(zip(D.KEYS, D.SETS["Ocean"]))
    assert D.which(o) == "Ocean"
    o["np_c2"] = "#123456"
    assert D.which(o) == "Custom"


def test_every_set_draws_a_page_that_fits():
    for name, colours in D.SETS.items():
        o = {**T.DEFAULT_OPTIONS, **dict(zip(D.KEYS, colours))}
        assert len(T.now_playing_page(o, "Some Artist", "A rather long song name for a small screen")) <= T.PC_PAGE_MAX, name
