from openzoom_app import appprofiles as AP, extras as X

BASE = [[0, 4, 57], [57, 5, 0]]  # KC_A=4, KC_B=5, KC_CAPS=57


class FakeVia:
    def __init__(self):
        self.sent = []
        self.rgb = {"effect": 3, "hue": 10, "sat": 200, "brightness": 128, "speed": 90}   # the keyboard's own lighting
        self.rgb_calls, self.saved = [], False

    lent = False
    def light_lend(self, own): self.lent = bool(own); return True
    def light_lent(self): return self.lent

    def rgb_get(self):
        return dict(self.rgb)

    def rgb_set(self, key, *vals):
        self.rgb_calls.append((key, vals))
        if key == "color":
            self.rgb["hue"], self.rgb["sat"] = vals
        else:
            self.rgb[key] = vals[0]

    def rgb_save(self):
        self.saved = True

    def appmap_set(self, e):
        self.sent.append(list(e))


def eng(exe, cfg, via):
    e = AP.Engine(lambda: (via, [BASE]), foreground=lambda: exe[0])
    e.cfg = cfg
    return e


def cfg(enabled=True):
    return {"enabled": enabled, "profiles": [{"name": "x", "exe": "code.exe", "rules": [{"src": "CAPS", "dst": "Ctrl+Z"}]}]}


def test_rule_entries_finds_all_positions():
    out = AP.rule_entries({"src": "CAPS", "dst": "Ctrl+Z"}, BASE)
    assert [(r, c) for r, c, _ in out] == [(0, 2), (1, 0)]
    assert out[0][2] == X.parse_code("Ctrl+Z")


def test_rule_errors():
    for bad in ({"src": "", "dst": "A"}, {"src": "CAPS", "dst": ""}, {"src": "CAPS", "dst": "Macro 1"}, {"src": "Z", "dst": "A"}):
        try:
            AP.rule_entries(bad, BASE)
        except X.ExtrasError:
            continue
        raise AssertionError(bad)


def test_engine_sends_on_change_only():
    via, exe = FakeVia(), ["code.exe"]
    e = eng(exe, cfg(), via)
    assert e.tick() and len(via.sent[0]) == 2
    assert not e.tick()
    exe[0] = "other.exe"
    assert e.tick() and via.sent[-1] == []
    assert not e.tick()


def test_engine_off_and_unknown_program_only_clear():
    for exe, c in (("code.exe", cfg(False)), ("other.exe", cfg())):
        via = FakeVia()
        e = eng([exe], c, via)
        assert not e.tick() and not e.tick()
        assert via.sent == [[]]                  # once: an app that was ended may have left replacements behind


def test_engine_keeps_state_when_nothing_readable():
    via, exe = FakeVia(), ["code.exe"]
    e = eng(exe, cfg(), via)
    e.tick()
    exe[0] = ""
    assert not e.tick() and len(via.sent) == 1


def test_resend_after_reconnect():
    via, exe = FakeVia(), ["code.exe"]
    e = eng(exe, cfg(), via)
    e.tick()
    e.reset()
    assert e.tick() and len(via.sent) == 2


LIGHT = {"on": True, "effect": 1, "hue": 120, "sat": 255, "brightness": 200}


def test_a_programs_lighting_is_set_and_the_keyboards_own_comes_back():
    via, exe = FakeVia(), ["code.exe"]
    c = cfg()
    c["profiles"][0]["light"] = AP.clean_light(LIGHT)
    e = eng(exe, c, via)
    own = dict(via.rgb)
    e.tick()
    assert (via.rgb["effect"], via.rgb["hue"], via.rgb["brightness"]) == (1, 120, 200)
    n = len(via.rgb_calls)
    e.tick()
    assert len(via.rgb_calls) == n                       # nothing is sent again while nothing changed
    exe[0] = "other.exe"
    e.tick()
    assert via.rgb == own and not via.saved              # the program left: own lighting back; never written to the keyboard's memory
    e.tick()
    assert via.rgb == own


def test_lighting_switches_between_two_programs_and_keeps_the_original():
    via, exe = FakeVia(), ["a.exe"]
    a, b = AP.clean_light(LIGHT), AP.clean_light(dict(LIGHT, hue=30, effect=2))
    c = {"enabled": True, "profiles": [{"name": "a", "exe": "a.exe", "rules": [], "light": a}, {"name": "b", "exe": "b.exe", "rules": [], "light": b}]}
    e = eng(exe, c, via)
    own = dict(via.rgb)
    e.tick()
    exe[0] = "b.exe"
    e.tick()
    assert via.rgb["hue"] == 30 and via.rgb["effect"] == 2
    exe[0] = "c.exe"
    e.tick()
    assert via.rgb == own                                # not the first program's lighting: the keyboard's own


def test_a_profile_without_lighting_leaves_it_alone_and_switching_it_off_restores():
    via, exe = FakeVia(), ["code.exe"]
    e = eng(exe, cfg(), via)
    e.tick()
    assert via.rgb_calls == []                           # no lighting in the profile: nothing touched
    c = cfg()
    c["profiles"][0]["light"] = AP.clean_light(LIGHT)
    e.cfg = c
    e.tick()
    assert via.rgb["hue"] == 120
    c["profiles"][0]["light"]["on"] = False
    e.tick()
    assert via.rgb["hue"] == 10


def test_stopping_gives_the_own_lighting_back_and_bad_values_are_cleaned():
    via, exe = FakeVia(), ["code.exe"]
    c = cfg()
    c["profiles"][0]["light"] = AP.clean_light(LIGHT)
    e = eng(exe, c, via)
    e.tick()
    e.sync_light(via, None)                              # what the app does when it quits
    assert via.rgb["hue"] == 10 and via.rgb["effect"] == 3
    d = AP.clean_light({"on": 1, "effect": 99, "hue": 999, "sat": "x", "brightness": -5})
    assert d == {"on": True, "effect": 1, "hue": 255, "sat": 255, "brightness": 0}
