"""Firmware updates for the GPU interface: the keyboard firmware (GitHub release, checksum, then dfu-util) and the screen firmware
(release, checksum, then the write through the keyboard). Same steps and safeguards as the classic app (settings_tab.update_firmware,
screenflash_dialog.py): nothing is downloaded before a first yes, nothing is flashed or written before a second explicit yes
(the panel asks with a held button), the screen session is always ended (screenflash.flash does it in a finally) and the keyboard
handle is always closed (hid_guard). Each step is a stage that the panel shows; the work runs on its own thread and answers by signal.
No tkinter here."""
import glob
import os
import re
import shutil
import sys
import tempfile
import threading
import time
from openzoom_app import applog

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from openzoom_app import backup, hid_guard, oza, screenflash as F, settings, updater as U

SCREEN_STEPS = list(F.STEPS)


def keep_awake(on):
    """Keeps Windows from sleeping while a long write or backup runs (for the calling thread)."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)


def register(engine, backend, kbd):
    """Creates the bridge and exposes it to QML as 'updater'. -> the bridge (keep it alive; call shutdown() when the app quits)."""
    b = UpdateBridge(kbd)
    engine.rootContext().setContextProperty("updater", b)
    backend.updateb = b
    backend.settingChanged.connect(b.setting)
    return b


class UpdateBridge(QObject):
    changed = Signal()
    _back = Signal(object)                 # run a callable on the UI thread

    def __init__(self, kbd=None, parent=None):
        super().__init__(parent)
        self.kbd = kbd
        self._back.connect(lambda fn: fn())
        self.platform = sys.platform       # tests change it
        self.backup_dir = F.backup_dir
        self._busy = False
        self._forget_found = False
        self._pair = ""
        # keyboard card
        self._kb = dict(stage="idle", text="", tag="", note="", digest="", file="")
        self._kb_rel = None
        self._kb_files = None              # (dfu, bin, digest)
        # app card
        self._app = dict(stage="idle", text="", tag="", file="")
        self._app_rel = None
        self._app_path = ""
        # screen card
        self._sc = dict(stage="idle", text="", tag="", note="", digest="", file="", frac=0.0, step=-1, ok=True, saved=False)
        self._sc_rel = None
        self._sc_path = None
        self._sc_restore = ""             # the full backup to write back, when that was asked for
        self._sc_pick = ""                # the file in the picker
        self._sc_cancel = threading.Event()
        self._sc_t0 = 0.0
        self._sc_thread = None
        self._tick = QTimer(self)
        self._tick.setInterval(500)
        self._tick.timeout.connect(self.changed.emit)

    # ------------------------------------------------------------ plumbing
    def _bg(self, fn, done, name="oz-qt-update"):
        """fn on a thread; done(result, error) on the UI thread."""
        def work():
            try:
                r, e = fn(), None
            except Exception as ex:                      # shown to the user
                r, e = None, ex
            self._back.emit(lambda: done(r, e))
        t = threading.Thread(target=work, daemon=True, name=name)
        t.start()
        return t

    def _set(self, card, **kv):
        now = {"kb": self._kb, "sc": self._sc, "app": self._app}[card]
        if "stage" in kv and kv["stage"] != now.get("stage"):
            applog.write("update", "%s: %s %s" % ({"kb": "keyboard", "sc": "screen", "app": "app"}[card], kv["stage"], kv.get("text") or ""))
        now.update(kv)
        self.changed.emit()

    def _set_busy(self, v):
        self._busy = v
        self.changed.emit()
        if not v and self._forget_found:              # after the job has put down what it found
            QTimer.singleShot(0, self._drop_found)

    @Property(bool, notify=changed)
    def busy(self):
        return self._busy

    @Property(bool, notify=changed)
    def windows(self):
        return self.platform == "win32"

    # ------------------------------------------------------------ keyboard firmware card
    @Property(str, notify=changed)
    def kbStage(self):
        return self._kb["stage"]            # idle checking found downloading ready flashing done failed

    @Property(str, notify=changed)
    def kbText(self):
        return self._kb["text"]

    @Property(str, notify=changed)
    def kbTag(self):
        return self._kb["tag"]

    @Property(str, notify=changed)
    def kbDigest(self):
        return self._kb["digest"]

    @Property(str, notify=changed)
    def kbFile(self):
        return self._kb["file"]

    def _fresh_tmp(self, prefix):
        """A new folder for a download; the folders of earlier downloads go."""
        for old in glob.glob(os.path.join(tempfile.gettempdir(), prefix + "*")):
            shutil.rmtree(old, ignore_errors=True)
        return tempfile.mkdtemp(prefix=prefix)

    def _he_board(self):
        """The releases hold firmware for the stock board only. It must not go onto the Hall Effect board."""
        if not getattr(self.kbd, "he_board", False):
            return False
        self._set("kb", stage="failed", text="The keyboard connected last has the Hall Effect board. The releases have no firmware for it yet, so nothing was changed.")
        return True

    @Slot()
    def kbCheck(self):
        """Step 1: look for the newest release. Changes nothing."""
        if self._busy:
            return
        if self.platform != "win32":
            self._set("kb", stage="failed", text="Updating from the app works on Windows only. Use the steps under How to flash (docs/flashing.md).")
            return
        if self._he_board():
            return
        self._kb_rel, self._kb_files = None, None
        self._set_busy(True)
        self._set("kb", stage="checking", text="Looking for the newest release...", tag="", digest="")

        def done(rel, err):
            self._set_busy(False)
            if err:
                self._set("kb", stage="failed", text=str(err))
                return
            try:
                U.find_assets(rel)
            except U.UpdateError as e:
                self._set("kb", stage="failed", text=str(e))
                return
            self._kb_rel = rel
            tag = rel.get("tag_name", "?")
            self._set("kb", stage="found", tag=tag, text="Newest release: %s%s.%s Download it, check its checksum, and then ask before flashing? "
                      "Nothing is changed on the keyboard yet." % (tag, U.beta_mark(rel), U.older_note(rel)))
        self._bg(U.latest_release, done)

    @Slot()
    def kbDownload(self):
        """Step 2 (after the user said yes to the release): download, verify the checksums, unpack. Still changes nothing on the keyboard."""
        if self._busy or self._kb["stage"] != "found" or not self._kb_rel:
            return
        rel, tag = self._kb_rel, self._kb["tag"]
        self._set_busy(True)
        self._set("kb", stage="downloading", text="Downloading %s..." % tag)
        tmp = self._fresh_tmp("openzoom_update_")

        def prog(a, b):
            self._back.emit(lambda: self._set("kb", text="Downloading %s... %d%%" % (tag, 100 * a // b)))

        def done(r, err):
            self._set_busy(False)
            if err:
                self._set("kb", stage="failed", text=str(err))
                return
            self._kb_files = r
            dfu, binp, digest = r
            self._set("kb", stage="ready", digest=digest, file=U.BIN_NAME,
                      text="Downloaded and checked %s. Flash it now? The keyboard switches to flash mode and restarts when done. Keep the USB "
                      "cable connected and do not unplug it until it is finished. A failed flash can leave the keyboard unusable until "
                      "you flash it again from flash mode (DFU)." % tag)
        self._bg(lambda: U.prepare(rel, tmp, prog), done)

    @Slot()
    def kbCancel(self):
        """The user said no at a question: back to the start, nothing was changed."""
        if self._busy:
            return
        self._kb_rel, self._kb_files = None, None
        self._set("kb", stage="idle", text="Update cancelled; nothing was changed.", tag="", digest="")

    @Slot()
    def kbFlash(self):
        """Step 3 (after the explicit confirmation): flash mode if needed, wait for it, flash."""
        if self._busy or self._kb["stage"] != "ready" or not self._kb_files or self._he_board():
            return
        dfu, binp, _ = self._kb_files
        tag = self._kb["tag"]
        kbd = self.kbd
        self._set_busy(True)
        self._set("kb", stage="flashing", text="Checking for flash mode...")
        saved = []
        # flash mode looks the same on every board; without a keyboard seen since the start, the user is asked once more
        unseen = getattr(kbd, "first", None) is None and not getattr(self, "_board_said", False)

        def job():
            present = U.dfu_present(dfu)
            if present and unseen:
                return "confirm"
            if not present:
                via = getattr(kbd, "via", None) if kbd else None
                if not via:
                    raise U.UpdateError("Connect the keyboard with the USB cable first (or put it in flash mode yourself), then try again.")
                self._back.emit(lambda: self._set("kb", text="Saving the keyboard's settings..."))
                try:
                    saved.append(kbd._ex.submit(lambda: backup.save_auto(via, self.backup_dir())).result(timeout=60)[0])
                except Exception as e:
                    raise U.UpdateError("Nothing was flashed, because the settings could not be saved first: %s" % (e or "no answer"))
                self._back.emit(lambda: self._set("kb", text="Settings saved. Entering flash mode..."))
                try:                                       # on the keyboard bridge's own worker: one device call at a time
                    kbd._ex.submit(lambda: via.enter_dfu()).result(timeout=10)
                except Exception as e:
                    raise U.UpdateError("Entering flash mode failed: %s" % e)
                self._back.emit(lambda: kbd._close() or kbd._set_state(False, "Flash mode requested"))
            self._back.emit(lambda: self._set("kb", text="Waiting for flash mode, then flashing..."))
            if not U.wait_dfu(dfu, 25):
                raise U.UpdateError("The keyboard did not show up as 2E3C:DF11. Nothing was flashed. "
                                    "Unplug and re-plug the cable, or enter flash mode by hand, then try again.")
            return U.flash(dfu, binp)

        def done(r, err):
            self._set_busy(False)
            if err:
                self._set("kb", stage="failed", text=str(err))
                return
            if r == "confirm":
                self._board_said = True
                self._set("kb", stage="ready", text="A keyboard is already in flash mode, and the app cannot tell which board it is. The releases are for "
                          "the stock Zoom TKL Dyna only, not the Hall Effect board. Press Flash again if it is the stock board.")
                return
            ok, out = r
            note = ("\nYour settings from before the update are in %s. If something is missing: Backup and history > Restore from a file." % saved[0] if saved
                    else "\nThe settings were not saved first, because the keyboard was already in flash mode.")
            if ok:
                self._set("kb", stage="done", text="Flashed %s. The keyboard restarts now; press Connect on the Connection page if the app does not find it by itself." % tag + note)
            else:
                self._set("kb", stage="failed", text="Flashing did not finish. Keep the keyboard in flash mode and try again "
                          "(or follow How to flash).\n\n" + out[-800:])
        self._bg(job, done, "oz-qt-kbflash")

    # ------------------------------------------------------------ the app itself
    @Slot(str)
    def setting(self, key):
        """Beta releases were switched on or off: what was found before may not be wanted any more."""
        if key == "beta_releases":
            self._forget_found = True
            self._drop_found()

    def _drop_found(self):
        if self._busy or not self._forget_found:
            return                                    # a check or a download is under way: when it ends (_set_busy)
        self._forget_found = False
        self._kb_rel, self._kb_files, self._app_rel = None, None, None
        if self._kb["stage"] in ("found", "ready"):
            self._set("kb", stage="idle", text="", tag="", digest="")
        if self._app["stage"] == "found":
            self._set("app", stage="idle", text="", tag="")
        if self._sc["stage"] in ("found", "ready") and not self._sc_restore:
            self._sc_rel, self._sc_path = None, None
            self._set("sc", stage="idle", text="", tag="", digest="")

    @Property(str, notify=changed)
    def appStage(self):
        return self._app["stage"]           # idle checking found downloading done failed

    @Property(str, notify=changed)
    def appText(self):
        return self._app["text"]

    @Slot()
    def appCheck(self):
        if self._busy:
            return
        self._app_rel = None
        self._set_busy(True)
        self._set("app", stage="checking", text="Looking for the newest release...", tag="")

        def fn():
            rel = U.latest_release()
            return rel, U.find_app(rel)[0]["name"]

        def done(r, err):
            self._set_busy(False)
            if err:
                self._set("app", stage="failed", text=str(err))
                return
            self._app_rel, name = r
            tag, how = r[0].get("tag_name", "?"), U.app_state(r[0])
            says = {"newer": "You have %s.", "same": "You already have it.", "older": "It is older than the one you have (%s)."}[how]
            self._set("app", stage="found", tag=tag, file=name, text="Newest release: %s%s. %s" % (tag, U.beta_mark(r[0]), says % U.__version__ if "%" in says else says))
        self._bg(fn, done)

    def downloads(self):
        from PySide6.QtCore import QStandardPaths
        return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation) or os.path.expanduser("~")

    @Slot()
    def appDownload(self):
        """The new app as a zip in the Downloads folder, checked. The user unpacks and starts it."""
        if self._busy or self._app["stage"] != "found" or not self._app_rel:
            return
        rel, tag = self._app_rel, self._app["tag"]
        self._set_busy(True)
        self._set("app", stage="downloading", text="Downloading %s..." % tag)
        said = [-1]

        def prog(a, b):
            p = 100 * a // b
            if p != said[0]:
                said[0] = p
                self._back.emit(lambda: self._set("app", text="Downloading %s... %d%%" % (tag, p)))

        def done(path, err):
            self._set_busy(False)
            if err:
                self._set("app", stage="failed", text=str(err))
                return
            self._app_path = path
            self._set("app", stage="done", text="Downloaded and checked: %s, in your Downloads folder. Unzip it to a new folder, quit this app and start "
                      "OpenZoomTKLToolbox.exe there. Your settings stay." % os.path.basename(path))
            self.appShow()
        self._bg(lambda: U.fetch_app(rel, self.downloads(), prog), done)

    @Slot()
    def appShow(self):
        """The downloaded file in the file manager."""
        path = self._app_path
        if not path or not os.path.exists(path):
            return
        if sys.platform == "win32":
            import subprocess
            subprocess.Popen('explorer /select,"%s"' % os.path.normpath(path))
        else:
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(path)))

    # ------------------------------------------------------------ screen firmware card
    @Property(str, notify=changed)
    def scStage(self):
        return self._sc["stage"]            # idle checking found downloading ready writing done failed

    @Property(str, notify=changed)
    def scText(self):
        return self._sc["text"]

    @Property(str, notify=changed)
    def scTag(self):
        return self._sc["tag"]

    @Property(str, notify=changed)
    def scDigest(self):
        return self._sc["digest"]

    @Property(str, notify=changed)
    def scFile(self):
        return self._sc["file"]

    @Property(float, notify=changed)
    def scFrac(self):
        return float(self._sc["frac"])

    @Property(int, notify=changed)
    def scStep(self):
        return int(self._sc["step"])

    @Property(bool, notify=changed)
    def scOk(self):
        return bool(self._sc["ok"])

    @Property(bool, notify=changed)
    def scBackupSaved(self):
        return bool(self._sc["saved"])

    @Property(bool, notify=changed)
    def scHands(self):
        """The owner has to take the top half of the keyboard off and put it back on, now."""
        return self._sc["stage"] == "writing" and self._sc["text"].startswith(F.TOP_OFF)

    @Property(int, notify=changed)
    def scLeft(self):
        """Seconds left for that."""
        m = re.search(r"\((\d+) s left\)", self._sc["text"])
        return int(m.group(1)) if m else F.ARM_WAIT_S

    @Property(str, notify=changed)
    def scElapsed(self):
        if self._sc["stage"] != "writing":
            return ""
        e = int(time.monotonic() - self._sc_t0)
        return "%d:%02d" % (e // 60, e % 60)

    @Property("QStringList", constant=True)
    def scSteps(self):
        return SCREEN_STEPS

    @Property(bool, notify=changed)
    def scHasFullBackup(self):
        """A full backup of a screen module is there (cheap look: names only; the file is checked before it is written)."""
        try:
            return any(n.startswith(F.FULL_PREFIX) and n.endswith(".bin") for n in os.listdir(self.backup_dir()))
        except OSError:
            return False

    @Property(str, constant=True)
    def scBackupFolder(self):
        """Where the backups of the original screen firmware are, as the user's file manager shows it."""
        return os.path.normpath(self.backup_dir())

    @Property(bool, notify=changed)
    def scRestoring(self):
        return bool(self._sc_restore)

    @Property(str, notify=changed)
    def scRestorePath(self):
        return self._sc_pick

    @Property(str, constant=True)
    def scBackupUrl(self):
        """The backup folder as a URL, for the file dialog."""
        from PySide6.QtCore import QUrl
        return QUrl.fromLocalFile(self.scBackupFolder).toString()

    @Slot()
    def scRestorePickFile(self):
        """First step of going back to the maker's screen firmware: the user picks the backup file. The newest one in the folder the
        app saves them to is already filled in."""
        if self._busy or self._sc["stage"] == "writing":
            return
        self._sc_restore = ""
        self._sc_pick = F.default_backup(self.backup_dir())
        self._set("sc", stage="restorepick", ok=True, step=-1, tag="", digest="", saved=False,
                  text="Choose the backup file of the original screen firmware." if self._sc_pick else
                  "Choose the backup file of the original screen firmware (a 16 MB file). The app saves it in %s when it first replaces "
                  "that firmware; no backup was found there." % self.scBackupFolder)

    @Slot(str)
    def scRestoreSetPath(self, path):
        """The file the user typed or chose (a file:/// URL from the dialog is fine)."""
        from PySide6.QtCore import QUrl
        path = path.strip().strip('"')
        if path.startswith("file:"):
            path = QUrl(path).toLocalFile()
        self._sc_pick = path
        self.changed.emit()

    @Slot(str)
    def scRestoreAsk(self, path):
        """The user chose the file: check it, then show what will happen; scWrite does it after the confirmation."""
        self.scRestoreSetPath(path)
        path = self._sc_pick
        if self._busy:
            return
        self._set_busy(True)
        self._set("sc", stage="checking", text="Checking the backup...", tag="", digest="", saved=False)

        def done(r, err):
            self._set_busy(False)
            if err:
                self._set("sc", stage="restorepick", ok=False, text=str(err))
                return
            self._sc_restore = path
            self._set("sc", stage="ready", ok=True, file=path, tag="",
                      text="This writes the original screen firmware and its data back from this backup. Your themes, animations and "
                      "pairing key stay.")
        self._bg(lambda: F.read_full_backup(path) and None, done)

    @Property(bool, notify=changed)
    def scCanCancel(self):
        """Cancelling is possible until the module is being written (the step after reading)."""
        return self._sc["stage"] == "writing" and self._sc["step"] < 2 and not self._sc_cancel.is_set()

    @Property(bool, notify=changed)
    def writing(self):
        return self._sc["stage"] == "writing" or self._kb["stage"] == "flashing"

    @Property(str, constant=True)
    def closeWarning(self):
        return ("A firmware write is running (screen module or keyboard); stopping now can leave it unfinished until you write again.")

    @Slot()
    def scCheck(self):
        if self._busy:
            return
        self._sc_rel, self._sc_path, self._sc_restore = None, None, ""
        self._set_busy(True)
        self._set("sc", stage="checking", text="Looking for the newest release...", tag="", digest="", saved=False)

        def fn():
            rel = U.latest_release()
            asset, _ = F.find_screen_assets(rel)
            return rel, asset

        def done(r, err):
            self._set_busy(False)
            if err:
                self._set("sc", stage="failed", ok=False, text=str(err))
                return
            rel, asset = r
            self._sc_rel = rel
            tag = rel.get("tag_name", "?")
            kind = U.beta_mark(rel)
            self._set("sc", stage="found", ok=True, tag=tag, file=asset["name"],
                      text="Newest release: %s%s. File: %s. Download it and check its checksum? "
                      "Nothing is changed on the keyboard or the screen yet." % (tag, kind, asset["name"]))
        self._bg(fn, done)

    @Slot()
    def scDownload(self):
        if self._busy or self._sc["stage"] != "found" or not self._sc_rel:
            return
        rel, tag = self._sc_rel, self._sc["tag"]
        self._set_busy(True)
        self._set("sc", stage="downloading", text="Downloading the screen firmware...")
        work = self._fresh_tmp("openzoom_screen_")

        def prog(a, b):
            self._back.emit(lambda: self._set("sc", text="Downloading the screen firmware... %d%%" % (100 * a // b)))

        def done(r, err):
            self._set_busy(False)
            if err:
                self._set("sc", stage="failed", ok=False, text=str(err))
                return
            path, digest = r
            self._sc_path = path
            self._set("sc", stage="ready", digest=digest,
                      text="Downloaded and checked %s. This replaces the firmware of the screen module. It takes a few minutes; the first time, "
                      "a full backup of the screen is made before that, which takes about an hour." % tag)
        self._bg(lambda: F.prepare(rel, work, prog), done)

    @Slot()
    def scCancelAsk(self):
        """The user said no before anything was written."""
        if self._busy:
            return
        self._sc_rel, self._sc_path, self._sc_restore = None, None, ""
        self._set("sc", stage="idle", text="Screen update cancelled; nothing was changed.", tag="", digest="")

    @Slot()
    def scWrite(self):
        """After the explicit confirmation (the disconnect/reconnect steps were shown): the write itself."""
        restore = self._sc_restore
        if self._busy or self._sc["stage"] != "ready" or not (self._sc_path or restore):
            return
        tag, digest = self._sc["tag"], self._sc["digest"]
        image = b""
        if not restore:
            with open(self._sc_path, "rb") as f:
                image = f.read()
        self._sc_cancel = threading.Event()
        cancel = self._sc_cancel
        self._sc_t0 = time.monotonic()
        self._set_busy(True)
        self._set("sc", stage="writing", ok=True, step=0, frac=0.0, saved=False, text="Connecting to the keyboard...")
        self._tick.start()
        backup = self.backup_dir()

        def progress(frac, message):
            def apply():
                self._set("sc", frac=frac, text=message, step=F.step_of(frac))
            self._back.emit(apply)

        def job():
            with oza.exclusive_link():
                from openzoom_app import hid
                p = hid.find_raw_path()
                if not p:
                    raise F.FlashError("Keyboard not found (USB cable).")
                t = hid_guard.open_transport(p)                  # also closed at exit if the program is killed
                try:
                    keep_awake(True)                             # a full backup takes about an hour
                    if restore:
                        return F.restore(t, restore, progress, cancel)
                    return F.flash(t, image, progress, cancel, backup)
                finally:
                    keep_awake(False)
                    hid_guard.close_transport(t)

        def done(r, err):
            self._tick.stop()
            self._set_busy(False)
            if err:
                self._set("sc", stage="failed", ok=False, text=str(err))
                return
            if restore:
                self._sc_restore = ""
                settings.update(screen_fw_sha="", screen_fw_tag="")
                self._set("sc", stage="done", ok=True, frac=1.0, step=len(SCREEN_STEPS), text=r)
                return
            same = "already has" in r                                          # nothing was written: no restart, no theme to send again
            text = r if same else ("%s\n\nThe screen restarts with the new firmware. Send your theme to the screen again if it shows its "
                                   "built-in one." % r)
            if digest:                                                         # the module now holds this file (written, or found identical)
                settings.update(screen_fw_sha=digest, screen_fw_tag=tag)
            saved = "saved in" in r and os.path.isdir(self.backup_dir())      # a copy of the old firmware was made
            self._set("sc", stage="done", ok=True, frac=1.0, step=len(SCREEN_STEPS), text=text, saved=saved)
        self._sc_thread = self._bg(job, done, "oz-qt-screen-update")

    @Slot()
    def scCancelWrite(self):
        """Stop the running write. The flash code only honours it until the first write to the module."""
        if self._sc["stage"] == "writing" and self._sc["step"] < 2:
            self._sc_cancel.set()
            self.changed.emit()

    @Slot()
    def scReset(self):
        if self._busy:
            return
        self._sc_rel, self._sc_path = None, None
        self._set("sc", stage="idle", text="", tag="", digest="", frac=0.0, step=-1, saved=False, ok=True)

    @Property(str, notify=changed)
    def pairText(self):
        return self._pair

    def _say_pair(self, text):
        self._pair = text
        self.changed.emit()

    @Slot()
    def pairBluetooth(self):
        """Pairs this PC with the screen's radio. The one hold of the keys on the keyboard is the owner's consent."""
        if self._busy:
            return
        self._set_busy(True)
        self._say_pair("Connecting to the keyboard...")

        def job():
            from openzoom_app import ble_provision as P, hid
            with oza.exclusive_link():
                p = hid.find_raw_path()
                if not p:
                    raise P.ProvisionError("Keyboard not found (USB cable).")
                t = hid_guard.open_transport(p)
                try:
                    return P.pair_over_cable(oza.UsbLink(t), P.KeyStore(), lambda s: self._back.emit(lambda: self._say_pair(s)))
                finally:
                    hid_guard.close_transport(t)

        def done(kid, err):
            self._set_busy(False)
            self._say_pair(str(err) if err else "Paired over Bluetooth (key %s)." % kid)
        self._bg(job, done, "oz-qt-pair")

    @Slot()
    def kbReset(self):
        if self._busy:
            return
        self._kb_rel, self._kb_files = None, None
        self._set("kb", stage="idle", text="", tag="", digest="")

    @Slot()
    def openBackupFolder(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        d = self.backup_dir()
        if os.path.isdir(d):
            QDesktopServices.openUrl(QUrl.fromLocalFile(d))

    def shutdown(self, wait=8.0):
        """The app quits while a screen write runs: ask it to stop (it can only until the module is written) and give the worker a
        moment, so that the keyboard's session is ended and the handle closed in its finally blocks."""
        if getattr(self, "_down", False):
            return
        self._down = True
        if self._sc["stage"] == "writing":
            self._sc_cancel.set()
            t = self._sc_thread
            if t is not None:
                t.join(wait)
        self._tick.stop()
