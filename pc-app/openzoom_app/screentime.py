"""Date and time for the keyboard screen (screen command 0x38), built from the PC's local time.

Frame (zoom-sync boards/zoom-tkl-dyna abi.rs `datetime`, read; test time_packet_matches_reference):
  payload 10 bytes: 00 01 | year (BE, 2) | month | day | hour (0-23) | minute | second | day of week (0 = Sunday)
  A5 frame, carried in Raw-HID 0x1C report type 3. The firmware remembers the last 0x38 and resends it
  (zd_screen_keep.c). The screen answers a valid 0x38 frame with fe 00 (observed by the owner).
  The Dyna screen is 24-hour only (zoom-sync ignores use_12hr for this board), so there is no 12/24 switch.
"""
from . import weather as W

CMD_DATETIME = 0x38


def dow_sunday0(dt) -> int:
    """Python weekday (Monday = 0 .. Sunday = 6) -> screen day of week (Sunday = 0 .. Saturday = 6)."""
    return (dt.weekday() + 1) % 7


def time_payload(dt) -> bytes:
    if not 1970 <= dt.year <= 65535:
        raise ValueError("year out of range")
    return bytes([0x00, 0x01]) + dt.year.to_bytes(2, "big") + bytes(
        [dt.month, dt.day, dt.hour, dt.minute, dt.second, dow_sunday0(dt)])


def time_report(dt) -> bytes:
    return W.hid_report(W.screen_frame(CMD_DATETIME, time_payload(dt)), 3)
