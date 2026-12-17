"""Put the radio words into a screen firmware image, taken from a firmware dump of YOUR OWN module (for local test builds).

    python tools/radiowords_patch.py <image.bin> <your module's firmware dump> <output.bin>

The dump can be the module maker's firmware (a backup the update tool saved in ~/OpenZoom/backups, or a read of the module's first
0x26000 bytes) or an OpenZoom image that already carries the words. Nothing is printed except whether it worked: the words
are the maker's data, they stay on your machine and the output file must not be shared or published.
Normally you do not need this: the update tool does the same thing automatically when it writes the screen firmware."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pc-app"))
from openzoom_app import radiowords as R  # noqa: E402


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    image = open(argv[0], "rb").read()
    dump = open(argv[1], "rb").read()
    if len(image) not in (R.FW_END, R.FW_BIG):
        print("The image must be %d or %d bytes." % (R.FW_END, R.FW_BIG))
        return 1
    out, note = R.patch_image(image, dump[:R.FW_END])
    print(note)
    if out == image:
        return 1
    with open(argv[2], "wb") as f:
        f.write(out)
    print("Wrote %s. Keep it private: it contains the module maker's radio data." % argv[2])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
