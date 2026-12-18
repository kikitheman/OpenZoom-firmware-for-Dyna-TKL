"""The radio words are taken from the user's own module (docs/screen-bluetooth.md 8.10). Only synthetic data here: made-up numbers, never the maker's."""
import hashlib
import struct

from openzoom_app import radiowords as R


def fake_words(seed):
    return [(seed * 2654435761 + i * 40503) & 0xFFFFFFFF for i in range(R.STOCK_TABLE_WORDS)]


def fake_stock(seed=7):
    """A made-up 'maker firmware' (FW_END bytes) with a made-up table at the maker's table offset, and its checksum."""
    data = bytearray(b"\xff" * R.FW_END)
    table = b"".join(struct.pack("<I", w) for w in fake_words(seed))
    data[R.STOCK_TABLE_OFFSET:R.STOCK_TABLE_OFFSET + len(table)] = table
    return bytes(data), {hashlib.sha256(table).hexdigest()}


def release_image():
    img = bytearray(b"\xff" * R.FW_END)
    img[0:64] = bytes(range(64))
    tag = b"OpenZoom screen firmware v5"
    img[0x100:0x100 + len(tag)] = tag
    return bytes(img)


def test_block_round_trip_and_crc():
    words = [0x01020304 + i for i in range(len(R.RADIO_INDICES))]
    blk = R.block_from_words(words)
    assert len(blk) == R.BLOCK_SIZE
    assert R.words_from_block(blk) == words
    bad = bytearray(blk)
    bad[12] ^= 1
    assert R.words_from_block(bytes(bad)) is None
    assert R.words_from_block(b"\xff" * R.BLOCK_SIZE) is None


def test_from_stock_only_with_a_known_checksum():
    stock, known = fake_stock()
    w = R.words_from_stock(stock, known)
    assert w == [fake_words(7)[i] for i in R.RADIO_INDICES]
    assert R.words_from_stock(stock, {"0" * 64}) is None          # another version: not guessed at
    assert R.words_from_stock(b"\xff" * 100, known) is None
    assert R.words_from_stock(stock) is None                     # the real checksum list does not know the made-up table


def test_patch_takes_words_from_the_makers_firmware():
    stock, known = fake_stock()
    out, note = R.patch_image(release_image(), stock, known)
    assert out[:R.BLOCK_OFFSET] == release_image()[:R.BLOCK_OFFSET]
    assert R.words_from_block(out[R.BLOCK_OFFSET:R.BLOCK_OFFSET + R.BLOCK_SIZE]) == [fake_words(7)[i] for i in R.RADIO_INDICES]
    assert "maker" in note or "module's own" in note
    assert not any(("%08x" % w) in note.lower() for w in fake_words(7))   # the sentence never carries a word


def test_patch_carries_words_over_from_our_own_firmware():
    stock, known = fake_stock()
    first, _ = R.patch_image(release_image(), stock, known)       # what is on the module after the first install
    second, note = R.patch_image(release_image(), first, known)   # the next update: the maker's firmware is gone
    assert second == first
    assert "already on the module" in note


def test_patch_without_words_leaves_the_radio_off_and_changes_nothing():
    img = release_image()
    out, note = R.patch_image(img, b"\xff" * R.FW_END)
    assert out == img and R.block_is_empty(out)
    out2, note2 = R.patch_image(img, bytes(R.FW_END))            # some unknown firmware
    assert out2 == img and "radio stays off" in note2


def test_an_image_that_already_carries_words_is_left_alone():
    stock, known = fake_stock(3)
    img, _ = R.patch_image(release_image(), stock, known)
    other, _ = fake_stock(9)
    out, note = R.patch_image(img, other, {hashlib.sha256(other[R.STOCK_TABLE_OFFSET:R.STOCK_TABLE_OFFSET + 336]).hexdigest()})
    assert out == img and "already in the image" in note


def test_release_image_never_holds_words():
    assert R.block_is_empty(release_image())
    assert R.BLOCK_OFFSET + R.BLOCK_SIZE == R.FW_END


def test_the_big_image_gets_its_block_at_its_own_end():
    block = R.block_from_words(list(range(100, 100 + len(R.RADIO_INDICES))))
    current = bytearray(b"\xff" * R.FW_END)
    current[R.BLOCK_OFFSET:] = block
    out, _ = R.patch_image(b"\xff" * R.FW_BIG, bytes(current))
    assert len(out) == R.FW_BIG and out[-R.BLOCK_SIZE:] == block
    assert out[:-R.BLOCK_SIZE] == b"\xff" * (R.FW_BIG - R.BLOCK_SIZE)


def test_a_module_that_lost_the_words_gets_them_from_the_users_backup(tmp_path):
    stock, known = fake_stock()
    ours = bytes(R.FW_BIG)                                        # an earlier OpenZoom image without the words
    (tmp_path / "screen_firmware_backup_20261201_000000_aaaaaaaa.bin").write_bytes(stock)
    (tmp_path / "screen_firmware_backup_20261202_000000_bbbbbbbb.bin").write_bytes(b"\x00" * R.FW_END)    # newer, but not one we know
    (tmp_path / "notes.bin").write_bytes(stock)
    out, note = R.patch_image(b"\xff" * R.FW_BIG, ours, known, str(tmp_path))
    assert R.words_from_module(out) == (R.words_from_stock(stock, known), "own") and "backup" in note
    assert out[:R.FW_BIG - R.BLOCK_SIZE] == b"\xff" * (R.FW_BIG - R.BLOCK_SIZE)


def test_without_a_backup_the_image_stays_as_it_is(tmp_path):
    image = b"\xff" * R.FW_BIG
    for folder in (None, str(tmp_path), str(tmp_path / "missing")):
        out, note = R.patch_image(image, bytes(R.FW_BIG), {"x"}, folder)
        assert out == image and "stays off" in note
