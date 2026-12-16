"""Theme page backend for the GPU interface: the same options, rendering and upload code as the tkinter Theme tab
(screentheme, oza), none of its widgets. The preview picture is served to QML by an image provider."""
import threading

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from openzoom_app import designkit, extras_card, oza, screentheme as T, settings

CONN = {"USB": 5, "2.4G": 4, "Bluetooth 1": 1, "Bluetooth 2": 2, "Bluetooth 3": 3, "None": 0}
TEXT_SIZES = ["Small", "Medium", "Large"]
DATE_FORMATS = ["2026-12-14", "14.12.2026", "12/14/2026", "14 DEC"]
QUALITY = [("Smooth (4 bits, larger)", 4), ("Medium (2 bits)", 2), ("Sharp (1 bit, smallest)", 1)]
SYS_FONTS = [("Ubuntu (default)", ""), ("Each look's own font", "own"), ("Old pixel letters", "pixel")]
NOTHING = "Nothing"
COLOURS = [("bg", "Background"), ("clock", "Clock"), ("accent", "Connection"), ("text", "Battery and text"),
           ("dim", "Layer, system, date"), ("caps", "Caps Lock badge"), ("charging", "Charging"), ("low", "Low battery")]
EXTRA_COLOURS = [("back_c1", "Background colour 1"), ("back_c2", "Background colour 2"), ("clock_alt", "Clock pulse colour"),
                 ("bars_c1", "Edge bars colour 1"), ("bars_c2", "Edge bars colour 2")]
SAMPLE = {"cpu_temp": 58, "gpu_temp": 71, "cpu_load": 34, "gpu_load": 82, "ram_pct": 61, "vram_pct": 47,
          "cpu_fan": 1180, "gpu_fan": 1650, "net_down": 124, "net_up": 18, "ping": 23, "disk_pct": 72}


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
    busyChanged = Signal()
    progress = Signal(float)
    finished = Signal(bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        saved = settings.load().get("screen_theme")
        if saved and "opt_ver" not in saved:
            saved.pop("x_media", None)
        self.o = T.options(**{k: v for k, v in (saved or {}).items() if k in T.DEFAULT_OPTIONS})
        self._preset = "Classic" if not saved else "Custom"
        self.state = {"battery": 87, "charging": False, "caps": False, "conn": "USB", "page": "Status page"}
        self.image = None
        self._img = None
        self._rev = 0
        self._size = ""
        self._pages = ["Status page"]
        self._busy = False
        self._cache = {}
        self._msg = "Needs the USB cable and the OpenZoom screen firmware (v5)."
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self.refresh)
        self.refresh()

    # ---- options
    @Slot(str, result="QVariant")
    def get(self, key):
        return self.o.get(key)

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
            if key == "clock_scale":
                value = max(1, min(8, value))
            elif key.endswith("_font_px"):
                value = max(8, min(64, value))
        elif isinstance(cur, str):
            value = str(value)
        if key.endswith(("_c1", "_c2", "_alt")) or key in dict(COLOURS):
            if not (isinstance(value, str) and len(value) == 7 and value[0] == "#"):
                return
            try:
                int(value[1:], 16)
            except ValueError:
                return
        self.o[key] = value
        if self._preset != "Custom":
            self._preset = "Custom"
        self.optionsChanged.emit()
        self._timer.start()

    @Property("QStringList", constant=True)
    def presetNames(self):
        return list(designkit.DESIGNS) + [p for p in T.PRESETS if p not in designkit.DESIGNS] + ["Custom"]

    @Property(str, notify=optionsChanged)
    def preset(self):
        return self._preset

    @Slot(str)
    def applyPreset(self, name):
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
        return next((i for i, (_, v) in enumerate(QUALITY) if v == int(self.o["font_bpp"])), 0)

    @Slot(int)
    def setQuality(self, i):
        self.set("font_bpp", QUALITY[max(0, min(2, i))][1])

    @Property("QStringList", constant=True)
    def screenFonts(self):
        return [n for n, _ in SYS_FONTS]

    @Slot(result=int)
    def screenFontIndex(self):
        return next((i for i, (_, v) in enumerate(SYS_FONTS) if v == self.o.get("screen_font", "")), 0)

    @Slot(int)
    def setScreenFont(self, i):
        self.set("screen_font", SYS_FONTS[max(0, min(2, i))][1])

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

    @Property(int, notify=previewChanged)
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

    def _theme(self):
        o = dict(self.o)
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
            th = self._theme()
            img = th.build()
            widgets = T.parse(img)[2]
            mask = extras_card.page_mask(self.o)
            names = ["Status page"] + ["Theme page %d" % i for i in range(1, len(T.split_pages(widgets, 0)))]
            names += [T.BUILTIN_NAMES[k] for k in T.builtin_indexes(widgets, mask)]
            self._pages = names
            if self.state["page"] not in names:
                self.state["page"] = names[0]
            st = T.State(charge=2 if self.state["charging"] else 0, battery=int(self.state["battery"]), conn=CONN.get(self.state["conn"], 5),
                         leds=2 if self.state["caps"] else 0, values={T.SLOTS[k]: v for k, v in SAMPLE.items()}, ms=0)
            px = T.render(img, st, names.index(self.state["page"]), mask)
            pic = T.to_image(px).convert("RGBA").resize((640, 344))
            q = QImage(pic.tobytes(), pic.width, pic.height, 4 * pic.width, QImage.Format.Format_RGBA8888).copy()
            self.image = q
            self._img = img
            self._size = "Theme size %d KB of %d KB" % (max(1, len(img) // 1024), T.MAX_IMAGE // 1024)
        except T.ThemeError as e:
            self._img = None
            self._size = str(e)
        self._rev += 1
        settings.update(screen_theme=self.o)
        self.previewChanged.emit()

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
                    t = hidt.Transport(path)
                    try:
                        link = oza.UsbLink(t)
                        if not oza.is_openzoom_screen(link):
                            raise oza.OzaError("The screen does not run the OpenZoom screen firmware.")
                        job(link)
                    finally:
                        t.close()
            except Exception as e:
                ok, text = False, str(e)
            self._finish(ok, text)
        threading.Thread(target=work, daemon=True, name="oz-qt-theme").start()

    def _finish(self, ok, text):
        self._busy = False
        self._msg = text
        self.busyChanged.emit()
        self.previewChanged.emit()
        self.finished.emit(ok, text)

    @Slot()
    def send(self):
        img = self._img
        if not img:
            return
        self._run(lambda link: oza.upload(link, img, progress=lambda f: self.progress.emit(f), target=1, log=lambda m: None),
                  "Theme sent. The status page shows it now.")

    @Slot()
    def resetDefault(self):
        def job(link):
            if oza.theme_area(link) is None:
                raise oza.OzaError("The screen firmware does not support themes (it needs v5).")
            if not oza.delete_theme(link):
                raise oza.OzaError("The screen did not delete the theme.")
        self._run(job, "The screen shows its built-in look again.")
