#!/bin/sh
# Build the screen test image v1: v1.bin (padded with 0xFF to the 0x26000-byte firmware area).
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
$CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -T v1.ld -o v1.elf v1.c
$OBJCOPY -O binary v1.elf v1_raw.bin
$PYTHON -c "
d = open('v1_raw.bin', 'rb').read()
assert len(d) <= 0x26000
open('v1.bin', 'wb').write(d + b'\xff' * (0x26000 - len(d)))
print('v1.bin: %d bytes of image, padded to 0x26000' % len(d))
"
