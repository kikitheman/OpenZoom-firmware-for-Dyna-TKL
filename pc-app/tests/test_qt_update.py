"""Firmware update flows of the GPU interface (openzoom_qt/updatebridge.py + UpdatePanel.qml). Everything is faked: no network, no
dfu-util, no keyboard, no screen."""
import contextlib
import os
import sys
import time

import pytest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PySide6.QtCore import QByteArray, QUrl                        # noqa: E402
from PySide6.QtGui import QGuiApplication                          # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent     # noqa: E402
from PySide6.QtQuickControls2 import QQuickStyle                   # noqa: E402

from openzoom_app import oza, screenflash as F, settings, updater as U   # noqa: E402
from openzoom_qt import updatebridge as UB                         # noqa: E402
from fakevia import FakeVia                                        # noqa: E402
from test_qt_preview import window                                 # noqa: E402,F401

QML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "openzoom_qt", "qml")
REL = {"tag_name": "v9.9", "prerelease": True, "assets": [
    {"name": "x-windows-flasher.zip", "browser_download_url": "u1"}, {"name": "x-windows-flasher.zip.sha256", "browser_download_url": "u2"},
    {"name": "openzoom_screen_v5.bin", "browser_download_url": "u3"}, {"name": "openzoom_screen_v5.bin.sha256", "browser_download_url": "u4"}]}


@pytest.fixture(scope="module")
def app():
    QQuickStyle.setStyle("Basic")
    yield QGuiApplication.instance() or QGuiApplication(sys.argv)


def pump(app, until=None, seconds=3.0):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.processEvents()
        if until and until():
            return True
        time.sleep(0.005)
    return until() if until else True


class FakeKbd:
    def __init__(self):
        from concurrent.futures import ThreadPoolExecutor
        self._ex = ThreadPoolExecutor(max_workers=1)
        self.calls = []
        self.via = FakeVia()
        self.via.enter_dfu = lambda: self.calls.append("dfu")
        self.closed = 0

    def _close(self):
        self.closed += 1

    def _set_state(self, ok, text):
        self.calls.append(("state", ok))


@pytest.fixture
def ub(app, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    saved = {}
    monkeypatch.setattr(settings, "update", lambda **kv: saved.update(kv))
    monkeypatch.setattr(U, "latest_release", lambda: REL)
    b = UB.UpdateBridge(FakeKbd())
    b.platform = "win32"
    b.backup_dir = lambda: str(tmp_path / "bk")
    b.saved = saved
    yield b
    b.shutdown(1)


def test_keyboard_flow_asks_twice_and_flashes_only_after_the_second_yes(app, ub, monkeypatch):
    log = []
    monkeypatch.setattr(U, "prepare", lambda rel, tmp, prog: (log.append("prepare") or ("dfu.exe", "fw.bin", "ab" * 32)))
    monkeypatch.setattr(U, "dfu_present", lambda d: False)
    monkeypatch.setattr(U, "wait_dfu", lambda d, s=25: True)
    monkeypatch.setattr(U, "flash", lambda d, b: (log.append("flash") or (True, "Download done.")))
    ub.kbFlash()                                     # not ready: refused
    ub.kbDownload()
    assert ub.kbStage == "idle" and log == []
    ub.kbCheck()
    assert pump(app, lambda: ub.kbStage == "found")
    assert "v9.9 (beta, for testing)" in ub.kbText and log == []          # nothing downloaded before the first yes
    ub.kbFlash()
    assert ub.kbStage == "found"                      # cannot jump to flashing
    ub.kbDownload()
    assert pump(app, lambda: ub.kbStage == "ready")
    assert log == ["prepare"] and ub.kbDigest == "ab" * 32      # downloaded, still not flashed
    ub.kbFlash()
    assert pump(app, lambda: ub.kbStage == "done"), ub.kbText
    assert log == ["prepare", "flash"] and ub.kbd.calls[0] == "dfu" and ub.kbd.closed == 1
    saved = [f for f in os.listdir(ub.backup_dir()) if f.startswith("keyboard-settings-")]
    assert len(saved) == 1 and saved[0] in ub.kbText          # the settings were saved before flash mode


def test_no_flash_when_the_settings_cannot_be_saved(app, ub, monkeypatch, tmp_path):
    flashed = []
    monkeypatch.setattr(U, "prepare", lambda *a: ("d", "b", "cd" * 32))
    monkeypatch.setattr(U, "dfu_present", lambda d: False)
    monkeypatch.setattr(U, "flash", lambda d, b: flashed.append(1) or (True, "done"))
    (tmp_path / "file").write_text("")
    ub.backup_dir = lambda: str(tmp_path / "file")            # not a folder
    ub.kbCheck(); pump(app, lambda: ub.kbStage == "found")
    ub.kbDownload(); pump(app, lambda: ub.kbStage == "ready")
    ub.kbFlash()
    assert pump(app, lambda: ub.kbStage == "failed") and "Nothing was flashed" in ub.kbText
    assert flashed == [] and "dfu" not in ub.kbd.calls        # it did not even enter flash mode


def test_the_hall_effect_board_never_gets_the_stock_firmware(app, ub, monkeypatch):
    flashed = []
    monkeypatch.setattr(U, "prepare", lambda *a: ("d", "b", "cd" * 32))
    monkeypatch.setattr(U, "dfu_present", lambda d: True)
    monkeypatch.setattr(U, "flash", lambda d, b: flashed.append(1) or (True, "done"))
    ub.kbCheck(); pump(app, lambda: ub.kbStage == "found")
    ub.kbDownload(); pump(app, lambda: ub.kbStage == "ready")
    ub.kbd.he_board = True                           # connected after the download
    ub.kbFlash()
    assert ub.kbStage == "failed" and "Hall Effect" in ub.kbText and flashed == []
    ub.kbCheck()
    assert ub.kbStage == "failed" and not ub.busy and flashed == []


def test_keyboard_flow_declines_and_errors(app, ub, monkeypatch):
    monkeypatch.setattr(U, "prepare", lambda *a: (_ for _ in ()).throw(U.UpdateError("The downloaded zip does not match its checksum. Nothing was flashed.")))
    flashed = []
    monkeypatch.setattr(U, "flash", lambda d, b: flashed.append(1))
    ub.kbCheck()
    pump(app, lambda: ub.kbStage == "found")
    ub.kbCancel()
    assert ub.kbStage == "idle" and "nothing was changed" in ub.kbText
    ub.kbCheck()
    pump(app, lambda: ub.kbStage == "found")
    ub.kbDownload()
    assert pump(app, lambda: ub.kbStage == "failed") and "checksum" in ub.kbText and flashed == []
    ub.platform = "linux"
    ub.kbCheck()
    assert ub.kbStage == "failed" and "Windows only" in ub.kbText


def test_keyboard_flash_needs_a_connection_or_flash_mode(app, ub, monkeypatch):
    monkeypatch.setattr(U, "prepare", lambda *a: ("d", "b", "cd" * 32))
    monkeypatch.setattr(U, "dfu_present", lambda d: False)
    flashed = []
    monkeypatch.setattr(U, "flash", lambda d, b: flashed.append(1) or (True, "download done"))
    ub.kbd.via = None
    ub.kbCheck(); pump(app, lambda: ub.kbStage == "found")
    ub.kbDownload(); pump(app, lambda: ub.kbStage == "ready")
    ub.kbFlash()
    assert pump(app, lambda: ub.kbStage == "failed") and "Connect the keyboard" in ub.kbText and flashed == []


def test_keyboard_flash_failure_reports_output(app, ub, monkeypatch):
    monkeypatch.setattr(U, "prepare", lambda *a: ("d", "b", "cd" * 32))
    monkeypatch.setattr(U, "dfu_present", lambda d: True)
    monkeypatch.setattr(U, "flash", lambda d, b: (False, "boom"))
    ub.kbCheck(); pump(app, lambda: ub.kbStage == "found")
    ub.kbDownload(); pump(app, lambda: ub.kbStage == "ready")
    ub.kbFlash()                                   # already in flash mode and no keyboard seen: which board?
    assert pump(app, lambda: ub.kbStage == "ready" and "Hall Effect" in ub.kbText)
    ub.kbFlash()
    assert pump(app, lambda: ub.kbStage == "failed") and "boom" in ub.kbText and ub.kbd.calls == []


@pytest.fixture
def screen(ub, monkeypatch, tmp_path):
    img = tmp_path / "s.bin"
    img.write_bytes(b"\x00" * 16)
    opened, closed, order = [], [], []
    monkeypatch.setattr(F, "prepare", lambda rel, work, prog: (str(img), "ef" * 32))

    @contextlib.contextmanager
    def link():
        order.append("lock")
        yield
        order.append("unlock")
    monkeypatch.setattr(oza, "exclusive_link", link)
    from openzoom_app import hid, hid_guard
    monkeypatch.setattr(hid, "find_raw_path", lambda: "fakepath")
    monkeypatch.setattr(hid_guard, "open_transport", lambda p: opened.append(p) or "T")
    monkeypatch.setattr(hid_guard, "close_transport", lambda t: closed.append(t))
    ub.opened, ub.closed, ub.order = opened, closed, order
    return ub


def test_screen_flow_confirm_write_progress_and_cleanup(app, screen, monkeypatch):
    ub = screen
    seen = []

    def fake_flash(t, image, progress, cancel, backup):
        progress(0.0, "Take the top half off")
        progress(0.1, "Reading")
        progress(0.5, "Writing")
        seen.append((t, bytes(image), backup))
        return "Written and read back identical: 3 of 38 blocks. The module's own firmware is saved in x"
    monkeypatch.setattr(F, "flash", fake_flash)
    ub.scWrite()
    assert ub.scStage == "idle" and ub.opened == []             # no write without the earlier steps
    ub.scCheck()
    assert pump(app, lambda: ub.scStage == "found") and "openzoom_screen_v5.bin" in ub.scText
    ub.scWrite()
    assert ub.scStage == "found" and ub.opened == []
    ub.scDownload()
    assert pump(app, lambda: ub.scStage == "ready") and ub.scDigest == "ef" * 32
    assert ub.opened == []                                      # still nothing opened
    ub.scWrite()
    assert pump(app, lambda: ub.scStage == "done")
    assert ub.opened == ["fakepath"] and ub.closed == ["T"] and ub.order == ["lock", "unlock"]
    assert seen[0][1] == b"\x00" * 16
    assert ub.saved == {"screen_fw_sha": "ef" * 32, "screen_fw_tag": "v9.9"}
    assert ub.scStep == 4 and ub.scFrac == 1.0 and "restarts" in ub.scText


def test_screen_write_error_closes_handle_and_does_not_record(app, screen, monkeypatch):
    ub = screen
    monkeypatch.setattr(F, "flash", lambda *a: (_ for _ in ()).throw(F.FlashError("Block 0x01000 could not be written correctly.")))
    ub.scCheck(); pump(app, lambda: ub.scStage == "found")
    ub.scDownload(); pump(app, lambda: ub.scStage == "ready")
    ub.scWrite()
    assert pump(app, lambda: ub.scStage == "failed") and "Block" in ub.scText
    assert ub.closed == ["T"] and ub.saved == {} and not ub.busy


def test_screen_keyboard_not_found_and_cancel_while_waiting(app, screen, monkeypatch):
    ub = screen
    from openzoom_app import hid
    monkeypatch.setattr(hid, "find_raw_path", lambda: None)
    ub.scCheck(); pump(app, lambda: ub.scStage == "found")
    ub.scDownload(); pump(app, lambda: ub.scStage == "ready")
    ub.scWrite()
    assert pump(app, lambda: ub.scStage == "failed") and "Keyboard not found" in ub.scText and ub.opened == []
    # cancel during the wait: the cancel event reaches flash()
    monkeypatch.setattr(hid, "find_raw_path", lambda: "p")
    got = {}

    def waiting(t, image, progress, cancel, backup):
        progress(0.0, "Waiting for the module")
        for _ in range(500):
            if cancel.is_set():
                got["cancelled"] = True
                raise F.Cancelled("Cancelled. Nothing was written.")
            time.sleep(0.01)
    monkeypatch.setattr(F, "flash", waiting)
    ub.scCheck(); pump(app, lambda: ub.scStage == "found")
    ub.scDownload(); pump(app, lambda: ub.scStage == "ready")
    ub.scWrite()
    assert pump(app, lambda: ub.scStep == 0 and ub.scStage == "writing")
    assert ub.scCanCancel and ub.writing
    ub.scCancelWrite()
    assert not ub.scCanCancel
    assert pump(app, lambda: ub.scStage == "failed") and got["cancelled"] and ub.closed[-1] == "T"


def test_no_cancel_once_the_module_is_being_written_and_shutdown_stops_the_write(app, screen, monkeypatch):
    ub = screen
    got = {}

    def long(t, image, progress, cancel, backup):
        progress(0.5, "Writing")
        for _ in range(300):
            if cancel.is_set():
                got["stopped"] = True
                break
            time.sleep(0.01)
        return "Written"
    monkeypatch.setattr(F, "flash", long)
    ub.scCheck(); pump(app, lambda: ub.scStage == "found")
    ub.scDownload(); pump(app, lambda: ub.scStage == "ready")
    ub.scWrite()
    assert pump(app, lambda: ub.scStep == 2)
    assert not ub.scCanCancel
    ub.scCancelWrite()                                          # ignored in the writing step
    ub.shutdown(5)                                              # app quits: asks the work to stop and waits for it
    assert got.get("stopped") and ub.closed == ["T"]


def test_updates_and_recovery_pages_follow_the_stages(app, window):
    """Hold to update shows only after the checks; the steps of the screen firmware show on the page they were started from."""
    win, backend, warnings = window
    ub = backend.updateb

    def walk(o):
        yield o
        for c in o.childItems():
            yield from walk(c)
    shown = lambda name: any(o.objectName() == name and o.isVisible() for o in walk(win.contentItem()))
    texts = lambda: " ".join(str(o.property("text")) for o in walk(win.contentItem()) if o.isVisible() and o.property("text"))
    backend.nav.go("updates")
    pump(app, lambda: shown("kbCheck"))
    assert shown("kbCheck") and not shown("kbFlash")
    ub._set("kb", stage="ready", tag="v9.9", digest="ab" * 32, file=U.BIN_NAME, text="Downloaded and checked v9.9.")
    pump(app, lambda: shown("kbFlash"))
    assert shown("kbFlash")
    ub._set("sc", stage="writing", step=1, frac=0.1, text="Reading the firmware on the module")
    pump(app, lambda: "Cancel the write" in texts())
    assert "Cancel the write" in texts()                           # the page opens the screen's part by itself
    ub._set("sc", stage="writing", step=0, frac=0.0, text="%s (97 s left)" % F.TOP_OFF)
    pump(app, seconds=0.3)
    assert shown("topOff") and "97 s" in texts() and F.TOP_OFF not in texts()       # large, with the time left, and said once
    if os.environ.get("OZ_SHOTS"):
        win.grabWindow().save(os.path.join(os.environ["OZ_SHOTS"], "topoff.png"))
    ub._set("sc", stage="writing", step=1, frac=0.1, text="Reading the firmware on the module")
    pump(app, seconds=0.2)
    assert not shown("topOff")
    backend.nav.go("recovery")
    pump(app, lambda: shown("dfu"))
    pump(app, seconds=0.5)                                         # the page before has gone
    assert "Cancel the write" not in texts()                       # started on the other page
    ub._set("sc", stage="restorepick", step=-1, text="")
    pump(app, seconds=0.3)
    assert "Use this backup" in texts()
    backend.nav.go("updates")
    pump(app, seconds=0.3)
    assert "Use this backup" not in texts()
    assert not warnings


def test_the_app_download_and_the_beta_switch(app, window, monkeypatch, tmp_path):
    win, backend, warnings = window
    ub = backend.updateb
    asked = []
    r = {**REL, "tag_name": "v9.9-beta.1", "assets": REL["assets"] + [{"name": "OpenZoomTKLToolbox-v9.9-beta.1-windows.zip"}, {"name": "OpenZoomTKLToolbox-v9.9-beta.1-windows.zip.sha256"}]}
    monkeypatch.setattr(U, "latest_release", lambda: r)
    monkeypatch.setattr(U, "fetch_app", lambda rel, folder, prog: asked.append(folder) or str(tmp_path / "App.zip"))
    monkeypatch.setattr(ub, "downloads", lambda: "DL")
    backend.nav.go("updates")
    ub.appDownload()                                                # nothing was found yet
    assert asked == []
    ub.appCheck()
    assert pump(app, lambda: ub.appStage == "found") and "(beta, for testing)" in ub.appText and "You have" in ub.appText
    ub.appDownload()
    assert pump(app, lambda: ub.appStage == "done") and asked == ["DL"] and "App.zip" in ub.appText and str(tmp_path) not in ub.appText

    def walk(o):
        yield o
        for c in o.childItems():
            yield from walk(c)
    page = lambda: next((o for o in walk(win.contentItem()) if o.objectName() == "beta" and o.isVisible()), None)
    assert pump(app, page)
    pad = next(o for o in walk(win.contentItem()) if o.property("lead") is not None and "newest app" in str(o.property("lead")))
    pad.setProperty("at", 2)
    pump(app, seconds=0.5)
    assert any(o.objectName() == "appCheck" and o.isVisible() for o in walk(win.contentItem()))
    if os.environ.get("OZ_SHOTS"):
        win.grabWindow().save(os.path.join(os.environ["OZ_SHOTS"], "beta.png"))
    # switching betas off forgets the beta that was found or downloaded for the keyboard
    settings.update(beta_releases=True)
    ub._kb_rel = r
    ub._set("kb", stage="ready", tag="v9.9-beta.1", text="x")
    ub._kb_files = ("d", "b", "c")
    backend.set("beta_releases", False)
    assert ub.kbStage == "idle" and ub._kb_files is None
    # also when it is switched off while the look-up is still under way
    settings.update(beta_releases=True)
    ub._set("app", stage="idle", text="", tag="")
    ub.appCheck()
    backend.set("beta_releases", False)
    assert pump(app, lambda: not ub.busy and ub.appStage == "idle") and ub._app_rel is None
    assert not warnings


def test_the_board_is_asked_for_also_after_a_try_without_a_keyboard(app, ub, monkeypatch):
    """Flash without a keyboard said "connect it or put it in flash mode yourself"; the next try then flashed whatever board that was, unasked."""
    flashed, there = [], []
    monkeypatch.setattr(U, "prepare", lambda *a: ("d", "b", "cd" * 32))
    monkeypatch.setattr(U, "dfu_present", lambda d: bool(there))
    monkeypatch.setattr(U, "wait_dfu", lambda d, s=25: True)
    monkeypatch.setattr(U, "flash", lambda d, b: flashed.append(1) or (True, "done"))
    ub.kbd.via = None
    for _ in range(2):
        ub.kbCheck(); pump(app, lambda: ub.kbStage == "found")
        ub.kbDownload(); pump(app, lambda: ub.kbStage == "ready")
        ub.kbFlash()
        pump(app, lambda: not ub.busy)
        there.append(1)
    assert ub.kbStage == "ready" and "cannot tell which board" in ub.kbText and flashed == []
    ub.kbFlash()
    assert pump(app, lambda: ub.kbStage == "done") and flashed == [1]
