import os, struct, sys, zlib
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from openzoom_app import oza
from openzoom_app.protocol import WIDTH, HEIGHT
from openzoom_app.weather import crc16


def synthetic_frames(n=12):
    """Own test pictures: a colour gradient with a square moving across it and a bar that grows."""
    from PIL import Image, ImageDraw
    frames = []
    for i in range(n):
        im = Image.new("RGB", (WIDTH, HEIGHT))
        px = im.load()
        for y in range(HEIGHT):
            for x in range(0, WIDTH, 4):
                c = (x * 255 // WIDTH, y * 255 // HEIGHT, 128)
                for k in range(4):
                    px[x + k, y] = c
        d = ImageDraw.Draw(im)
        d.rectangle([10 + i * 20, 40, 50 + i * 20, 80], fill=(255, 255, 0))
        d.rectangle([0, 150, 10 + i * 25, 160], fill=(255, 0, 0))
        frames.append(im)
    return frames


def test_short_and_long_codes_round_trip():
    prev = bytes(oza.PIXELS)
    cur = bytearray(prev)
    cur[5:9] = b"\x01\x02\x03\x04"            # literal
    cur[100:300] = b"\x07" * 200              # long repeat
    cur[40000:40070] = bytes(range(70))       # literal over 64
    cur[-1] = 9                               # last pixel
    code = oza.encode_frame(bytes(cur), prev)
    screen = bytearray(prev)
    oza.decode_frame(code, screen)
    assert screen == cur
    key = oza.encode_frame(bytes(cur))
    screen = bytearray(b"\x55" * oza.PIXELS)
    oza.decode_frame(key, screen)
    assert screen == cur


def test_unchanged_frame_is_one_byte():
    f = bytes(range(256)) * (oza.PIXELS // 256) + bytes(oza.PIXELS % 256)
    assert oza.encode_frame(f, f) == b"\xff"


def test_build_play_matches_every_frame_and_loops():
    frames = synthetic_frames()
    delays = [40 + i for i in range(len(frames))]
    img = oza.build(frames, delays)
    info = oza.parse(img)
    assert info["frames"] == len(frames)
    assert [d for _, d in info["table"]] == delays
    _, indexed = oza.index_frames(frames)
    shown = list(oza.play(img, loops=2))
    expect = [indexed[i % len(frames)] for i in range(len(shown))]
    assert shown == expect
    raw = len(frames) * WIDTH * HEIGHT * 2
    assert len(img) < raw / 4                 # far smaller than raw RGB565


def test_image_layout_is_what_the_firmware_checks():
    img = oza.build(synthetic_frames(3), [100, 100, 100])
    assert img[:4] == b"OZA1"
    hs, w, h, n, colours, _, total, crc, pal, table, key = struct.unpack_from("<HHHHHHIIIII", img, 4)
    assert (hs, w, h, n) == (64, 320, 172, 3) and total == len(img) and 1 <= colours <= 256
    assert pal == 64 and table % 8 == 0 and table >= pal + 2 * colours and key == table + 8 * n
    assert crc == zlib.crc32(img[64:])


def test_one_delay_per_frame():
    with pytest.raises(oza.OzaError):
        oza.build(synthetic_frames(2), [100])


def test_fragments():
    frame = bytes([0xA5, 0x61]) + bytes(range(60))
    reps = oza.fragments(frame)
    assert len(reps) == 3 and all(len(r) == 32 for r in reps)
    assert [r[1] for r in reps] == [0x82, 0x82, 0x02]
    assert b"".join(r[8:8 + r[5]] for r in reps) == frame
    for r in reps:
        z = bytearray(r)
        z[6] = z[7] = 0
        assert crc16(bytes(z)) == r[6] | r[7] << 8


class FakeKeyboardScreen:
    """Keyboard (fragment reassembly, ACKs, passing answers back) plus a model of the screen firmware's upload
    commands, with the same rules as firmware/screen/app/screen.c."""

    def __init__(self, drop_answer_at=None, keyboard_knows_speed=True, theme_area=None):
        self.keyboard_knows_speed = keyboard_knows_speed
        self.THEME_AREA = oza.MAX_THEME + 8 if theme_area is None else theme_area
        self.speed = 0
        self.out, self.frame, self.flash = [], bytearray(), bytearray(b"\xff" * oza.AREA)
        self.up = None
        self.themes = True                     # False: a v4 screen without the theme commands
        self.theme_flash = bytearray(b"\xff" * self.THEME_AREA)
        self.drop_answer_at = drop_answer_at
        self.answers = 0

    def write(self, r):
        self.out.append(bytes([0x1C, (r[1] & 0xC0) | 1]) + bytes(30))
        off = r[2] | r[3] << 8
        if off == 0:
            self.frame = bytearray()
        self.frame += r[8:8 + r[5]]
        if not r[1] & 0x80:
            f = bytearray(self.frame)
            if f[1] == 0x64 and self.keyboard_knows_speed:   # new keyboard firmware marks the frame
                f[6] = 0xA5
                f[-1] = (~sum(f[1:-1])) & 0xFF
            self.screen(bytes(f))
        return True

    def read(self, timeout):
        return self.out.pop(0) if self.out else None

    def answer(self, cmd, payload):
        self.answers += 1
        if self.answers == self.drop_answer_at:
            return
        f = bytes([0xA5, cmd, 0, len(payload)]) + payload
        f += bytes([(~sum(f[1:])) & 0xFF])
        for i in range(0, len(f), 24):
            part = f[i:i + 24]
            self.out.append(bytes([0x1C, 2 | (0x80 if i + 24 < len(f) else 0), i, 0, 0, len(part), 0, 0]) +
                            part.ljust(24, b"\0"))

    def reply(self, cmd, status, value):
        self.answer(cmd, bytes([0xFE, status]) + struct.pack("<I", value))

    def screen(self, f):
        cmd, n = f[1], f[2] << 8 | f[3]
        p = f[4:4 + n]
        assert (~sum(f[1:4 + n])) & 0xFF == f[4 + n]
        if cmd == 0x64:
            if p[2] != 0xA5:
                return self.reply(cmd, 1, 0)
            self.speed = p[1]
            return self.reply(cmd, 0, 0)
        if cmd == 0x63:
            if p[1] == 4:
                return self.reply(cmd, 0, self.THEME_AREA) if self.themes else self.reply(cmd, 1, 0)
            if p[1] == 3:
                self.theme_flash[0:4096] = b"\xff" * 4096
                return self.reply(cmd, 0, 0)
            return self.reply(cmd, 0, oza.AREA)
        if cmd == 0xFB:
            return self.answer(0xFB, b"\xfe\x07OZSCR\x00\x00\x04")
        if cmd == 0x60:
            total = struct.unpack_from("<I", p, 1)[0]
            target = p[5] if len(p) > 5 else 0
            self.target = target
            mem = self.theme_flash if target == 1 else self.flash
            mem[0:4096] = b"\xff" * 4096
            self.up = {"total": total, "next": 0, "crc": 0, "last": None}
            return self.reply(cmd, 0, 0)
        if cmd == 0x61:
            off = struct.unpack_from("<I", p, 1)[0]
            data = p[5:]
            if self.up["last"] == (off, len(data)):
                return self.reply(cmd, 0, self.up["next"])
            if off != self.up["next"]:
                return self.reply(cmd, 2, self.up["next"])
            data = bytes(data)
            if off < 4:
                data = b"\xff" * (4 - off) + data[4 - off:]
            (self.theme_flash if self.target == 1 else self.flash)[off:off + len(data)] = data
            self.up.update(next=off + len(data), last=(off, len(data)))
            return self.reply(cmd, 0, self.up["next"])
        if cmd == 0x62:
            total, crc = struct.unpack_from("<II", p, 1)
            mem = self.theme_flash if self.target == 1 else self.flash
            if total != self.up["next"] or zlib.crc32(bytes(mem[4:total])) != crc:
                return self.reply(cmd, 4, 0)
            mem[0:4] = b"OZT1" if self.target == 1 else b"OZA1"
            return self.reply(cmd, 0, total)


def test_upload_end_to_end():
    img = oza.build(synthetic_frames(4), [80] * 4)
    dev = FakeKeyboardScreen()
    link = oza.UsbLink(dev)
    assert oza.is_openzoom_screen(link)
    seen = []
    oza.upload(link, img, progress=seen.append, log=lambda m: None)
    assert bytes(dev.flash[:len(img)]) == img
    assert seen[-1] == 1.0


def test_upload_with_an_older_keyboard_stays_slow():
    img = oza.build(synthetic_frames(3), [80] * 3)
    dev = FakeKeyboardScreen(keyboard_knows_speed=False)
    oza.upload(oza.UsbLink(dev), img, log=lambda m: None)
    assert bytes(dev.flash[:len(img)]) == img and dev.speed == 0


def test_upload_switches_speed_and_back():
    img = oza.build(synthetic_frames(3), [80] * 3)
    dev = FakeKeyboardScreen()
    seen = []
    orig = dev.screen
    dev.screen = lambda f: (seen.append((f[1], dev.speed)), orig(f))[1]
    oza.upload(oza.UsbLink(dev), img, log=lambda m: None)
    assert bytes(dev.flash[:len(img)]) == img
    assert any(c == 0x61 and sp == 2 for c, sp in seen) and dev.speed == 0


def test_upload_survives_a_lost_answer():
    img = oza.build(synthetic_frames(4), [80] * 4)
    dev = FakeKeyboardScreen(drop_answer_at=5)
    oza.upload(oza.UsbLink(dev), img, log=lambda m: None)
    assert bytes(dev.flash[:len(img)]) == img


def _host_gcc():
    import shutil
    for c in (shutil.which("gcc"), "C:/QMK_MSYS/mingw64/bin/gcc.exe"):
        if c and os.path.exists(c):
            return c
    return None


class NoisyCable(FakeKeyboardScreen):
    """Another program on the same cable: now and then a report's ACK is missing, the keyboard refuses a piece, or a stranger's ACK comes in."""

    def __init__(self, every, kind, **k):
        super().__init__(**k)
        self.every, self.kind, self.n = every, kind, 0

    def write(self, r):
        self.n += 1
        if self.n % self.every:
            return super().write(r)
        if self.kind == "lost":                          # gone: no ACK at all
            return True
        if self.kind == "refused":                       # the keyboard's half frame was thrown away
            self.out.append(bytes([0x1C, (r[1] & 0xC0) | 3]) + bytes(30))
            return True
        self.out.append(bytes([0x1C, 1]) + bytes(30))    # "stranger": one ACK too many
        return super().write(r)


@pytest.mark.parametrize("kind", ["lost", "refused", "stranger"])
def test_upload_survives_another_program_on_the_cable(kind):
    import random
    img = b"OZT1" + random.Random(3).randbytes(40000)
    kb = NoisyCable(97, kind)
    oza.upload(oza.UsbLink(kb), img, log=lambda m: None, target=1)
    assert bytes(kb.theme_flash[:len(img)]) == img


class WeakFlash(FakeKeyboardScreen):
    """Every so often a write does not hold: status 3, and the upload is over."""

    def __init__(self, fail_at):
        super().__init__()
        self.fail_at, self.chunks, self.begins = set(fail_at), 0, 0

    def screen(self, f):
        self.begins += f[1] == 0x60
        if f[1] == 0x61:
            self.chunks += 1
            if self.chunks in self.fail_at:
                self.up = None
                return self.reply(0x61, 3, 0)
        return super().screen(f)


def test_upload_starts_over_when_the_screens_flash_write_fails(monkeypatch):
    monkeypatch.setattr(oza, "RESTART_WAIT", 0)
    img = b"OZT1" + bytes(range(256)) * 60
    kb = WeakFlash({5, 30})
    oza.upload(oza.UsbLink(kb), img, log=lambda m: None, target=1)
    assert bytes(kb.theme_flash[:len(img)]) == img and kb.begins == 3
    kb = WeakFlash(range(1, 999))
    with pytest.raises(oza.WriteFailed):
        oza.upload(oza.UsbLink(kb), img, log=lambda m: None, target=1)
    assert kb.begins == oza.UPLOAD_TRIES


def test_upload_gives_up_on_a_dead_cable():
    class Dead(FakeKeyboardScreen):
        def write(self, r):
            return True if self.answers > 20 else super().write(r)
    with pytest.raises(oza.OzaError, match="did not answer"):
        oza.upload(oza.UsbLink(Dead()), b"OZT1" + bytes(40000), log=lambda m: None, target=1)


def test_firmware_decoder_in_c_matches(tmp_path):
    """Build the screen firmware's own decoder (oza_decode.h) for the PC and compare every screen it draws."""
    import subprocess
    gcc = _host_gcc()
    if not gcc:
        pytest.skip("no host C compiler")
    src = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "screen", "app", "test", "oza_host.c")
    exe = str(tmp_path / "oza_host.exe")
    env = dict(os.environ, PATH=os.path.dirname(gcc) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([gcc, "-O2", "-Wall", "-Wextra", "-Werror", "-o", exe, src], check=True, env=env)
    frames = synthetic_frames(6)
    img = oza.build(frames, [50] * len(frames))
    (tmp_path / "a.oza").write_bytes(img)
    steps = 2 * len(frames)
    r = subprocess.run([exe, str(tmp_path / "a.oza"), str(steps), str(tmp_path / "out.bin")], env=env)
    assert r.returncode == 0
    out = (tmp_path / "out.bin").read_bytes()
    pal = oza.parse(img)["palette"]
    size = oza.PIXELS * 2
    for k, screen in enumerate(oza.play(img, loops=2)):
        expect = struct.pack("<%dH" % oza.PIXELS, *(pal[i] for i in screen))
        assert out[k * size:(k + 1) * size] == expect, "screen %d differs" % k


def test_firmware_upload_code_in_c(tmp_path):
    """Build the screen firmware's own upload commands (oza_upload.h) for the PC and run an upload against a
    simulated flash: data arrives exactly, a bad checksum leaves no animation, nothing outside the area changes."""
    import subprocess
    gcc = _host_gcc()
    if not gcc:
        pytest.skip("no host C compiler")
    src = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "screen", "app", "test", "upload_host.c")
    exe = str(tmp_path / "upload_host.exe")
    env = dict(os.environ, PATH=os.path.dirname(gcc) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([gcc, "-O2", "-Wall", "-Wextra", "-Werror", "-o", exe, src], check=True, env=env)
    img = oza.build(synthetic_frames(5), [60] * 5)
    (tmp_path / "a.oza").write_bytes(img)
    r = subprocess.run([exe, str(tmp_path / "a.oza"), "%08x" % zlib.crc32(img[4:])], env=env,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def noisy_frames(n=10, amp=6, seed=1):
    """Own test clip like a video: the gradient frames with a little random noise in every pixel."""
    import random
    from PIL import Image
    rnd = random.Random(seed)
    out = []
    for f in synthetic_frames(n):
        noise = Image.frombytes("RGB", f.size, bytes(rnd.randrange(amp) for _ in range(WIDTH * HEIGHT * 3)))
        from PIL import ImageChops
        out.append(ImageChops.add(f, noise))
    return out


def test_tolerance_error_never_grows():
    frames = noisy_frames(6)
    tol = 12
    pal, shown = oza.index_frames(frames, tolerance=tol)
    _, exact = oza.index_frames(frames)
    rgb = [((c >> 11) << 3, ((c >> 5) & 63) << 2, (c & 31) << 3) for c in pal]
    for s, e in zip(shown[1:], exact[1:]):
        worst = max(max(abs(a - b) for a, b in zip(rgb[x], rgb[y])) for x, y in zip(s, e) if x != y) \
            if s != e else 0
        assert worst <= tol + 8          # + RGB565 rounding of both colours


def test_every_nth_keeps_total_time():
    f, d = oza.every_nth(list("abcdefg"), [10, 20, 30, 40, 50, 60, 70], 3)
    assert f == ["a", "d", "g"] and d == [60, 150, 70] and sum(d) == 280


def test_build_fit_loses_detail_only_when_needed():
    frames = noisy_frames(8)
    delays = [40] * 8
    lossless = oza.build(frames, delays)
    img, how = oza.build_fit(frames, delays, limit=len(lossless) + 100, log=lambda m: None, smooth=False)
    assert how == "lossless" and img == lossless
    img, how = oza.build_fit(frames, delays, limit=len(lossless) * 2 // 3, log=lambda m: None, smooth=False)
    assert len(img) <= len(lossless) * 2 // 3 and how != "lossless"
    info = oza.parse(img)
    assert sum(d for _, d in info["table"]) == sum(delays)   # same length, even with frames dropped
    list(oza.play(img, loops=1))                              # decodes
    with pytest.raises(oza.TooLarge):
        oza.build(frames, delays, limit=1000)


def test_firmware_theme_drawing_in_c(tmp_path):
    """The screen firmware's status-page drawing (theme.h, built-in theme) for the PC: drawing only what changed
    after another state gives the same picture as drawing everything, and nothing is drawn outside the screen."""
    import subprocess
    gcc = _host_gcc()
    if not gcc:
        pytest.skip("no host C compiler")
    src = os.path.join(os.path.dirname(__file__), "..", "..", "firmware", "screen", "app", "test", "theme_host.c")
    exe = str(tmp_path / "theme_host.exe")
    env = dict(os.environ, PATH=os.path.dirname(gcc) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([gcc, "-O1", "-Wall", "-Wextra", "-Werror", "-o", exe, src], check=True, env=env)
    states = (None, "0 5 1 4 3 0 -1 0 0 0 0", "2 100 2 1 2 2 43200 2026 2 28 6", "1 15 1 2 9 0 86399 2028 12 31 0")
    for st in states:
        args = [] if st is None else ["-"] + st.split()
        a, b = tmp_path / "a.rgb", tmp_path / "b.rgb"
        subprocess.run([exe, str(a)] + args, check=True, env=env)
        subprocess.run([exe, str(b)] + args, check=True, env=dict(env, TH_BEFORE="1"))
        pic = a.read_bytes()
        assert pic == b.read_bytes(), st
        assert 0x1234 not in struct.unpack("<%dH" % (len(pic) // 2), pic)  # every pixel drawn


def test_draw_time_estimate_counts_pixels_and_windows():
    img = oza.build(synthetic_frames(4), [80] * 4)
    info = oza.parse(img)
    off = info["table"][1][0]
    ms = oza.entry_cost_ms(img, off)
    assert ms > 0
    assert oza.entry_cost_ms(img, off, pixel_us=0, window_us=0) == 0
    assert oza.entry_cost_ms(img, off, pixel_us=2 * oza.COST_PIXEL_US, window_us=2 * oza.COST_WINDOW_US) == pytest.approx(2 * ms)
    assert oza.play_cost(oza.build(synthetic_frames(2), [50, 50]))[2] == 50   # average delay of the drawn entries


def test_busy_frames_get_a_pixel_budget():
    frames, delays = noisy_frames(8, amp=40), [40] * 8
    plain = oza.build(frames, delays, tolerance=0)
    budget = oza.build(frames, delays, tolerance=0, speed=0.5)
    assert oza.play_cost(budget)[0] < oza.play_cost(plain)[0]
    assert len(budget) < len(plain)
    cap = int(0.5 * 40 * 1000 / oza.COST_PIXEL_US)
    info = oza.parse(budget)
    screen = bytearray(oza.PIXELS)
    oza.decode_frame(budget[info["key"]:], screen)
    for j in range(1, info["frames"]):
        before = bytes(screen)
        oza.decode_frame(budget[info["table"][j][0]:], screen)
        assert sum(1 for a, b in zip(before, screen) if a != b) <= cap


def test_build_fit_makes_a_busy_clip_playable_in_time():
    frames, delays = noisy_frames(10, amp=40), [40] * 10
    img, how = oza.build_fit(frames, delays, log=lambda m: None)
    assert oza.plays_smoothly(img) or "every" in how
    quiet, qd = synthetic_frames(4), [80] * 4
    img2, how2 = oza.build_fit(quiet, qd, log=lambda m: None)
    assert how2 == "lossless"
