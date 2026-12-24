"""Small helper that writes KiCad 10 schematics from Python.

Every pin gets a short wire and a net label (or a power symbol, or a no-connect mark),
so the connections are listed once, in the board script, and KiCad's own ERC can check them.
"""
import os
import re
import uuid

KICAD_SYMBOLS = os.environ.get("KICAD10_SYMBOL_DIR", "D:/KiCad/share/kicad/symbols")
HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, "..", "kicad", "lib", "openzoom_he.kicad_sym")
NS = uuid.UUID("6f1c0c52-6f0e-4b52-9d7e-0e0b7a5c4051")
POWER = {"GND": "GND", "+5V": "+5V", "+3.3V": "+3.3V", "+3.3VA": "+3.3VA", "VBUS": "VBUS"}
NC = None


class Q(str):
    """A quoted string in an s-expression."""


def parse(text):
    tok = re.compile(r'\s*(?:(\()|(\))|"((?:[^"\\]|\\.)*)"|([^\s()"]+))')
    stack, pos = [[]], 0
    text = text.strip()
    while pos < len(text):
        m = tok.match(text, pos)
        pos = m.end()
        if m.group(1):
            stack.append([])
        elif m.group(2):
            done = stack.pop()
            stack[-1].append(done)
        elif m.group(3) is not None:
            stack[-1].append(Q(m.group(3)))
        else:
            stack[-1].append(m.group(4))
    return stack[0][0]


def dump(x, ind=0):
    if isinstance(x, Q):
        return '"%s"' % x
    if not isinstance(x, list):
        return str(x)
    if all(not isinstance(i, list) for i in x):
        return "(" + " ".join(dump(i) for i in x) + ")"
    out, pad = "(", "\n" + "\t" * (ind + 1)
    for n, i in enumerate(x):
        out += (pad if isinstance(i, list) else (" " if n else "")) + dump(i, ind + 1)
    return out + "\n" + "\t" * ind + ")"


def kids(x, name):
    return [i for i in x if isinstance(i, list) and i and i[0] == name]


_libs = {}


def lib_symbol(lib_id):
    """Return a flattened copy of a library symbol, named with its full library id."""
    lib, name = lib_id.split(":")
    if lib not in _libs:
        path = LIB if lib == "openzoom_he" else os.path.join(KICAD_SYMBOLS, lib + ".kicad_sym")
        with open(path, encoding="utf-8") as f:
            _libs[lib] = {s[1]: s for s in kids(parse(f.read()), "symbol")}
    sym = parse(dump(_libs[lib][name]))
    ext = kids(sym, "extends")
    if ext:
        base = parse(dump(_libs[lib][ext[0][1]]))
        props = {p[1]: p for p in kids(sym, "property")}
        for i, item in enumerate(base):
            if isinstance(item, list) and item[0] == "property" and item[1] in props:
                base[i] = props.pop(item[1])
        base[2:2] = list(props.values())
        for unit in kids(base, "symbol"):
            unit[1] = Q(unit[1].replace(str(ext[0][1]), name, 1))
        sym = base
    sym[1] = Q(lib_id)
    return sym


def pins_of(sym):
    out = []
    for unit in kids(sym, "symbol"):
        if unit[1].rsplit("_", 1)[1] not in ("1", "0"):
            continue
        for p in kids(unit, "pin"):
            at = kids(p, "at")[0]
            hidden = any(kids(p, "hide")) or "hide" in p
            out.append((str(kids(p, "number")[0][1]), str(kids(p, "name")[0][1]), float(at[1]), float(at[2]),
                        int(float(at[3])), str(p[1]), hidden))
    return out


def snap(v):
    return round(round(v / 1.27) * 1.27, 4)


def g(v):
    return ("%.4f" % v).rstrip("0").rstrip(".")


class Sheet:
    def __init__(self, project, title, paper="A3", path="/", scope="label", name=None, rev="0.1"):
        self.project, self.title, self.paper, self.scope = project, title, paper, scope
        self.name = name or project
        self.uuid = str(uuid.uuid5(NS, project + "/" + self.name))
        self.path = path if path != "/" else "/" + self.uuid
        self.rev, self.syms, self.items, self.n, self.pwr = rev, {}, [], 0, 0
        self.parts, self.sheets, self.fplibs = [], [], set()

    def uid(self):
        self.n += 1
        return str(uuid.uuid5(NS, "%s/%s/%d" % (self.project, self.name, self.n)))

    def text(self, x, y, s, size=2.0):
        s = s.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')
        self.items.append('(text "%s" (exclude_from_sim no) (at %s %s 0) (effects (font (size %s %s)) (justify left top)) '
                          '(uuid "%s"))' % (s, g(x), g(y), size, size, self.uid()))

    def box(self, x, y, w, h):
        self.items.append('(rectangle (start %s %s) (end %s %s) (stroke (width 0.15) (type dash)) (fill (type none)) '
                          '(uuid "%s"))' % (g(x), g(y), g(x + w), g(y + h), self.uid()))

    def wire(self, x1, y1, x2, y2):
        self.items.append('(wire (pts (xy %s %s) (xy %s %s)) (stroke (width 0) (type default)) (uuid "%s"))'
                          % (g(x1), g(y1), g(x2), g(y2), self.uid()))

    def _instance(self, lib_id, ref, value, x, y, fp="", props=None, dnp=False, power=False, ref_at=None, val_at=None):
        self.syms.setdefault(lib_id, lib_symbol(lib_id))
        rx, ry = ref_at or (x, y - 6)
        vx, vy = val_at or (x, y + 6)
        hide = " (hide yes)"
        s = ['(symbol (lib_id "%s") (at %s %s 0) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp %s) '
             '(uuid "%s")' % (lib_id, g(x), g(y), "no" if power or lib_id.split(":")[0] == "Mechanical" or "TestPoint" in lib_id else "yes", "yes" if dnp else "no", self.uid())]

        def prop(k, v, px, py, hidden):
            s.append('(property "%s" "%s" (at %s %s 0)%s (effects (font (size 1.27 1.27))))'
                     % (k, v, g(px), g(py), hide if hidden else ""))
        prop("Reference", ref, rx, ry, power)
        prop("Value", value, vx, vy, False)
        prop("Footprint", fp, x, y, True)
        prop("Datasheet", "", x, y, True)
        for k, v in (props or {}).items():
            prop(k, v, x, y, True)
        for num, *_ in pins_of(self.syms[lib_id]):
            s.append('(pin "%s" (uuid "%s"))' % (num, self.uid()))
        s.append('(instances (project "%s" (path "%s" (reference "%s") (unit 1))))' % (self.project, self.path, ref))
        self.items.append("\n\t\t".join(s) + ")")

    def power(self, net, x, y):
        self.pwr += 1
        up = net != "GND"
        self._instance("power:" + POWER[net], "#PWR%s%03d" % (self.tag, self.pwr), net, x, y, power=True,
                       ref_at=(x, y), val_at=(x, y - 3.6 if up else y + 3.6))

    tag = ""

    def flag(self, net, x, y):
        self.pwr += 1
        x, y = snap(x), snap(y)
        self._instance("power:PWR_FLAG", "#FLG%s%03d" % (self.tag, self.pwr), "PWR_FLAG", x, y, power=True, ref_at=(x, y),
                       val_at=(x, y - 3.6))
        self.net_at(net, x, y, 270)

    def label(self, net, x, y, ang):
        just = "right" if ang in (180, 270) else "left"
        shape = " (shape bidirectional)" if self.scope == "global_label" else ""
        self.items.append('(%s "%s"%s (at %s %s %d) (effects (font (size 1.27 1.27)) (justify %s)) (uuid "%s"))'
                          % (self.scope, net, shape, g(x), g(y), ang, just, self.uid()))

    def net_at(self, net, x, y, ang):
        """Short wire from a pin end at (x, y), going in direction ang (0 right, 90 up), then the net."""
        dx, dy = {0: (1, 0), 180: (-1, 0), 90: (0, -1), 270: (0, 1)}[ang]
        ex, ey = x + 2.54 * dx, y + 2.54 * dy
        self.wire(x, y, ex, ey)
        if net in POWER:
            self.power(net, ex, ey)
        else:
            self.label(net, ex, ey, ang)

    def part(self, lib_id, ref, value, x, y, nets, fp, lcsc="", mpn="", dnp=False, note="", ref_at=None, val_at=None):
        """nets: pin number or pin name -> net name, or NC. Every pin must be listed."""
        dx, dy = snap(x) - x, snap(y) - y
        x, y = snap(x), snap(y)
        ref_at = ref_at and (ref_at[0] + dx, ref_at[1] + dy)
        val_at = val_at and (val_at[0] + dx, val_at[1] + dy)
        props = {}
        if lcsc:
            props["LCSC"] = lcsc
        if mpn:
            props["MPN"] = mpn
        if note:
            props["Note"] = note
        self._instance(lib_id, ref, value, x, y, fp, props, dnp, ref_at=ref_at, val_at=val_at)
        self.parts.append(ref)
        if ":" in fp:
            self.fplibs.add(fp.split(":")[0])
        used, seen = set(), {}
        for num, name, px, py, ang, _t, _h in pins_of(self.syms[lib_id]):
            key = num if num in nets else name
            if key not in nets:
                raise KeyError("%s: pin %s (%s) has no net" % (ref, num, name))
            used.add(key)
            net, ax, ay = nets[key], round(x + px, 4), round(y - py, 4)
            if (ax, ay) in seen:
                if seen[(ax, ay)] != net:
                    raise ValueError("%s: stacked pins with different nets" % ref)
                continue
            seen[(ax, ay)] = net
            if net is NC:
                self.items.append('(no_connect (at %s %s) (uuid "%s"))' % (g(ax), g(ay), self.uid()))
            else:
                self.net_at(net, ax, ay, (ang + 180) % 360)
        if set(nets) - used:
            raise KeyError("%s: unknown pins %s" % (ref, set(nets) - used))

    def two(self, kind, ref, value, x, y, a, b, fp, lcsc="", **kw):
        """Vertical two-pin part: pin 1 on top."""
        self.part("Device:" + kind, ref, value, x, y, {"1": a, "2": b}, fp, lcsc, ref_at=(x + 4.2, y - 1.3),
                  val_at=(x + 4.2, y + 1.3), **kw)

    def subsheet(self, sheet, x, y, w=60, h=20):
        self.sheets.append(sheet)
        u = sheet.sheet_uuid
        self.items.append(
            '(sheet (at %s %s) (size %s %s) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) '
            '(stroke (width 0.15) (type solid)) (fill (color 0 0 0 0)) (uuid "%s") '
            '(property "Sheetname" "%s" (at %s %s 0) (effects (font (size 1.8 1.8)) (justify left bottom))) '
            '(property "Sheetfile" "%s.kicad_sch" (at %s %s 0) (effects (font (size 1.27 1.27)) (justify left top))) '
            '(instances (project "%s" (path "%s" (page "%d")))))'
            % (g(x), g(y), g(w), g(h), u, sheet.title, g(x), g(y - 0.7), sheet.name, g(x), g(y + h + 0.7), self.project,
               self.path, len(self.sheets) + 1))

    def write(self, folder):
        out = ['(kicad_sch (version 20250114) (generator "openzoom_kisch") (generator_version "10.0")',
               '(uuid "%s")' % self.uuid, '(paper "%s")' % self.paper,
               '(title_block (title "%s") (rev "%s") (company "OpenZoom"))' % (self.title, self.rev), "(lib_symbols"]
        out += [dump(s, 2) for s in self.syms.values()]
        out.append(")")
        out += self.items
        if self.path.count("/") == 1:
            out.append('(sheet_instances (path "/" (page "1")))')
        out.append("(embedded_fonts no))")
        with open(os.path.join(folder, self.name + ".kicad_sch"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n\t".join(out) + "\n")


def child(root, name, title, paper="A3"):
    """A sheet inside root. Nets are shared between sheets by global labels."""
    su = str(uuid.uuid5(NS, root.project + "/sheet/" + name))
    s = Sheet(root.project, title, paper, root.path + "/" + su, "global_label", name)
    s.sheet_uuid = su
    s.tag = name[:2].upper()
    return s


def write_tables(folder, libs, fplibs):
    with open(os.path.join(folder, "sym-lib-table"), "w", newline="\n") as f:
        f.write("(sym_lib_table\n\t(version 7)\n")
        f.write('\t(lib (name "openzoom_he")(type "KiCad")(uri "${KIPRJMOD}/../lib/openzoom_he.kicad_sym")(options "")(descr ""))\n')
        for n in libs:
            f.write('\t(lib (name "%s")(type "KiCad")(uri "${KICAD10_SYMBOL_DIR}/%s.kicad_sym")(options "")(descr ""))\n' % (n, n))
        f.write(")\n")
    with open(os.path.join(folder, "fp-lib-table"), "w", newline="\n") as f:
        f.write('(fp_lib_table\n\t(version 7)\n\t(lib (name "openzoom_he")(type "KiCad")(uri "${KIPRJMOD}/../lib/openzoom_he.pretty")'
                '(options "")(descr ""))\n')
        for n in fplibs:
            f.write('\t(lib (name "%s")(type "KiCad")(uri "${KICAD10_FOOTPRINT_DIR}/%s.pretty")(options "")(descr ""))\n' % (n, n))
        f.write(")\n")
