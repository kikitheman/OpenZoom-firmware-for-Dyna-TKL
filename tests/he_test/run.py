# SPDX-License-Identifier: GPL-3.0-or-later
"""HE test board firmware against a model of the board. Usage: run.py NETLIST [GCC]
NETLIST: kicad-cli sch export netlist hardware/he-pcb/kicad/test-board/test-board.kicad_sch"""
import os
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "hardware/he-pcb/scripts")]
import he_test
import kisch

tree, kids = kisch.parse(open(sys.argv[1], encoding="utf-8").read()), kisch.kids
nets, pins = {}, {}
for n in kids(kids(tree, "nets")[0], "net"):
    for node in kids(n, "node"):
        ref, pin, name = str(kids(node, "ref")[0][1]), str(kids(node, "pin")[0][1]), str(kids(n, "name")[0][1])
        f = kids(node, "pinfunction")
        nets.setdefault(name, []).append((ref, pin))
        pins[ref, pin] = (name, str(f[0][1]).rsplit("_", 1)[0] if f else "")
value = {str(kids(c, "ref")[0][1]): str(kids(c, "value")[0][1]) for c in kids(kids(tree, "components")[0], "comp")}


def chip_pin(net):  # "PC9" -> 41
    p = next(pins[r, n][1] for r, n in nets[net] if r == "U4").split("/")[0]
    return (ord(p[1]) - 65) * 16 + int(p[2:])


def other(ref, pin):
    return next(net for (r, p), (net, _) in pins.items() if r == ref and p != pin)


INPUT = {"4": 0, "5": 1, "6": 2, "7": 3, "12": 4, "11": 5, "10": 6, "9": 7}  # TMUX1208, TSSOP pin -> S1..S8
keys = []
for k in range(1, 5):
    sensor, socket = "U1%d" % k, "SW1%d" % k
    r, p = next(x for x in nets[pins[sensor, "4"][0]] if x[0][0] == "R")
    he = other(r, p)  # sensor output -> resistor -> key line
    assert value[r] == "3.3k" and pins[socket, "2"][0] == he and pins[socket, "1"][0] == "GND" and pins["D%d" % k, "1"][0] == "GND"
    mux, mp = next(x for x in nets[he] if value[x[0]] == "TMUX1208PWR")
    cap = [value[x[0]] for x in nets[he] if x[0][0] == "C"]
    keys.append((chip_pin(pins[sensor, "3"][0]), chip_pin(pins[mux, "2"][0]), INPUT[mp], int(cap[0][:-2]) if cap else 0))
    assert pins[mux, "8"][0] == "/MUX_OUT"
assert [other("R12", p) for p in "12"] == ["/ADC0", "/MUX_OUT"] and chip_pin("/ADC0") == 32 and chip_pin("/LED_DATA") == 24
half = next(x for x in nets["/MID_REF"] if x[0] in ("U5", "U6"))
chain = [pins["D%d" % k, p][0] for k in (1, 2, 3, 4) for p in "24"]
assert chain[1:7:2] == chain[2:8:2] and pins["U7", "4"][0] == chain[0] and pins["U7", "2"][0] == "/LED_DATA"
print("wiring from the drawing:", keys)

tmp = tempfile.mkdtemp()
with open(os.path.join(tmp, "wiring.h"), "w") as f:
    f.write("#define SIM_KEYS {%s}\n" % ", ".join("{%d, %d, %d, %d}" % k for k in keys))
    f.write("#define SIM_ADDRESS {%d, %d, %d}\n" % tuple(chip_pin(pins["U5", p][0]) for p in ("1", "16", "15")))
    f.write("#define SIM_HALF_ENABLE %d\n#define SIM_HALF_INPUT %d\n" % (chip_pin(pins[half[0], "2"][0]), INPUT[half[1]]))
fw = os.path.join(ROOT, "firmware/qmk/keyboards/openzoom/he_test")
exe = os.path.join(tmp, "sim.exe")
subprocess.run([sys.argv[2] if len(sys.argv) > 2 else "gcc", "-O2", "-Wall", "-Werror", "-I", HERE, "-I", tmp, "-I", fw, "-o", exe,
                os.path.join(HERE, "sim.c"), os.path.join(fw, "matrix.c"), os.path.join(fw, "he_usb.c"), "-lm"], check=True)


class Sim:
    def __init__(self):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def send(self, line, answer=True):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()
        if answer:
            r = self.p.stdout.readline().strip()
            assert r and "ERROR" not in r, r or "the model stopped"
            return r

    def ask(self, data):
        return bytes.fromhex(self.send("h" + data.hex())[1:])

    def scan(self):
        w = self.send("s").split()
        return {"row": int(w[2]), "us": int(w[4]), "data": int(w[6]), "contact_v": float(w[8]), "light": w[10]}


sim = Sim()
b = he_test.Board(sim)
MV = he_test.MV
for r in b.live(True)["rest"]:
    assert abs(r * MV - 1710) < 5, r * MV
s = sim.scan()
assert s["row"] == 0 and s["data"] == 0 and s["light"] == "0,0,40"
print("one scan: %d us" % s["us"])
for k in range(4):  # magnet, both ways round, one key at a time
    for sign in (1, -1):
        sim.send("m %d %f" % (k, 2 + sign * 5), False)
        assert sim.scan()["row"] == 1 << k, (k, sign)
        assert abs(b.live()["level"][k] * MV - (1650 + 30 * (2 + sign * 5))) < 4
        sim.send("m %d 2" % k, False)
        assert sim.scan()["row"] == 0
sim.send("m 0 5.0", False); assert sim.scan()["row"] == 0  # 90 mV: not yet pressed (100 mV)
sim.send("m 0 5.8", False); assert sim.scan()["row"] == 1  # 114 mV
sim.send("m 0 5.0", False); assert sim.scan()["row"] == 1  # stays pressed until 80 mV
sim.send("m 0 4.3", False); assert sim.scan()["row"] == 0
sim.send("m 0 2", False)
for mask in range(16):  # mechanical switches, every combination
    for k in range(4):
        sim.send("c %d %d" % (k, mask >> k & 1), False)
    s = sim.scan()
    assert s["row"] == mask and b.live()["contacts"] == mask, (mask, s)
for k in range(4):
    sim.send("c %d 0" % k, False)
sim.scan()
b.set("typing", 0); sim.send("c 1 1", False); assert sim.scan()["row"] == 0 and b.live()["pressed"] == 2
assert b.live(True)["rest"][1] == 0xFFFF  # no rest level while a contact is closed
sim.send("c 1 0", False); b.live(True); b.set("typing", 1); assert sim.scan()["row"] == 0
for bad in ((6, 0, 0, 0), (6, 9, 1, 0), (3, 4, 1), (3, 0, 65), (4, 2, 0), (5, 243), (99,)):
    assert sim.ask(bytes(bad).ljust(32, b"\0"))[0] == 0xFF, bad
b.set("press", 50); assert b.settings["release"] == 49
b.set("press", 124); b.set("release", 100)
b.set("sample", 1)
on, switch = [[he_test.settled(b.curve(kind, k), b.sample_us(), 3 / MV) for k in range(4)] for kind in (0, 1)]
assert all(40 < t < 50 for t in on) and all(0 < t < 10 for t in switch), (on, switch)
assert switch[2] > switch[0]  # key 3 has the 220 pF capacitor
b.set("sample", 3)
text = he_test.report(b)
assert b.settings["lights"] == 1 and b.settings["sample"] == 3 and "not settled" not in text
mean, deviation, _ = b.noise(255)
assert abs(mean - 1650) < 2 and 0.5 < deviation < 1.0, (mean, deviation)
print(text)
rows = []
print("record:", he_test.record(b, 0.05, rows.append), "row(s), header has", rows[0].count(",") + 1, "columns")
print("ALL OK")
sim.p.stdin.close()
