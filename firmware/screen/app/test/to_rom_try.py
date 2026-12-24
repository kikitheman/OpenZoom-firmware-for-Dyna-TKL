"""One try of the way into the module's boot ROM without cutting its power (to_rom.h). Reads 128 bytes and starts the screen again; writes nothing.

    python firmware/screen/app/test/to_rom_try.py

Needs a screen firmware with command 0x7E (built after v1.0.0). Close the OpenZoom app first: one program at a time on the cable. If the module does not come up in its
boot ROM within 4 seconds this says so and ends; then taking the top half of the keyboard off and on starts the screen as always."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "..", "pc-app"))

CMD, WORD = 0x7E, b"\x00TOROM5A"


def attempt(link, rom, F, clock=time.monotonic, sleep=time.sleep):
    """-> (worked, sentence)."""
    answer = link.request(CMD, WORD, 1.2)
    if not answer or len(answer) < 2 or answer[0] != 0xFE:
        return False, "The screen does not know the command: its firmware is older."
    if answer[1] != 0:
        return False, "The screen refused (status %d): is an upload running?" % answer[1]
    # the screen resets once the keyboard has been silent for 0.4 s; arming stops the keyboard's own traffic. A read, not a restore: it cannot write.
    if rom.ask(0, (0).to_bytes(4, "little") + (128).to_bytes(2, "little") + bytes([0]))[2] != 1:
        return False, "The keyboard is busy with another screen session."
    end = clock() + 4.0
    step = F.ARMED
    while clock() < end:
        step, err, r = rom.step()
        if step in (F.DONE, F.FAILED, F.STUCK):
            break
        sleep(0.02)
    if step == F.ARMED:
        rom.ask(3)
        return False, "No greeting from the boot ROM: the reset does not open the window, or the screen did not reset."
    if step != F.DONE or not err & 0x80:
        return False, "The boot ROM greeted, but the read failed (step %d, error %d)." % (step, err & 0x3F)
    head = rom.fetch(128)
    good = len(head) == 128 and head[0x60:0x64] == bytes.fromhex("51525251")
    return good, "It works: greeting, read and start without cutting the power." if good else "The boot ROM answered, but the image header looks wrong."


def main():
    from openzoom_app import hid, oza, screenflash as F
    path = hid.find_raw_path()
    if not path:
        print("Keyboard not found (USB cable).")
        return 1
    t = hid.Transport(path)
    try:
        good, text = attempt(oza.UsbLink(t), F.Rom(t), F)
        print(text)
        return 0 if good else 1
    finally:
        t.close()


if __name__ == "__main__":
    sys.exit(main())
