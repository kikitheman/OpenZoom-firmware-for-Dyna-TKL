"""Writes the key tables of the main board firmware (keyboard.json, he_wiring.h) from the key list the drawing uses."""
import json
import os
import keys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../../firmware/qmk/keyboards/openzoom/zoom_dyna_he")
ks = keys.assign(keys.load())
rows = sorted(ks, key=lambda k: (int(k["y"]), k["x"]))  # the order of LAYOUT: row by row, left to right
lights = sorted(ks, key=lambda k: k["light"])
fx = lambda k: {"matrix": [k["row"], k["col"]], "x": round((k["x"] - 0.5) * 224 / 17.25), "y": round((k["y"] - 0.75) * 64 / 5.25), "flags": 4}
one = lambda items: "[\n" + ",\n".join("                " + json.dumps(i) for i in items) + "\n            ]"
text = json.dumps({
    "keyboard_name": "OpenZoom HE for the Zoom TKL Dyna", "manufacturer": "OpenZoom", "maintainer": "OpenZoom",
    "processor": "AT32F405", "bootloader": "at32-dfu",
    "usb": {"vid": "0xFEED", "pid": "0x4846", "device_version": "0.0.1"},
    "features": {"bootmagic": False, "extrakey": True, "mousekey": False, "nkro": True, "encoder": True, "rgb_matrix": True},
    "host": {"default": {"nkro": True}},
    "matrix_size": {"rows": 6, "cols": 16},
    "debounce": 5, "build": {"debounce_type": "asym_eager_defer_pk"},
    "encoder": {"rotary": [{"pin_a": "C10", "pin_b": "A15"}]},
    "ws2812": {"pin": "B8", "driver": "pwm"},
    "rgb_matrix": {"driver": "ws2812", "max_brightness": 15, "sleep": True, "default": {"animation": "solid_color", "val": 15},
                   "animations": {n: True for n in ("solid_color", "breathing", "cycle_all", "cycle_left_right", "cycle_up_down", "rainbow_moving_chevron",
                                                "solid_reactive_simple")},
                   "layout": "@lights"},
    "layouts": {"LAYOUT": {"layout": "@keys"}}}, indent=4)
text = text.replace('"@lights"', one(fx(k) for k in lights))
text = text.replace('"@keys"', one({"matrix": [k["row"], k["col"]], "x": k["x"] - k["w"] / 2, "y": k["y"] - k["h"] / 2 - 0.25, "w": k["w"], "h": k["h"]} for k in rows))
with open(os.path.join(OUT, "keyboard.json"), "w", encoding="utf-8", newline="\n") as f:
    f.write(text + "\n")
with open(os.path.join(OUT, "he_wiring.h"), "w", encoding="utf-8", newline="\n") as f:
    f.write("// Made by hardware/he-pcb/scripts/make_firmware.py from the key list of the drawing. Do not edit.\n#pragma once\n#include <stdint.h>\n\n")
    f.write("#define HE_NONE 0xFF // nothing connected\n#define HE_KEYS %d\n\n// [sensor group = multiplexer input][multiplexer 0 to 11] -> matrix row * 16 + column\n" % len(ks))
    f.write("static const uint8_t he_cell[8][12] = {\n")
    for a in range(8):
        cells = {k["mux"]: "0x%02X" % (k["row"] * 16 + k["col"]) for k in ks if k["addr"] == a}
        f.write("    {" + ", ".join(cells.get(m, "HE_NONE") for m in range(12)) + "},\n")
    f.write("};\n")
if __name__ == "__main__":
    print("written:", os.path.normpath(OUT))
