#!/bin/sh
# Build the OpenZoom screen BLE probe image: ble_test.bin (padded with 0xFF to the 0x26000-byte firmware area, like screen.bin).
# Build only. Do not write it to a module without reading docs/screen-bluetooth.md.
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
$CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -T ble_test.ld -o ble_test.elf ble_test.c
$OBJCOPY -O binary ble_test.elf ble_test_raw.bin
$PYTHON -c "
d = open('ble_test_raw.bin', 'rb').read()
assert len(d) <= 0x26000
open('ble_test.bin', 'wb').write(d + b'\xff' * (0x26000 - len(d)))
print('ble_test.bin: %d bytes of image, padded to 0x26000' % len(d))
"
