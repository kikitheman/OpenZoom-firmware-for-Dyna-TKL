#!/bin/sh
# Build the OpenZoom screen firmware image: screen.bin (padded with 0xFF to the 0x26000-byte firmware area).
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
$PYTHON font_gen.py
$CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -T screen.ld -o screen.elf screen.c
$OBJCOPY -O binary screen.elf screen_raw.bin
$PYTHON -c "
d = open('screen_raw.bin', 'rb').read()
assert len(d) <= 0x26000
open('screen.bin', 'wb').write(d + b'\xff' * (0x26000 - len(d)))
print('screen.bin: %d bytes of image, padded to 0x26000' % len(d))
"
