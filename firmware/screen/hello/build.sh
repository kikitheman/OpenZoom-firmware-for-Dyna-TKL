#!/bin/sh
# Build the screen test image: hello.bin (padded with 0xFF to the 0x26000-byte firmware area).
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
$CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -T hello.ld -o hello.elf hello.c
$OBJCOPY -O binary hello.elf hello_raw.bin
$PYTHON -c "
d = open('hello_raw.bin', 'rb').read()
assert len(d) <= 0x26000
open('hello.bin', 'wb').write(d + b'\xff' * (0x26000 - len(d)))
print('hello.bin: %d bytes of image, padded to 0x26000' % len(d))
"
