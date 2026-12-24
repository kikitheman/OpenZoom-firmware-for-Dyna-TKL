"""USB-C board (docs/spec.md section 6). The protection circuit (fuse, surge diode, ESD part, CC resistors, one grounded screw)
follows the Unified Daughterboard C5, MIT licence, see THIRD_PARTY.md. The battery sockets and the 14-wire cable are ours."""
import os
import kisch
from cable import CABLE_PINS
from kisch import NC, Sheet
from parts import C4, LCSC, R4

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "usb-board")
s = Sheet("usb-board", "OpenZoom HE USB-C board", "A4")
s.text(20, 14, "USB-C board: USB, protection, two cells, cable to the main board", 3)
gnd = {k: "GND" for k in ("A1", "A12", "B1", "B12", "SH")}
s.part("Connector:USB_C_Receptacle_USB2.0_16P", "J1", "TYPE-C-31-M-12", 45, 65,
       {**gnd, "A4": "VBUS_IN", "A9": "VBUS_IN", "B4": "VBUS_IN", "B9": "VBUS_IN", "A5": "USB_CC1", "B5": "USB_CC2", "A6": "USB_D_P",
        "B6": "USB_D_P", "A7": "USB_D_N", "B7": "USB_D_N", "A8": NC, "B8": NC},
       "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", LCSC["TYPE-C-31-M-12"], ref_at=(45, 40), val_at=(45, 92))
s.two("R", "R1", "5.1k", 85, 45, "USB_CC1", "GND", R4, LCSC["5.1k"])
s.two("R", "R2", "5.1k", 105, 45, "USB_CC2", "GND", R4, LCSC["5.1k"])
s.part("Power_Protection:TPD4E05U06DQA", "U1", "TPD4E05U06DQA", 105, 85,
       {"1": "USB_CC2", "10": "USB_CC2", "2": "USB_D_P", "9": "USB_D_P", "4": "USB_D_N", "7": "USB_D_N", "5": "USB_CC1", "6": "USB_CC1",
        "3": "GND", "8": "GND"}, "Package_SON:USON-10_2.5x1.0mm_P0.5mm", LCSC["TPD4E05U06DQA"], ref_at=(105, 70), val_at=(105, 102),
       note="each line passes through two pads")
s.two("Polyfuse", "F1", "2A", 130, 45, "VBUS_IN", "VBUS", "Fuse:Fuse_1206_3216Metric", LCSC["2A"])
s.part("Device:D_Zener", "D1", "SMF6.0A", 155, 45, {"1": "VBUS", "2": "GND"}, "Diode_SMD:D_SOD-123F", LCSC["SMF6.0A"],
       ref_at=(155, 40), val_at=(155, 50), note="surge diode, bar side to VBUS")
s.two("C", "C1", "1uF", 180, 45, "VBUS", "GND", C4, LCSC["1uF"])
s.two("C", "C2", "100nF", 200, 45, "VBUS", "GND", C4, LCSC["100nF"])
s.part("Connector_Generic_MountingPin:Conn_01x14_MountingPin", "J2", "SM14B-GHS-TB", 170, 100, {**CABLE_PINS, "MP": "GND"},
       "Connector_JST:JST_GH_SM14B-GHS-TB_1x14-1MP_P1.25mm_Horizontal", LCSC["SM14B-GHS-TB"], ref_at=(178, 78), val_at=(182, 124))
for ref, cell, y in (("J3", "A", 85), ("J4", "B", 115)):
    s.part("Connector_Generic_MountingPin:Conn_01x02_MountingPin", ref, "XY-S2B-PH-SM4-TB", 235, y,
           {"1": "BAT_%s" % cell, "2": "GND", "MP": "GND"}, "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal",
           LCSC["XY-S2B-PH-SM4-TB"], ref_at=(243, y - 7), val_at=(250, y + 12), note="cell %s; plug type and polarity not measured yet" % cell)
for n, x in ((1, 40), (3, 80), (4, 100)):
    s.part("Mechanical:MountingHole", "H%d" % n, "M2", x, 130, {}, "MountingHole:MountingHole_2.2mm_M2")
s.part("Mechanical:MountingHole_Pad", "H2", "M2", 60, 130, {"1": "GND"}, "MountingHole:MountingHole_2.2mm_M2_Pad", note="the one screw that joins ground and case")
s.text(20, 170, "PLACEHOLDER: outline, screw holes and battery plug are not measured yet", 2)
for net, x in (("VBUS_IN", 90), ("VBUS", 110), ("GND", 130), ("BAT_A", 150), ("BAT_B", 170)):
    s.flag(net, x, 145)
assert len(s.parts) == len(set(s.parts)), "same name used twice"
os.makedirs(OUT, exist_ok=True)
s.write(OUT)
kisch.write_tables(OUT, sorted({i.split(":")[0] for i in s.syms}), sorted(s.fplibs))
