"""GIF upload page backend for the GPU interface: same loading, framing, compression and upload code as the tkinter app
(imaging, oza, protocol, ble); no widgets. Frames reach QML through an image provider."""
from openzoom_app import applog
import asyncio
import os
import threading

from PySide6.QtCore import QObject, Property, Signal, Slot, QUrl
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from openzoom_app import hid_guard
from openzoom_app import oza, protocol as P, settings
from openzoom_app.ble import Cancelled, UploadError, Uploader
from openzoom_app.imaging import MAX_FPS, MODES, Source, to_rgb565
PREVIEW_MAX = 400                      # longest preview (frames); a longer clip is thinned evenly

COMPRESSION = ["Auto (fit the screen)", "Lossless only"]


class GifProvider(QQuickImageProvider):
    def __init__(self, bridge):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._b = bridge

    def requestImage(self, id, size, requested):
        try:
            i = int(id.split("?")[0])
        except ValueError:
            i = 0
        fr = self._b.frames
        img = fr[i % len(fr)] if fr else QImage(320, 172, QImage.Format.Format_RGB32)
        if not fr:
            img.fill(0xFF13161C)
        size.setWidth(img.width()), size.setHeight(img.height())
        return img


class GifBridge(QObject):
    loadedChanged = Signal()
    choicesChanged = Signal()
    busyChanged = Signal()
    progressChanged = Signal(float)
    status = Signal(str)
    logChanged = Signal()
    finished = Signal(bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.src = None
        self.frames = []                    # QImage per frame of the chosen mode
        self._info = "Choose a picture or GIF."
        self._name = ""
        self._mode = MODES[0]
        self._compression = COMPRESSION[0]
        self._speed = int(settings.get("default_gif_speed") or 0) or int(settings.load().get("speed_level", 0) or 0) or P.SPEED_LEVELS // 2
        self._busy = False
        self._cancel = threading.Event()
        self._uploader = None
        self._log_lines = []
        self.status.connect(self._log)
        self._delays = [100]

    # ---- choices
    @Property("QStringList", constant=True)
    def modes(self):
        return list(MODES)

    @Property("QStringList", constant=True)
    def compressions(self):
        return COMPRESSION

    @Property(str, notify=choicesChanged)
    def mode(self):
        return self._mode

    @mode.setter
    def mode(self, v):
        if v in MODES and v != self._mode:
            self._mode = v
            self.choicesChanged.emit()
            self._rebuild()

    @Property(str, notify=choicesChanged)
    def compression(self):
        return self._compression

    @compression.setter
    def compression(self, v):
        self._compression = v
        self.choicesChanged.emit()

    @Property(int, constant=True)
    def speedLevels(self):
        return P.SPEED_LEVELS

    @Property(int, notify=choicesChanged)
    def speed(self):
        return self._speed

    @speed.setter
    def speed(self, v):
        self._speed = max(1, min(P.SPEED_LEVELS, int(v)))
        settings.update(speed_level=self._speed)
        self.choicesChanged.emit()

    @Property(str, notify=choicesChanged)
    def speedText(self):
        d = P.speed_to_delay(self._speed)
        return "Speed %d of %d  -  device delay byte %d%s" % (self._speed, P.SPEED_LEVELS, d, " (slower than the phone app)" if d > P.STOCK_DELAY_MAX else "")

    # ---- state
    @Property(bool, notify=loadedChanged)
    def loaded(self):
        return self.src is not None

    @Property(str, notify=loadedChanged)
    def info(self):
        return self._info

    @Property(str, notify=loadedChanged)
    def fileName(self):
        return self._name

    @Property(int, notify=loadedChanged)
    def frameCount(self):
        return len(self.frames)

    @Property(int, notify=loadedChanged)
    def frameDelay(self):
        return int(self._delays[0]) if self._delays else 100

    @Slot(int, result=int)
    def delayAt(self, i):
        """Display time of preview frame i in ms."""
        return int(self._delays[i % len(self._delays)]) if self._delays else 100

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Slot(str, result=bool)
    def load(self, path):
        if path.startswith("file:"):
            path = QUrl(path).toLocalFile()
        try:
            self.src = Source(path)
        except Exception as e:
            self.src = None
            self._info = "Could not read this image: %s" % e
            self.frames = []
            self.loadedChanged.emit()
            return False
        self._name = os.path.basename(path)
        self._rebuild()
        return True

    def _rebuild(self):
        s = self.src
        if not s:
            return
        # the preview shows EVERY frame left after the FPS cap (what the OpenZoom screen firmware plays), each for its own duration;
        # a very long clip is thinned evenly (merging the dropped frames' time) so the preview stays light
        frames, delays = s.all_frames_for(self._mode), s.all_delays_ms()
        if len(frames) > PREVIEW_MAX:
            step = len(frames) / PREVIEW_MAX
            pick = [int(i * step) for i in range(PREVIEW_MAX)] + [len(frames)]
            delays = [sum(delays[pick[i]:pick[i + 1]]) for i in range(PREVIEW_MAX)]
            frames = [frames[pick[i]] for i in range(PREVIEW_MAX)]
        out = []
        for f in frames:
            rgb = f.convert("RGBA")
            out.append(QImage(rgb.tobytes(), rgb.width, rgb.height, 4 * rgb.width, QImage.Format.Format_RGBA8888).copy())
        self.frames = out
        self._delays = [max(20, int(d)) for d in delays] or [100]
        fps = "%.1f FPS" % s.fps if s.fps else "still"
        cap = " (capped to %.0f FPS: %d frames)" % (MAX_FPS, s.after_cap) if s.after_cap < s.count else ""
        self._info = ("Source %dx%d, %d frame(s), %s%s\nOpenZoom screen firmware: uploads all %d frame(s) over USB, compressed, at the source speed.\n"
                      "Stock screen firmware: uploads %d frame(s) over Bluetooth (it stores at most %d); the speed sets the rate.\nThe preview shows all %d frame(s) at the clip's own speed." % (
                          s.size[0], s.size[1], s.count, fps, cap, s.after_cap, min(s.after_cap, P.MAX_FRAMES), P.MAX_FRAMES, len(out)))
        self.loadedChanged.emit()

    # ---- upload
    @Slot()
    def upload(self):
        if self._busy or not self.src:
            return
        self._busy = True
        self._cancel = threading.Event()
        self.busyChanged.emit()
        threading.Thread(target=self._run, args=(self.src, self._mode, self._speed, self._compression == COMPRESSION[0]), daemon=True,
                         name="oz-qt-gif").start()

    @Slot()
    def cancel(self):
        self._cancel.set()
        if self._uploader:
            self._uploader.cancel()

    def _with_screen(self, job):
        from openzoom_app import hid as hidt, via
        with oza.exclusive_link():
            path = hidt.find_raw_path()
            if not path:
                return False
            try:
                t = hid_guard.open_transport(path)
            except via.TransportError as e:
                self.status.emit("USB: %s" % e)
                return False
            try:
                link = oza.UsbLink(t)
                return job(link) if oza.is_openzoom_screen(link) else False
            finally:
                hid_guard.close_transport(t)

    def _usb_upload(self, src, mode, fit):
        if not self._with_screen(lambda link: True):
            return False
        self.status.emit("OpenZoom screen firmware found (USB). Compressing frames")
        frames, delays = src.all_frames_for(mode), src.all_delays_ms()
        img, how = oza.build_fit(frames, delays, log=self._log) if fit else (oza.build(frames, delays), "lossless")
        self.status.emit("Writing %d frame(s), %d KB compressed, %s" % (len(src.keep), len(img) // 1024, how))

        def job(link):
            oza.upload(link, img, lambda f: self.progressChanged.emit(f), self._cancel, self._log)
            return True
        if not self._with_screen(job):
            raise oza.OzaError("The keyboard or the screen is no longer connected.")
        return True

    def _log(self, m):
        self._log_lines = (self._log_lines + [str(m)])[-300:]
        self.logChanged.emit()

    @Property(str, notify=logChanged)
    def logText(self):
        return "\n".join(self._log_lines)

    def _run(self, src, mode, speed, fit):     # src: the picture chosen now; another one may be loaded while this works
        self._log_lines = []
        self.logChanged.emit()
        ok, msg = True, "Uploaded"
        try:
            try:
                done = self._usb_upload(src, mode, fit)
            except oza.Cancelled as e:
                raise Cancelled(str(e))
            except oza.OzaError as e:
                raise UploadError(str(e))
            if not done:
                self.status.emit("Uploading over Bluetooth")
                blob = P.build_image_blob([to_rgb565(f) for f in src.frames_for(mode)], P.speed_to_delay(speed), 2)
                self._uploader = Uploader(self._log, lambda f: self.progressChanged.emit(f))
                if self._cancel.is_set():            # pressed while the cable was tried or the frames were made
                    self._uploader.cancel()
                asyncio.run(self._uploader.upload(blob))
        except Cancelled:
            ok, msg = False, "Cancelled"
        except UploadError as e:
            ok, msg = False, "Error: %s" % e
        except Exception as e:
            ok, msg = False, "Unexpected error: %r (is Bluetooth turned on?)" % (e,)
        self._busy = False
        self._uploader = None
        self.busyChanged.emit()
        applog.write("picture", msg if ok else "NOT sent: %s\n%s" % (msg, "\n".join(self._log_lines[-15:])))
        self.status.emit(msg)
        self.finished.emit(ok, msg)
