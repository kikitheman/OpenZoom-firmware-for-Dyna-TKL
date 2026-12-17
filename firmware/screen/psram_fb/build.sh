#!/bin/sh
# Build the OpenZoom screen PSRAM frame-buffer demo image: psram_fb.bin (padded with 0xFF to the 0x26000-byte firmware area, like screen.bin).
# Build only. Do not write it to a module without reading docs/screen-psram.md.
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
$CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -T psram_fb.ld -o psram_fb.elf psram_fb.c
$OBJCOPY -O binary psram_fb.elf psram_fb_raw.bin
$PYTHON -c "
d = open('psram_fb_raw.bin', 'rb').read()
assert len(d) <= 0x26000
open('psram_fb.bin', 'wb').write(d + b'\xff' * (0x26000 - len(d)))
print('psram_fb.bin: %d bytes of image, padded to 0x26000' % len(d))
"
