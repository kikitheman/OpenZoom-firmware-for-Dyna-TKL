#!/bin/sh
# Build the OpenZoom screen PSRAM 3D FAST images (each padded with 0xFF to the 0x26000-byte firmware area, like screen.bin).
# Build only. Do not write an image to a module without reading docs/screen-psram.md sections 8 to 11.
#
#   sh build.sh                 all variants below (the eight images the owner tests)
#   sh build.sh all             one image: everything on (SPEED 96, ROWDMA, INCEDGE, HOLEOPT, HUD lite)
#   sh build.sh base            the same code with every option off (48 MHz, CPU row copy, old edges, old hole loop, full HUD)
#   sh build.sh only96 | onlyrow | onlyedge | onlyhole | onlyhud | hudoff     base plus exactly one option
#   sh build.sh s48             everything on except the clock (48 MHz): isolates the 96 MHz step
#   SPEED=96 ROWDMA=1 INCEDGE=1 HOLEOPT=1 HUD=lite PROFILE=0 SCENE=all NAME=my sh build.sh custom     any mix; NAME names the file
# Options: SPEED 96|48, ROWDMA 0|1, INCEDGE 0|1, HOLEOPT 0|1, HUD full|lite|off, PROFILE 0|1 (keeps psram_3d's profile stage; needs RAM),
#          SCENE all|torus|hole|planet (default all: 12 s each, in the order torus, hole, planet).
# All images are RAM-code images (the code is copied to RAM by the start-up code after a RAM test, as psram_3d_ram.bin).
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}

build_one() { # name speed rowdma incedge holeopt hud
    NAME=$1; SP=$2; RD=$3; IE=$4; HO=$5; HU=$6
    SC=${SCENE:-all}
    case "$SC" in
        planet) SEL=0 ;;
        torus) SEL=1 ;;
        hole) SEL=2 ;;
        all) SEL=3 ;;
        *) echo "SCENE must be planet, torus, hole or all"; exit 1 ;;
    esac
    case "$HU" in
        full) HM=0 ;;
        lite) HM=1 ;;
        off) HM=2 ;;
        *) echo "HUD must be full, lite or off"; exit 1 ;;
    esac
    OUT=psram_3d_fast_$NAME
    if [ "$SC" != all ]; then
        OUT=${OUT}_$SC
    fi
    DEFS="-DSCENE_SEL=$SEL -DRAMCODE -DSPEED=$SP -DROWDMA=$RD -DINCEDGE=$IE -DHOLEOPT=$HO -DHUD_MODE=$HM -DPROFILE=${PROFILE:-0}"
    # -Os for the start-up and platform code; the drawing code in p3d_scenes.h stays at -O2 (pragma): everything has to fit in RAM
    $CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -fno-tree-loop-distribute-patterns $DEFS \
        -T psram_3d_fast_ram.ld -Wl,-Map,$OUT.map -o $OUT.elf psram_3d_fast.c
    $OBJCOPY -O binary $OUT.elf ${OUT}_raw.bin
    OUT=$OUT $PYTHON -c "
import os, hashlib
n = os.environ['OUT']
d = open(n + '_raw.bin', 'rb').read()
assert len(d) <= 0x26000
assert d.count(b'OpenZoom screen firmware v5') == 1
img = d + b'\xff' * (0x26000 - len(d))
assert len(img) == 0x26000
open(n + '.bin', 'wb').write(img)
print('%s.bin: %d bytes of image, padded to %d, sha256 %s' % (n, len(d), len(img), hashlib.sha256(img).hexdigest()))
"
}

V=${1:-every}
case "$V" in
    every)
        for v in base only96 onlyrow onlyedge onlyhole onlyhud hudoff s48 all; do
            sh "$0" $v
        done
        ;;
    all)      build_one all 96 1 1 1 lite ;;
    base)     build_one base 48 0 0 0 full ;;
    only96)   build_one only96 96 0 0 0 full ;;
    onlyrow)  build_one onlyrow 48 1 0 0 full ;;
    onlyedge) build_one onlyedge 48 0 1 0 full ;;
    onlyhole) build_one onlyhole 48 0 0 1 full ;;
    onlyhud)  build_one onlyhud 48 0 0 0 lite ;;
    hudoff)   build_one hudoff 48 0 0 0 off ;;
    s48)      build_one s48 48 1 1 1 lite ;;
    custom)   build_one "${NAME:-custom}" "${SPEED:-96}" "${ROWDMA:-1}" "${INCEDGE:-1}" "${HOLEOPT:-1}" "${HUD:-lite}" ;;
    *) echo "unknown variant $V"; exit 1 ;;
esac
