"""Writing the screen firmware through the keyboard (screenflash.py), against a model of the keyboard and the module's flash."""
import hashlib
import os
import sys
import threading

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from openzoom_app import oza, screenflash as F, updater as U  # noqa: E402

IMAGE = bytearray(os.urandom(F.FW_END))
IMAGE[0x1234:0x1234 + len(F.TAG)] = F.TAG
IMAGE = bytes(IMAGE)
STOCK = bytes(os.urandom(F.FW_END))                    # somebody else's firmware


class Keyboard:
    """The keyboard's 0x2C command (zd_screen_rom.c) in front of the module's boot ROM and its flash chip."""

    def __init__(self, flash, restore=True, open_after=3, bad_writes=0, answer=True):
        self.flash, self.restore_build, self.open_after, self.bad_writes, self.answer = bytearray(flash), restore, open_after, bad_writes, answer
        self.step, self.err, self.restore, self.polls, self.data_ok = F.IDLE, 0, False, 0, False
        self.wbuf, self.sr, self.info, self.data, self.busy_next = bytearray(256), [0x7C, 0x02], bytes(7), b"", None
        self.out, self.writes, self.protect_calls, self.sent = [], [], [], []

    def write(self, pkt):
        pkt = bytes(pkt)
        if len(pkt) == 32 and pkt[0] == 0x1C:                # a frame for the screen
            return self.screen(pkt)
        assert len(pkt) == 32 and pkt[0] == F.HID_ID
        self.sent.append(pkt[1])
        if not self.answer:
            return True
        sub, r = pkt[1], bytearray(32)
        r[0], r[1] = F.HID_ID, sub
        word = lambda i: int.from_bytes(pkt[i:i + 4], "little")
        if sub == 0:
            if self.step in (F.IDLE, F.DONE, F.FAILED):
                self.step, self.polls, self.err, self.restore = F.ARMED, 0, 0, self.restore_build and pkt[9:11] == b"\x5a\xa5"
                r[2] = 1
        elif sub == 1:
            if self.step == F.ARMED:
                self.polls += 1
                if self.polls >= self.open_after:
                    self.step = F.OPEN
            elif self.step in F.BUSY:
                self.step, self.data_ok = F.OPEN, True
            r[2], r[3] = self.step, self.err | (0x80 if self.data_ok else 0) | (0x40 if self.restore else 0)
            r[25:32] = self.info
        elif sub == 2:
            off = int.from_bytes(pkt[2:4], "little")
            n = max(0, min(27, len(self.data) - off)) if self.data_ok else 0
            r[2:4], r[4] = pkt[2:4], n
            r[5:5 + n] = self.data[off:off + n]
        elif sub == 3:
            if self.step == F.STUCK:
                self.step = F.IDLE
            elif self.step in (F.ARMED, F.WAIT_ENABLE, F.WAIT_DATA, F.OPEN):
                self.step, self.err = F.DONE, 6                  # like the keyboard: not while a module command runs
            r[2] = self.step
        elif sub == 4 and self.step == F.OPEN:
            self.data, self.data_ok, self.step, r[2] = bytes(self.flash[word(2):word(2) + 256]).ljust(256, b"\xff"), False, F.WAIT_DATA, 1
        elif sub == 5 and self.step == F.OPEN:
            self.step, r[2] = F.DONE, 1
        elif sub == 7 and self.step == F.OPEN and word(2) % 0x1000 == 0:
            if not self.sr[0] & 0x7C:
                self.flash[word(2):word(2) + 0x1000] = b"\xff" * 0x1000
            self.step, self.data_ok, r[2] = F.WAIT_ERASE, False, 1
        elif sub == 8:
            off, n = int.from_bytes(pkt[2:4], "little"), pkt[4]
            self.wbuf[off:off + n], r[2] = pkt[5:5 + n], 1
        elif sub == 9 and self.step == F.OPEN:
            a, n = word(2), int.from_bytes(pkt[6:8], "little")
            if not self.sr[0] & 0x7C:
                data = bytearray(self.wbuf[:n])
                if self.bad_writes:
                    self.bad_writes -= 1
                    data[7] ^= 0x55
                self.writes.append(a)
                for i in range(n):
                    self.flash[a + i] &= data[i]                    # a flash chip can only clear bits
            self.step, self.data_ok, r[2] = F.WAIT_WRITE, False, 1
        elif sub == 12 and self.step == F.OPEN:
            a, n = word(2), word(6)
            self.data = hashlib.md5(bytes(self.flash[a:a + n]).ljust(n, b"\xff")).digest()
            self.data_ok, self.step, r[2] = False, F.WAIT_HASH, 1
        elif sub == 10 and self.step == F.OPEN:
            self.info, self.step, self.data_ok, r[2] = bytes([0x1C, 0, 0, 0, 0, self.sr[0], self.sr[1]]), F.WAIT_INFO, False, 1
        elif sub == 11 and self.step == F.OPEN:
            self.sr = [0x7C if pkt[2] else 0, 0x02]
            self.protect_calls.append(bool(pkt[2]))
            self.step, self.data_ok, r[2] = F.WAIT_STATUS, False, 1
        self.out.append(bytes(r))
        return True

    restart = None                                      # what the screen answers to 0x7E; None: no OpenZoom firmware there
    commands = ()

    def screen(self, pkt):
        """The keyboard's ACK and the screen's answer (short frames only, one report each way)."""
        if self.restart is None:
            return True
        frame = pkt[8:8 + pkt[5]]
        cmd, n = frame[1], frame[2] << 8 | frame[3]
        self.commands += ((cmd, bytes(frame[4:4 + n])),)
        self.out.append(bytes([0x1C, 1, 0, 0, 0, 0]).ljust(32, b"\0"))
        answer = b"\x00\x01OZSCR" if cmd == 0xFB else bytes([0xFE, self.restart.pop(0)]) if self.restart else b""
        if answer:
            f = oza.screen_frame(cmd, answer)
            self.out.append((bytes([0x1C, 0, 0, 0, 0, len(f), 0, 0]) + f).ljust(32, b"\0"))
        return True

    def read(self, timeout):
        return self.out.pop(0) if self.out else None


def run(kb, image=IMAGE, **kw):
    log = []
    kw.setdefault("sleep", lambda s: None)
    return F.flash(kb, image, lambda f, t: log.append((f, t)), **kw), log


def test_an_update_from_somebody_elses_firmware_saves_it_first(tmp_path):
    kb = Keyboard(STOCK)
    result, log = run(kb, backup_dir=str(tmp_path))
    assert bytes(kb.flash) == IMAGE and "identical" in result
    saved = F.full_backups(str(tmp_path))
    assert len(saved) == 1 and open(saved[0], "rb").read()[:F.FW_END] == STOCK                  # the backup is the stock firmware, written before anything else
    assert kb.protect_calls == [False, True] and kb.step == F.DONE                # unlocked once, locked again
    assert kb.writes[-1] < 0x1000 and kb.writes[0] >= 0x1000                      # the image header is the last thing written
    assert [f for f, _ in log] == sorted(f for f, _ in log) and log[-1][0] == 1.0


def test_an_update_of_our_own_firmware_needs_no_backup(tmp_path):
    old = bytearray(IMAGE)
    old[0x5000] ^= 1
    kb = Keyboard(bytes(old))
    run(kb, backup_dir=str(tmp_path))
    assert bytes(kb.flash) == IMAGE and not list(tmp_path.iterdir())


def test_only_the_blocks_that_differ_are_written(tmp_path):
    old = bytearray(IMAGE)
    old[0x5010] ^= 1                                      # one block of 38 differs
    old[0x0100] ^= 1                                      # and the header block
    kb = Keyboard(bytes(old))
    result, _ = run(kb, backup_dir=str(tmp_path))
    assert bytes(kb.flash) == IMAGE and "2 of 38" in result
    assert sorted({a & ~0xFFF for a in kb.writes}) == [0, 0x5000] and kb.writes[-1] < 0x1000       # the header last


def test_the_same_firmware_is_not_written_again(tmp_path):
    kb = Keyboard(IMAGE)
    result, _ = run(kb, backup_dir=str(tmp_path))
    assert "already" in result and not kb.writes and kb.protect_calls == [] and kb.step == F.DONE


def test_a_keyboard_firmware_without_screen_writing_is_refused_before_the_cable_is_touched():
    kb = Keyboard(STOCK, restore=False)
    with pytest.raises(F.NotSupported, match="keyboard firmware"):
        run(kb)
    assert bytes(kb.flash) == STOCK and kb.step == F.DONE and 3 in kb.sent        # armed, found out, cancelled


def test_a_keyboard_that_does_not_answer():
    with pytest.raises(F.NotSupported, match="did not answer"):
        run(Keyboard(STOCK, answer=False))


def test_cancelling_while_waiting_for_the_cable_writes_nothing():
    kb, stop = Keyboard(STOCK, open_after=50), threading.Event()
    stop.set()
    with pytest.raises(F.Cancelled):
        run(kb, cancel=stop)
    assert bytes(kb.flash) == STOCK and not kb.writes


def test_a_block_that_reads_back_wrong_is_written_again():
    kb = Keyboard(STOCK, bad_writes=1)
    run(kb)
    assert bytes(kb.flash) == IMAGE


def test_a_block_that_never_verifies_leaves_the_module_in_its_boot_loader(tmp_path):
    kb = Keyboard(STOCK, bad_writes=10 ** 6)
    with pytest.raises(F.FlashError, match="boot loader") as e:
        run(kb, backup_dir=str(tmp_path))
    assert "0x01000" in str(e.value) and kb.step == F.DONE and kb.protect_calls == [False]      # session ended (3), no start-up (5) of a half written image
    assert 3 in kb.sent and 5 not in kb.sent
    assert list(tmp_path.iterdir())                                                          # the old firmware was saved before


def test_a_failed_repair_is_repaired_by_running_it_again():
    kb = Keyboard(STOCK, bad_writes=10 ** 6)
    with pytest.raises(F.FlashError):
        run(kb)
    kb.step, kb.bad_writes = F.DONE, 0                    # the module is reset by taking the cable out, the keyboard resets itself
    run(kb)
    assert bytes(kb.flash) == IMAGE


def test_only_our_own_firmware_of_the_right_size_is_written():
    twice = IMAGE[:0x2000] + F.TAG + IMAGE[0x2000 + len(F.TAG):]               # the tag must be there exactly once
    for bad in (IMAGE[:-1], IMAGE + b"\0", bytes(F.FW_END), IMAGE.replace(F.TAG, b"X" * len(F.TAG)), twice):
        kb = Keyboard(STOCK)
        with pytest.raises(F.FlashError):
            run(kb, image=bad)
        assert not kb.sent                                                          # the keyboard was not even asked


def _release(name="openzoom_screen_v5_test.bin"):
    return {"tag_name": "v9", "assets": [{"name": name, "browser_download_url": "u1"}, {"name": name + ".sha256", "browser_download_url": "u2"}]}


def _fetch(monkeypatch, tmp_path, data, digest=None):
    monkeypatch.setattr(U, "_get", lambda url, timeout=30: ((digest or hashlib.sha256(data).hexdigest()) + "  x.bin\n").encode())
    monkeypatch.setattr(U, "download", lambda url, dest, progress=None: open(dest, "wb").write(data))
    return F.prepare(_release(), str(tmp_path / "w"))


def test_the_release_file_is_checked_before_it_is_used(monkeypatch, tmp_path):
    path, digest = _fetch(monkeypatch, tmp_path, IMAGE)
    assert open(path, "rb").read() == IMAGE and digest == hashlib.sha256(IMAGE).hexdigest()
    with pytest.raises(U.UpdateError, match="checksum"):
        _fetch(monkeypatch, tmp_path, IMAGE, "0" * 64)
    with pytest.raises(U.UpdateError, match="size"):
        _fetch(monkeypatch, tmp_path, IMAGE[:-4])
    with pytest.raises(U.UpdateError, match="not an OpenZoom"):
        _fetch(monkeypatch, tmp_path, bytes(F.FW_END))


def test_assets_of_a_release():
    assert F.find_screen_assets(_release())[0]["name"] == "openzoom_screen_v5_test.bin"
    for rel in ({"assets": []}, {"assets": [{"name": "openzoom_screen_v5_test.bin"}]}, {"assets": [{"name": "openzoom_tkl_dyna.bin"}, {"name": "openzoom_tkl_dyna.bin.sha256"}]}):
        with pytest.raises(U.UpdateError):
            F.find_screen_assets(rel)


def test_the_image_the_firmware_builds_passes_the_checks():
    path = os.path.join(HERE, "..", "..", "firmware", "screen", "app", "screen.bin")
    if not os.path.exists(path):
        pytest.skip("screen.bin is built by firmware/screen/app/build.sh")
    F.check_image(open(path, "rb").read())


def test_the_notice_about_a_newer_screen_firmware(monkeypatch):
    """Compared by checksum: the same firmware under a new release name is not 'newer'."""
    sha_a, sha_b = "a" * 64, "b" * 64
    assert F.update_state("", "", ("v2", sha_a, "x"))[0] == "unknown"
    assert F.update_state(sha_a, "v1", ("v2", sha_a, "x")) == ("current", "Screen firmware: up to date (v1).")
    state, text = F.update_state(sha_a, "v1", ("v3", sha_b, "x"))
    assert state == "newer" and "v3" in text and "Update screen firmware" in text
    monkeypatch.setattr(U, "_get", lambda url, timeout=30: (sha_b + "  f.bin\n").encode())
    assert F.release_info(_release()) == ("v9", sha_b, "openzoom_screen_v5_test.bin")
    with pytest.raises(U.UpdateError):
        F.release_info({"assets": []})


# ---------------------------------------------------------------- interrupted writes

class Dying(Keyboard):
    """Raises (Ctrl+C, SystemExit, ...) when the n-th erase is asked, like a killed script."""

    def __init__(self, *a, exc=KeyboardInterrupt, at_erase=3, **kw):
        super().__init__(*a, **kw)
        self.exc, self.at_erase, self.erases = exc, at_erase, 0

    def write(self, pkt):
        if pkt[1] == 7:
            self.erases += 1
            if self.erases == self.at_erase:
                raise self.exc()
        return super().write(pkt)


@pytest.mark.parametrize("exc", [KeyboardInterrupt, SystemExit, RuntimeError])
def test_an_interrupted_write_ends_the_keyboards_session(exc, tmp_path):
    kb = Dying(STOCK, exc=exc)
    with pytest.raises(exc):
        run(kb, backup_dir=str(tmp_path))
    assert kb.sent[-1] == 3 and kb.step == F.DONE and 5 not in kb.sent                   # aborted, the module was not started
    run(kb)                                                                                # and the next write is not refused
    assert bytes(kb.flash) == IMAGE


def test_a_cleanup_that_fails_is_swallowed():
    kb = Dying(STOCK)
    orig = kb.write
    kb.write = lambda pkt: (_ for _ in ()).throw(OSError("gone")) if pkt[1] == 3 else orig(pkt)
    with pytest.raises(KeyboardInterrupt):                                                  # the original exception, not the cleanup's
        run(kb)
    kb2 = Keyboard(STOCK)
    kb2.write = lambda pkt: False
    assert F.abort_session(F.Rom(kb2)) is False


def test_a_normal_write_sends_no_abort(tmp_path):
    kb = Keyboard(STOCK)
    run(kb, backup_dir=str(tmp_path))
    assert 3 not in kb.sent and kb.sent[-1] == 5


def test_a_session_left_open_by_a_killed_run_is_aborted_once():
    kb = Keyboard(STOCK)
    kb.step = F.WAIT_WRITE                                  # what a killed write leaves behind
    run(kb)
    assert bytes(kb.flash) == IMAGE and kb.sent.count(3) == 1


def test_a_session_that_stays_stuck_is_still_refused():
    kb = Keyboard(STOCK)
    kb.step = F.WAIT_WRITE
    orig = kb.write
    kb.write = lambda pkt: True if pkt[1] == 3 and not kb.sent.append(3) else orig(pkt)     # the abort does not take
    with pytest.raises(F.FlashError, match="busy with another screen session"):
        run(kb)
    assert kb.sent.count(3) == 1 and not kb.writes


def test_a_stuck_session_is_never_aborted_for_the_user():
    kb = Keyboard(STOCK)
    kb.step = F.STUCK                                       # an abort would claim "the module was power-cycled"
    with pytest.raises(F.FlashError, match="busy with another screen session"):
        run(kb)
    assert 3 not in kb.sent


def test_the_transport_guard_closes_what_is_left_open():
    from openzoom_app import hid_guard as G

    class T:
        closed = 0

        def close(self):
            self.closed += 1
    a, b, bad = T(), T(), T()
    bad.close = lambda: (_ for _ in ()).throw(OSError("x"))
    for t in (a, bad, b):
        G.track(t)
    G.untrack(b)
    G.close_all()
    assert a.closed == 1 and b.closed == 0                  # an error in one close does not stop the others
    G.close_all()
    assert a.closed == 1


def test_the_lock_file_of_the_command_line_tool(tmp_path):
    sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
    import screenwrite as S
    lock = str(tmp_path / "l.lock")
    assert S.acquire_lock(lock, alive=lambda p: True, pid=100) == lock
    with pytest.raises(RuntimeError, match="Another screen write"):
        S.acquire_lock(lock, alive=lambda p: True, pid=200)               # held by a live process
    assert S.acquire_lock(lock, alive=lambda p: False, pid=200) == lock    # stale: the holder is dead
    assert open(lock).read() == "200"
    open(lock, "w").write("garbage")
    assert S.acquire_lock(lock, alive=lambda p: True, pid=300) == lock      # unreadable lock is stale too
    assert S.pid_alive(os.getpid()) and not S.pid_alive(0)
    S.release_lock(lock)                                                    # not ours (pid 300): stays
    assert os.path.exists(lock)


def test_the_bigger_radio_image_is_written_whole(tmp_path):
    big = bytearray(b"\xff" * F.FW_BIG)
    big[:len(IMAGE)] = IMAGE
    big[0x2A000:0x2A100] = bytes(range(256))
    kb = Keyboard(STOCK + b"\xff" * (F.FW_BIG - F.FW_END))
    run(kb, bytes(big), backup_dir=str(tmp_path))
    assert bytes(kb.flash[:F.FW_BIG]) == bytes(big)
    assert kb.writes[0] >= F.FW_END and kb.writes[-1] < 0x1000      # high blocks first, header last


def _module():
    """A 16 MB module with the maker's firmware, some of the maker's data and a key store."""
    flash = bytearray(b"\xff" * F.FLASH_SIZE)
    flash[:F.FW_END] = STOCK
    flash[0x90000:0x92000] = os.urandom(0x2000)
    flash[0xFFA000:0xFFA100] = os.urandom(0x100)
    flash[0xFFB000:0xFFB010] = b"k" * 16
    return bytes(flash)


def test_the_first_write_saves_the_whole_flash_and_it_can_be_restored(tmp_path):
    stock = _module()
    kb = Keyboard(stock)
    big = bytearray(b"\xff" * 0x92000)                    # an image reaching over the maker's data
    big[:len(IMAGE)] = IMAGE
    big[0x90000:0x92000] = os.urandom(0x2000)
    run(kb, bytes(big), backup_dir=str(tmp_path))
    path, = F.full_backups(str(tmp_path))
    with open(path, "rb") as f:
        saved = f.read()
    assert saved[:0xFFB000] == stock[:0xFFB000] and saved[0xFFD000:] == stock[0xFFD000:]
    assert saved[0xFFB000:0xFFD000] == b"\xff" * 0x2000      # the key is never read out
    assert bytes(kb.flash[0x90000:0x92000]) == bytes(big[0x90000:])
    after = Keyboard(bytes(kb.flash))
    F.restore(after, path, sleep=lambda s: None)
    assert bytes(after.flash) == stock and after.writes[-1] < 0x1000


def test_a_damaged_full_backup_is_not_restored(tmp_path):
    p = tmp_path / (F.FULL_PREFIX + "x.bin")
    p.write_bytes(_module())
    (tmp_path / (F.FULL_PREFIX + "x.bin.sha256")).write_text("0" * 64)
    kb = Keyboard(STOCK)
    with pytest.raises(F.FlashError):
        F.restore(kb, str(p), sleep=lambda s: None)
    assert not kb.sent


def test_a_backup_without_a_checksum_file_can_be_picked_but_a_wrong_one_cannot(tmp_path):
    p = tmp_path / "dump.bin"
    p.write_bytes(_module())
    assert len(F.read_full_backup(str(p))) == F.FLASH_SIZE            # from somewhere else: no .sha256 beside it
    (tmp_path / "dump.bin.sha256").write_text("0" * 64)
    with pytest.raises(F.FlashError):
        F.read_full_backup(str(p))
    short = tmp_path / "short.bin"
    short.write_bytes(b"\x00" * 1000)
    with pytest.raises(F.FlashError):
        F.read_full_backup(str(short))


def test_the_newest_backup_in_the_default_folder_is_offered(tmp_path):
    assert F.default_backup(str(tmp_path)) == ""
    stock = _module()
    run(Keyboard(stock), IMAGE, backup_dir=str(tmp_path))
    found = F.default_backup(str(tmp_path))
    assert found.startswith(str(tmp_path)) and found.endswith(".bin") and os.path.dirname(found) == str(tmp_path)


# ---------------------------------------------------------------- into the update mode without cutting the power

class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def restart_run(kb, tmp_path):
    c = Clock()
    text, log = run(kb, backup_dir=str(tmp_path), clock=c, sleep=c.sleep)
    assert bytes(kb.flash) == IMAGE
    return [t for f, t in log if f == 0], c


def test_the_screen_restarts_by_itself(tmp_path):
    kb = Keyboard(STOCK)
    kb.restart = [0]
    said, _ = restart_run(kb, tmp_path)
    assert [c for c, _ in kb.commands] == [0xFB, 0x7E] and kb.commands[1][1] == F.RESTART_WORD
    assert said and not any("top half" in t for t in said)
    assert kb.sent.index(0) <= 1                                     # armed right after the answer: the screen waits only 0.4 s


def test_a_screen_busy_for_a_moment_is_asked_again(tmp_path):
    kb = Keyboard(STOCK)
    kb.restart = [1, 0]
    said, _ = restart_run(kb, tmp_path)
    assert [c for c, _ in kb.commands].count(0x7E) == 2 and not any("top half" in t for t in said)


def test_a_restart_that_does_not_come_asks_for_the_top_half(tmp_path):
    kb = Keyboard(STOCK, open_after=100)                             # said yes, but no greeting until the power was cut
    kb.restart = [0]
    said, c = restart_run(kb, tmp_path)
    first = next(i for i, t in enumerate(said) if "top half" in t)
    assert first >= 1 and "by itself" in said[0] and c.t > F.RESTART_WAIT_S


@pytest.mark.parametrize("answers, asked", [(None, []), ([2], [0xFB, 0x7E])])
def test_another_firmware_is_never_asked_and_an_older_one_needs_the_top_half(tmp_path, answers, asked):
    kb = Keyboard(STOCK)
    kb.restart = answers
    said, _ = restart_run(kb, tmp_path)
    assert [c for c, _ in kb.commands] == asked and "top half" in said[0]
