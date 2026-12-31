# SPDX-License-Identifier: GPL-3.0-or-later
"""What the window itself needs: nav (areas and pages by name), reach (what works over the present link) and sync (what the keyboard
would forget, with one Save and one Undo). See docs/ux-redesign.md."""
from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from openzoom_app import applog, settings

AREAS = (("Layout & Keys", (("keymap", "Keymap"), ("macros", "Macros"), ("advanced", "Advanced keys"), ("programs", "Programs"), ("autocorrect", "Auto-correct"), ("lock", "Key lock"))),
         ("Display & Lighting", (("theme", "Screen theme"), ("pages", "Screen pages"), ("gif", "Picture or GIF"), ("lights", "Key lights"), ("sleep", "Brightness and sleep"))),
         ("Performance & Connection", (("connection", "Connection"), ("speed", "Speed"), ("games", "Games"), ("battery", "Battery"), ("health", "Switch health"))),
         ("Firmware & Storage", (("updates", "Updates"), ("backup", "Backup and history"), ("recovery", "Recovery"))),
         ("App Preferences", (("look", "Appearance"), ("startup", "Startup"), ("logs", "Logs and about"))))
# the new window (qml/bench): the same pages in other company
SECTIONS = (("Keys", (("keymap", "Keymap"), ("macros", "Macros"), ("advanced", "Advanced keys"), ("programs", "Programs"), ("autocorrect", "Auto-correct"), ("lock", "Key lock"))),
            ("Lights", (("lights", "Key lights"), ("sleep", "Brightness and sleep"))),
            ("Screen", (("theme", "Theme"), ("pages", "Pages"), ("gif", "Picture or GIF"))),
            ("Games", (("games", "Your games"), ("speed", "Speed"))),
            ("Keyboard", (("connection", "Connection"), ("battery", "Battery"), ("health", "Switch health"), ("updates", "Updates"), ("backup", "Backup and history"), ("recovery", "Recovery"))),
            ("Preferences", (("look", "Appearance"), ("startup", "Startup"), ("logs", "Logs and about"))))
# the words under the keyboard: a page, or a part of one ("lights:keys")
TABS = {"Lights": (("lights:all", "Whole keyboard"), ("lights:keys", "Single keys"), ("lights:layers", "Per layer"), ("sleep", "Brightness and sleep")),
        "Games": (("games", "Your games"), ("games:steer", "Steering"), ("games:pairs", "Key pairs"), ("speed", "Speed"))}
PAGES = [p for _, ps in AREAS for p, _ in ps]
# the pages of the app before version 1.1: their numbers (kept in the settings file) and names
OLD = {0: "gif", 1: "keymap", 2: "pages", 3: "theme", 4: "look"}
ALIASES = {"GIF Upload": "gif", "Keyboard": "keymap", "Screen": "pages", "Screen Theme": "theme", "Settings": "look", "Lighting": "lights:all", "Layers": "lights:layers",
           "Per Key RGB": "lights:keys", "Smart keys": "lock", "SOCD": "games:pairs", "Program profiles": "programs", "Keyboard settings": "speed", "Firmware update": "updates",
           **{t: p for _, ps in AREAS for p, t in ps}}


class Nav(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._page, self._part = "keymap", ""
        self._keep = QTimer(self)               # the settings file is written when the page has arrived, not while it moves
        self._keep.setSingleShot(True)
        self._keep.setInterval(700)
        self._keep.timeout.connect(self.keep)
        if settings.get("start_last_tab"):
            last = settings.load().get("qt_last_page")
            self._page = last if last in PAGES else OLD.get(last if isinstance(last, int) else None, "keymap")

    @Property("QVariantList", constant=True)
    def areas(self):
        return [{"name": n, "pages": [{"key": k, "name": t} for k, t in ps]} for n, ps in AREAS]

    @Property("QStringList", constant=True)
    def pages(self):
        return PAGES

    @Property(str, notify=changed)
    def page(self):
        return self._page

    @Property(str, notify=changed)
    def part(self):
        """A place inside the page: "keys" in "lights:keys"."""
        return self._part

    @Property(int, notify=changed)
    def area(self):
        return next(i for i, (_, ps) in enumerate(AREAS) if self._page in [k for k, _ in ps])

    @Property("QVariantList", constant=True)
    def sections(self):
        """The new window: four sections in the middle, what is needed rarely behind the keyboard's name and behind Preferences."""
        return [{"name": n, "pages": [{"key": k, "name": t} for k, t in ps], "tabs": [{"key": k, "name": t} for k, t in TABS.get(n, ps)]} for n, ps in SECTIONS]

    @Property(int, notify=changed)
    def section(self):
        return next(i for i, (_, ps) in enumerate(SECTIONS) if self._page in [k for k, _ in ps])

    def keep(self):
        self._keep.stop()
        settings.update(qt_last_page=self._page)

    @Slot(str)
    def go(self, name):
        page, _, part = ALIASES.get(name, name).partition(":")
        part = part or {"lights": "all"}.get(page, "")
        if page not in PAGES or (page, part) == (self._page, self._part):
            return
        self._page, self._part = page, part
        applog.write("window", "page %s %s" % (page, part))
        self.changed.emit()
        self._keep.start()


# over which link of the app each thing works: u = USB cable, b = the screen's Bluetooth (docs/ux-redesign.md, section 3)
WORKS = {"keymap": "ub", "lights": "ub", "pairs": "ub", "advanced": "ub", "settings": "ub", "theme": "ub", "pages": "ub", "battery": "ub", "backup": "ub", "macros": "u", "health": "u",
         "lock": "u", "gif": "u", "steering": "u", "updates": "u", "flash": "u", "autocorrect": "u"}
ASK = {"macros": "to read and change macros", "health": "to read the counts", "lock": "to lock from here", "gif": "to send a picture", "steering": "to use steering",
       "updates": "to update", "flash": "to start flash mode", "autocorrect": "to send words to the keyboard"}


class Reach(QObject):
    changed = Signal()

    def __init__(self, kbd, parent=None):
        super().__init__(parent)
        self.kbd = kbd
        kbd.connectionChanged.connect(self.changed)

    @Property(str, notify=changed)
    def link(self):
        return "none" if not self.kbd.connected else "ble" if self.kbd.overRadio else "usb"

    @Property(str, notify=changed)
    def name(self):
        return {"usb": "USB cable", "ble": "Bluetooth, through the screen", "none": "Not connected"}[self.link]

    @Property("QVariantMap", notify=changed)
    def why(self):
        """{thing: ""} when it works now, else what to do."""
        link = self.link
        return {k: "" if link[0] in w and link != "none" else "Plug in the USB cable %s.%s" % (ASK.get(k, "to change this"), " Bluetooth cannot do it." if link == "ble" else "")
                for k, w in WORKS.items()}


class SyncState(QObject):
    """The changes the keyboard would forget (or does not have yet). One bar at the bottom of the window shows them."""
    changed = Signal()

    def __init__(self, kbd, backend=None, parent=None):
        super().__init__(parent)
        self.kbd, self._now = kbd, []
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(1500)
        self._timer.timeout.connect(lambda: self.kbd.keep(auto=True))
        for s in (kbd.connectionChanged, kbd.dataChanged, kbd.macrosChanged, kbd.extrasChanged, kbd.socdChanged, kbd.toolChanged, kbd.perkeyChanged, kbd.edited):
            s.connect(self._look)
        if backend is not None:
            backend.settingChanged.connect(lambda key: self._look() if key == "auto_save" else None)

    def _look(self):
        now = [t for _, t in self.kbd.unsaved()]
        if now and settings.get("auto_save"):
            self._timer.start()
        elif not now:
            self._timer.stop()
        if now != self._now:
            self._now = now
            self.changed.emit()

    @Property("QStringList", notify=changed)
    def waiting(self):
        return self._now

    @Slot()
    def save(self):
        self.kbd.keep()

    @Slot()
    def undo(self):
        self.kbd.forget()


def register(engine, backend, kbd):
    """nav, reach and sync for the QML files -> (nav, reach, sync)"""
    parts = Nav(engine), Reach(kbd, engine), SyncState(kbd, backend, engine)
    for name, o in zip(("nav", "reach", "sync"), parts):
        engine.rootContext().setContextProperty(name, o)
    return parts
