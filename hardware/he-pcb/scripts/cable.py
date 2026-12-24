"""The 14 wires between the USB-C board and the main board. Both ends use this one list.
Read backwards it is the same, except D+/D- and CC1/CC2: a cable fitted the wrong way round stops USB but harms nothing."""
CABLE = ("BAT_A", "GND", "BAT_B", "VBUS", "USB_CC2", "GND", "USB_D_P", "USB_D_N", "GND", "USB_CC1", "VBUS", "BAT_B", "GND", "BAT_A")
CABLE_PINS = {str(i + 1): net for i, net in enumerate(CABLE)}
SWAP = {"USB_CC1": "USB_CC2", "USB_CC2": "USB_CC1", "USB_D_P": "USB_D_N", "USB_D_N": "USB_D_P"}
assert [SWAP.get(n, n) for n in reversed(CABLE)] == list(CABLE), "a reversed cable would connect the wrong lines"
