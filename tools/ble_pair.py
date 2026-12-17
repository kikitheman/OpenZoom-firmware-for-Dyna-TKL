"""Pairs this PC with the screen module's radio: a new random key goes once over the cable, through the keyboard
(docs/screen-bluetooth.md 8.12). The key is kept in your user profile and is never printed.

    python tools/ble_pair.py

Needs keyboard firmware with key pairing and a screen firmware with the radio. Close the app first."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pc-app"))

from openzoom_app import ble_provision as P, hid, oza  # noqa: E402

def main() -> int:
    path = hid.find_raw_path()
    if not path:
        print("No keyboard found.")
        return 2
    tr = hid.Transport(path)
    try:
        print("Paired. Key id %s." % P.pair_over_cable(oza.UsbLink(tr), P.KeyStore(), print))
        return 0
    except P.ProvisionError as e:
        print(e)
        return 1
    finally:
        tr.close()


if __name__ == "__main__":
    sys.exit(main())
