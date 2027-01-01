"""Key provisioning (ble_provision.py) against the firmware's C code (firmware/screen/app/ble_key_store.h, ble_provision_rx.h run on the PC
with a flash simulator) and the keyboard's gate (zd_prov_core.h). Synthetic keys only; every file goes to a pytest tmp path.
No keyboard, module or radio is involved. (docs/screen-bluetooth.md 8.12)"""
import hmac as stdhmac
import hashlib
import os
import re
import struct
import subprocess
import sys
import zlib

import pytest

from openzoom_app import ble_link as B
from openzoom_app import ble_provision as V
from openzoom_app import wireless_proto as P

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
OKS_SRC = os.path.join(ROOT, "firmware", "screen", "app", "test", "oks_host.c")
PROV_SRC = os.path.join(ROOT, "tests", "provision", "test_prov.c")
KEY = bytes((i * 5 + 3) & 0xFF for i in range(32))   # public test keys, not secrets
KEY2 = bytes((i * 9 + 1) & 0xFF for i in range(32))


def _gcc():
    import shutil
    for c in (shutil.which("gcc"), r"C:\QMK_MSYS\mingw64\bin\gcc.exe"):
        if c and os.path.exists(c):
            return c
    return None


def _build(tmp_path_factory, src, name):
    gcc = _gcc()
    if not gcc:
        pytest.skip("no host C compiler")
    exe = str(tmp_path_factory.mktemp(name) / (name + ".exe"))
    env = dict(os.environ, PATH=os.path.dirname(gcc) + os.pathsep + os.environ.get("PATH", ""))
    subprocess.run([gcc, "-O1", "-Wall", "-Wextra", "-Werror", "-o", exe, src], check=True, env=env)
    return exe, env


@pytest.fixture(scope="module")
def oks_exe(tmp_path_factory):
    return _build(tmp_path_factory, OKS_SRC, "oks_host")


@pytest.fixture(scope="module")
def prov_exe(tmp_path_factory):
    return _build(tmp_path_factory, PROV_SRC, "test_prov")


class CStore:
    """The firmware's key store and provisioning receiver, driven line by line. `now` is the screen's millisecond clock."""

    def __init__(self, oks_exe):
        exe, env = oks_exe
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
        self.now = 1000

    def ask(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()
        return self.p.stdout.readline().strip()

    def close(self):
        self.p.stdin.close()
        self.p.wait(5)

    def reset(self):
        return int(self.ask("reset"))

    def reboot(self):
        self.now += 100
        return int(self.ask("reboot"))

    def frame(self, cmd, payload, advance=100):
        self.now += advance
        a = self.ask("frame %02x %s %d" % (cmd, payload.hex() or "-", self.now))
        return None if a == "-" else bytes.fromhex(a)

    def presence(self, kind, advance=100):
        return self.frame(0x69, bytes([0, 1, kind]), advance)

    def key_id(self):
        return self.ask("id")

    def dump(self):
        return bytes.fromhex(self.ask("dump"))


@pytest.fixture
def dev(oks_exe):
    d = CStore(oks_exe)
    assert d.reset() == 1
    yield d
    d.close()


class FakeLink:
    """oza.UsbLink look-alike that hands command 0x68 to the C code. Optionally refuses like the keyboard gate does."""

    def __init__(self, dev, gate=True, offer_blocked=False):
        self.dev, self.sent, self.offer_blocked = dev, [], offer_blocked

    def request(self, cmd, payload, timeout=1.2):
        self.sent.append((cmd, payload))
        if payload[:2] == b"\x00\x01" and self.offer_blocked:
            raise V.ProvisionError("The keyboard did not take the data.")   # what oza.OzaError looks like to the caller
        return self.dev.frame(cmd, payload)


def make_store(tmp_path, protector=None):
    return V.KeyStore(str(tmp_path / "keys"), protector or V.PlainProtector())


# ---------------------------------------------------------------- the C code's own tests

def test_c_selftest_with_power_failure_at_every_flash_step(oks_exe):
    exe, env = oks_exe
    out = subprocess.run([exe, "selftest"], capture_output=True, text=True, env=env, timeout=120)
    assert out.returncode == 0, out.stdout
    m = re.search(r"(\d+) checks, 0 failed", out.stdout)
    assert m and int(m.group(1)) > 50000


def test_keyboard_gate_core(prov_exe):
    exe, env = prov_exe
    out = subprocess.run([exe], capture_output=True, text=True, env=env, timeout=60)
    assert out.returncode == 0 and "checks passed" in out.stdout


# ---------------------------------------------------------------- Python twin of the C code

def test_key_id_and_crc_agree_with_c(dev):
    assert V.key_id(KEY) == B.key_id(KEY) == dev.ask("keyid " + KEY.hex())
    assert V.key_id(KEY2) == dev.ask("keyid " + KEY2.hex())
    for data in (b"", b"a", bytes(range(256)) * 3):
        assert int(dev.ask("crc32 " + (data.hex() or "-")), 16) == zlib.crc32(data)


def test_offer_frame_layout():
    f = V.build_offer(KEY)
    assert len(f) == 40 and f[:2] == b"\x00\x01" and f[2:4] == bytes.fromhex(V.key_id(KEY)) and f[4:36] == KEY
    assert struct.unpack(">I", f[36:])[0] == zlib.crc32(f[1:36])
    assert V.build_query() == b"\x00\x02" and V.build_abort() == b"\x00\x03"
    with pytest.raises(ValueError):
        V.build_offer(KEY[:31])


def test_command_is_never_allowed_over_the_radio():
    for cmd in (V.CMD_PROV, 0x69):
        assert not P.command_allowed(bytes([cmd, 0, 1, 1]))
        assert not P.command_allowed(bytes([cmd, 0, 2]))


def test_reply_parse():
    r = V.parse_reply(bytes([0, 2, 0, V.F_HAS_KEY | V.F_STAGED, 0x12, 0x34, 0xAB, 0xCD, 1]))
    assert r.has_key and r.staged and not r.window_open and r.key_id == "1234" and r.staged_id == "abcd" and r.last == 1
    assert V.parse_reply(bytes([0, 2, 0, 0, 0, 0, 0, 0, 0])).key_id is None
    for bad in (None, b"", b"\x00" * 8, b"\x01" + b"\x00" * 8):
        with pytest.raises(V.ProvisionError):
            V.parse_reply(bad)


# ---------------------------------------------------------------- the whole conversation against the C code

def test_full_provisioning_with_physical_confirmation(dev, tmp_path):
    store = make_store(tmp_path)
    pv = V.Provisioner(FakeLink(dev), store, sleep=lambda s: None)
    # without the owner's chord the screen refuses and the PC keeps nothing
    with pytest.raises(V.ProvisionError) as e:
        pv.begin()
    assert "window is not open" in str(e.value) and store.load_pending() is None and store.load_active() is None
    r = pv.status()
    assert not r.has_key and r.key_id is None
    # owner holds the chord on the keyboard (the keyboard's presence frame reaches the screen)
    dev.presence(1)
    kid = pv.begin()
    assert store.load_pending() is not None and store.load_active() is None
    assert dev.ask("line").startswith("NEW KEY " + kid)          # the owner compares this with the app's id
    assert pv.status().staged_id == kid and not pv.status().has_key  # staged only: the screen stored nothing yet
    # second hold = confirmation
    dev.presence(1)
    assert pv.wait_commit(timeout=5) == kid
    assert store.active_id() == kid and store.load_pending() is None
    assert dev.ask("line") == "KEY " + kid and dev.key_id() == kid
    assert dev.ask("samekey " + store.load_active().hex()) == "1"
    # a reboot keeps it
    assert dev.reboot() == 2 and dev.key_id() == kid and dev.ask("samekey " + store.load_active().hex()) == "1"


def test_replacing_a_key_needs_the_chord_and_rotates_the_key(dev, tmp_path):
    store = make_store(tmp_path)
    pv = V.Provisioner(FakeLink(dev), store, sleep=lambda s: None)
    dev.presence(1)
    first = pv.begin()
    dev.presence(1)
    pv.wait_commit(timeout=5)
    old_key = store.load_active()
    # a program without the chord cannot replace it
    with pytest.raises(V.ProvisionError):
        pv.begin()
    assert store.active_id() == first and store.load_pending() is None
    dev.presence(1)
    second = pv.begin()
    assert second != first                           # always a fresh key, never the old one again
    assert store.active_id() == first                # still the working key on the PC until confirmed
    dev.presence(1)
    assert pv.wait_commit(timeout=5) == second
    assert store.load_active() != old_key and dev.key_id() == second
    assert old_key.hex() not in dev.dump().hex()     # the replaced key is gone from the module's flash


def test_unconfirmed_key_times_out_and_the_old_key_stays(dev, tmp_path):
    store = make_store(tmp_path)
    pv = V.Provisioner(FakeLink(dev), store, sleep=lambda s: setattr(dev, "now", dev.now + 20000), clock=lambda: dev.now / 1000.0)
    dev.presence(1)
    first = pv.begin()
    dev.presence(1)
    pv.wait_commit(timeout=5)
    dev.presence(1)
    pv.begin()
    with pytest.raises(V.ProvisionError):             # nobody holds the chord a second time
        pv.wait_commit(timeout=30)
    assert store.load_pending() is None and store.active_id() == first and dev.key_id() == first


def test_a_second_offer_cannot_replace_the_staged_one(dev, tmp_path):
    """A hostile program that races the real app: the first offer wins, and the owner sees a different id and does not confirm."""
    store = make_store(tmp_path)
    pv = V.Provisioner(FakeLink(dev), store, sleep=lambda s: None)
    dev.presence(1)
    evil = os.urandom(32)
    assert dev.frame(V.CMD_PROV, V.build_offer(evil))[2] == V.S_OK
    with pytest.raises(V.ProvisionError) as e:
        pv.begin()                                    # the real app: refused as busy
    assert "already holds another key" in str(e.value) and store.load_pending() is None
    assert dev.ask("line").startswith("NEW KEY " + V.key_id(evil))


def test_keyboard_refusal_is_reported_and_leaves_nothing(dev, tmp_path):
    store = make_store(tmp_path)
    pv = V.Provisioner(FakeLink(dev, offer_blocked=True), store, sleep=lambda s: None)
    with pytest.raises(V.ProvisionError):
        pv.begin()
    assert store.load_pending() is None


def test_abort_and_damaged_frames(dev, tmp_path):
    dev.presence(1)
    f = bytearray(V.build_offer(KEY))
    f[10] ^= 1                                        # a damaged key
    assert dev.frame(V.CMD_PROV, bytes(f))[2] == V.S_CRC
    assert dev.frame(V.CMD_PROV, V.build_offer(KEY))[2] == V.S_OK
    assert dev.frame(V.CMD_PROV, V.build_abort())[3] & V.F_STAGED == 0
    assert dev.frame(V.CMD_PROV, V.build_offer(KEY))[2] == V.S_CLOSED
    for bad in (b"", b"\x00", b"\x00\x09", b"\x01\x02", b"\x00\x01" + b"\x00" * 10):
        r = dev.frame(V.CMD_PROV, bad)
        assert r is None or r[2] in (V.S_BAD, V.S_CLOSED)
    assert dev.key_id() == "0000"


def test_revoke_needs_two_physical_holds(dev, tmp_path):
    store = make_store(tmp_path)
    pv = V.Provisioner(FakeLink(dev), store, sleep=lambda s: None)
    dev.presence(1)
    kid = pv.begin()
    dev.presence(1)
    pv.wait_commit(timeout=5)
    # nothing the PC can send revokes: every 0x68 op is refused or harmless
    for op in range(0, 256):
        dev.frame(V.CMD_PROV, bytes([0, op]))
    assert dev.key_id() == kid
    dev.presence(2)
    assert dev.ask("line").startswith("REVOKE " + kid)
    assert dev.key_id() == kid
    dev.presence(2)
    assert dev.key_id() == "0000" and dev.ask("line") == "NO KEY"
    assert bytes(store.load_active()).hex() not in dev.dump().hex()      # gone from the flash as well
    assert V.key_id(KEY) not in ("",)                                    # (keep flake8 quiet about unused)


def test_flash_layout_checked_in_python(dev, tmp_path):
    """Reads the simulated sectors with an independent parser: slots of 64 bytes, crc32, one key slot, key only in the active sector."""
    store = make_store(tmp_path)
    pv = V.Provisioner(FakeLink(dev), store, sleep=lambda s: None)
    dev.presence(1)
    pv.begin()
    dev.presence(1)
    pv.wait_commit(timeout=5)
    for _ in range(70):                                # enough boots to force compactions
        dev.reboot()
    img = dev.dump()
    assert len(img) == 8192
    key = store.load_active()
    seqs, keyslots, bootmax = [], 0, 0
    for sec in (0, 1):
        s = img[sec * 4096:(sec + 1) * 4096]
        hdr = s[:64]
        if hdr[0] == 0x48 and hdr[8:12] == b"OZKS" and zlib.crc32(hdr[:60]) == struct.unpack("<I", hdr[60:64])[0]:
            seqs.append((struct.unpack("<I", hdr[4:8])[0], sec))
            for i in range(1, 64):
                sl = s[i * 64:(i + 1) * 64]
                if sl == b"\xff" * 64:
                    continue
                assert zlib.crc32(sl[:60]) == struct.unpack("<I", sl[60:64])[0]
                if sl[0] == 0x4B:
                    keyslots += 1
                    assert sl[8:40] == key and sl[2:4] == bytes.fromhex(V.key_id(key))[::-1]
                if sl[0] == 0x42:
                    bootmax = max(bootmax, struct.unpack("<I", sl[4:8])[0])
        else:
            assert s == b"\xff" * 4096                  # the other sector is erased, not holding an old copy
    assert len(seqs) == 1 and keyslots == 1 and bootmax == 71
    assert img.count(key) == 1                          # the key is in the flash exactly once


def test_nonce_is_hmac_of_boot_connection_and_cycles(dev, tmp_path):
    store = make_store(tmp_path)
    pv = V.Provisioner(FakeLink(dev), store, sleep=lambda s: None)
    assert dev.ask("nonce 5") == "refused"             # no key yet
    dev.presence(1)
    pv.begin()
    dev.presence(1)
    pv.wait_commit(timeout=5)
    key = store.load_active()
    seen = set()
    for boot in (1, 2, 3):
        if boot > 1:
            assert dev.reboot() == boot
        for conn in (1, 2, 3):
            out = dev.ask("nonce 12345")
            nd, rest = out.split(" ", 1)
            assert rest == "boot=%d conn=%d" % (boot, conn)
            want = stdhmac.new(key, b"OZW1 nonce2" + struct.pack("<III", boot, conn, 12345), hashlib.sha256).digest()[:8]
            assert bytes.fromhex(nd) == want
            seen.add(nd)
    assert len(seen) == 9                               # same cycle count each time, never the same nonce twice


# ---------------------------------------------------------------- the PC's key store

def test_key_store_round_trip_and_promotion(tmp_path):
    st = make_store(tmp_path)
    assert st.load_active() is None and st.load_pending() is None
    st.save_pending(KEY)
    assert st.load_pending() == KEY and st.load_active() is None
    st.promote_pending(V.key_id(KEY))
    assert st.load_active() == KEY and st.load_pending() is None
    st.save_pending(KEY2)
    assert st.load_active() == KEY                      # a pending key does not replace the working one
    with pytest.raises(V.ProvisionError):
        st.promote_pending("0000")
    st.discard_pending()
    st.delete_active()
    assert st.load_active() is None
    st.delete_active()                                  # idempotent


def test_key_store_detects_damage(tmp_path):
    st = make_store(tmp_path)
    st.save_pending(KEY)
    p = st.pending_path
    raw = bytearray(open(p, "rb").read())
    raw[-1] ^= 1
    open(p, "wb").write(bytes(raw))
    with pytest.raises(V.ProvisionError):
        st.load_pending()
    open(p, "wb").write(b"junk")
    with pytest.raises(V.ProvisionError):
        st.load_pending()


@pytest.mark.skipif(sys.platform.startswith("win"), reason="POSIX file modes")
def test_key_store_refuses_group_readable_file(tmp_path):
    st = make_store(tmp_path)
    st.save_pending(KEY)
    assert os.stat(st.pending_path).st_mode & 0o077 == 0
    os.chmod(st.pending_path, 0o644)
    with pytest.raises(V.ProvisionError):
        st.load_pending()


@pytest.mark.skipif(not sys.platform.startswith("win"), reason="DPAPI is Windows only")
def test_dpapi_protects_the_file(tmp_path):
    st = V.KeyStore(str(tmp_path / "k"), V.DpapiProtector())
    st.save_pending(KEY)
    raw = open(st.pending_path, "rb").read()
    assert KEY not in raw                               # the key is not in the file in the clear
    assert st.load_pending() == KEY
    raw2 = bytearray(raw)
    raw2[-3] ^= 0xFF
    open(st.pending_path, "wb").write(bytes(raw2))
    with pytest.raises(V.ProvisionError):
        st.load_pending()


def test_default_directory_is_outside_appdata_roaming_and_creates_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    d = V.default_directory()
    assert d.startswith(str(tmp_path)) and d.endswith(os.path.join("OpenZoom", "keys"))
    assert not os.path.exists(str(tmp_path / "local")) and not os.path.exists(str(tmp_path / "xdg"))
    assert "Roaming" not in d and "settings.json" not in d


# ---------------------------------------------------------------- the key is never printed or logged

def test_key_never_appears_in_output_or_errors(dev, tmp_path, capsys):
    store = make_store(tmp_path)
    pv = V.Provisioner(FakeLink(dev), store, sleep=lambda s: None)
    keys = []
    orig = V.new_key
    V.new_key = lambda: (keys.append(orig()) or keys[-1])
    try:
        with pytest.raises(V.ProvisionError) as e:      # window closed: an error message is built
            pv.begin()
        dev.presence(1)
        pv.begin()
        dev.presence(1)
        pv.wait_commit(timeout=5)
    finally:
        V.new_key = orig
    out = capsys.readouterr()
    for k in keys:
        assert k.hex() not in out.out + out.err + str(e.value)
    src = open(os.path.join(HERE, "..", "openzoom_app", "ble_provision.py")).read()
    assert "print(" not in src and "logging" not in src


def test_no_command_returns_the_key(dev, tmp_path):
    """Every reply the screen can give to every 0x68 and 0x69 frame is 9 bytes of status and ids, never key material."""
    store = make_store(tmp_path)
    pv = V.Provisioner(FakeLink(dev), store, sleep=lambda s: None)
    dev.presence(1)
    pv.begin()
    dev.presence(1)
    pv.wait_commit(timeout=5)
    key = store.load_active()
    replies = []
    for op in range(256):
        for extra in (b"", b"\x00" * 3, bytes(range(40))):
            for cmd in (0x68, 0x69):
                r = dev.frame(cmd, bytes([0, op]) + extra)
                if r:
                    replies.append(r)
    assert replies and all(len(r) == 9 for r in replies)
    assert all(key[:4] not in r and key[-4:] not in r for r in replies)


def test_a_lost_answer_does_not_end_the_pairing(dev, tmp_path):
    """The screen saves the key while this PC asks: one answer that got lost there left the PC with the old key and the screen with the new one."""
    store = make_store(tmp_path)
    real = FakeLink(dev)
    lose = []

    class Link:
        def request(self, *a, **k):
            return None if lose and lose.pop() else real.request(*a, **k)
    pv = V.Provisioner(Link(), store, sleep=lambda s: None)
    dev.presence(1)
    kid = pv.begin()
    dev.presence(1)
    lose[:] = [True, True]
    assert pv.wait_commit(timeout=5) == kid and store.active_id() == kid
