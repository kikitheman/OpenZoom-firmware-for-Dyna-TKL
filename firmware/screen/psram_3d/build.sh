#!/bin/sh
# Build the OpenZoom screen PSRAM 3D demo image (padded with 0xFF to the 0x26000-byte firmware area, like screen.bin).
# Build only. Do not write it to a module without reading docs/screen-psram.md.
#   sh build.sh                 psram_3d.bin       code runs from flash (as psram_fb2), scenes in turn: torus, hole, planet
#   RAMCODE=1 sh build.sh       psram_3d_ram.bin   code and constants run from RAM (start-up tests and copies them)
#   SCENE=torus|hole|planet|all sh build.sh        one scene only (default all); the output name gets the scene as a suffix
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
SCENE=${SCENE:-all}
case "$SCENE" in
    planet) SEL=0 ;;
    torus) SEL=1 ;;
    hole) SEL=2 ;;
    all) SEL=3 ;;
    *) echo "SCENE must be planet, torus, hole or all"; exit 1 ;;
esac
NAME=psram_3d
LD=psram_3d.ld
DEFS="-DSCENE_SEL=$SEL"
OPT=-O2
if [ -n "$RAMCODE" ]; then
    NAME=${NAME}_ram
    LD=psram_3d_ram.ld
    DEFS="$DEFS -DRAMCODE"
    OPT=-Os # the drawing code in p3d_scenes.h stays at -O2 (pragma); the rest is compiled for size so that everything fits in RAM
fi
if [ "$SCENE" != all ]; then
    NAME=${NAME}_$SCENE
fi
$CC -mcpu=cortex-m3 -mthumb $OPT -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -fno-tree-loop-distribute-patterns $DEFS \
    -T $LD -o $NAME.elf psram_3d.c
$OBJCOPY -O binary $NAME.elf ${NAME}_raw.bin
NAME=$NAME $PYTHON -c "
import os
n = os.environ['NAME']
d = open(n + '_raw.bin', 'rb').read()
assert len(d) <= 0x26000
assert d.count(b'OpenZoom screen firmware v5') == 1
open(n + '.bin', 'wb').write(d + b'\xff' * (0x26000 - len(d)))
print('%s.bin: %d bytes of image, padded to 0x26000' % (n, len(d)))
"
