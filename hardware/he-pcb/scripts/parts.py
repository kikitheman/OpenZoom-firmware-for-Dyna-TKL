"""JLCPCB part numbers by value, from parts.csv."""
import os

LCSC = {}
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "parts.csv"), encoding="utf-8") as f:
    for line in f:
        if line.strip() and not line.startswith("#"):
            LCSC[line.split(",")[0]] = line.split(",")[1].strip()
C8, L8 = "Capacitor_SMD:C_0805_2012Metric", "Inductor_SMD:L_0805_2012Metric"
C4, C6, R4 = "Capacitor_SMD:C_0402_1005Metric", "Capacitor_SMD:C_0603_1608Metric", "Resistor_SMD:R_0402_1005Metric"
R6 = "Resistor_SMD:R_0603_1608Metric"
