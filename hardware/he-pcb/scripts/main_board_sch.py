"""Full keyboard, option A. Drawn: sensors, multiplexers, main chip, key lights, power, radio, USB cable.
Not drawn: screen socket, knob contacts and bottom lights. Their wiring has to be measured first (docs/measuring.md)."""
import os
import keys
import kisch
from cable import CABLE_PINS
from kisch import NC, Sheet, child
from parts import C4, C6, C8, L8, LCSC, R4, R6

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "kicad", "main-board")
KEYS = keys.assign(keys.load())
GROUP_PINS = ["PB0", "PB1", "PB2", "PB5", "PB9", "PB10", "PB12", "PB13"]  # one port, so one write switches groups
root = Sheet("main-board", "OpenZoom HE keyboard for the Zoom TKL Dyna", "A3")
root.text(20, 20, "Draft. Not drawn: screen socket, knob contacts, bottom lights. Their wiring has to be measured first.", 3)
sheets = [root]


def add(name, title, paper, x, y):
    s = child(root, name, title, paper)
    root.subsheet(s, x, y)
    sheets.append(s)
    return s


# --- sensors: every part of a key has the same number, e.g. key 101 = U101, C101, C201, D101 ----------------------------
s = add("sensors", "90 key sensors", "A1", 40, 60)
s.text(20, 14, "90 keys, 8 sensor groups. HE_row_column = matrix cell. Each key takes a magnetic or a 3/5-pin mechanical switch; a mechanical switch pulls HE to 0 V", 4)
for i, k in enumerate(KEYS):
    x, y, n = 45 + 79 * (i % 10), 42 + 53 * (i // 10), k["n"]
    s.box(x - 28, y - 18, 76, 51)
    s.text(x - 27, y - 17, "row %d column %d" % (k["row"], k["col"]), 1.5)
    s.part("openzoom_he:TMAG5253BA2", "U%d" % n, "TMAG5253BA2", x, y,
           {"EN": "GROUP%d" % k["addr"], "VCC": "+3.3VA", "OUT": "S_%d_%d" % (k["row"], k["col"]), "EP": "GND", "GND": "GND"},
           "openzoom_he:TI_DMR0004A_X2SON-4", LCSC["TMAG5253BA2"], "TMAG5253BA2IQDMRR", ref_at=(x, y - 5), val_at=(x, y + 6))
    s.two("C", "C%d" % n, "100nF", x - 14, y + 23, "+3.3VA", "GND", C4, LCSC["100nF"])
    s.two("C", "C%d" % (n + 100), "100pF", x + 6, y + 23, "HE_%d_%d" % (k["row"], k["col"]), "GND", C4, LCSC["100pF"], dnp=True,
          note="fitted or not, and its value: decided with the test board")
    s.two("R", "R%d" % n, "3.3k", x + 36, y, "S_%d_%d" % (k["row"], k["col"]), "HE_%d_%d" % (k["row"], k["col"]), R4, LCSC["3.3k"],
          note="keeps the sensor safe when a mechanical switch closes")
    s.part("Switch:SW_Push", "SW%d" % n, "MX socket", x + 30, y + 24, {"1": "GND", "2": "HE_%d_%d" % (k["row"], k["col"])},
           "openzoom_he:Key_MX_HE_Socket", LCSC["MX socket"], "CPG151101S11", ref_at=(x + 30, y + 18), val_at=(x + 30, y + 28))

# --- multiplexers ---------------------------------------------------------------------------------------------------------
s = add("mux", "12 multiplexers", "A2", 130, 60)
s.text(20, 14, "12 multiplexers in pairs on 6 analog inputs. The address is also the power group", 4)
for m in range(12):
    x, y = 60 + 140 * (m % 4), 50 + 90 * (m // 4)
    nets = {"D": "ADC%d_IN" % (m // 2), "A0": "MUX_A0", "A1": "MUX_A1", "A2": "MUX_A2", "EN": "MUX_EN_%s" % "AB"[m % 2],
            "VDD": "+3.3VA", "GND": "GND", "NC": NC, **{"S%d" % j: "GND" for j in range(1, 9)}}
    for k in KEYS:
        if k["mux"] == m:
            nets["S%d" % (k["addr"] + 1)] = "HE_%d_%d" % (k["row"], k["col"])
    s.part("openzoom_he:TMUX1208PWR", "U%d" % (21 + m), "TMUX1208PWR", x, y, nets, "Package_SO:TSSOP-16_4.4x5mm_P0.65mm",
           LCSC["TMUX1208PWR"], ref_at=(x, y - 15), val_at=(x, y + 18))
    s.two("C", "C%d" % (21 + m), "100nF", x + 48, y, "+3.3VA", "GND", C4, LCSC["100nF"])
    if m % 2 == 0:
        s.two("R", "R%d" % (21 + m // 2), "100", x + 66, y, "ADC%d_IN" % (m // 2), "ADC%d" % (m // 2), R4, LCSC["100"])
for j, net in enumerate(["GROUP%d" % a for a in range(8)] + ["MUX_EN_A", "MUX_EN_B"]):
    s.two("R", "R%d" % (31 + j), "100k", 50 + 24 * j, 330, net, "GND", R4, LCSC["100k"], note="off until the chip drives the line")

# --- main chip ------------------------------------------------------------------------------------------------------------
s = add("mcu", "Main chip", "A3", 220, 60)
s.text(20, 14, "Main chip. Radio, screen, light, knob and charging pins are the same as on the stock board", 3)
used = {"VDD": "+3.3V", "VDDA": "+3.3VA", "VSS": "GND", "VSSA": "GND", "NRST": "NRST", "PF11/BOOT0": "BOOT0",
        "PF0/HEXT_IN": "XIN", "PF1/HEXT_OUT": "XOUT", "OTGHS1_R": "USB_RREF", "OTGHS1_D-": "USB_D_N", "OTGHS1_D+": "USB_D_P",
        "PC6": "MUX_A0", "PC7": "MUX_A1", "PC8": "MUX_A2", "PC9": "MUX_EN_A", "PC11": "MUX_EN_B",
        "PA2": "RADIO_RX", "PA3": "RADIO_TX", "PC14": "RADIO_RESET", "PB3": "RADIO_DEBUG_1", "PB7": "RADIO_DEBUG_2",
        "PB6": "SCREEN_RX", "PB4": "SCREEN_TX", "PA4": "SCREEN_CTRL_1", "PA11": "SCREEN_CTRL_2", "PC15": "SCREEN_CTRL_3",
        "PB8": "LED_DATA", "PA1": "LED_POWER", "PC10": "KNOB_A", "PA15": "KNOB_B", "PD2": "KNOB_PRESS",
        "PA0": "CHARGING_N", "PA9": "USB_PRESENT", "PA8": "CHARGER_1_OFF", "PF6": "CHARGER_2_ON", "PA5": "USB_CC1_SENSE", "PA6": "USB_CC2_SENSE",
        "PA13/SWDIO": "SWDIO", "PA14/SWCLK": "SWCLK"}
used.update({"PC%d" % i: "ADC%d" % i for i in range(6)})
used.update({p: "GROUP%d" % i for i, p in enumerate(GROUP_PINS)})
pins = {num: used.get(name, NC) for num, name, *_ in kisch.pins_of(kisch.lib_symbol("openzoom_he:AT32F405RCT7-7"))}
assert set(used.values()) == {p for p in pins.values() if p} and len(set(used.values())) == len(used) - 1  # GND twice
s.part("openzoom_he:AT32F405RCT7-7", "U1", "AT32F405RCT7-7", 85, 105, pins, "Package_QFP:LQFP-64_7x7mm_P0.4mm",
       LCSC["AT32F405RCT7-7"], ref_at=(85, 40), val_at=(85, 172))
for i, (val, net, fp) in enumerate((("100nF", "+3.3V", C4), ("100nF", "+3.3V", C4), ("100nF", "+3.3V", C4), ("4.7uF", "+3.3V", C6),
                                    ("100nF", "+3.3VA", C4), ("1uF", "+3.3VA", C4))):
    s.two("C", "C%d" % (1 + i), val, 160 + 18 * i, 45, net, "GND", fp, LCSC[val])
s.part("Device:Crystal_GND24", "Y1", "12MHz", 170, 90, {"1": "XIN", "3": "XOUT", "2": "GND", "4": "GND"},
       "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", LCSC["12MHz"], ref_at=(177, 82), val_at=(179, 98))
s.two("C", "C7", "30pF", 205, 90, "XIN", "GND", C4, LCSC["30pF"])
s.two("C", "C8", "30pF", 225, 90, "XOUT", "GND", C4, LCSC["30pF"])
s.two("R", "R1", "12k 1%", 250, 90, "USB_RREF", "GND", R4, LCSC["12k 1%"], note="1 %, value fixed by the chip datasheet")
s.two("R", "R2", "3.3k", 160, 135, "BOOT0", "GND", R4, LCSC["3.3k"], note="datasheet: 3.3 k or below")
s.two("C", "C9", "100nF", 230, 135, "NRST", "GND", C4, LCSC["100nF"])
for ref, val, x, a, b in (("SW1", "RESET", 260, "NRST", "GND"), ("SW2", "BOOT", 192, "+3.3V", "BOOT0")):
    s.part("Switch:SW_Push", ref, val, x, 135, {"1": a, "2": b}, "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", LCSC["TS-1187A"],
           ref_at=(x, 128), val_at=(x, 140))
s.part("Connector_Generic:Conn_01x04", "J1", "DEBUG", 200, 175, {"1": "+3.3V", "2": "SWDIO", "3": "SWCLK", "4": "GND"},
       "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical", dnp=True, note="holes only, not fitted")

s.flag("GND", 260, 175)

# --- key lights -----------------------------------------------------------------------------------------------------------
s = add("lights", "Key lights", "A1", 310, 60)
s.text(20, 14, "90 key lights in one chain. The bottom lights are added when their count and place are known", 4)
s.part("74xGxx:74AHCT1G125", "U2", "74AHCT1G125", 60, 45, {"1": "GND", "2": "LED_DATA", "3": "GND", "4": "LED_100", "5": "VLED"},
       "Package_TO_SOT_SMD:SOT-23-5", LCSC["74AHCT1G125"], ref_at=(70, 36), val_at=(75, 58))
s.two("C", "C10", "100nF", 100, 45, "VLED", "GND", C4, LCSC["100nF"])
s.two("R", "R3", "100k", 125, 45, "LED_DATA", "GND", R4, LCSC["100k"], note="light data stays quiet while the chip starts")
for i, k in enumerate(KEYS):
    x, y, n = 45 + 79 * (i % 10), 95 + 53 * (i // 10), k["n"]
    s.part("LED:SK6812MINI-E", "D%d" % n, "SK6812MINI-E", x, y,
           {"VDD": "VLED", "VSS": "GND", "DIN": "LED_%d" % (100 + k["light"]), "DOUT": "LED_%d" % (101 + k["light"]) if k["light"] < 89 else NC},
           "LED_SMD:LED_SK6812MINI-E_3.2x2.8mm_P1.5mm_ReverseMount", LCSC["SK6812MINI-E"], ref_at=(x + 9, y - 10), val_at=(x + 13, y + 11))
    s.two("C", "C%d" % (n + 200), "100nF", x + 32, y, "VLED", "GND", C4, LCSC["100nF"])
# --- power ------------------------------------------------------------------------------------------------------------------
s = add("power", "Power and charging", "A2", 40, 110)
s.text(20, 14, "Power: USB or cells -> VSYS -> 3.8 V -> two separate 3.3 V supplies. Lights have their own 5 V", 4)
n = {"c": 40, "r": 40}


def cap(val, x, y, net, other="GND", **kw):
    n["c"] += 1
    s.two("C", "C%d" % n["c"], val, x, y, net, other, C8 if val == "22uF" else C6 if val in ("4.7uF", "10uF") else C4, LCSC[val], **kw)


def res(val, x, y, a, b="GND", **kw):
    n["r"] += 1
    s.two("R", "R%d" % n["r"], val, x, y, a, b, R4, LCSC[val.split()[0]], **kw)


for i, (cell, ce) in enumerate((("BAT_A", "CHARGE_A_CE"), ("BAT_B", "CHARGER_2_ON"))):
    y = 60 + 70 * i
    s.part("Battery_Management:TP4056-42-ESOP8", "U%d" % (5 + i), "TP4056", 75, y,
           {"1": "GND", "2": "PROG_%s" % cell[-1], "3": "GND", "4": "VBUS", "5": cell, "6": NC, "7": "CHARGING_N", "8": ce, "9": "GND"},
           "Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm", LCSC["TP4056"], ref_at=(60, y - 17), val_at=(60, y + 17),
           note="UMW part only: other makers use other resistor values")
    cap("10uF", 30, y, "VBUS", "DAMP_%s" % cell[-1])
    s.two("R", "R%d" % (81 + i), "1", 30, y + 20, "DAMP_%s" % cell[-1], "GND", R6, LCSC["1"], note="keeps the plug-in spike on VBUS below 6 V")
    cap("10uF", 110, y, cell)
    res("3.3k", 130, y, "PROG_%s" % cell[-1], note="364 mA, 400 at most")
s.text(150, 28, "Cell A charges by default. Cell B only when the firmware allows it:", 2)
s.text(150, 32, "both together take 800 mA, more than a basic USB port may give.", 2)
res("100k", 160, 60, "VBUS", "CHARGE_A_CE")
s.part("Transistor_FET:2N7002", "Q1", "2N7002", 192, 66, {"1": "CHARGER_1_OFF", "2": "GND", "3": "CHARGE_A_CE"}, "Package_TO_SOT_SMD:SOT-23",
       LCSC["2N7002"], ref_at=(202, 62), val_at=(204, 66))
res("100k", 225, 66, "CHARGER_1_OFF")
res("100k", 160, 125, "CHARGER_2_ON")
res("100k", 185, 125, "+3.3V", "CHARGING_N")
res("100k", 215, 125, "VBUS", "USB_PRESENT")
res("150k", 240, 125, "USB_PRESENT", note="3.0 V at 5 V")

s.part("openzoom_he:LM66200DRLR", "U3", "LM66200DRLR", 300, 60, {"3": "BAT_A", "6": "BAT_B", "4": "BATTERY_OFF", "2": "VBAT", "7": "VBAT",
       "8": NC, "1": "GND", "5": "GND"}, "Package_TO_SOT_SMD:SOT-583-8", LCSC["LM66200DRLR"], ref_at=(300, 47), val_at=(300, 74),
       note="uses the fuller cell, so one cell does not charge the other")
s.part("openzoom_he:LM66200DRLR", "U4", "LM66200DRLR", 390, 60, {"3": "VBUS", "6": "VBAT", "4": "GND", "2": "VSYS", "7": "VSYS",
       "8": NC, "1": "GND", "5": "GND"}, "Package_TO_SOT_SMD:SOT-583-8", LCSC["LM66200DRLR"], ref_at=(390, 47), val_at=(390, 74),
       note="USB always wins over the cells")
cap("10uF", 340, 60, "VBAT")
s.two("C", "C82", "1uF", 365, 85, "VBUS", "GND", C4, LCSC["1uF"], note="at U4")
s.two("C", "C83", "1uF", 265, 85, "BAT_A", "GND", C4, LCSC["1uF"], note="at U3")
s.two("C", "C84", "1uF", 335, 85, "BAT_B", "GND", C4, LCSC["1uF"], note="at U3")
cap("22uF", 430, 60, "VSYS")
s.part("Switch:SW_SPDT", "SW3", "POWER", 300, 125, {"2": "GND", "1": "BATTERY_OFF", "3": NC},
       "Button_Switch_SMD:SW_SPDT_Shouhan_MSK12C02", LCSC["MSK12C02"], ref_at=(300, 116), val_at=(300, 134), note="ON = connected to ground")
res("1M", 335, 125, "BAT_A", "BATTERY_OFF")
res("1M", 355, 125, "BAT_B", "BATTERY_OFF")
s.text(280, 152, "Switch off: cells disconnected. The keyboard still runs and charges on USB.", 2)

s.part("Regulator_Switching:TPS63000", "U7", "TPS63000DRCR", 95, 225, {"5": "VSYS", "8": "VINA", "6": "VSYS", "7": "GND", "4": "BB_L1", "2": "BB_L2",
       "1": "+3.8V", "10": "FB_38", "9": "GND", "3": "GND", "11": "GND"}, "Package_SON:Texas_DRC0010J_ThermalVias", LCSC["TPS63000DRCR"],
       ref_at=(80, 208), val_at=(80, 245))
s.part("Device:L", "L1", "2.2uH", 95, 190, {"1": "BB_L1", "2": "BB_L2"}, "Inductor_SMD:L_Sunlord_SWPA4030S", LCSC["2.2uH"], ref_at=(102, 188), val_at=(104, 192))
cap("10uF", 30, 225, "VSYS")
res("100", 48, 225, "VSYS", "VINA")
cap("100nF", 48, 250, "VINA")
res("1M", 140, 225, "+3.8V", "FB_38")
res("150k", 140, 250, "FB_38", note="0.5 V x (1 + 1000/150) = 3.83 V")
cap("2.2pF", 160, 225, "+3.8V", "FB_38")
cap("22uF", 180, 225, "+3.8V")
cap("22uF", 200, 225, "+3.8V")
for i, (ref, out) in enumerate((("U8", "+3.3V"), ("U9", "+3.3VA"))):
    y = 205 + 50 * i
    s.part("Regulator_Linear:TLV75733PDBV", ref, "TLV75733PDBV", 260, y, {"1": "+3.8V", "3": "+3.8V", "2": "GND", "4": NC, "5": out},
           "Package_TO_SOT_SMD:SOT-23-5", LCSC["TLV75733PDBV"], ref_at=(260, y - 10), val_at=(268, y + 10))
    cap("1uF", 230, y, "+3.8V")
    cap("4.7uF", 295, y, out)
s.part("openzoom_he:TPS61023DRLR", "U10", "TPS61023DRLR", 390, 225, {"3": "VSYS", "5": "BOOST_SW", "2": "LED_POWER", "6": "VLED", "1": "FB_LED", "4": "GND"},
       "Package_TO_SOT_SMD:SOT-563", LCSC["TPS61023DRLR"], ref_at=(390, 212), val_at=(390, 240))
s.part("Device:L", "L2", "1uH", 350, 190, {"1": "VSYS", "2": "BOOST_SW"}, "Inductor_SMD:L_Sunlord_SWPA4030S", LCSC["1uH"], ref_at=(357, 188), val_at=(358, 192))
cap("10uF", 340, 225, "VSYS")
res("100k", 340, 255, "LED_POWER", note="lights stay off until the chip switches them on")
res("750k", 440, 225, "VLED", "FB_LED")
res("100k", 440, 250, "FB_LED", note="0.595 V x 8.5 = 5.06 V")
cap("22uF", 465, 225, "VLED")
cap("22uF", 485, 225, "VLED")

# --- USB cable ----------------------------------------------------------------------------------------------------------------
s = add("usb", "Cable to the USB-C board", "A4", 130, 110)
s.text(20, 14, "Cable to the USB-C board: USB, port strength, both cells", 3)
s.part("Connector_Generic_MountingPin:Conn_01x14_MountingPin", "J2", "SM14B-GHS-TB", 100, 80,
       {**CABLE_PINS, "MP": "GND"},
       "Connector_JST:JST_GH_SM14B-GHS-TB_1x14-1MP_P1.25mm_Horizontal", LCSC["SM14B-GHS-TB"], ref_at=(108, 58), val_at=(112, 104))
res("10k", 170, 60, "USB_CC1", "USB_CC1_SENSE")
res("10k", 200, 60, "USB_CC2", "USB_CC2_SENSE")
s.text(150, 90, "The voltage on CC tells the firmware whether", 1.8)
s.text(150, 94, "the port gives 0.5, 1.5 or 3 A", 1.8)
s.flag("VBUS", 180, 125)
s.flag("VINA", 215, 125)

# --- radio --------------------------------------------------------------------------------------------------------------------
s = add("radio", "Radio", "A3", 220, 110)
s.text(20, 14, "Radio. Same serial pins to the main chip as the stock module", 3)
s.part("openzoom_he:CH585F", "U11", "CH585F", 130, 90, {"4": "+3.3V", "3": "RADIO_SW", "2": "RADIO_CORE", "25": "RADIO_CORE", "23": "RADIO_REF",
       "22": "R_XIN", "21": "R_XOUT", "19": "RADIO_RESET", "9": "RADIO_DEBUG_1", "10": "RADIO_DEBUG_2", "20": "R_BOOT", "33": "GND",
       "24": "R_ANT", "28": "RADIO_RX", "29": "RADIO_TX", "26": "CELL_A_SENSE", "27": "CELL_B_SENSE", "13": "R_USB_P", "14": "R_USB_N",
       **{k: NC for k in ("1", "5", "6", "7", "8", "11", "12", "15", "16", "17", "18", "30", "31", "32")}},
       "Package_DFN_QFN:QFN-32-1EP_4x4mm_P0.4mm_EP2.65x2.65mm", LCSC["CH585F"], ref_at=(130, 58), val_at=(130, 122))
s.part("Device:L", "L3", "10uH", 40, 50, {"1": "RADIO_SW", "2": "RADIO_CORE"}, L8, LCSC["10uH"], ref_at=(47, 48), val_at=(48, 52))
for val, x, net in (("4.7uF", 65, "RADIO_CORE"), ("100nF", 40, "RADIO_CORE")):
    cap(val, x, 92 if val == "100nF" else 50, net)
cap("1uF", 65, 92, "RADIO_REF")
cap("2.2uF", 40, 122, "+3.3V")
cap("100nF", 65, 122, "+3.3V")
s.part("Device:Crystal_GND24", "Y2", "32MHz", 50, 156, {"1": "R_XIN", "3": "R_XOUT", "2": "GND", "4": "GND"},
       "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", LCSC["32MHz"], ref_at=(57, 148), val_at=(59, 164), note="load capacitors are inside the radio chip")
s.part("Device:R", "R80", "0", 230, 55, {"1": "R_ANT", "2": "ANT_FEED"}, R4, "C17168", ref_at=(236, 53), val_at=(236, 57), note="antenna tuning, value after measurement")
for ref, x, net in (("C80", 210, "R_ANT"), ("C81", 255, "ANT_FEED")):
    s.part("Device:C", ref, "tune", x, 75, {"1": net, "2": "GND"}, C4, dnp=True, ref_at=(x + 5, 73), val_at=(x + 6, 77), note="antenna tuning, value after measurement")
s.part("Device:Antenna_Shield", "AE1", "2.4GHz", 285, 55, {"1": "ANT_FEED", "2": "GND"}, "RF_Antenna:Texas_SWRA117D_2.4GHz_Left", ref_at=(294, 50), val_at=(296, 54))
for i, cell in enumerate("AB"):
    res("1M", 215 + 45 * i, 104, "BAT_%s" % cell, "CELL_%s_SENSE" % cell)
    res("1M", 215 + 45 * i, 142, "CELL_%s_SENSE" % cell)
    cap("100nF", 235 + 45 * i, 142, "CELL_%s_SENSE" % cell)
for i, (net, name) in enumerate((("R_BOOT", "BOOT"), ("GND", "GND"), ("R_USB_P", "D+"), ("R_USB_N", "D-"))):
    s.part("Connector:TestPoint", "TP%d" % (1 + i), name, 110 + 22 * i, 165, {"1": net}, "TestPoint:TestPoint_Pad_D1.5mm",
           ref_at=(114 + 22 * i, 158), val_at=(114 + 22 * i, 161), note="first programming of the radio over USB")

names = [r for s in sheets for r in s.parts]
assert len(names) == len(set(names)), "same name used twice: %s" % {r for r in names if names.count(r) > 1}
libs, fps = set(), set()
for s in sheets:
    s.write(OUT)
    libs |= {i.split(":")[0] for i in s.syms}
    fps |= s.fplibs
kisch.write_tables(OUT, sorted(libs - {"openzoom_he"}), sorted(fps - {"openzoom_he"}))
