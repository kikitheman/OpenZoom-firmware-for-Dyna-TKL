#!/usr/bin/env python3
"""Turn the SDK's armlink symbol list (syscall.txt) into GNU ld symbol assignments (ROM function and data addresses).
Usage: make_rom_ld.py <syscall.txt> <rom.ld>      SPDX-License-Identifier: GPL-3.0-or-later"""
import sys
n = 0
with open(sys.argv[2], "w") as out:
    for line in open(sys.argv[1], errors="replace"):
        p = line.split()
        if len(p) >= 3 and p[0].startswith("0x") and p[2].isidentifier() and not p[2].startswith("__ARM"):
            out.write("%s = %s;\n" % (p[2], p[0])); n += 1
print(n, "symbols")
