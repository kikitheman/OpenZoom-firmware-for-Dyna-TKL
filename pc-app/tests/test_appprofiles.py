from openzoom_app import appprofiles as AP, extras as X

BASE = [[0, 4, 57], [57, 5, 0]]  # KC_A=4, KC_B=5, KC_CAPS=57


class FakeVia:
    def __init__(self):
        self.sent = []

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


def test_engine_off_and_unknown_program_do_nothing():
    via = FakeVia()
    assert not eng(["code.exe"], cfg(False), via).tick()
    assert not eng(["other.exe"], cfg(), via).tick()
    assert via.sent == []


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
