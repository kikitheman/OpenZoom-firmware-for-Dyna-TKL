# SPDX-License-Identifier: GPL-3.0-or-later
"""Some pictures side by side, enlarged, to look at: python look.py OUT.png FACTOR COLUMNS IN.png ..."""
import sys
from PIL import Image
k, c, f = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
r = -(-len(f) // c)
o = Image.new("RGB", (c * (320 * k + 16) + 16, r * (172 * k + 16) + 16), "#0a0b0c")
for i, n in enumerate(f):
    o.paste(Image.open(n).convert("RGB").resize((320 * k, 172 * k), Image.Resampling.NEAREST), (16 + i % c * (320 * k + 16), 16 + i // c * (172 * k + 16)))
o.save(sys.argv[1])
