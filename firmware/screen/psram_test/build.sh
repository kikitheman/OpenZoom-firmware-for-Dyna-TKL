#!/bin/sh
# Build the OpenZoom screen PSRAM test image: psram_test.bin (padded with 0xFF to the 0x26000-byte firmware area, like screen.bin).
# Build only. Do not write it to a module without reading docs/screen-psram.md.
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
$CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -T psram_test.ld -o psram_test.elf psram_test.c
$OBJCOPY -O binary psram_test.elf psram_test_raw.bin
$PYTHON -c "
d = open('psram_test_raw.bin', 'rb').read()
assert len(d) <= 0x26000
open('psram_test.bin', 'wb').write(d + b'\xff' * (0x26000 - len(d)))
print('psram_test.bin: %d bytes of image, padded to 0x26000' % len(d))
"
