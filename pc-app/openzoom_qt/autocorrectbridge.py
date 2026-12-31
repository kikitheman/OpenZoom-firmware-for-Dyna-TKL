# SPDX-License-Identifier: GPL-3.0-or-later
"""Auto-correct (services.autocorrect): the lists and own words on this PC, sending them to the keyboard, and resting while chosen
programs or a password field are in front. Device calls run on the keyboard bridge's worker thread. No word, typo or program name may
reach a message, an error or the log: messages are written there."""
import os
import threading
import time

from PySide6.QtCore import QObject, Property, QTimer, QUrl, Signal, Slot

from openzoom_app import applog, appprofiles as AP, autocorrect as A, passwordfield

PROGRAM, PASSWORD = 1, 2
RESTS = ((1, "a program where it is off is in front"), (2, "the cursor is in a password field"), (4, "game mode is on"), (8, "steering is on"), (16, "SOCD cleaning is on"))
AGAIN_S = 25                                                      # the keyboard forgets a pause after a minute


def _path(url):
    return QUrl(url).toLocalFile() if url.startswith("file:") else url


class AutoCorrect(QObject):
    changed = Signal()
    said = Signal(str, bool)                                      # a result for the page: text, good
    _back = Signal(object)

    def __init__(self, kbd, parent=None, foreground=None, watch=None):
        super().__init__(parent)
        self.kbd, self._foreground = kbd, foreground or AP.foreground_exe
        self._watch = watch or passwordfield.Watch()
        self._can_rest = os.name == "nt" or foreground is not None
        self.d = A.load()
        self.info, self.supported = None, None
        self.built, self._stale, self._building, self._loading, self._part = None, True, False, "", 0.0
        self._sent_why, self._sent_at = 0, 0.0
        self._back.connect(lambda f: f())
        self._build_timer, self._save_timer = QTimer(self), QTimer(self)
        for t, fn, ms in ((self._build_timer, self._build, 400), (self._save_timer, self._save, 600)):
            t.setSingleShot(True)
            t.setInterval(ms)
            t.timeout.connect(fn)

    hold = staticmethod(lambda: False)                            # set by Services: True while an upload owns the keyboard

    # ---- called by Services
    def connection(self):
        self._save_timer.stop()
        self.info, self.supported, self._sent_why, self._loading = None, None, 0, ""
        self.changed.emit()
        self.read()

    @Slot()
    def read(self):
        via = self.kbd.via
        if not self.kbd.connected or via is None or self._loading or self.hold():
            return

        def done(i):
            if not self._save_timer.isActive():                  # a switch just moved: its save reads again
                self.info, self.supported = i, i is not None
                self._watching()
                self.changed.emit()
        self.kbd.read_again(via.autocorrect_get, done, "Reading auto-correct")

    def _watching(self):
        self._watch.run(bool(self.info and self.info["on"] and self.d["passwords"]))

    def tick(self):
        """Twice a second on the keyboard's worker thread."""
        via, i = self.kbd.via, self.info
        if via is None or not i or not i["on"] or self._loading:
            return
        why = (PROGRAM if self.d["programs"] and self._foreground().lower() in self.d["programs"] else 0) | (PASSWORD if self.d["passwords"] and self._watch.now else 0)
        if why != self._sent_why or (why and time.monotonic() - self._sent_at > AGAIN_S):
            via.autocorrect_pause(why)
            self._sent_why, self._sent_at = why, time.monotonic()

    def quit(self, via):
        self._watch.run(False)
        if self._sent_why:
            via.autocorrect_pause(0)

    # ---- what the page shows
    @Slot(result="QVariant")
    def state(self):
        i, d = self.info, self.d
        layout = A.Layout(d["layout"])
        if self.supported is False:
            note = "This keyboard has no auto-correct yet. Update it on the Updates page. (The Hall Effect board does not have it.)"
        elif not self.kbd.connected:
            note = "Connect the keyboard first."
        else:
            note = ""
        stats = self.built[2] if self.built else {}
        lists = []
        for e in d["lists"]:
            st = stats.get(e["id"])
            if e["kind"] == "words":
                text = "A word list: typos that are words in it are never corrected"
            elif not e["on"]:
                text = "Off"
            elif st is None:
                text = "Counting..."
            else:
                left = [("%d did not fit" % st["room"], st["room"]), ("%d have more than one correction" % e["unclear"], e["unclear"]), ("%d cannot be typed on this layout" % st["typing"], st["typing"]),
                        ("%d are no typo of one word, a real word, or already in another list" % st["words"], st["words"])]
                text = "%d corrections taken" % st["taken"] + "".join("; " + t for t, n in left if n) + "."
            lists.append({"id": e["id"], "name": e["name"], "on": e["on"], "text": text, "from": ", ".join(x for x in (e["by"], e["licence"]) if x)})
        have = {e["id"] for e in d["lists"]}
        differs = bool(i and self.built and tuple(self._crc()) != tuple(i["crc"]))
        return {"ok": i is not None, "note": note, "cable": self.kbd.connected and not self.kbd.overRadio, "on": bool(i and i["on"]), "enter": bool(i and i["enter"]), "count": i["count"] if i else 0,
                "entries": sum(i["entries"]) if i else 0, "rests": " and ".join(t for b, t in RESTS if i and i["on"] and i["rests"] & b), "layout": A.LAYOUTS[d["layout"]][1],
                "layouts": [v[1] for v in A.LAYOUTS.values()], "lists": lists, "sources": [s["name"] + " (" + s["by"] + ")" for s in A.SOURCES if s["id"] not in have],
                "own": [{"typo": t, "fix": f, "bad": A.check_own(layout, t, f)} for t, f in d["own"]], "keep": list(d["keep"]), "programs": list(d["programs"]), "passwords": d["passwords"],
                "canRest": self._can_rest, "differs": differs, "counting": self._stale or self._building, "loading": self._loading, "part": self._part}

    def _crc(self):
        """What the keyboard would say with these lists; an area with nothing in it is erased there."""
        return [A.crc_of(b) if self._entries(b) else 0 for b in self.built[:2]]

    @staticmethod
    def _entries(blob):
        return blob[16] | blob[17] << 8

    # ---- making the lists, on a thread of its own: the large one takes a second or two
    @Slot()
    def prepare(self):
        """The page is shown."""
        if self._stale:
            self._build()
        self.read()

    def _build(self):
        if self._building:
            self._build_timer.start()
            return
        self._building, self._stale = True, False
        d, room = A._good(self.d), self.info["room"] if self.info else (28 * A.SECTOR, 4 * A.SECTOR)

        def work():
            why = ""
            try:
                built = A.build(d, *room)
            except A.ListError as e:
                built, why = None, str(e)
            except Exception as e:
                built, why = None, "The lists could not be made (%s)." % type(e).__name__

            def done():
                self._building, self.built = False, built
                if why:
                    self.said.emit(why, False)
                self.changed.emit()
            self._back.emit(done)
        threading.Thread(target=work, daemon=True, name="oz-autocorrect").start()
        self.changed.emit()

    def _edited(self, lists=True):
        try:
            A.save(self.d)
        except OSError as e:
            self.said.emit("This PC could not keep the change (%s)." % type(e).__name__, False)
        if lists:
            self._stale = True
            self._build_timer.start()
        self.changed.emit()

    # ---- switches in the keyboard
    @Slot(str, bool)
    def set(self, key, on):
        if self.info is None or key not in ("on", "enter"):
            return
        self.info[key] = bool(on)
        self._watching()
        self._save_timer.start()
        self.changed.emit()

    def _save(self):
        via, i = self.kbd.via, self.info
        if via is None or i is None:
            return

        def work():
            via.autocorrect_set(i["on"], i["enter"])
            via.tool_save()
        self.kbd._run(work, lambda _: self.read(), "Saving auto-correct", failed=self.read)

    @Slot()
    def resetCount(self):
        via = self.kbd.via
        if via is not None and self.info:
            self.kbd._run(via.autocorrect_count_reset, lambda _: self.read(), "Resetting the correction counter")

    # ---- lists
    @Slot(str)
    def setLayout(self, name):
        key = next((k for k, v in A.LAYOUTS.items() if v[1] == name), None)
        if key and key != self.d["layout"]:
            self.d["layout"] = key
            self._edited()

    @Slot(str)
    def addSource(self, name):
        src = next((s for s in A.SOURCES if s["name"] + " (" + s["by"] + ")" == name), None)
        if src is None or self._loading:
            return
        self._loading, self._part = "Downloading", 0.0
        self.changed.emit()

        def work():
            why, found = "", None
            try:
                found = A.fetch(src)
            except A.ListError as e:
                why = str(e)
            except Exception as e:
                why = "The list could not be downloaded (%s)." % type(e).__name__
            applog.write("job", "auto-correct list %s: %s" % (src["id"], why or "downloaded"))

            def done():
                self._loading = ""
                if self.info is None:
                    self.read()                              # put off while the list came
                if found:
                    self._add(src["id"], src["name"], found, src["by"], src["licence"])
                else:
                    self.said.emit(why, False)
                    self.changed.emit()
            self._back.emit(done)
        threading.Thread(target=work, daemon=True, name="oz-autocorrect-get").start()

    def _add(self, key, name, found, by="", licence=""):
        try:
            A.list_add(self.d, key, name, found, by, licence)
        except OSError as e:
            self.said.emit("This PC could not keep the list (%s)." % type(e).__name__, False)
            return
        self._edited()
        self.said.emit("Added. Send it to the keyboard when you are ready.", True)

    def _file(self, url):
        """(name, content) or None after saying why."""
        p = _path(url)
        try:
            if os.path.getsize(p) > A.MAX_FILE:
                raise A.ListError("This file is too large for a typo list.")
            with open(p, "rb") as f:
                return os.path.basename(p), f.read()
        except A.ListError as e:
            self.said.emit(str(e), False)
        except OSError as e:
            self.said.emit("The file could not be read (%s)." % type(e).__name__, False)
        return None

    @Slot(str)
    def addFile(self, url):
        got = self._file(url)
        if got is None:
            return
        try:
            found = A.parse(*got)
        except A.ListError as e:
            self.said.emit(str(e), False)
            return
        used = {e["id"] for e in self.d["lists"]}
        key = next("file-%d" % n for n in range(1, 10000) if "file-%d" % n not in used)
        self._add(key, got[0], found, "your file")

    @Slot(str)
    def removeList(self, key):
        A.list_remove(self.d, key)
        self._edited()

    @Slot(str, bool)
    def setList(self, key, on):
        for e in self.d["lists"]:
            if e["id"] == key:
                e["on"] = bool(on)
        self._edited()

    # ---- own words
    @Slot(str, str, result=str)
    def addOwn(self, typo, fix):
        """"" when it was taken, else why not."""
        typo, fix = typo.strip(), fix.strip()
        why = A.check_own(A.Layout(self.d["layout"]), typo, fix)
        if not why:
            self.d["own"] = sorted([p for p in self.d["own"] if p[0].lower() != typo.lower()] + [[typo, fix]], key=lambda p: p[0].lower())
            self._edited()
        return why

    @Slot(str)
    def removeOwn(self, typo):
        self.d["own"] = [p for p in self.d["own"] if p[0] != typo]
        self._edited()

    @Slot(str, result=str)
    def addKeep(self, word):
        word = word.strip()
        if A.Layout(self.d["layout"]).typo(word) is None:
            return "One word of letters, at most %d, that this layout can type." % A.WORD
        self.d["keep"] = sorted({w for w in self.d["keep"] if w.lower() != word.lower()} | {word}, key=str.lower)
        self._edited()
        return ""

    @Slot(str)
    def removeKeep(self, word):
        self.d["keep"] = [w for w in self.d["keep"] if w != word]
        self._edited()

    @Slot(str)
    def exportWords(self, url):
        try:
            with open(_path(url), "w", encoding="utf-8") as f:
                f.write(A.export_own(self.d))
            self.said.emit("Your words were saved to the file.", True)
        except OSError as e:
            self.said.emit("The file could not be written (%s)." % type(e).__name__, False)

    @Slot(str)
    def importWords(self, url):
        got = self._file(url)
        if got is None:
            return
        try:
            n = A.import_own(self.d, *got)
        except A.ListError as e:
            self.said.emit(str(e), False)
            return
        self._edited()
        self.said.emit("%d words added. Send them to the keyboard when you are ready." % n, True)

    # ---- where it rests
    @Slot(str)
    def addProgram(self, exe):
        exe = exe.strip().lower()
        if exe and exe not in self.d["programs"]:
            self.d["programs"] = sorted(self.d["programs"] + [exe])
            self._edited(lists=False)

    @Slot(str)
    def removeProgram(self, exe):
        self.d["programs"] = [p for p in self.d["programs"] if p != exe]
        self._edited(lists=False)

    @Slot(bool)
    def setPasswords(self, on):
        self.d["passwords"] = bool(on)
        self._watching()
        self._edited(lists=False)

    # ---- to the keyboard
    @Slot()
    def send(self):
        via, built, info = self.kbd.via, self.built, self.info
        if via is None or built is None or info is None or self.kbd.overRadio or self._loading or self._stale or self._building or self.hold():
            return
        crc = self._crc()
        todo = [(area, built[area]) for area in (A.OWN, A.LISTS) if crc[area] != info["crc"][area]]
        total = sum(len(b) for _, b in todo) or 1
        self._loading, self._part = "Sending", 0.0
        self.changed.emit()

        def work():
            done = 0
            for area, blob in todo:
                def step(p, before=done, size=len(blob)):
                    self._back.emit(lambda: self._step((before + p * size) / total))
                if self._entries(blob):
                    via.autocorrect_load(area, blob, step)
                else:
                    via.autocorrect_clear(area)
                done += len(blob)

        def end(good):
            self._loading = ""
            if good:
                self.said.emit("The keyboard has your words." + ("" if self.info and self.info["on"] else " Switch auto-correct on to use them."), True)
            else:
                self.said.emit("Sending stopped. Send again; until then the keyboard corrects less, or nothing.", False)
            self.read()
        self.kbd._run(work, lambda _: end(True), "Saving the auto-correct words", failed=lambda: end(False))

    def _step(self, p):
        self._part = p
        self.changed.emit()

    @Slot()
    def eraseKeyboard(self):
        """All words out of the keyboard; the lists on this PC stay."""
        via = self.kbd.via
        if via is None or self.info is None or self.kbd.overRadio or self._loading:
            return

        def work():
            via.autocorrect_clear(A.OWN)
            via.autocorrect_clear(A.LISTS)
        self.kbd._run(work, lambda _: self.read(), "Clearing the auto-correct words")

    @Property(bool, notify=changed)
    def busy(self):
        return bool(self._loading)
