"""USB receiver for 2.4 GHz (docs/spec.md section 7). The radio part is the same circuit as on the main board, so two receivers also
serve as the radio test: one plays the keyboard. Test pads carry the serial link to the keyboard chip and the debug lines."""
import os
import kisch
from kisch import NC, Sheet
from parts import C4, C6, L8, LCSC, R4

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "receiver")
s = Sheet("receiver", "OpenZoom HE receiver", "A4")
s.text(20, 14, "USB receiver: same radio circuit as the keyboard", 3)


def cap(ref, val, x, y, net):
    s.two("C", ref, val, x, y, net, "GND", C6 if val == "4.7uF" else C4, LCSC[val])


gnd = {k: "GND" for k in ("A1", "A12", "B1", "B12", "SH")}
s.part("Connector:USB_C_Receptacle_USB2.0_16P", "J1", "TYPE-C-31-M-12", 35, 50,
       {**gnd, "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A5": "USB_CC1", "B5": "USB_CC2", "A6": "USB_D_P",
        "B6": "USB_D_P", "A7": "USB_D_N", "B7": "USB_D_N", "A8": NC, "B8": NC},
       "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", LCSC["TYPE-C-31-M-12"], ref_at=(35, 25), val_at=(35, 77))
s.two("R", "R5", "5.1k", 65, 72, "USB_CC1", "GND", R4, LCSC["5.1k"])
s.two("R", "R6", "5.1k", 85, 72, "USB_CC2", "GND", R4, LCSC["5.1k"])
for n in (1, 2):
    s.part("Mechanical:MountingHole", "H%d" % n, "M2", 190 + 12 * n, 170, {}, "MountingHole:MountingHole_2.2mm_M2")
s.part("Power_Protection:USBLC6-2SC6", "U3", "USBLC6-2SC6", 75, 45, {"1": "USB_D_P", "6": "USB_D_P", "3": "USB_D_N", "4": "USB_D_N", "5": "VBUS", "2": "GND"},
       "Package_TO_SOT_SMD:SOT-23-6", LCSC["USBLC6-2SC6"], ref_at=(86, 34), val_at=(90, 56))
s.part("Regulator_Linear:TLV75733PDBV", "U2", "TLV75733PDBV", 135, 40, {"1": "VBUS", "3": "VBUS", "2": "GND", "4": NC, "5": "+3.3V"},
       "Package_TO_SOT_SMD:SOT-23-5", LCSC["TLV75733PDBV"], ref_at=(135, 30), val_at=(143, 50))
cap("C6", "1uF", 112, 45, "VBUS")
cap("C7", "1uF", 160, 45, "+3.3V")
s.part("openzoom_he:CH585F", "U1", "CH585F", 135, 110, {"4": "+3.3V", "3": "RADIO_SW", "2": "RADIO_CORE", "25": "RADIO_CORE", "23": "RADIO_REF",
       "22": "R_XIN", "21": "R_XOUT", "19": "RESET", "9": "DEBUG_1", "10": "DEBUG_2", "20": "BUTTON", "33": "GND", "24": "R_ANT", "28": "RX", "29": "TX",
       "11": "USB_D_P", "12": "USB_D_N", "13": "USB_SLOW_P", "14": "USB_SLOW_N", "17": "LED",
       **{k: NC for k in ("1", "5", "6", "7", "8", "15", "16", "18", "26", "27", "30", "31", "32")}},
       "Package_DFN_QFN:QFN-32-1EP_4x4mm_P0.4mm_EP2.65x2.65mm", LCSC["CH585F"], ref_at=(135, 78), val_at=(135, 144))
# Reports go over the fast USB port. The chip's built-in update program most likely answers only on the slow port, so that one shares the plug;
# the resistors keep its pins from loading the fast lines.
s.two("R", "R3", "22", 205, 125, "USB_D_P", "USB_SLOW_P", R4, LCSC["22"])
s.two("R", "R4", "22", 230, 125, "USB_D_N", "USB_SLOW_N", R4, LCSC["22"])
s.part("Device:L", "L1", "10uH", 45, 95, {"1": "RADIO_SW", "2": "RADIO_CORE"}, L8, LCSC["10uH"], ref_at=(52, 93), val_at=(53, 97))
cap("C1", "4.7uF", 70, 95, "RADIO_CORE")
cap("C2", "100nF", 90, 95, "RADIO_CORE")
cap("C3", "1uF", 90, 120, "RADIO_REF")
cap("C4", "2.2uF", 45, 120, "+3.3V")
cap("C5", "100nF", 70, 120, "+3.3V")
s.part("Device:Crystal_GND24", "Y1", "32MHz", 55, 145, {"1": "R_XIN", "3": "R_XOUT", "2": "GND", "4": "GND"},
       "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", LCSC["32MHz"], ref_at=(62, 137), val_at=(64, 153), note="load capacitors are inside the radio chip")
s.part("Device:R", "R1", "0", 205, 80, {"1": "R_ANT", "2": "ANT_FEED"}, R4, LCSC["0"], ref_at=(211, 78), val_at=(211, 82), note="antenna tuning, value after measurement")
for ref, x, net in (("C8", 188, "R_ANT"), ("C9", 228, "ANT_FEED")):
    s.part("Device:C", ref, "tune", x, 100, {"1": net, "2": "GND"}, C4, dnp=True, ref_at=(x + 5, 98), val_at=(x + 6, 102), note="antenna tuning, value after measurement")
s.part("Device:Antenna_Shield", "AE1", "2.4GHz", 255, 80, {"1": "ANT_FEED", "2": "GND"}, "RF_Antenna:Texas_SWRA117D_2.4GHz_Left", ref_at=(264, 75), val_at=(266, 79))
s.part("Switch:SW_Push", "SW1", "TS-1187A", 205, 40, {"1": "GND", "2": "BUTTON"}, "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", LCSC["TS-1187A"],
       ref_at=(205, 32), val_at=(205, 48), note="pairing; held while plugging in: update over USB")
s.part("Device:LED", "D1", "red", 235, 40, {"1": "LED", "2": "LED_A"}, "LED_SMD:LED_0603_1608Metric", LCSC["red LED"], ref_at=(235, 34), val_at=(235, 46))
s.two("R", "R2", "3.3k", 262, 40, "+3.3V", "LED_A", R4, LCSC["3.3k"])
for i, net in enumerate(("GND", "+3.3V", "RX", "TX", "RESET", "DEBUG_1", "DEBUG_2")):
    s.part("Connector:TestPoint", "TP%d" % (1 + i), net, 40 + 22 * i, 170, {"1": net}, "TestPoint:TestPoint_Pad_D1.5mm",
           ref_at=(44 + 22 * i, 163), val_at=(44 + 22 * i, 166))
for net, x in (("VBUS", 215), ("GND", 235)):
    s.flag(net, x, 150)
assert len(s.parts) == len(set(s.parts)), "same name used twice"
os.makedirs(OUT, exist_ok=True)
s.write(OUT)
kisch.write_tables(OUT, sorted({i.split(":")[0] for i in s.syms} - {"openzoom_he"}), sorted(s.fplibs - {"openzoom_he"}))
