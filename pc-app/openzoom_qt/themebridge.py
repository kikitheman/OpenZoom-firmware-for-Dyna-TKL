"""Theme page backend for the GPU interface: the same options, rendering and upload code as the tkinter Theme tab
(screentheme, oza), none of its widgets. The preview picture is served to QML by an image provider."""
from openzoom_app import applog
import threading
import time
from pathlib import Path

from PySide6.QtCore import QObject, Property, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from openzoom_app import hid_guard
from openzoom_app import layout_card_data as layout_card, designkit, designs, extras_card, oza, screenbright, screenextras as X, screenfeed, screentheme as T, settings   # designs: fills designkit.DESIGNS, the picture themes of the list
from openzoom_app import private_themes, sysfont

CONN = {"USB": 5, "2.4G": 4, "Bluetooth 1": 1, "Bluetooth 2": 2, "Bluetooth 3": 3, "None": 0}
TEXT_SIZES = ["Small", "Medium", "Large"]
DATE_FORMATS = ["2026-12-14", "14.12.2026", "12/14/2026", "14 DEC"]
QUALITY = [("Smooth (4 bits, larger)", 4), ("Medium (2 bits)", 2), ("Sharp (1 bit, smallest)", 1)]
SYS_FONTS = [("Ubuntu (default)", ""), ("Each look's own font", "own"), ("Old pixel letters", "pixel")]
NOTHING = "Nothing"
NOTIF_SHOW = {"App names only": T.NOTIF_APP, "App and sender": T.NOTIF_SENDER, "App, sender and message": T.NOTIF_MESSAGE}
COLOURS = [("bg", "Background"), ("clock", "Clock"), ("accent", "Connection"), ("text", "Battery and text"),
           ("dim", "Layer, system, date"), ("caps", "Caps Lock badge"), ("charging", "Charging"), ("low", "Low battery")]
EXTRA_COLOURS = [("back_c1", "Background colour 1"), ("back_c2", "Background colour 2"), ("clock_alt", "Clock pulse colour"),
                 ("bars_c1", "Edge bars colour 1"), ("bars_c2", "Edge bars colour 2")]
SAMPLE = {"cpu_temp": 58, "gpu_temp": 71, "cpu_load": 34, "gpu_load": 82, "ram_pct": 61, "vram_pct": 47,
          "cpu_fan": 1180, "gpu_fan": 1650, "net_down": 124, "net_up": 18, "ping": 23, "disk_pct": 72,
          "wx_temp": 4, "wx_hi": 6, "wx_lo": 1, "wx_hum": 78, "wx_wind": 14, "wx_code": 4, "notif_count": 3, "media_pos": 83, "media_left": -148, "media_progress": 36, "wpm": 72, "keys": 8412}
EXAMPLE = [("Mail", "Anna", "Lunch at noon tomorrow? The place by the river has a table for four."), ("Chat", "Ben", "Build is green"), ("Mail", "Clara", "Thanks!")]
BANDS = (107, 178, 234, 204, 158, 188, 140, 168, 122, 92, 132, 102, 71, 87, 51, 33)


MILLED = "Milled (built in)"                                # the clock in the screen firmware (mill.h): shown while no theme is stored
METALS = {n: Path(__file__).parent / "qml/bench/looks" / ("milled-%s.png" % m) for n, m in ((1, "silver"), (2, "gunmetal"))}      # by the look of the pages
SEND_AGAIN = "System information follows the look now. Send the theme to the screen once more: the old page is part of it."


class PreviewProvider(QQuickImageProvider):
    def __init__(self, bridge):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._b = bridge

    def requestImage(self, id, size, requested):
        img = self._b.image or QImage(640, 344, QImage.Format.Format_RGB32)
        if self._b.image is None:
            img.fill(0xFF13161C)
        size.setWidth(img.width()), size.setHeight(img.height())
        return img


class ThemeBridge(QObject):
    optionsChanged = Signal()
    previewChanged = Signal()
    frameChanged = Signal()                # a new picture only: a playing preview draws 20 a second, the words around it stay
    _drawn = Signal(object)
    busyChanged = Signal()
    progress = Signal(float)
    finished = Signal(bool, str)
    extrasChanged = Signal()
    layoutChanged = Signal()
    playChanged = Signal()
    fwChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        saved = settings.load().get("screen_theme")
        if saved and "opt_ver" not in saved:
            saved.pop("x_media", None)
        self.o = T.options(**{k: v for k, v in (saved or {}).items() if k in T.DEFAULT_OPTIONS})
        if saved and "x_sys_look" not in saved and T.own_page_to_look(self.o):      # settings from before the looks
            self._xmsg = SEND_AGAIN
        self._preset = "Classic" if not saved else "Custom"
        if self.o["x_theme"] == MILLED or self.o["x_theme"] in private_themes.names():
            self._preset = self.o["x_theme"]
        self.state = {"battery": 87, "charging": False, "caps": False, "conn": "USB", "page": "Status page"}
        self.image = None
        self._img = None
        self._rev = 0
        self._size = ""
        self._pages = ["Status page"]
        self._own_pages = 1                              # how many of them are the theme's
        self._busy = False
        self._cache = {}
        self._msg = "Needs the USB cable and the OpenZoom screen firmware (v5)."
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self.refresh)
        QTimer.singleShot(1500, self._autostart)      # like the classic app: what was left on keeps running after a restart
        self.refresh()

    # ---- options
    @Slot(str, result="QVariant")
    def get(self, key):
        if key in private_themes.LOOK and self._preset.startswith(private_themes.PREFIXES):   # an imported theme: yours, or its own
            changed = self.o["x_look"].get(self._preset, {})
            if key in changed:
                return changed[key]
            try:
                was = self._mine_value(key, private_themes.look_of)
            except T.ThemeError:
                was = None
            return self.o.get(key) if was is None else was
        if key in private_themes.SWITCHES and self._preset.startswith(private_themes.PREFIXES) and key not in self.o["x_items"]:
            try:
                return self._mine_value(key, private_themes.has)      # an imported theme: what it holds
            except T.ThemeError:
                pass
        return self.o.get(key)

    _mine = None

    def _mine_img(self):
        """The file of the "My: ..." theme in use, read again only when the file changed: every option row asks at each change
        (about 90 rows), and reading and checking the file each time made editing such a theme slow. Raises T.ThemeError."""
        name = self._preset
        try:
            st = private_themes.path_of(name).stat()
            sig = (name, st.st_mtime_ns, st.st_size)
        except (OSError, ValueError):
            sig = None
        if sig is None or self._mine is None or self._mine["sig"] != sig:
            self._mine = None
            img = private_themes.load(name)
            self._mine = {"sig": sig, "img": img, "values": {}}
        return self._mine["img"]

    def _mine_value(self, key, fn):
        img = self._mine_img()
        values = self._mine["values"]
        if (fn, key) not in values:
            values[(fn, key)] = fn(img, key)
        return values[(fn, key)]

    @Slot(str, "QVariant")
    def set(self, key, value):
        cur = self.o.get(key)
        if isinstance(cur, bool):
            value = bool(value)
        elif isinstance(cur, int):
            try:
                value = int(round(float(value)))
            except (TypeError, ValueError):
                return
            if key == "bp_menu":
                value = 1 if value else 0
            elif key == "bp_icons":
                value = max(0, min(4, value))
            elif key == "bp_look":
                value = max(0, min(2, value))
            elif key == "clock_scale":
                value = max(1, min(8, value))
            elif key.endswith("_font_px"):
                value = max(8, min(64, value))
        elif isinstance(cur, str):
            value = str(value)
        if key.endswith(("_c1", "_c2", "_alt")) or key.startswith("sys_") or key in dict(COLOURS):
            if not (isinstance(value, str) and len(value) == 7 and value[0] == "#"):
                return
            try:
                int(value[1:], 16)
            except ValueError:
                return
        mine = self._preset.startswith(private_themes.PREFIXES)
        milled = self._preset == MILLED
        beside = key in ("live_feed", "feed_host") or key.startswith(("bp_", "x_", "toast_", "sp_", "np_", "nt_", "sys_"))   # not the file's own look
        if milled and not beside:
            self._say("Milled is part of the screen firmware: only its metal can be chosen.")
            self.optionsChanged.emit()
            return
        if mine and not beside and key not in private_themes.SWITCHES:
            if key not in private_themes.LOOK:
                self._say("This setting cannot be changed in \"%s\", a finished theme file." % self._preset)
            else:                                                             # kept for this theme only
                mine_now = {**self.o["x_look"].get(self._preset, {}), key: value}
                self.o["x_look"] = {**self.o["x_look"], self._preset: mine_now}
            self.optionsChanged.emit()
            self._timer.start()
            self._hooks(key)
            return
        self.o[key] = value
        if key == "bp_look" and T.own_page_to_look(self.o):
            self._say(SEND_AGAIN)
        if key in private_themes.SWITCHES:
            self.o["x_items"] = {**self.o["x_items"], key: value}
        if self._preset != "Custom" and not mine and not milled and key not in ("bp_menu", "bp_icons", "bp_look"):        # these are not part of a theme
            self._preset, self.o["x_theme"] = "Custom", ""
        self.optionsChanged.emit()
        self._timer.start()
        self._hooks(key)

    @Property("QStringList", notify=optionsChanged)
    def presetNames(self):
        return [MILLED] + sorted({*designkit.DESIGNS, *T.PRESETS, *private_themes.names()} - {"Custom"}, key=str.casefold) + ["Custom"]

    @Property(bool, notify=optionsChanged)
    def milled(self):
        """The clock in the screen firmware is chosen: there is no theme to change or to export."""
        return self._preset == MILLED

    @Property(int, notify=optionsChanged)
    def metal(self):
        """Milled in 0 silver, 1 gunmetal: it follows the look of the pages."""
        return int(self.o["bp_look"] == 2)

    @Property(bool, notify=optionsChanged)
    def hasThemeChanges(self):
        return self._preset.startswith(private_themes.PREFIXES) and bool(self.o["x_look"].get(self._preset))

    @Slot()
    def undoThemeChanges(self):
        """The imported theme as its file has it."""
        self.o["x_look"] = {k: v for k, v in self.o["x_look"].items() if k != self._preset}
        self.optionsChanged.emit()
        self._timer.start()

    @Property(str, notify=optionsChanged)
    def preset(self):
        return self._preset

    @Slot(str)
    def applyPreset(self, name):
        if name == MILLED or name.startswith(private_themes.PREFIXES):     # a finished theme file of the user's own: shown and sent as it is
            self._preset = self.o["x_theme"] = name
            self.optionsChanged.emit()
            self._timer.start()
            return
        if name not in T.PRESETS:
            return
        o = self.o
        keep = {k: o[k] for k in ("font_bpp", "start_page", "label", "spot_top", "spot_mid", "spot_low", "page_system", "live_feed", "feed_host")}
        keep.update({k: v for k, v in o.items() if k.startswith(("bp_", "x_", "toast_", "sp_", "np_", "nt_"))})
        if not any(T.PRESETS[name].get(k) for k in ("clock_font_try", "text_font_try")):
            keep.update({k: o[k] for k in ("clock_font", "clock_font_px", "text_font", "text_font_px")})
        if T.PRESETS[name].get("design"):
            keep.update({k: o[k] for k in ("hour12", "ampm", "seconds", "date_format")})
        keep.update({k: o[k] for k in ("motion", "text_size", "big_clock", "screen_font")})
        self.o = T.options(name, **keep)
        self.o.update({k: v for k, v in self.o["x_items"].items() if k in private_themes.SWITCHES})     # the user's switches hold
        self.o["x_theme"] = ""
        self._preset = name
        self.optionsChanged.emit()
        self.refresh()

    @Property("QStringList", constant=True)
    def backgroundNames(self):
        return list(T.B_NAMES)

    @Property("QStringList", constant=True)
    def animationNames(self):
        return list(T.A_NAMES)

    @Property("QStringList", constant=True)
    def textSizes(self):
        return TEXT_SIZES

    @Property("QStringList", constant=True)
    def dateFormats(self):
        return DATE_FORMATS

    @Property("QStringList", constant=True)
    def qualityNames(self):
        return [n for n, _ in QUALITY]

    @Slot(result=int)
    def qualityIndex(self):
        return next((i for i, (_, v) in enumerate(QUALITY) if v == int(self.get("font_bpp"))), 0)

    @Slot(int)
    def setQuality(self, i):
        self.set("font_bpp", QUALITY[max(0, min(2, i))][1])

    # fonts: the installed ones are found once, on first use
    def _fonts(self):
        if getattr(self, "_installed", None) is None:
            try:
                self._installed = T.installed_fonts()
            except Exception:
                self._installed = {}
        return self._installed

    def _label(self, path):
        if not path:
            return "Built-in pixel font"
        return next((n for n, p in self._fonts().items() if p == path), path.replace("\\", "/").rsplit("/", 1)[-1])

    def fontPath(self, name):
        """The file of a name in the font lists ("" = none: pixel letters, or a font that is gone)."""
        if name == SYS_FONTS[0][0]:
            return sysfont.bundled()
        return self._fonts().get(name) or next((p for p in (self.get(k) or "" for k in ("screen_font", "clock_font", "text_font")) if p and self._label(p) == name), "")

    @Property("QStringList", constant=True)
    def screenFonts(self):
        return [n for n, _ in SYS_FONTS] + list(self._fonts())

    @Slot(result=int)
    def screenFontIndex(self):
        cur = self.get("screen_font") or ""
        for i, (_, v) in enumerate(SYS_FONTS):
            if v == cur:
                return i
        names = list(self._fonts())
        return len(SYS_FONTS) + names.index(next((n for n, p in self._fonts().items() if p == cur), names[0])) if names else 0

    @Slot(result=str)
    def screenFontLabel(self):
        cur = self.get("screen_font") or ""
        return next((n for n, v in SYS_FONTS if v == cur), self._label(cur))

    @Slot(int)
    def setScreenFont(self, i):
        i = max(0, i)
        if i < len(SYS_FONTS):
            self.set("screen_font", SYS_FONTS[i][1])
        else:
            names = list(self._fonts())
            if i - len(SYS_FONTS) < len(names):
                self.set("screen_font", self._fonts()[names[i - len(SYS_FONTS)]])

    @Slot(str)
    def setScreenFontFile(self, url):
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        if path:
            self.set("screen_font", path)
            self.optionsChanged.emit()

    @Property("QStringList", constant=True)
    def fontNames(self):
        return ["Built-in pixel font"] + list(self._fonts())

    @Slot(str, result=str)
    def fontLabel(self, which):
        return self._label(self.get(which + "_font") or "")

    @Slot(str, str)
    def setFont(self, which, name):
        """which = clock or text; name = Built-in pixel font or an installed font."""
        if which not in ("clock", "text"):
            return
        self.o[which + "_font_try"] = ""                  # choosing a font replaces the preset's own choice
        self.set(which + "_font", "" if name.startswith("Built-in") else self._fonts().get(name, ""))
        self.optionsChanged.emit()

    @Slot(str, str)
    def setFontFile(self, which, url):
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        if which in ("clock", "text") and path:
            self.o[which + "_font_try"] = ""
            self.set(which + "_font", path)
            self.optionsChanged.emit()

    # theme files
    @Slot(str, result=str)
    def saveTheme(self, url):
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        if not path:
            return ""
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            T.save_options(self.o, path)
        except OSError as e:
            self._say("Cannot save: %s" % e)
            return ""
        self._say("Saved " + path)
        return path

    # ---- the themes made by OpenZoom, a download of their own
    _dl = False

    @Property(bool, notify=previewChanged)
    def themesBusy(self):
        return self._dl

    def _dl_say(self, text):
        self._msg = text
        self.previewChanged.emit()

    @Slot()
    def downloadThemes(self):
        if self._dl:
            return
        self._dl = True
        self._dl_say("Looking for the themes on GitHub...")

        def work():
            from openzoom_app import themepack
            said = [-1]

            def progress(got, total):
                p = got * 100 // total
                if p != said[0]:
                    said[0] = p
                    self._dl_say("Downloading the themes: %d %%" % p)
            try:
                text = "%d themes added. Choose one under Preset (\"Included: ...\")." % themepack.fetch(progress)
            except Exception as e:
                text = str(e)
            applog.write("theme", "download: " + text)
            self._dl = False
            self._dl_say(text)
            self.optionsChanged.emit()
        threading.Thread(target=work, daemon=True, name="oz-qt-themes").start()

    @Slot(str, result=bool)
    def importThemeFile(self, url):
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        try:
            name = private_themes.add(path)
        except T.ThemeError as e:
            self._say(str(e))
            return False
        self.applyPreset(name)
        self._say("Imported %s. Send it to the screen below." % name[len(private_themes.PREFIX):])
        return True

    @Slot(str, result=str)
    def exportThemeFile(self, url):
        """The theme as shown, as one file that another user can import."""
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        self.refresh()
        if not path or self._img is None:
            return ""
        if self.milled:
            self._say("Milled is part of the screen firmware: there is no file to share.")
            return ""
        if not path.lower().endswith(".ozt"):
            path += ".ozt"
        try:
            with open(path, "wb") as f:
                f.write(self._img)
        except OSError as e:
            self._say("Cannot save: %s" % e)
            return ""
        self._say("Saved %s. Others can import it on this page." % path)
        return path

    @Slot(str, result=bool)
    def loadTheme(self, url):
        path = QUrl(url).toLocalFile() if url.startswith("file:") else url
        try:
            o = T.load_options(path)
        except (OSError, ValueError, T.ThemeError) as e:
            self._say("Cannot read that file: %s" % e)
            return False
        self.o.clear()
        self.o.update(o)
        self._preset, self.o["x_theme"] = "Custom", ""
        settings.update(screen_theme=self.o)
        self.optionsChanged.emit()
        self._timer.start()
        self._say("Loaded " + path)
        return True

    @Property("QStringList", constant=True)
    def spotNames(self):
        return [NOTHING] + list(T.SPOTS)

    @Slot(str, str)
    def setSpot(self, key, name):
        self.state["page"] = "Status page"
        self.set(key, "" if name == NOTHING else name)

    @Slot(str, result=str)
    def spot(self, key):
        v = self.o.get(key, "")
        return v if v in T.SPOTS else NOTHING

    @Property("QVariantList", constant=True)
    def colours(self):
        return [[k, n] for k, n in COLOURS]

    @Property("QVariantList", constant=True)
    def extraColours(self):
        return [[k, n] for k, n in EXTRA_COLOURS]

    @Property(str, notify=optionsChanged)
    def design(self):
        return self.o.get("design", "")

    # ---- preview state
    @Property("QStringList", constant=True)
    def connNames(self):
        return list(CONN)

    @Slot(str, "QVariant")
    def setState(self, key, value):
        self.state[key] = value
        self._timer.start()

    @Property("QStringList", notify=previewChanged)
    def pages(self):
        return self._pages

    @Property("QStringList", notify=previewChanged)
    def ownPages(self):
        """The screen's own pages, those a look (Glass, Calm) is for."""
        return self._pages[self._own_pages:]

    @Property(str, notify=previewChanged)
    def previewPage(self):
        """The page the preview shows; the first one when the wanted page was switched off."""
        return self.state["page"] if self.state["page"] in self._pages else self._pages[0]

    @Property(int, notify=frameChanged)
    def revision(self):
        return self._rev

    @Property(str, notify=previewChanged)
    def sizeText(self):
        return self._size

    @Property(bool, notify=previewChanged)
    def canSend(self):
        return self._img is not None and not self._busy

    @Property(str, notify=previewChanged)
    def message(self):
        return self._msg

    def _theme(self, o=None):
        o = dict(self.o if o is None else o)
        key = tuple(o[k] for k in ("clock_font", "clock_font_px", "text_font", "text_font_px", "font_bpp", "font_soft", "clock_font_try", "text_font_try"))
        if self._cache.get("key") != key:
            self._cache = {"key": key}
        orig = T.font_from_file

        def cached(path, px, bpp=4, *a, **kw):
            k = (path, px, bpp, kw.get("soft", 0))
            if k not in self._cache:
                self._cache[k] = orig(path, px, bpp, *a, **kw)
            return self._cache[k]
        T.font_from_file = cached
        try:
            return T.theme_from_options(o)
        finally:
            T.font_from_file = orig

    @Slot()
    def refresh(self):
        try:
            if self._preset.startswith(private_themes.PREFIXES):
                img = private_themes.restyle(self._mine_img(), self.o["x_look"].get(self._preset, {}), self.o)
                img = T.with_system_colours(private_themes.with_items(img, self.o["x_items"]), self.o)
            else:
                img = self._theme().build()
            widgets = T.parse(img)[2]
            mask = extras_card.page_mask(self.o)
            names, self._own_pages = T.page_names(widgets, mask)
            self._pages = names
            if self.state["page"] not in names:
                self.state["page"] = names[0]
            self._layout_refresh(names)
            it = self._lay_now(self.lay_sel) if self.lay_sel else None
            page = names.index(self.state["page"])
            more = {"milled": 2 if self.o["bp_look"] == 2 else 1} if self.milled and not page else self._own_page(self.state["page"])
            self._shot = (img, page, mask, layout_card.box_of(it) if it is not None and not it["hide"] else None, more)
            self.image = self._draw(self._shot, self._state(), self._ms)
            self._img = img
            self._size = "Built into the screen: nothing to upload" if self.milled else "Theme size %d KB of %d KB" % (max(1, len(img) // 1024), T.MAX_IMAGE // 1024)
        except T.ThemeError as e:
            self._img = None
            self._size = str(e)
        self._rev += 1
        self._save_options()
        self.previewChanged.emit()
        self.frameChanged.emit()

    _shot = None                               # (theme image, page, pages switched on, frame round a part, what the built-in pages need): what is drawn

    def _own_page(self, name):
        """What T.render needs to show a page of the screen's own as the screen will: its look, and with an example what the PC sends."""
        o = self.o
        more = {"look": int(o.get("bp_look", 0))}
        if name == "Now playing":
            more["media"] = T.now_playing_page(o, "Artist", "A song with a long name")
        elif name == "Notifications":
            more["notif"] = T.notifications_page(o, EXAMPLE)
        return more
    _draw_lock = threading.Lock()              # screentheme keeps the colour cycle in one place for the picture it draws

    def _state(self):
        return dict(charge=2 if self.state["charging"] else 0, battery=int(self.state["battery"]), conn=CONN.get(self.state["conn"], 5),
                    leds=2 if self.state["caps"] else 0, values={T.SLOTS[k]: v for k, v in SAMPLE.items()}, strings=["", self.o.get("x_city") or "Berlin", "Anna: Lunch at noon?", "", "Artist", "A song with a long name"],
                    tmode=3, tsecs=765, ttotal=1500, bands=BANDS)

    @classmethod
    def _draw(cls, shot, state, ms):
        """One picture of the screen, 640 x 344; any thread."""
        img, page, mask, box, more = shot
        if "milled" in more:
            return QImage(str(METALS[more["milled"]])).scaled(640, 344).convertToFormat(QImage.Format.Format_RGBA8888)
        with cls._draw_lock:
            px = T.render(img, T.State(ms=ms, sod=(13 * 3600 + 7 * 60 + 9 + ms // 1000) % 86400, **state), page, mask, **more)
        pic = T.to_image(px).convert("RGBA").resize((640, 344))
        if box is not None:
            from PIL import ImageDraw
            x, y, w, h = box
            ImageDraw.Draw(pic).rectangle((x * 2 - 2, y * 2 - 2, (x + w) * 2 + 2, (y + h) * 2 + 2), outline=(255, 190, 60))
        return QImage(pic.tobytes(), pic.width, pic.height, 4 * pic.width, QImage.Format.Format_RGBA8888).copy()

    _saved = None

    def _save_options(self):
        """Into the settings file, only when something changed (the preview is drawn again twice a second while it plays)."""
        import json
        try:
            now = json.dumps(self.o, sort_keys=True)
        except (TypeError, ValueError):
            now = None
        if now is None or now != self._saved:
            settings.update(screen_theme=self.o)
            self._saved = now

    # ---- the screen
    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    def _run(self, job, done_text):
        if self._busy:
            return
        self._busy = True
        self.busyChanged.emit()
        self.previewChanged.emit()

        def work():
            ok, text = True, done_text
            try:
                with oza.exclusive_link():
                    from openzoom_app import hid as hidt
                    path = hidt.find_raw_path()
                    if not path:
                        raise oza.OzaError("Keyboard not found (USB cable).")
                    t = hid_guard.open_transport(path)
                    try:
                        link = oza.UsbLink(t)
                        if not oza.is_openzoom_screen(link):
                            raise oza.OzaError("The screen does not run the OpenZoom screen firmware.")
                        text += job(link) or ""
                    finally:
                        hid_guard.close_transport(t)
            except Exception as e:
                applog.error("theme", e)
                ok, text = False, str(e)
            self._finish(ok, text)
        threading.Thread(target=work, daemon=True, name="oz-qt-theme").start()

    def _finish(self, ok, text):
        if not ok:
            from openzoom_app import ble_feed
            ble_feed._note("theme: " + text, "screen.log")
        applog.write("theme", ("sent: " if ok else "NOT sent: ") + text)
        self._busy = False
        self._msg = text
        self.busyChanged.emit()
        self.previewChanged.emit()
        self.finished.emit(ok, text)

    def _send_radio(self, img):
        if self._busy:
            return
        self._busy = True
        self.busyChanged.emit()
        self.previewChanged.emit()

        def work():
            from openzoom_app import ble_feed
            ok, text = True, "Theme sent over Bluetooth."
            try:
                text += self._with_lights(img, ble_feed.ViaOverRadio(), lambda: ble_feed.radio.upload_theme(img, lambda f: self.progress.emit(f)), True)
            except Exception as e:
                applog.error("theme", e)
                ok, text = False, str(e)
            self._finish(ok, text)
        threading.Thread(target=work, daemon=True, name="oz-qt-theme-radio").start()

    @Slot()
    def send(self):
        img = self._img
        if not img:
            return
        if self.milled:
            if not self.o["bp_look"]:                 # with the look Classic the screen draws the plain clock of before
                self.set("bp_look", 1)
            self.resetDefault("The screen shows Milled now.")
            return
        from openzoom_app import ble_feed
        if ble_feed.fallback():
            self._send_radio(img)
            return
        def job(link):
            return self._with_lights(img, getattr(link, "t", None),
                                     lambda: oza.upload(link, img, progress=lambda f: self.progress.emit(f), target=1, log=lambda m: None))
        self._run(job, "Theme sent. The status page shows it now.")

    def _with_lights(self, img, transport, upload, radio=False):
        """Runs upload(), which puts img on the screen, and the Theme picture lighting with it: the keyboard gets the frames before and shows
        them right after. A problem with the lights never stops the theme. -> text to add to the message, "" when all went well."""
        from openzoom_app import ble_feed, themelight, via
        v, fr, due, trouble = via.Via(transport), None, False, None
        try:
            whole = themelight.frames(img)
            fr = themelight.frames(img, themelight.FRAMES_RADIO) if radio else whole
            due = themelight.load(v, fr)
        except Exception as e:
            trouble = e
        upload()
        try:
            if fr:
                themelight.remember(whole)
            if trouble is not None and fr:
                themelight.push(v, fr)              # once more, from the start
                trouble = None
            elif due:
                themelight.show(v, fr)
        except Exception as e:
            trouble = e
        if trouble is None:
            return ""
        ble_feed._note("theme lights: %s" % trouble, "screen.log")
        return " The keyboard lights did not follow: %s" % trouble

    def lightFrames(self):
        """(the LED frames of the last theme that was sent, True), or of the one selected here and False when none was sent since this was added."""
        from openzoom_app import themelight
        try:
            fr = themelight.remembered()
            return (fr, True) if fr else (themelight.frames(self._img), False) if self._img else None
        except Exception:
            return None

    @Slot()
    def resetDefault(self, said="The screen shows its built-in look again."):
        look = extras_card.pages(self.o)

        def job(link):
            if oza.theme_area(link) is None:
                raise oza.OzaError("The screen firmware does not support themes (it needs v5).")

            def delete():
                if not oza.delete_theme(link):
                    raise oza.OzaError("The screen did not delete the theme.")
                link.send(look)                       # silver or gunmetal
            return self._with_lights(T.theme_from_options(T.options()).build(), getattr(link, "t", None), delete)
        self._run(job, said)


    # ---- pages on the screen, live feed, banners, timers, brightness (the classic Theme tab's extra cards, same code underneath)
    @Property("QVariantList", constant=True)
    def pageChoices(self):
        return [[k, n] for k, n in extras_card.PAGES] + [["bp_spectrum", "Audio spectrum"], ["bp_calendar", "Calendar (the date)"],
                                                         ["bp_layers", "Layers (shows the active one)"], ["bp_links", "Connections (USB, Bluetooth 1 to 3, 2.4 GHz)"]]

    @Property("QStringList", constant=True)
    def notificationShows(self):
        return list(NOTIF_SHOW)

    @Slot(result=int)
    def notificationShowIndex(self):
        return next((i for i, v in enumerate(NOTIF_SHOW.values()) if v == self.o["nt_show"]), 0)

    @Slot(int)
    def setNotificationShow(self, i):
        self.set("nt_show", list(NOTIF_SHOW.values())[max(0, min(2, i))])

    @Property("QStringList", constant=True)
    def spectrumSets(self):
        from openzoom_app import spectrum_card_data as D
        return list(D.SETS) + ["Custom"]

    @Slot(result=str)
    def spectrumSetNow(self):
        from openzoom_app import spectrum_card_data as D
        now = tuple(str(self.o.get("sp_c%d" % i, "")).lower() for i in (1, 2, 3))
        return next((n for n, c in D.SETS.items() if tuple(x.lower() for x in c) == now), "Custom")

    @Property("QStringList", constant=True)
    def sysSets(self):
        from openzoom_app import sysmon_colour_sets as D
        return list(D.SETS) + ["Custom"]

    @Slot(result=str)
    def sysSetNow(self):
        from openzoom_app import sysmon_colour_sets as D
        return D.which(self.o)

    @Slot(int)
    def setSysSet(self, i):
        from openzoom_app import sysmon_colour_sets as D
        names = list(D.SETS)
        if 0 <= i < len(names):
            for key, c in zip(D.KEYS, D.SETS[names[i]]):
                self.set(key, c)

    @Property("QStringList", constant=True)
    def nowSets(self):
        from openzoom_app import nowplaying_colour_sets as D
        return list(D.SETS) + ["Custom"]

    @Slot(result=str)
    def nowSetNow(self):
        from openzoom_app import nowplaying_colour_sets as D
        return D.which(self.o)

    @Slot(int)
    def setNowSet(self, i):
        from openzoom_app import nowplaying_colour_sets as D
        names = list(D.SETS)
        if 0 <= i < len(names):
            for key, c in zip(D.KEYS, D.SETS[names[i]]):
                self.set(key, c)

    @Property(str, notify=extrasChanged)
    def extrasMessage(self):
        return getattr(self, "_xmsg", "")

    def _say(self, text):
        applog.write("message", "screen: %s" % text)
        self._xmsg = text
        self.extrasChanged.emit()

    def _hooks(self, key):
        if key.startswith("bp_") or key in ("toast_layer", "toast_battery", "sp_c1", "sp_c2", "sp_c3"):
            t = getattr(self, "_pt", None)
            if t is None:
                t = self._pt = QTimer(self)
                t.setSingleShot(True)
                t.setInterval(400)
                t.timeout.connect(lambda: self._send_frames([extras_card.pages(self.o)]))
            t.start()
            if key == "bp_spectrum":
                self._spectrum()
        elif key == "live_feed":
            self._feed()

    def _send_frames(self, frames):
        # Through the live feed's sender when it exists, else through a sender of its own. This used to make the live feed
        # itself (without the system monitor and the weather, media and notification sources), and a live feed switched on
        # later then ran with that empty one.
        feeder = getattr(self, "feeder", None)
        if feeder is not None:
            send = feeder.send
        else:
            if getattr(self, "_oneshot", None) is None:
                self._oneshot = screenfeed.usb_sender()
            send = self._oneshot

        def run():
            try:
                send(frames)
                self._say("Sent.")
            except Exception as e:
                self._say(str(e))
        threading.Thread(target=run, daemon=True, name="oz-qt-frames").start()

    @Slot(str)
    def timer(self, kind):
        f = {"stopwatch": lambda: X.timer_frame(X.TIMER_STOPWATCH), "pause": lambda: X.timer_frame(X.TIMER_PAUSE),
             "stop": lambda: X.timer_frame(X.TIMER_RESET), "pomodoro": lambda: X.timer_frame(X.TIMER_POMODORO, 25, 5)}[kind]
        self._send_frames([f()])

    @Slot(str)
    def countdown(self, minutes):
        try:
            m = float(minutes.replace(",", "."))
        except ValueError:
            self._say("Enter the minutes as a number.")
            return
        self._send_frames([X.countdown_frame(round(m * 60))])

    @Slot(str)
    def banner(self, text):
        self._send_frames([X.toast_frame(text, 5)])

    @Slot()
    def syncLighting(self):
        kbd = getattr(self, "kbd", None)
        if kbd is None or not kbd.via:
            self._say("Connect the keyboard first.")
            return
        hue, sat = X.colour_to_hs(self.o.get("accent") or "#00ffff")
        via = kbd.via

        def done(_):
            kbd.rgb.update(hue=hue, sat=sat)
            kbd.dataChanged.emit()
            self._say("Lighting colour set (hue %d, saturation %d)." % (hue, sat))
        kbd._run(lambda: via.rgb_set("color", hue, sat),
                 done, "Setting the lighting")

    def _autostart(self):
        """The live feed (system values, now playing, notifications, weather) and the audio spectrum start by themselves
        when they were switched on last time; before this the Qt app waited for a click and the screen went quiet."""
        try:
            if self.o.get("bp_spectrum"):
                self._spectrum()
            if self.o.get("live_feed"):
                self._feed()
        except Exception as e:
            self._say("Could not start the live data: %s" % e)

    def _feed(self):
        if self.o.get("live_feed"):
            if getattr(self, "feeder", None) is None:
                from openzoom_app import sysinfo
                col = screenfeed.Collector(monitor=sysinfo.Monitor(download_only=True), ping=False, main_adapter=True)
                extras_card.attach(self, col)
                self.feeder = screenfeed.Feeder(col, screenbright.sync().wrap(screenfeed.usb_sender()))
            self.feeder.start()
            if not hasattr(self, "_ft"):
                self._ft = QTimer(self)
                self._ft.timeout.connect(lambda: self.feedNoteChanged.emit())
            self._ft.start(1000)
        elif getattr(self, "feeder", None):
            self.feeder.stop()
            if hasattr(self, "_ft"):
                self._ft.stop()
            self.feedNoteChanged.emit()

    feedNoteChanged = Signal()

    @Property(str, notify=feedNoteChanged)
    def feedNote(self):
        f = getattr(self, "feeder", None)
        return f.note if f and self.o.get("live_feed") else "Off."

    def _spectrum(self):
        from openzoom_app import spectrum
        if getattr(self, "spectrum_feed", None) is None:
            self.spectrum_feed = spectrum.SpectrumFeed(spectrum.UsbSender().send)
        if self.o.get("bp_spectrum"):
            self.spectrum_feed.start()
        else:
            self.spectrum_feed.stop()

    @Slot(int)
    def setSpectrumSet(self, i):
        from openzoom_app import spectrum_card_data as D
        names = list(D.SETS)
        if 0 <= i < len(names):
            for key, c in zip(("sp_c1", "sp_c2", "sp_c3"), D.SETS[names[i]]):
                self.set(key, c)

    @Slot()
    def shutdown(self):
        """The app quits: stop the live feed, the helper processes and the spectrum capture."""
        for f in (getattr(self, "feeder", None), getattr(self, "spectrum_feed", None)):
            try:
                if f:
                    f.stop()
            except Exception:
                pass
        if hasattr(self, "_play_t"):
            self._play_t.stop()
        if self._wake is not None:
            self._due = None
            self._wake.set()
        extras_card.stop(self)
        from openzoom_app import ble_feed
        ble_feed.radio.close()

    # screen brightness
    @Property(int, notify=extrasChanged)
    def brightness(self):
        return screenbright.sync().level

    @Property(int, constant=True)
    def brightnessMin(self):
        return oza.BRIGHT_MIN

    @Slot(int)
    def setBrightness(self, v):
        level = screenbright.sync().set(int(v))
        self._say("Screen brightness %d %%." % level)

    @Slot()
    def readBrightness(self):
        def work():
            v = screenbright.sync().read_back()
            self._say("Screen brightness is %s." % ("%d %%" % v if v is not None else "unknown (screen not answering)"))
            self.extrasChanged.emit()
        threading.Thread(target=work, daemon=True, name="oz-qt-bright").start()


    # ---- layout editor: move, resize, recolour or hide the parts of the status page and the theme's own pages
    lay_sel = None
    lay_items = []

    def _lay_page(self):
        """The theme page the preview shows, or None for one of the screen's own."""
        i = self._pages.index(self.state["page"]) if self.state["page"] in self._pages else 0
        return i if i < self._own_pages else None

    def _layout_refresh(self, names):
        try:
            page = None if self.milled else self._lay_page()
            items = [it for it in T.layout_items(self._theme(dict(self.o, layout={}))) if it["page"] == page] if page is not None else []
        except T.ThemeError:
            items = []
        self.lay_items = items
        if self.lay_sel not in [it["key"] for it in items]:
            self.lay_sel = None
        self.layoutChanged.emit()

    def _lay_now(self, key):
        it = next((i for i in self.lay_items if i["key"] == key), None)
        if it is None:
            return None
        e = T.clean_layout(self.o.get("layout")).get(key, {})
        return dict(it, **{k: e[k] for k in ("x", "y", "scale", "fg") if k in e}, hide=e.get("hide", False))

    @Property("QVariantList", notify=layoutChanged)
    def layoutList(self):
        lay = T.clean_layout(self.o.get("layout"))
        out = []
        for it in self.lay_items:
            label = (it["text"] or "").strip()[:14]
            out.append([it["key"], "%s%s%s" % (it["name"], (' "%s"' % label) if label else "", "  (hidden)" if lay.get(it["key"], {}).get("hide") else "")])
        return out

    @Property(str, notify=layoutChanged)
    def layoutSelected(self):
        return self.lay_sel or ""

    @Slot(result="QVariant")
    def layoutValues(self):
        it = self._lay_now(self.lay_sel) if self.lay_sel else None
        return {"x": it["x"], "y": it["y"], "scale": it["scale"], "hide": bool(it["hide"]), "fg": it["fg"]} if it else {"x": 0, "y": 0, "scale": 1, "hide": False, "fg": "#ffffff"}

    @Slot(str)
    def layoutSelect(self, key):
        self.lay_sel = key if any(i["key"] == key for i in self.lay_items) else None
        self.layoutChanged.emit()
        self._timer.start()

    @Slot(str, "QVariant")
    def layoutEdit(self, field, value):
        if self.lay_sel is None or field not in ("x", "y", "scale", "hide", "fg"):
            return
        if field in ("x", "y", "scale"):
            try:
                value = int(round(float(value)))
            except (TypeError, ValueError):
                return
        lay = {k: dict(v) for k, v in T.clean_layout(self.o.get("layout")).items()}
        lay.setdefault(self.lay_sel, {})[field] = bool(value) if field == "hide" else value
        self.set("layout", T.clean_layout(lay))
        self.layoutChanged.emit()

    @Slot(bool)
    def layoutReset(self, everything):
        lay = {} if everything else {k: v for k, v in T.clean_layout(self.o.get("layout")).items() if k != self.lay_sel}
        self.set("layout", lay)
        self.layoutChanged.emit()

    @Slot(float, float)
    def layoutPress(self, fx, fy):
        """A click on the preview (fractions of its width and height): pick the part under it."""
        items = [self._lay_now(it["key"]) for it in self.lay_items]
        hit = layout_card.pick_at([it for it in items if not it["hide"]], int(fx * T.WIDTH), int(fy * T.HEIGHT))
        if hit is None:
            return
        self.lay_sel = hit["key"]
        self._drag0 = (fx, fy, hit["x"], hit["y"])
        self.layoutChanged.emit()
        self._timer.start()

    @Slot(float, float)
    def layoutDrag(self, fx, fy):
        d = getattr(self, "_drag0", None)
        if not d or self.lay_sel is None:
            return
        x0, y0, ox, oy = d
        nx = max(0, min(T.WIDTH - 1, ox + round((fx - x0) * T.WIDTH)))
        ny = max(0, min(T.HEIGHT - 1, oy + round((fy - y0) * T.HEIGHT)))
        lay = {k: dict(v) for k, v in T.clean_layout(self.o.get("layout")).items()}
        lay.setdefault(self.lay_sel, {}).update(x=nx, y=ny)
        self.set("layout", T.clean_layout(lay))
        self.layoutChanged.emit()

    @Slot()
    def layoutRelease(self):
        self._drag0 = None


    # ---- play the animations in the preview: 20 pictures a second like the screen itself, drawn by a thread of their own
    STEP = 50                                  # ms, one step of every movement in the screen firmware
    _ms = 0
    _playing = False
    _shown = True
    _keeps = False                             # the choice is remembered
    _wake = None                               # set: draw the next picture
    _due = None

    @Property(bool, notify=playChanged)
    def playing(self):
        return self._playing

    @Slot(bool)
    def setPlaying(self, on):
        if self._keeps and bool(on) != self._playing and hasattr(self, "_play_t"):
            settings.update(preview_play=bool(on))
        self._playing = bool(on)
        if not hasattr(self, "_play_t"):
            self._play_t = QTimer(self)
            self._play_t.setTimerType(Qt.TimerType.PreciseTimer)
            self._play_t.timeout.connect(self._play_tick)
            self._drawn.connect(self._show)
        self._play()
        self.playChanged.emit()

    @Slot()
    def playFromStart(self):
        """The window with the drawn keyboard: its screen moves whenever the window can be seen, unless the owner switched that off."""
        self._keeps = True
        self.setPlaying(settings.load().get("preview_play", True) is not False)

    @Slot(bool)
    def setPreviewShown(self, shown):
        """The window tells whether the preview can be seen (not hidden or minimised): a playing preview is drawn only then."""
        self._shown = bool(shown)
        if hasattr(self, "_play_t"):
            self._play()

    def _play(self):
        on = self._shown and self._playing
        if on and not self._play_t.isActive():
            self._from = time.monotonic() - self._ms / 1000
            self._play_t.start(self.STEP)
        elif not on:
            self._play_t.stop()

    def _play_tick(self):
        """Time goes on by the clock, not by the number of pictures: a slow picture is left out, the movement keeps its speed."""
        self._ms = int((time.monotonic() - self._from) * 1000) // self.STEP * self.STEP
        if self._shot is None or self._img is None or self._due is not None:
            return
        self._due = (self._shot, self._state(), self._ms)
        if self._wake is None:
            self._wake = threading.Event()
            threading.Thread(target=self._painter, args=(self._wake,), daemon=True, name="oz-preview").start()
        self._wake.set()

    def _painter(self, wake):
        while True:
            wake.wait()
            wake.clear()
            due = self._due
            if due is None:                    # shutdown
                return
            try:
                q = self._draw(*due)
            except Exception:                  # refresh() tells what is wrong with a theme
                q = None
            try:
                self._drawn.emit((due[0], q))
            except RuntimeError:               # the app has gone
                return

    @Slot(object)
    def _show(self, got):
        self._due = None
        if got[1] is not None and got[0] is self._shot and self._playing and got[1] != self.image:       # not a picture of what was changed meanwhile, nor the same again
            self.image = got[1]
            self._rev += 1
            self.frameChanged.emit()

    # ---- notice about a newer screen firmware (only a notice; nothing is installed here)
    _fw_info = None
    _fw_err = ""

    @Property(str, notify=fwChanged)
    def fwMessage(self):
        from openzoom_app import screenflash as F
        if self._fw_err:
            return self._fw_err
        d = settings.load()
        sha, tag = d.get("screen_fw_sha", ""), d.get("screen_fw_tag", "")
        if self._fw_info:
            return F.update_state(sha, tag, self._fw_info)[1]
        if sha:
            return "Screen firmware: %s was installed by this app." % (tag or "a release")
        return "Screen firmware: the app has not installed or checked it yet."

    @Slot()
    def forgetFirmware(self):
        """Another choice of releases: what GitHub said before does not count."""
        self._fw_info, self._fw_err = None, ""
        settings.update(screen_check_at=0)
        self.fwChanged.emit()

    @Slot(bool)
    def checkFirmware(self, force):
        """Ask GitHub (in the background) for the newest screen firmware; once a day unless forced or switched off."""
        import time
        if not force and (not settings.get("screen_update_check") or time.time() - float(settings.load().get("screen_check_at", 0) or 0) < 86400):
            return

        def work():
            from openzoom_app import screenflash as F, updater as U
            try:
                self._fw_info = F.release_info(U.latest_release())
                self._fw_err = ""
                settings.update(screen_check_at=time.time())
            except Exception as e:
                if force:
                    self._fw_err = "Could not check: %s" % e
            self.fwChanged.emit()
        threading.Thread(target=work, daemon=True, name="oz-qt-fwcheck").start()
