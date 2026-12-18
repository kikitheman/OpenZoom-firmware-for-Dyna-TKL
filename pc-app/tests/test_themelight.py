"""The Theme picture lighting effect: the keyboard's storage and drawing code (C, built on the PC), the frames made from a theme, and when they are sent."""
import json
import os
import shutil
import subprocess
import zlib
from pathlib import Path

import pytest

from openzoom_app import designs, designkit, screentheme as T, themelight as L, via as V   # noqa: F401  (designs fills designkit.DESIGNS)

KB = Path(__file__).resolve().parents[2] / "firmware/qmk/keyboards/meletrix/zoom_dyna"

# zd_themelight.c itself, with a flash that behaves like flash: erase sets a sector to FF, programming only clears bits.
SHIM = r'''
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define RGB_MATRIX_LED_COUNT 100
#define WEAR_LEVELING_EFL_FIRST_SECTOR 120
#define HAL_RET_SUCCESS 0
#define FLASH_NO_ERROR 0
#define ZD_STALL_EEPROM 0
typedef int BaseFlash; typedef int flash_error_t; static int EFLD1;
static uint8_t mem[256 * 1024]; static uint32_t now = 1000, quiet = 100000; static int running, ops;
static int eflStart(int *d, void *c) { running = 1; return 0; }
static void eflStop(int *d) { running = 0; }
static int flashStartEraseSector(int *f, uint32_t s) { assert(running && s >= 104 && s < 114); memset(mem + s * 2048, 255, 2048); ops++; return 0; }
static int flashWaitErase(int *f) { return 0; }
static int flashProgram(int *f, uint32_t at, uint32_t n, const uint8_t *d) {
    assert(running && at >= 104 * 2048 && at + n <= 114 * 2048 && at % 4 == 0 && n % 4 == 0); ops++;
    for (uint32_t i = 0; i < n; i++) { assert(mem[at + i] == 255); mem[at + i] &= d[i]; } return 0; }
static uint32_t timer_read32(void) { return now; }
static uint32_t timer_elapsed32(uint32_t t) { return now - t; }
static uint32_t last_matrix_activity_elapsed(void) { return quiet; }
static uint32_t zd_cyc(void) { return 0; }
static void zd_stall_since(int i, uint32_t t) {}
'''
MAIN = r'''
static void boot(void) { cur = 0; flash_ok = open = 0; step = 0; memset(buf, 0, sizeof buf); zd_themelight_load(); }
static int send(const uint8_t *d, int n, int st, int bad) {
    uint8_t h[3] = {n, st, st >> 8}, in[28] = {n, st, st >> 8}; uint32_t len = n * 300u, c = zd_tl_crc(zd_tl_crc(0, h, 3), d, len) ^ bad;
    for (int i = 0; i < 4; i++) in[3 + i] = c >> (8 * i);
    if (!zd_themelight_set(1, in)) return 0;
    for (uint32_t at = 0; at < len; at += 26) { memset(in, 0xEE, 28); in[0] = at; in[1] = at >> 8; memcpy(in + 2, d + at, len - at < 26 ? len - at : 26); if (!zd_themelight_set(2, in)) return 0; }
    return zd_themelight_set(3, in);
}
static void run(int n) { while (n--) { now += 10; zd_themelight_task(); } }
int main(void) {
    static uint8_t a[64 * 300], b[64 * 300]; uint8_t o[28], c[3];
    for (int i = 0; i < 64 * 300; i++) a[i] = i * 7 + i / 300, b[i] = i * 13 + 5;
    assert(zd_tl_crc(0, (const uint8_t *)"123456789", 9) == 0xCBF43926u);
    memset(mem, 255, sizeof mem); boot(); assert(!zd_themelight());                      // new keyboard
    memset(mem, 0, sizeof mem); boot(); assert(!zd_themelight());
    assert(zd_themelight_set(2, o) == 0 && zd_themelight_set(3, o) == 0);                // nothing was begun
    assert(send(a, 64, 250, 0) && zd_themelight() == buf && !memcmp(zd_themelight() + 16, a, sizeof a));
    quiet = 0; run(200); assert(ops == 0); quiet = 100000;                               // not while typing
    run(200); assert(flash_ok && !step); zd_themelight_get(0, o); assert(o[0] == 1 && o[1] == 64 && o[2] == 100 && o[3] == 64 && o[4] == 250 && o[10] == 1);
    boot(); assert(zd_themelight() == TL_FLASH && !memcmp(TL_FLASH + 16, a, sizeof a));  // after a power cycle
    assert(!send(b, 20, 800, 1) && zd_themelight() == TL_FLASH);                         // damaged on the way: the old one stays
    for (int cut = 1; cut < 60; cut++) {                                                 // the power goes while it is being stored
        assert(send(cut & 1 ? a : b, 64, 250, 0)); run(cut); boot(); assert(!zd_themelight());
    }
    assert(send(a, 64, 250, 0)); run(30); assert(send(b, 20, 800, 0)); run(200); boot(); // another theme while it is being stored
    assert(zd_themelight() && o[0] && zd_themelight()[5] == 20 && !memcmp(zd_themelight() + 16, b, 6000));
    assert(send(a, 1, 16000, 0)); run(60); boot(); assert(zd_themelight()[5] == 1);
    o[0] = 65; o[1] = 1; assert(!zd_themelight_set(1, o)); o[0] = 0; assert(!zd_themelight_set(1, o));
    for (int i = 0; i < 100; i++) memset(a + i * 3, 0, 3), memset(a + 300 + i * 3, 200, 3), memset(a + 600 + i * 3, 100, 3);
    assert(send(a, 3, 250, 0)); int last = -1;
    for (uint32_t ms = 750000; ms < 751600; ms++) { zd_tl_pos_t p = zd_tl_at(buf, ms); zd_tl_led(&p, 99, 255, c); if (last >= 0) assert(c[0] - last < 4 && last - c[0] < 4); last = c[0]; zd_tl_led(&p, 99, 50, c); assert(c[0] <= 40); }
    zd_tl_pos_t p = zd_tl_at(buf, 750250); zd_tl_led(&p, 0, 255, c); assert(c[0] == 200); zd_tl_led(&p, 0, 0, c); assert(c[0] == 0);
    puts("ok");
}
'''


def test_the_keyboards_own_code(tmp_path):
    gcc = shutil.which("gcc") or shutil.which("gcc", path=r"C:\QMK_MSYS\mingw64\bin")
    if not gcc:
        pytest.skip("no C compiler")
    src = (KB / "zd_themelight.c").read_text(encoding="utf-8")
    for line in ("#include <hal.h>\n", '#include "zd_trace.h"\n'):
        assert line in src
        src = src.replace(line, "")
    src = src.replace("((const uint8_t *)(0x08000000u + TL_OFFSET))", "((const uint8_t *)mem + TL_OFFSET)")
    (tmp_path / "quantum.h").write_text("")
    (tmp_path / "t.c").write_text(SHIM + src + MAIN, encoding="utf-8")
    env = {**os.environ, "PATH": str(Path(gcc).parent) + os.pathsep + os.environ["PATH"]}
    subprocess.run([gcc, "-O1", "-Wall", "-Werror", "-Wno-unused-parameter", "-I", str(tmp_path), "-I", str(KB), "-o", str(tmp_path / "t.exe"), str(tmp_path / "t.c")], check=True, env=env)
    r = subprocess.run([str(tmp_path / "t.exe")], capture_output=True, text=True, env=env, timeout=60)
    assert r.stdout.strip() == "ok", r.stderr


def test_places_and_sizes_match_the_firmware():
    leds = json.loads((KB / "keyboard.json").read_text(encoding="utf-8"))["rgb_matrix"]["layout"]
    assert [(a["x"], a["y"]) for a in leds] == L.LEDS
    assert "#define ZD_TL_FRAMES %d " % L.FRAMES in (KB / "zd_themelight_core.h").read_text(encoding="utf-8")


def led(frame, x, y):
    i = min(range(92), key=lambda k: abs(L.LEDS[k][0] - x) + abs(L.LEDS[k][1] - y))
    return frame[i * 3:i * 3 + 3]


def test_a_black_hole_is_a_ring_on_the_right_with_a_dark_middle():
    fr = L.frames(T.theme_from_options(T.options("Cataclysm")).build())
    assert len(fr) == L.FRAMES and all(len(f) == 300 for f in fr) and max(max(f) for f in fr) >= 250
    f = fr[0]
    for x, y in ((25, 25), (58, 38)):                                              # the left is dark but for a faint star now and then
        assert sorted(max(led(g, x, y)) for g in fr)[len(fr) // 2] < 35 and max(max(led(g, x, y)) for g in fr) < 70
    hole = max(led(f, 162, 38))
    assert led(f, 155, 25)[0] > 60 and led(f, 198, 38)[0] > 60 and hole < 30       # bright, bright, dark between
    r, g, b = led(f, 155, 25)
    assert r > g > b                                                               # orange
    assert fr[0] != fr[20]                                                         # and it moves


def small(name, kind, flags):
    bg, _, widgets, _f = T.parse(T.theme_from_options(T.options(name)).build())
    w = next(w for w in T.split_pages(widgets, bg)[0][1] if w.type == kind and w.flags & 15 == flags)
    w.dec = 1
    return w


def test_a_snowflake_falls_from_the_top_row_to_the_bottom_row():
    w = small("Winter Cabin", T.T_MOTION, T.M_FALL)
    w.x -= 170                                                                     # over the letters: above the arrow keys there are no LEDs
    at, rows = L._things([w]), []
    for i in range(L.FRAMES):
        f = at(i * 5, [0.0] * 300)
        light = [max(f[k * 3:k * 3 + 3]) for k in range(92)]
        if max(light) > 60:
            rows.append(round(L._KEYS[light.index(max(light))][1] / L.KEY_H - 0.5))
    down = [b - a for a, b in zip(rows, rows[1:])]
    assert set(rows) == set(range(6)) and all(d in (0, 1) or d <= -4 for d in down)      # row by row, then again from the top


def test_a_bat_is_a_dark_key_that_crosses_the_sky():
    w = small("Mesa Dusk", T.T_SPRITE, T.S_FLOAT)
    at, dark = L._things([w]), set()
    for i in range(L.FRAMES):
        f = at(i * 5, [120.0] * 300)
        assert f[276:] == [120.0] * 24                                             # not on the light strip
        dark |= {k for k in range(92) if max(f[k * 3:k * 3 + 3]) < 60}
    assert len(dark) >= 4


def test_the_loop_closes_without_a_jump():
    fr = L.frames(T.theme_from_options(T.options("Black Hole")).build())
    diff = [sum(abs(a - b) for a, b in zip(fr[i], fr[(i + 1) % len(fr)])) for i in range(len(fr))]
    assert diff[-1] <= 1.5 * max(diff[:-1])


def test_a_theme_without_a_picture_shows_its_page_and_stands_still():
    fr = L.frames(T.theme_from_options(T.options()).build())
    assert len(fr) == 1 and max(fr[0]) >= 100


class Keyboard:
    """Answers value id 9 like zd_themelight.c."""
    def __init__(self, known=True):
        self.known, self.head, self.data, self.held, self.sets = known, b"", bytearray(), bytes(7), 0

    def exchange(self, d):
        assert len(d) == 32
        if not self.known or d[1:3] != bytes([V.CH_TOOL, V.THEMELIGHT_VALUE_ID]):
            return b"\xff" + d[1:]
        if d[0] == V.CUSTOM_GET:
            return (bytes(d[:4]) + b"\x01\x40\x64" + self.held + b"\x01").ljust(32, b"\0")
        self.sets += 1
        if d[3] == 1:
            self.head, self.data = d[4:11], bytearray(d[4] * 300)
        elif d[3] == 2:
            at = d[4] | d[5] << 8
            n = min(26, len(self.data) - at)
            self.data[at:at + n] = d[6:6 + n]
        elif zlib.crc32(self.data, zlib.crc32(self.head[:3])) != int.from_bytes(self.head[3:], "little"):
            return b"\xff" + d[1:]
        else:
            self.held = bytes(self.head)
        return d


class Wire(Keyboard):
    """The same over a cable: reports queue up, the keyboard says things of its own in between, and the tenth answer gets lost."""
    def __init__(self):
        super().__init__()
        self.out, self.n, self.most = [], 0, 0

    def write(self, d):
        a, self.n = self.exchange(d), self.n + 1
        self.out += [b"\x1c" + bytes(31)] if self.n % 5 == 0 else []
        self.out += [] if self.n == 10 else [a]
        self.most = max(self.most, len(self.out))
        return True

    def read(self, timeout):
        return self.out.pop(0) if self.out else None


FR = [bytes([i]) * 300 for i in range(20)]


@pytest.mark.parametrize("kind", [Keyboard, Wire])
def test_frames_travel_whole_once_and_show_only_when_told(kind):
    k = kind()
    via = V.Via(k)
    assert via.themelight_get() == (0, 0)
    assert L.load(via, FR) and bytes(k.data) == b"".join(FR) and via.themelight_get() == (0, 0)     # loaded, the old ones still show
    L.show(via, FR)
    assert via.themelight_get() == (20, L.checksum(FR))
    n = k.sets
    L.push(via, FR)
    assert k.sets == n                                                             # it has them already
    assert getattr(k, "most", 0) <= 16                                             # Windows keeps 32 unread reports


def test_old_firmware_is_left_alone_and_a_refusal_is_an_error():
    old = V.Via(Keyboard(known=False))
    assert old.themelight_get() is None and L.load(old, FR) is False
    k = Keyboard()
    via = V.Via(k)
    L.load(via, FR)
    k.data[5] ^= 1                                                                 # damaged on the way
    with pytest.raises(V.ViaError):
        L.show(via, FR)


def test_the_last_frames_are_remembered(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "_file", lambda: str(tmp_path / "t.bin"))
    assert L.remembered() is None
    L.remember(FR)
    assert L.remembered() == FR
    (tmp_path / "t.bin").write_bytes(b"123")
    assert L.remembered() is None


@pytest.fixture
def bridge(monkeypatch):
    pytest.importorskip("PySide6")
    from openzoom_app import ble_feed
    from openzoom_qt import themebridge as B
    monkeypatch.setattr(ble_feed, "fallback", lambda: False)
    monkeypatch.setattr(ble_feed, "_note", lambda *a: None)
    monkeypatch.setattr(L, "frames", lambda img, n=0: FR)
    k = Keyboard()

    class Me:
        _img, _with_lights, progress, said = b"theme", B.ThemeBridge._with_lights, None, None
        def _run(self, job, text): self.said = text + (job(type("Link", (), {"t": k})()) or "")
    return B, Me(), k


def test_the_lights_wait_for_the_screen_and_then_switch(bridge, monkeypatch):
    B, me, k = bridge
    seen = []
    monkeypatch.setattr(B.oza, "upload", lambda *a, **kw: seen.append((bytes(k.data) == b"".join(FR), k.held)))
    B.ThemeBridge.send(me)
    assert seen == [(True, bytes(7))]                                              # loaded before the upload, shown only after it
    assert V.Via(k).themelight_get() == (20, L.checksum(FR)) and L.remembered() == FR and "not follow" not in me.said


def test_a_failed_upload_leaves_the_lights_as_they_were(bridge, monkeypatch):
    B, me, k = bridge

    def broken(*a, **kw):
        raise B.oza.OzaError("cable")
    monkeypatch.setattr(B.oza, "upload", broken)
    with pytest.raises(B.oza.OzaError):
        B.ThemeBridge.send(me)
    assert V.Via(k).themelight_get() == (0, 0) and L.remembered() is None


def test_trouble_with_the_lights_is_tried_again_and_told(bridge, monkeypatch):
    B, me, k = bridge
    real, calls = L.load, []

    def flaky(via, fr):
        calls.append(1)
        if len(calls) == 1:
            raise V.TransportError("no answer")
        return real(via, fr)
    monkeypatch.setattr(L, "load", flaky)
    monkeypatch.setattr(B.oza, "upload", lambda *a, **kw: None)
    B.ThemeBridge.send(me)
    assert V.Via(k).themelight_get()[0] == 20 and "not follow" not in me.said

    def never(via, fr):
        raise V.TransportError("no answer")
    monkeypatch.setattr(L, "load", never)
    B.ThemeBridge.send(me)
    assert me.said.startswith("Theme sent.") and "lights did not follow: no answer" in me.said
