from openzoom_app import appprofiles as AP, hostremap as H


def prof(*rules):
    return {"name": "p", "exe": "x.exe", "rules": [{"src": s, "dst": d} for s, d in rules]}


def test_vk_mapping():
    assert H.vk_of(4) == 0x41 and H.vk_of(0x39) == 0x14  # A, Caps
    assert H.mod_vks(0x0100 | 0x0200) == [0xA2, 0xA0]
    assert H.mod_vks(0x1000 | 0x0100) == [0xA3]


def test_host_rules():
    rules, errs = H.host_rules(prof(("CAPS", "Ctrl+Z"), ("F1", "A"), ("A", "Macro 1"), ("Z", "")))
    assert rules == {0x14: ([0xA2], 0x5A), 0x70: ([], 0x41)} and len(errs) == 2


def test_translator_press_hold_release():
    out = []
    t = H.Translator(lambda vk, d: out.append((vk, d)))
    t.set_rules({0x14: ([0xA2], 0x5A)})
    assert not t.event(0x41, True)  # other key passes
    assert t.event(0x14, True) and out == [(0xA2, True), (0x5A, True)]
    assert t.event(0x14, True) and out[-1] == (0x5A, True) and len(out) == 3  # repeat: key only
    t.set_rules({})  # profile changed while held: release still matches
    assert t.event(0x14, False) and out[-2:] == [(0x5A, False), (0xA2, False)]
    assert not t.event(0x14, False)


def test_engine_uses_host_only_without_usb():
    class Host:
        def __init__(self):
            self.rules = None

        def set_rules(self, r):
            self.rules = r

    class Via:
        def appmap_set(self, e):
            pass

    h, usb = Host(), [False]
    e = AP.Engine(lambda: ((Via(), [[[4]]]) if usb[0] else (None, None)), foreground=lambda: "x.exe", host=h)
    e.cfg = {"enabled": True, "wireless": True, "profiles": [prof(("CAPS", "Ctrl+Z"))]}
    e.tick()
    assert h.rules == {0x14: ([0xA2], 0x5A)}
    usb[0] = True
    e.tick()
    assert h.rules == {}
    usb[0] = False
    e.cfg["wireless"] = False
    e.tick()
    assert h.rules == {}
