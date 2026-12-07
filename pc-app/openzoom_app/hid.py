"""Picks the raw-HID backend for this operating system: find_raw_path() and Transport."""
import sys

if sys.platform.startswith("win"):
    from .hid_win import find_raw_path, Transport
elif sys.platform.startswith("linux"):
    from .hid_linux import find_raw_path, Transport
else:  # macOS etc.: not supported yet
    from .via import TransportError

    def find_raw_path():
        return None

    class Transport:
        def __init__(self, path, timeout=1.0):
            raise TransportError("Keyboard access over USB is not supported on this system yet.")
