"""Writes our own symbols and footprints. Pin numbers: makers' datasheets, see docs/spec.md."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "kicad", "lib")

# AT32F405RCT7 / RCT7-7, LQFP64: Artery AT32F405/402 datasheet v2.02, section 3
MCU = """VDD PC13 PC14 PC15 PF0/HEXT_IN PF1/HEXT_OUT NRST PC0 PC1 PC2 PC3 VSSA VDDA PA0 PA1 PA2
PA3 PF4 PF5 PA4 PA5 PA6 PA7 PC4 PC5 PB0 PB1 PB2 PB10 PB12 VSS PB13
OTGHS1_R OTGHS1_D- OTGHS1_D+ VDD PC6 PC7 PC8 PC9 PA8 PA9 PA10 PA11 PA12 PA13/SWDIO PF6 PF7
PA14/SWCLK PA15 PC10 PC11 PC12 PD2 PB3 PB4 PB5 PB6 PB7 PF11/BOOT0 PB8 PB9 VSS VDD""".split()
assert len(MCU) == 64


def eff(size=1.27, extra=""):
    return "(effects (font (size %s %s))%s)" % (size, size, extra)


def symbol(name, left, right, width, fp, sheet, descr):
    """left/right: lists of (number, name, type) or None for a gap."""
    rows = max(len(left), len(right))
    top = (rows - 1) * 1.27
    top = round(top / 2.54) * 2.54
    h1, h2, w = top + 2.54, top - (rows - 1) * 2.54 - 2.54, width / 2
    s = ['(symbol "%s" (exclude_from_sim no) (in_bom yes) (on_board yes)' % name]
    for k, v, y, hide in (("Reference", "U", h1 + 1.5, ""), ("Value", name, h2 - 1.5, ""), ("Footprint", fp, 0, " (hide yes)"),
                          ("Datasheet", sheet, 0, " (hide yes)"), ("Description", descr, 0, " (hide yes)")):
        s.append('(property "%s" "%s" (at 0 %.2f 0)%s %s)' % (k, v, y, hide, eff()))
    s.append('(symbol "%s_0_1" (rectangle (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.254) (type default)) '
             '(fill (type background))))' % (name, -w, h1, w, h2))
    s.append('(symbol "%s_1_1"' % name)
    for side, x, ang in ((left, -w - 2.54, 0), (right, w + 2.54, 180)):
        for i, p in enumerate(side):
            if p:
                s.append('(pin %s line (at %.2f %.2f %d) (length 2.54) (name "%s" %s) (number "%s" %s))'
                         % (p[2], x, top - 2.54 * i, ang, p[1], eff(), p[0], eff()))
    s.append("))")
    return "\n\t\t".join(s)


def mcu():
    def p(n):
        name = MCU[n - 1]
        t = "power_in" if name.startswith("V") else "input" if name in ("NRST",) else "passive" if name == "OTGHS1_R" else "bidirectional"
        return str(n), name, t
    order = lambda pre: sorted((n for n in range(1, 65) if MCU[n - 1].startswith(pre)), key=lambda n: int(MCU[n - 1].split("/")[0][2:]))
    left = [p(n) for n in (1, 36, 64, 13)] + [None] + [p(n) for n in (12, 31, 63)] + [None] + [p(7), p(60), p(5), p(6)] + [None]
    left += [p(n) for n in (33, 34, 35)] + [None] + [p(n) for n in order("PF") if n not in (5, 6, 60)] + [p(54)]
    right = [p(n) for n in order("PA")] + [None] + [p(n) for n in order("PB")] + [None] + [p(n) for n in order("PC")]
    used = [x[0] for x in left + right if x]
    assert len(used) == len(set(used)) == 64, len(used)
    return symbol("AT32F405RCT7-7", left, right, 33.02, "Package_QFP:LQFP-64_7x7mm_P0.4mm", "https://www.arterychip.com",
                  "Cortex-M4F, 216 MHz, 256 KB flash, USB High Speed, LQFP64 7x7 mm")


def sensor(name, reach):
    return symbol(name, [("3", "EN", "input"), None, ("1", "VCC", "power_in")],
                [("4", "OUT", "tri_state"), ("5", "EP", "passive"), ("2", "GND", "power_in")], 15.24,
                "openzoom_he:TI_DMR0004A_X2SON-4", "https://www.ti.com/lit/ds/symlink/tmag5253.pdf",
                "Linear Hall sensor, +-%d mT, enable pin, output off when disabled" % reach)


MUX = symbol("TMUX1208PWR", [("4", "S1", "passive"), ("5", "S2", "passive"), ("6", "S3", "passive"), ("7", "S4", "passive"),
                             ("12", "S5", "passive"), ("11", "S6", "passive"), ("10", "S7", "passive"), ("9", "S8", "passive")],
             [("8", "D", "passive"), None, ("1", "A0", "input"), ("16", "A1", "input"), ("15", "A2", "input"), ("2", "EN", "input"),
              ("13", "VDD", "power_in"), ("14", "GND", "power_in"), ("3", "NC", "no_connect")], 17.78,
             "Package_SO:TSSOP-16_4.4x5mm_P0.65mm", "https://www.ti.com/lit/ds/symlink/tmux1208.pdf",
             "8:1 analog multiplexer, 1.08 to 5.5 V, 9 ohm at 3.3 V")

IDEAL = symbol("LM66200DRLR", [("3", "VIN1", "passive"), ("6", "VIN2", "passive"), None, ("4", "~{ON}", "input")],
               [("2", "VOUT", "power_out"), ("7", "VOUT", "passive"), ("8", "ST", "open_collector"), ("1", "GND", "power_in"), ("5", "GND", "passive")],
               15.24, "Package_TO_SOT_SMD:SOT-583-8", "https://www.ti.com/lit/ds/symlink/lm66200.pdf",
               "Two-input ideal diode: uses the higher input, 1.6 to 5.5 V, 2.5 A")
BOOST = symbol("TPS61023DRLR", [("3", "VIN", "power_in"), ("5", "SW", "passive"), None, ("2", "EN", "input")],
               [("6", "VOUT", "power_out"), ("1", "FB", "input"), None, ("4", "GND", "power_in")], 15.24,
               "Package_TO_SOT_SMD:SOT-563", "https://www.ti.com/lit/ds/symlink/tps61023.pdf", "Boost converter, passes the input through above the set voltage")
# CH585/CH584 datasheet V1.5 (Chinese), section 1.1 drawing and section 1.2 table. U2D is the fast USB port, UD the slow one.
RADIO = symbol("CH585F", [("4", "VIO33/VDD33", "power_in"), ("3", "VSW", "power_out"), ("2", "VDCID", "passive"), ("25", "VDCIA", "passive"),
                          ("23", "VINTA", "passive"), None, ("22", "X32MI", "passive"), ("21", "X32MO", "passive"), None,
                          ("19", "PB23/RST", "input"), ("9", "PB15/TCK", "bidirectional"), ("10", "PB14/TIO", "bidirectional"),
                          ("20", "PB22", "bidirectional"), None, ("33", "GND", "power_in")],
               [("24", "ANT", "passive"), None, ("28", "PA15/RXD0_", "bidirectional"), ("29", "PA14/TXD0_", "bidirectional"), None,
                ("26", "PA4/A0", "bidirectional"), ("27", "PA5/A1", "bidirectional"), None, ("11", "PB13/U2D+", "bidirectional"),
                ("12", "PB12/U2D-", "bidirectional"), ("13", "PB11/UD+", "bidirectional"), ("14", "PB10/UD-", "bidirectional")]
               + [(n, m, "bidirectional") for n, m in (("1", "PA10"), ("5", "PB9/PA9"), ("6", "PB8"), ("7", "PB17"), ("8", "PB16"), ("15", "PB7"),
                                                       ("16", "PB6"), ("17", "PB5"), ("18", "PB4"), ("30", "PA13"), ("31", "PA12"), ("32", "PA11"))],
               30.48, "Package_DFN_QFN:QFN-32-1EP_4x4mm_P0.4mm_EP2.65x2.65mm", "https://www.wch-ic.com", "RISC-V MCU with Bluetooth LE, 2.4 GHz radio and high-speed USB")


def fp_text(kind, txt, y, layer):
    return '\t(property "%s" "%s" (at 0 %s 0) (layer "%s") (effects (font (size 0.8 0.8) (thickness 0.12))))' % (kind, txt, y, layer)


def rect(x, y, layer, w):
    return '\t(fp_rect (start %s %s) (end %s %s) (stroke (width %s) (type solid)) (fill no) (layer "%s"))' % (-x, -y, x, y, w, layer)


def footprint(name, descr, attr, body):
    head = '(footprint "%s"\n\t(version 20241229)\n\t(generator "openzoom_make_lib")\n\t(layer "F.Cu")\n\t(descr "%s")\n\t(attr %s)\n' % (name, descr, attr)
    with open(os.path.join(OUT, "openzoom_he.pretty", name + ".kicad_mod"), "w", newline="\n") as f:
        f.write(head + "\n".join(body) + "\n)\n")


def main():
    with open(os.path.join(OUT, "openzoom_he.kicad_sym"), "w", newline="\n") as f:
        f.write('(kicad_symbol_lib (version 20241209) (generator "openzoom_make_lib") (generator_version "10.0")\n\t'
                + "\n\t".join((mcu(), sensor("TMAG5253BA2", 40), sensor("TMAG5253BA3", 80), MUX, IDEAL, BOOST, RADIO)) + "\n)\n")
    # Land pattern: TI drawing DMR0004A in the TMAG5253 datasheet. The Hall element is at the package centre (+-0.025 mm).
    b = [fp_text("Reference", "REF**", -1.7, "F.SilkS"), fp_text("Value", name := "TI_DMR0004A_X2SON-4", 1.7, "F.Fab")]
    for n, x, y in ((1, -0.25, -0.7), (2, -0.25, 0.7), (3, 0.25, 0.7), (4, 0.25, -0.7)):
        b.append('\t(pad "%d" smd roundrect (at %s %s) (size 0.22 0.4) (layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio 0.227))' % (n, x, y))
    b.append('\t(pad "5" smd rect (at 0 0) (size 0.8 0.6) (layers "F.Cu" "F.Mask"))')
    b.append('\t(pad "" smd rect (at 0 0) (size 0.76 0.57) (layers "F.Paste"))')
    b += [rect(0.55, 0.7, "F.Fab", 0.1), rect(0.8, 1.15, "F.CrtYd", 0.05),
          '\t(fp_circle (center -0.75 -0.95) (end -0.65 -0.95) (stroke (width 0.12) (type solid)) (fill solid) (layer "F.SilkS"))']
    footprint(name, "TI X2SON-4 DMR0004A, 1.1 x 1.4 mm, land pattern from the TMAG5253 datasheet", "smd", b)
    # The same sensor for a soldering iron: the outer pads reach 0.55 mm out from under the body. The middle pad is not connected inside the
    # chip (datasheet, pin table), so it stays under the solder mask: no hidden bridges, but the four joints alone hold the chip.
    b = [fp_text("Reference", "REF**", -2.1, "F.SilkS"), fp_text("Value", name := "TI_DMR0004A_X2SON-4_Iron", 2.1, "F.Fab")]
    for n, x, y in ((1, -0.25, -0.875), (2, -0.25, 0.875), (3, 0.25, 0.875), (4, 0.25, -0.875)):
        b.append('\t(pad "%d" smd roundrect (at %s %s) (size 0.24 0.75) (layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio 0.2))' % (n, x, y))
    b.append('\t(pad "5" smd rect (at 0 0) (size 0.8 0.6) (layers "F.Cu"))')
    b += [rect(0.55, 0.7, "F.Fab", 0.1), rect(0.8, 1.27, "F.CrtYd", 0.05),
          '\t(fp_circle (center -0.75 -0.95) (end -0.65 -0.95) (stroke (width 0.12) (type solid)) (fill solid) (layer "F.SilkS"))']
    footprint(name, "TI X2SON-4 DMR0004A with long pads for a soldering iron", "smd", b)
    # Key: hot-swap socket CPG151101S11 for MX switches with 3 or 5 pins, and room for magnetic switches in the same holes.
    # Socket size and pads: marbastlib (CERN-OHL-P-2.0). Side holes 1.75 mm also fit Gateron's 1.70 +-0.05 mm for magnetic switches.
    # Drawn as seen from the socket side; it goes on the underside of the board.
    name = "Key_MX_HE_Socket"
    b = [fp_text("Reference", "REF**", -7.8, "F.SilkS"), fp_text("Value", name, 8.4, "F.Fab")]
    for x, y, d in ((0, 0, 4.0), (-5.08, 0, 1.75), (5.08, 0, 1.75), (3.81, -2.54, 3.0), (-2.54, -5.08, 3.0)):
        b.append('\t(pad "" np_thru_hole circle (at %s %s) (size %s %s) (drill %s) (layers "*.Cu" "*.Mask"))' % (x, y, d, d, d))
    for n, x, y in ((1, 7.36, -2.54), (2, -6.09, -5.08)):
        b.append('\t(pad "%d" smd roundrect (at %s %s) (size 2.55 2.5) (layers "F.Cu" "F.Mask" "F.Paste") (roundrect_rratio 0.1))' % (n, x, y))
    edge = ((-4.9, -6.8), (6.1, -6.8), (6.1, -3.8), (8.7, -3.8), (8.7, -1.25), (6.1, -1.25), (6.1, -0.85), (2.4, -0.85), (1.6, -2.25),
            (0.2, -2.75), (-4.9, -2.75), (-4.9, -3.8), (-7.45, -3.8), (-7.45, -6.35), (-4.9, -6.35))
    b.append('\t(fp_poly (pts %s) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))' % " ".join("(xy %s %s)" % p for p in edge))
    b += [rect(7, 7, "Dwgs.User", 0.1), rect(9.525, 9.525, "Dwgs.User", 0.05)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            for x2, y2 in ((5, 7), (7, 5)):
                b.append('\t(fp_line (start %s %s) (end %s %s) (stroke (width 0.15) (type solid)) (layer "B.SilkS"))' % (7 * sx, 7 * sy, x2 * sx, y2 * sy))
    footprint(name, "MX hot-swap socket, 3 and 5 pin switches, also holds magnetic switches; sensor goes 2.85 mm beside the centre", "smd", b)


main()
