#!/bin/sh
# Builds the real radio driver for the PC (with a fake module) and shows the 25-day lock-up. Run from anywhere.
set -e
here=$(cd "$(dirname "$0")" && pwd)
src=$here/../../firmware/qmk/keyboards/meletrix/zoom_dyna
out=$(mktemp -d)
cp "$src/wireless_radio.c" "$src/wireless_radio.h" "$src/wireless.h" "$out/"
echo 'void radio_test_reset(void) { initialised = false; }' >> "$out/wireless_radio.c"
gcc -g -O1 -fsanitize=address,undefined -I"$here/stub" -I"$out" -DRADIO_NAME_BASE='"T"' "$out/wireless_radio.c" "$here/wrap_test.c" -o "$out/wrap"
"$out/wrap"
