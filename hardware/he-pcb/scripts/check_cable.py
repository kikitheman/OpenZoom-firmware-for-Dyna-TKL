"""Both ends of the 14-wire cable must match, also when the cable is fitted the wrong way round.
Usage: check_cable.py usb-board-netlist main-board-netlist"""
import sys
import kisch

k, ends = kisch.kids, []
for f in sys.argv[1:]:
    n = kisch.parse(open(f, encoding="utf-8").read())
    d = {}
    for x in k(k(n, "nets")[0], "net"):
        for a in k(x, "node"):
            if str(k(a, "ref")[0][1]) == "J2" and str(k(a, "pin")[0][1]).isdigit():
                d[int(str(k(a, "pin")[0][1]))] = str(k(x, "name")[0][1]).split("/")[-1]
    ends.append(d)
a, b = ends
assert len(a) == len(b) == 14, (len(a), len(b))
assert a == b, [(p, a[p], b[p]) for p in a if a[p] != b[p]]
signals = {"USB_D_P", "USB_D_N", "USB_CC1", "USB_CC2"}
for p in a:
    q = b[15 - p]
    assert a[p] == q or (a[p] in signals and q in signals), "reversed: %s on %s" % (a[p], q)
print("cable: 14 of 14 lines match; fitted the wrong way round, only", ", ".join(sorted({a[p] for p in a if a[p] != b[15 - p]})), "change places")
