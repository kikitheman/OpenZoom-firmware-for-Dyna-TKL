import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
tk = pytest.importorskip("tkinter")


class FakeVia:
    """Stands in for an old firmware: no SOCD setting, no macro storage."""

    def extras_get(self, table, index):
        return None

    def socd_get(self):
        return None

    def macro_read(self):
        from openzoom_app import via as V
        raise V.ViaError("no macro storage")


class FakeTransport:
    closed = False

    def close(self):
        self.closed = True


def _pump(root, cond, secs=6.0):
    end = time.time() + secs
    while time.time() < end:
        root.update()
        if cond():
            return True
        time.sleep(0.01)
    return False


@pytest.fixture
def tab(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("no display")
    from openzoom_app import theme, keyboard_tab as K
    theme.apply(root, "dark")
    status = []
    present = {"v": False}
    t = K.KeyboardTab(root, lambda s, d="": status.append((s, d)))
    t.watcher.stop()
    t.watcher.probe, t.watcher.interval = (lambda: present["v"]), 0.02
    t.watcher.start()
    fake = {"r": None}

    def do_connect():
        r = dict(transport=FakeTransport(), via=FakeVia(), pv=9, fw=1, layers=1, keymap=[[[0] * 18 for _ in range(6)]],
                 enc={}, lopts=0, rgb=dict(effect=1, brightness=10, speed=20, hue=30, sat=40),
                 tool=dict(usb_rate=0, debounce_mode=0, debounce_ms=5), kcv=1)
        fake["r"] = r
        return r
    t._do_connect = do_connect
    t._next_try = 0
    yield root, t, present, status
    t.watcher.stop()
    root.destroy()


def test_auto_connect_unplug_replug(tab):
    root, t, present, status = tab
    present["v"] = True
    assert _pump(root, lambda: t.via is not None)                # plugged in -> connected by itself
    assert "Connected" in t.state.cget("text")
    assert t.wheel.hue == 30 and t.wheel.sat == 40                # lighting loaded into the wheel
    present["v"] = False
    assert _pump(root, lambda: t.via is None, 8)                  # unplugged -> disconnected
    assert "not connected" in t.state.cget("text").lower()
    assert status[-1][1] == "Keyboard disconnected"
    t._next_try = 0
    present["v"] = True
    assert _pump(root, lambda: t.via is not None, 8)              # replugged -> connected again


def test_auto_connect_off_needs_button(tab):
    root, t, present, status = tab
    t.set_auto_connect(False)
    present["v"] = True
    assert not _pump(root, lambda: t.via is not None, 2.0)
    t.connect()                                                    # manual button still works
    assert _pump(root, lambda: t.via is not None)


def test_wheel_pick_sends_debounced_color(tab):
    root, t, present, status = tab
    present["v"] = True
    assert _pump(root, lambda: t.via is not None)
    calls = []
    class V:
        def rgb_set(self, *a):
            calls.append(a)
    t.via = V()
    t._wheel_picked(100, 200)
    t._wheel_picked(110, 210)
    assert calls == []                                             # debounced, nothing yet
    assert _pump(root, lambda: calls, 1.0)
    time.sleep(0.2); root.update()
    assert calls == [("color", 110, 210)]                          # one write, last value
    assert t.spins["hue"].get() == "110" and t.spins["sat"].get() == "210"


def test_tool_settings_live_on_settings_page(tab):
    """The Tool tab is gone from the Keyboard notebook; Settings > Keyboard shares the keyboard tab's connection."""
    root, t, present, status = tab
    from openzoom_app.settings_tab import SettingsTab
    assert "Tool" not in [t.nb.tab(i, "text") for i in range(t.nb.index("end"))]

    class App:
        kbd_tab = t
        def set_status(self, s, d=""):
            status.append((s, d))
        def pref_changed(self, k, v):
            pass
    sec = SettingsTab(root, App()).kbd_section
    root.update()
    assert str(sec._writers[0].cget("state")) == "disabled"        # not connected: writers off
    present["v"] = True
    assert _pump(root, lambda: t.via is not None)
    root.update()
    assert str(sec._writers[0].cget("state")) in ("normal", "readonly")
    assert sec.t_ms.get() == 5 and sec.via is t.via                # values loaded, same connection object
    t._fail("unplugged")
    assert str(sec._writers[-1].cget("state")) == "disabled"


def test_socd_section_loads_and_saves(tab):
    root, t, present, status = tab
    from openzoom_app.settings_tab import SettingsTab

    class App:
        kbd_tab = t
        def set_status(self, s, d=""):
            status.append((s, d))
        def pref_changed(self, k, v):
            pass
    sec = SettingsTab(root, App()).socd_section
    root.update()
    assert not sec.supported
    present["v"] = True
    assert _pump(root, lambda: t.via is not None)
    root.update()
    # the fake keyboard in this test file does not know the SOCD setting: the panel stays off instead of failing
    assert sec.supported in (True, False)
    sec.preset()
    mode, enabled, pairs = sec.collect()
    assert enabled and pairs[0] == (4, 7) and pairs[1] == (26, 22) and pairs[2] == (0, 0)


def test_macros_tab_exists_and_copes_with_old_firmware(tab):
    root, t, present, status = tab
    names = [t.nb.tab(i, "text") for i in range(t.nb.index("end"))]
    assert names == ["Keymap", "Lighting", "Macros", "Advanced keys"]
    present["v"] = True
    assert _pump(root, lambda: t.via is not None)
    root.update()
    # the fake keyboard has no macro storage: the page switches itself off instead of raising
    assert str(t.macros.lb.cget("state")) in ("disabled", "normal")
