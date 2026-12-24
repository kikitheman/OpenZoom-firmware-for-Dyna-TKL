"""4-key test board for sensor option A (docs/spec.md section 4). Run with KiCad's Python or any Python 3.
--hand: the same circuit with larger parts for soldering by hand, written to kicad/test-board-hand."""
import os
import sys
import kisch
from kisch import NC, Sheet
from parts import C4, C6, LCSC, R4

HERE = os.path.dirname(os.path.abspath(__file__))
HAND = "--hand" in sys.argv
NAME = "test-board-hand" if HAND else "test-board"
OUT = os.path.join(HERE, "..", "kicad", NAME)
s = Sheet(NAME, "OpenZoom HE test board, 4 keys" + (", hand soldered" if HAND else ""), "A2")
cn = rn = 0
R8, C8 = "Resistor_SMD:R_0805_2012Metric_Pad1.20x1.40mm_HandSolder", "Capacitor_SMD:C_0805_2012Metric_Pad1.18x1.45mm_HandSolder"
R6, C6H = "Resistor_SMD:R_0603_1608Metric_Pad0.98x0.95mm_HandSolder", "Capacitor_SMD:C_0603_1608Metric_Pad1.08x0.95mm_HandSolder"
SMALL = {"C15", "C16", "C17", "C18", "C19", "C20", "R6", "R7", "R8", "R9"}  # beside a sensor: 0603 is the largest that fits
BIG = {  # what the hand soldered board uses instead
    "Package_TO_SOT_SMD:SOT-23-5": "Package_TO_SOT_SMD:SOT-23-5_HandSoldering", "Package_TO_SOT_SMD:SOT-23-6": "Package_TO_SOT_SMD:SOT-23-6_Handsoldering",
    "Fuse:Fuse_0805_2012Metric": "Fuse:Fuse_0805_2012Metric_Pad1.15x1.40mm_HandSolder",
    "LED_SMD:LED_0603_1608Metric": "LED_SMD:LED_0805_2012Metric_Pad1.15x1.40mm_HandSolder",
    "Package_QFP:LQFP-64_7x7mm_P0.4mm": "Package_QFP:LQFP-64_10x10mm_P0.5mm"} if HAND else {}
MCU = "AT32F405RCT7" if HAND else "AT32F405RCT7-7"  # same chip and pins, 10 x 10 instead of 7 x 7 mm


def small(ref, val, fp):
    """Outline and part number of a resistor or capacitor."""
    if not HAND:
        return fp, LCSC[val]
    size = "0603" if ref in SMALL else "0805"
    return ((R6 if size == "0603" else R8) if ref[0] == "R" else C6H if size == "0603" else C8), LCSC[val + " " + size]


def cap(val, x, y, a, b="GND", fp=C4, **kw):
    global cn
    cn += 1
    if HAND and val == "4.7uF":
        val = "10uF"  # one part number less
    s.two("C", "C%d" % cn, val, x, y, a, b, *small("C%d" % cn, val, fp), **kw)


def res(val, x, y, a, b, **kw):
    global rn
    rn += 1
    s.two("R", "R%d" % rn, val, x, y, a, b, *small("R%d" % rn, val, R4), **kw)


# --- USB and power -------------------------------------------------------------------------------------------------
s.text(20, 18, "USB-C, 480 Mbit/s, and power", 3)
s.box(18, 25, 270, 92)
gnd = {k: "GND" for k in ("A1", "A12", "B1", "B12", "SH")}
s.part("Connector:USB_C_Receptacle_USB2.0_16P", "J1", "USB4105-GF-A" if HAND else "TYPE-C-31-M-12", 45, 65,
       {**gnd, "A4": "VBUS", "A9": "VBUS", "B4": "VBUS", "B9": "VBUS", "A5": "CC1", "B5": "CC2", "A6": "USB_CON_P", "B6": "USB_CON_P",
        "A7": "USB_CON_N", "B7": "USB_CON_N", "A8": NC, "B8": NC},
       *(("Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "") if HAND else
         ("Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", LCSC["TYPE-C-31-M-12"])), ref_at=(45, 40), val_at=(45, 92))
res("5.1k", 82, 55, "CC1", "GND")
res("5.1k", 97, 55, "CC2", "GND")
s.part("Power_Protection:USBLC6-2SC6", "U1", "USBLC6-2SC6", 122, 88,
       {"1": "USB_CON_N", "6": "USB_D_N", "3": "USB_CON_P", "4": "USB_D_P", "2": "GND", "5": "VBUS"},
       BIG.get("Package_TO_SOT_SMD:SOT-23-6", "Package_TO_SOT_SMD:SOT-23-6"), LCSC["USBLC6-2SC6"], ref_at=(135, 78), val_at=(140, 98))
s.two("Polyfuse", "F1", "500mA", 118, 55, "VBUS", "+5V", BIG.get("Fuse:Fuse_0805_2012Metric", "Fuse:Fuse_0805_2012Metric"), LCSC["500mA"])
cap("10uF", 135, 55, "+5V", fp=C6)
ldo = {"IN": "+5V", "EN": "+5V", "GND": "GND", "NC": NC}
s.part("Regulator_Linear:TLV75733PDBV", "U2", "TLV75733PDBV", 170, 50, {**ldo, "OUT": "+3.3V"}, BIG.get("Package_TO_SOT_SMD:SOT-23-5", "Package_TO_SOT_SMD:SOT-23-5"),
       LCSC["TLV75733PDBV"], ref_at=(170, 40), val_at=(178, 60))
s.part("Regulator_Linear:TLV75733PDBV", "U3", "TLV75733PDBV", 170, 88, {**ldo, "OUT": "+3.3VA"}, BIG.get("Package_TO_SOT_SMD:SOT-23-5", "Package_TO_SOT_SMD:SOT-23-5"),
       LCSC["TLV75733PDBV"], ref_at=(170, 78), val_at=(178, 98), note="Sensors, multiplexers and the ADC share this supply")
cap("1uF", 150, 60, "+5V")
cap("1uF", 150, 98, "+5V")
cap("10uF", 195, 60, "+3.3V", fp=C6)
cap("10uF", 195, 98, "+3.3VA", fp=C6)
for n, (net, x) in enumerate((("VBUS", 215), ("+5V", 228), ("+3.3V", 241), ("+3.3VA", 254), ("GND", 267))):
    if net in ("VBUS", "GND", "+5V"):
        s.flag(net, x, 50)
s.part("Device:LED", "D5", "red", 238, 95, {"1": "GND", "2": "PWR_LED"}, BIG.get("LED_SMD:LED_0603_1608Metric", "LED_SMD:LED_0603_1608Metric"), LCSC["red LED 0805" if HAND else "red LED"],
       ref_at=(238, 90), val_at=(238, 100))
res("5.1k", 262, 92, "+3.3V", "PWR_LED")

# --- main chip ------------------------------------------------------------------------------------------------------
s.text(20, 125, "Main chip: same type and same pins as planned for the full board", 3)
s.box(18, 132, 270, 150)
used = {"VDD": "+3.3V", "VDDA": "+3.3VA", "VSS": "GND", "VSSA": "GND", "NRST": "NRST", "PF11/BOOT0": "BOOT0",
        "PF0/HEXT_IN": "XIN", "PF1/HEXT_OUT": "XOUT", "OTGHS1_R": "USB_RREF", "OTGHS1_D-": "USB_D_N", "OTGHS1_D+": "USB_D_P",
        "PC0": "ADC0", "PC6": "MUX_A0", "PC7": "MUX_A1", "PC8": "MUX_A2", "PC9": "MUX_EN_A", "PC11": "MUX_EN_B",
        "PB0": "GROUP0", "PB1": "GROUP1", "PB8": "LED_DATA", "PA13/SWDIO": "SWDIO", "PA14/SWCLK": "SWCLK", "PA2": "UART_TX", "PA3": "UART_RX"}
pins = {}
for num, name, *_ in kisch.pins_of(kisch.lib_symbol("openzoom_he:AT32F405RCT7-7")):
    pins[num] = used.get(name, NC)
assert set(used.values()) == {p for p in pins.values() if p}
s.part("openzoom_he:AT32F405RCT7-7", "U4", MCU, 85, 205, pins, BIG.get("Package_QFP:LQFP-64_7x7mm_P0.4mm", "Package_QFP:LQFP-64_7x7mm_P0.4mm"), LCSC[MCU],
       ref_at=(85, 153), val_at=(85, 258))
for i in range(3):
    cap("100nF", 150 + 15 * i, 155, "+3.3V", note="one at each VDD pin")
cap("4.7uF", 195, 155, "+3.3V", fp=C6)
cap("100nF", 210, 155, "+3.3VA", note="at VDDA")
cap("1uF", 225, 155, "+3.3VA", note="at VDDA")
if HAND:
    s.two("Crystal", "Y1", "12MHz", 165, 192, "XIN", "XOUT", "Crystal:Crystal_HC49-4H_Vertical", LCSC["12MHz HC-49S"], note="wired part, on the top side")
else:
    s.part("Device:Crystal_GND24", "Y1", "12MHz", 165, 192, {"1": "XIN", "3": "XOUT", "2": "GND", "4": "GND"},
           "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", LCSC["12MHz"], ref_at=(172, 184), val_at=(174, 200))
cap("30pF", 195, 192, "XIN")
cap("30pF", 210, 192, "XOUT")
res("12k 1%", 235, 192, "USB_RREF", "GND", note="1 %, value fixed by the chip datasheet")
res("3.3k", 150, 228, "BOOT0", "GND", note="datasheet: 3.3 k or below")
cap("100nF", 215, 228, "NRST")
for ref, val, x, a, b in (("SW1", "RESET", 240, "NRST", "GND"), ("SW2", "BOOT", 180, "+3.3V", "BOOT0")):
    s.part("Switch:SW_Push", ref, val, x, 228, {"1": a, "2": b}, *(("Button_Switch_SMD:SW_SPST_PTS645Sx43SMTR92", "") if HAND else ("Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", LCSC["TS-1187A"])),
           ref_at=(x, 221), val_at=(x, 233))
s.part("Connector_Generic:Conn_01x06", "J2", "DEBUG", 200, 258,
       {"1": "+3.3V", "2": "SWDIO", "3": "SWCLK", "4": "UART_TX", "5": "UART_RX", "6": "GND"},
       "Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical", dnp=True, note="holes only, not fitted")

# --- sensors --------------------------------------------------------------------------------------------------------
s.text(300, 18, "Four keys. Each takes a magnetic switch or a 3/5-pin mechanical switch. A pressed mechanical switch pulls the line to 0 V", 3)
s.box(298, 25, 280, 150)
KEYS = (("GROUP0", None, "BA2"), ("GROUP1", "100pF", "BA2"), ("GROUP0", "220pF", "BA2"), ("GROUP1", None, "BA2"))  # keys 1 and 4 are equal: shows the spread between sensors
for i, (grp, out, kind) in enumerate(KEYS):
    n, y = i + 1, 48 + 34 * i
    s.part("openzoom_he:TMAG5253" + kind, "U%d" % (10 + n), "TMAG5253" + kind, 335, y,
           {"EN": grp, "VCC": "+3.3VA", "OUT": "SENSOR%d" % n, "EP": "GND", "GND": "GND"}, "openzoom_he:TI_DMR0004A_X2SON-4" + ("_Iron" if HAND else ""),
           LCSC["TMAG5253" + kind], "TMAG5253%sIQDMRR" % kind, note="exactly this version; 2.85 mm beside the centre of the key")
    res("3.3k", 368, y, "SENSOR%d" % n, "HE%d" % n, note="keeps the sensor safe when a mechanical switch closes")
    cap("100nF", 385, y, "+3.3VA", note="next to the sensor")
    if out:
        cap(out, 402, y, "HE%d" % n, note="next to the sensor")
    s.part("Connector:TestPoint", "TP%d" % n, "HE%d" % n, 425, y, {"1": "HE%d" % n}, "TestPoint:TestPoint_Pad_D1.0mm")
    s.part("Switch:SW_Push", "SW%d" % (10 + n), "MX socket", 455, y, {"1": "GND", "2": "HE%d" % n}, "openzoom_he:Key_MX_HE_Socket",
           LCSC["MX socket"], "CPG151101S11", note="socket only; a magnetic switch leaves the contacts open", ref_at=(455, y - 7), val_at=(455, y + 5))
res("100k", 490, 48, "GROUP0", "GND", note="sensors stay off until the chip drives the line")
res("100k", 490, 82, "GROUP1", "GND")

# --- multiplexers ---------------------------------------------------------------------------------------------------
s.text(300, 183, "Two multiplexers on one analog input, as on the full board", 3)
s.box(298, 190, 280, 92)
common = {"D": "MUX_OUT", "A0": "MUX_A0", "A1": "MUX_A1", "A2": "MUX_A2", "VDD": "+3.3VA", "GND": "GND", "NC": NC}
quiet = {"S%d" % n: "GND" for n in range(1, 9)}
s.part("openzoom_he:TMUX1208PWR", "U5", "TMUX1208PWR", 350, 222,
       {**common, **quiet, "S1": "HE1", "S2": "HE2", "S8": "MID_REF", "EN": "MUX_EN_A"}, "Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
       LCSC["TMUX1208PWR"], ref_at=(350, 207), val_at=(350, 240))
s.part("openzoom_he:TMUX1208PWR", "U6", "TMUX1208PWR", 430, 222,
       {**common, **quiet, "S1": "HE3", "S2": "HE4", "EN": "MUX_EN_B"}, "Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
       LCSC["TMUX1208PWR"], ref_at=(430, 207), val_at=(430, 240))
cap("100nF", 480, 205, "+3.3VA")
cap("100nF", 495, 205, "+3.3VA")
res("100", 515, 205, "MUX_OUT", "ADC0")
res("100k", 480, 232, "MUX_EN_A", "GND")
res("100k", 495, 232, "MUX_EN_B", "GND")
res("10k", 520, 232, "+3.3VA", "MID_REF", note="fixed half-supply level: shows the noise without a sensor")
res("10k", 540, 232, "MID_REF", "GND")
cap("100nF", 560, 232, "MID_REF")
s.part("Connector:TestPoint", "TP5", "ADC", 480, 262, {"1": "ADC0"}, "TestPoint:TestPoint_Pad_D1.0mm")
s.part("Connector:TestPoint", "TP6", "GROUP0", 500, 262, {"1": "GROUP0"}, "TestPoint:TestPoint_Pad_D1.0mm")
s.part("Connector:TestPoint", "TP7", "GND", 520, 262, {"1": "GND"}, "TestPoint:TestPoint_Pad_D1.0mm")

# --- lights ---------------------------------------------------------------------------------------------------------
s.text(20, 290, "Key lights: they show whether light data disturbs the sensors", 3)
s.box(18, 297, 560, 60)
s.part("74xGxx:74AHCT1G125", "U7", "74AHCT1G125", 60, 325, {"1": "GND", "2": "LED_DATA", "3": "GND", "4": "LED_5V", "5": "+5V"},
       BIG.get("Package_TO_SOT_SMD:SOT-23-5", "Package_TO_SOT_SMD:SOT-23-5"), LCSC["74AHCT1G125"], ref_at=(70, 316), val_at=(75, 338))
cap("100nF", 95, 325, "+5V")
res("100k", 32, 325, "LED_DATA", "GND", note="light data stays quiet while the chip starts")
for i in range(4):
    x = 140 + 95 * i
    s.part("LED:SK6812MINI-E", "D%d" % (i + 1), "SK6812MINI-E", x, 325,
           {"VDD": "+5V", "VSS": "GND", "DIN": "LED_5V" if i == 0 else "LED%d" % i, "DOUT": "LED%d" % (i + 1) if i < 3 else NC},
           "LED_SMD:LED_SK6812MINI-E_3.2x2.8mm_P1.5mm_ReverseMount", LCSC["SK6812MINI-E"], ref_at=(x + 9, 315), val_at=(x + 14, 338))
    cap("100nF", x + 42, 325, "+5V")
for i in range(4):
    s.part("Mechanical:MountingHole", "H%d" % (i + 1), "M2", 500 + 18 * i, 370, {}, "MountingHole:MountingHole_2.2mm_M2_ISO7380")

assert len(s.parts) == len(set(s.parts)), "same name used twice"
os.makedirs(OUT, exist_ok=True)
s.write(OUT)
kisch.write_tables(OUT, sorted({i.split(":")[0] for i in s.syms} - {"openzoom_he"}), sorted(s.fplibs - {"openzoom_he"}))
