# SPDX-License-Identifier: GPL-3.0-or-later
"""Main board firmware against a model wired from the drawing. Usage: run.py NETLIST [GCC]
NETLIST: kicad-cli sch export netlist hardware/he-pcb/kicad/main-board/main-board.kicad_sch"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "hardware/he-pcb/scripts"))
import kisch

tree, kids = kisch.parse(open(sys.argv[1], encoding="utf-8").read()), kisch.kids
nets, pins = {}, {}
for n in kids(kids(tree, "nets")[0], "net"):
    name = str(kids(n, "name")[0][1]).split("/")[-1]
    for node in kids(n, "node"):
        ref, pin, f = str(kids(node, "ref")[0][1]), str(kids(node, "pin")[0][1]), kids(node, "pinfunction")
        nets.setdefault(name, []).append((ref, pin))
        pins[ref, pin] = (name, str(f[0][1]).rsplit("_", 1)[0] if f else "")


def chip(net):  # "PC9" -> 41
    p = re.match(r"P([A-F])(\d+)", next(pins[r, n][1] for r, n in nets[net] if r == "U1"))
    return (ord(p[1]) - 65) * 16 + int(p[2])


def across(ref, pin):
    return next(net for (r, p), (net, _) in pins.items() if r == ref and p != pin)


INPUT = {"4": 0, "5": 1, "6": 2, "7": 3, "12": 4, "11": 5, "10": 6, "9": 7}  # TMUX1208, TSSOP pin -> S1..S8
keys, cells = [], []
for n in range(101, 191):
    he = across("R%d" % n, next(p for r, p in nets[pins["U%d" % n, "4"][0]] if r == "R%d" % n))
    mux, pin = next((r, p) for r, p in nets[he] if re.fullmatch(r"U(2[1-9]|3[0-2])", r))
    line = pins[mux, "8"][0]
    adc = across(*next((r, p) for r, p in nets[line] if r[0] == "R"))
    keys.append((chip(pins["U%d" % n, "3"][0]), chip(pins[mux, "2"][0]), INPUT[pin], chip(adc)))
    cells.append(tuple(int(v) for v in he.split("_")[1:]))
    assert {pins["SW%d" % n, p][0] for p in "12"} == {he, "GND"}
address = [chip(pins["U21", p][0]) for p in ("1", "16", "15")]
assert len(set(keys)) == len(set(cells)) == 90

# lights: follow the chain through the drawing and compare with the order in keyboard.json
fw = os.path.join(ROOT, "firmware/qmk/keyboards/openzoom/zoom_dyna_he")
with open(os.path.join(fw, "keyboard.json"), encoding="utf-8") as h:
    board = json.load(h)
start = {pins["D%d" % n, "2"][0]: n for n in range(101, 191)}
net, chain = pins["U2", "4"][0], []
while net in start:
    chain.append(cells[start[net] - 101])
    net = pins["D%d" % start[net], "4"][0]
assert chain == [tuple(k["matrix"]) for k in board["rgb_matrix"]["layout"]] and len(chain) == 90
assert sorted(tuple(k["matrix"]) for k in board["layouts"]["LAYOUT"]["layout"]) == sorted(cells)
assert chip("LED_DATA") == 24 and [chip("KNOB_A"), chip("KNOB_B")] == [42, 15]
assert [chip(n) for n in ("LED_POWER", "USB_CC1_SENSE", "USB_CC2_SENSE", "CHARGER_1_OFF", "CHARGER_2_ON", "CHARGING_N")] == [1, 5, 6, 8, 86, 0]

tmp = tempfile.mkdtemp()
with open(os.path.join(tmp, "wiring.h"), "w") as f:
    f.write("#define SIM_KEYS {%s}\n#define SIM_ADDRESS {%d, %d, %d}\n" % (", ".join("{%d, %d, %d, %d}" % k for k in keys), *address))


def build(name, *flags):
    exe = os.path.join(tmp, name + ".exe")
    subprocess.run([sys.argv[2] if len(sys.argv) > 2 else "gcc", "-O2", "-Wall", "-Werror", "-DVIA_ENABLE", "-DRGB_MATRIX_ENABLE", *flags, "-I", HERE, "-I", tmp, "-I", fw, "-include", os.path.join(fw, "config.h"), "-o", exe,
                    os.path.join(HERE, "sim.c"), os.path.join(fw, "matrix.c"), os.path.join(fw, "zoom_dyna_he.c")], check=True)
    return exe


class Sim:
    def __init__(self, exe):
        self.p = subprocess.Popen([exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def do(self, *lines):
        self.p.stdin.write("".join(x + "\n" for x in lines))
        self.p.stdin.flush()

    def ask(self, *lines):  # the last line prints an answer
        self.do(*lines)
        r = self.p.stdout.readline()
        assert r and "ERROR" not in r, r or "the model stopped"
        return r.split()

    def port(self, a, b, seconds):
        return self.ask("u %f %f" % (a, b), "h %d" % seconds)

    def down(self):
        self.do("s")
        r = self.p.stdout.readline().split()
        assert len(r) == 7, " ".join(r) or "the model stopped"
        self.us = int(r[6])
        return {(i, c) for i in range(6) for c in range(16) if int(r[i]) >> c & 1}


up = lambda k: 2 if k % 2 else -2
to = lambda k, more: "f %d %f" % (k, up(k) * (1 + more / 2))  # millitesla further away from zero, whichever way round the magnet is
sim = Sim(build("normal"))
assert sim.down() == set()
print("one scan: %d us without program time, %d per second at most" % (sim.us, 1e6 / sim.us))
for k in range(90):  # each key alone, magnet, then contact
    sim.do(to(k, 5)); assert sim.down() == {cells[k]}, k
    sim.do(to(k, 0)); assert sim.down() == set(), k
    sim.do("c %d 1" % k); assert sim.down() == {cells[k]}, k
    sim.do("c %d 0" % k); assert sim.down() == set(), k
sim.do(*[to(k, 5) for k in range(90)]); assert sim.down() == set(cells)  # all at once
sim.do(*[to(k, 0) for k in range(90)]); assert sim.down() == set()
sim.do(to(7, 3.0)); assert sim.down() == set()  # 90 mV, below the 100 mV level
sim.do(to(7, 3.7)); assert sim.down() == {cells[7]}
sim.do(to(7, 3.0)); assert sim.down() == {cells[7]}  # stays down until 80 mV
sim.do(to(7, 2.3)); assert sim.down() == set()
sim.do(to(7, 0), to(20, 5), "i"); assert sim.down() == set()  # powered up with a key held: not seen as pressed ...
sim.do(to(20, 0)); assert sim.down() == set()  # ... and right again as soon as it was released
sim.do(to(20, 5)); assert sim.down() == {cells[20]}
sim.do(to(20, 0)); sim.down()
for i in range(12):  # warmth moves every sensor by 60 mV in four minutes: more than half the way to a press
    sim.do(*[to(k, i * 0.17) for k in range(90)], "w 20"); assert sim.down() == set()
sim.do(to(33, 11 * 0.17 + 3.0)); assert sim.down() == set()  # measured from the new rest level
sim.do(to(33, 11 * 0.17 + 3.9)); assert sim.down() == {cells[33]}
fast = Sim(build("rapid", "-DHE_PRESS=124", "-DHE_RELEASE=40", "-DHE_RAPID=30"))  # 30 counts = 24 mV = 0.8 mT
for more, want in ((3.0, 0), (4, 1), (9, 1), (8.5, 1), (8.0, 0), (8.5, 0), (9.0, 1), (12, 1), (11, 0), (10, 0), (10.4, 0), (11, 1), (0.5, 0), (3, 0), (4, 1), (0, 0)):
    fast.do(to(5, more)); assert fast.down() == ({cells[5]} if want else set()), more
assert fast.ask("v 7 4 12 0") == ["7", "0"]  # charge on strong ports only
for a, b, seconds, want in ((0.41, 0, 5, "0"), (0.61, 0, 5, "0"), (0.92, 0, 1, "0"), (0.92, 0, 1, "1"), (0.41, 0, 1, "0"), (0, 1.68, 2, "1"), (0, 0.70, 2, "1"), (0, 0, 1, "0")):
    assert fast.port(a, b, seconds) == [want, "0", "1"], (a, b)  # charger 1 only on a strong port, charger 2 never, lights supplied
fast.do(to(5, 5)); assert fast.down() == {cells[5]}  # the key readings still work after it

# the owner's choice: charge from a weak port with the lights off. Answers are charger 1, charger 2, light supply
weak = Sim(build("weak"))
assert weak.ask("v 8 4 12 0") == ["8", "1"]  # on from the factory
for sub, value in ((0, 1), (5, 1), (12, 2)):
    assert weak.ask("v 7 4 %d %d" % (sub, value))[0] == "255"  # what the board does not have is refused
fast_rate, fast_ma = map(int, weak.ask("u 0 0", "r 1500"))
assert weak.port(0.41, 0, 1) == ["0", "0", "1"]
assert weak.port(0.41, 0, 1) == ["0", "0", "0"]  # lights off first
assert weak.port(0.41, 0, 1) == ["1", "0", "0"]  # then the charger
rate, ma = map(int, weak.ask("r 1500"))
print("sensors at most: %d mA at %d scans per second, %d mA at %d while charging from a weak port" % (fast_ma, fast_rate, ma, rate))
assert ma <= 40 and rate >= 900 and 400 + ma + 60 <= 500  # charger at most 400, chips 60
weak.do(to(5, 5), "w 1"); assert weak.down() == {cells[5]}  # keys work while charging
weak.do(to(5, 0), "w 1"); assert weak.down() == set()
assert weak.port(0, 0, 1) == ["0", "0", "1"]  # cable out: lights back at once
assert weak.port(0.41, 0, 3) == ["1", "0", "0"]
assert weak.port(0.92, 0, 1) == ["0", "0", "1"] and weak.port(0.92, 0, 1) == ["1", "0", "1"]  # strong port: both
assert weak.port(0.41, 0, 1) == ["0", "0", "1"] and weak.port(0.41, 0, 2) == ["1", "0", "0"]
assert weak.ask("e 1", "h 4") == ["1", "0", "0"] and weak.ask("h 1") == ["0", "0", "1"]  # full for five seconds: lights back
assert weak.ask("e 0", "h 60") == ["0", "0", "1"]  # and it stays that way until the cable is moved
assert weak.port(0, 0, 1)[0] == "0" and weak.port(0.41, 0, 3) == ["1", "0", "0"]
assert weak.ask("z 1", "h 3") == ["1", "0", "0"]  # computer asleep, or a wall charger without data
assert weak.ask("z 0", "h 1") == ["1", "0", "0"]  # awake again: the lights stay off
assert weak.ask("v 7 4 12 0") == ["7", "0"] and weak.ask("h 1") == ["0", "0", "1"]  # switched off in the app
assert weak.ask("z 1", "h 1") == ["0", "0", "0"] and weak.ask("z 0", "h 1") == ["0", "0", "1"]
assert weak.ask("v 9 0 0 0")[0] == "9"  # saved
assert weak.ask("v 7 4 12 1") == ["7", "1"] and weak.ask("p", "v 8 4 12 0") == ["8", "0"]  # after a restart the saved choice is back
weak.do(to(9, 5), "w 1"); assert weak.down() == {cells[9]}  # keys after all the switching
for s in (sim, fast, weak):
    s.p.stdin.close()
    s.p.wait()
print("ALL OK")
