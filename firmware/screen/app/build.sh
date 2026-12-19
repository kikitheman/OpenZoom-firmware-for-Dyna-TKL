#!/bin/sh
# Build the OpenZoom screen firmware image: screen.bin (padded with 0xFF to the 0x26000-byte firmware area).
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
$PYTHON font_gen.py
if [ -n "$BLE" ]; then
    # BLE=1: the firmware of the releases, with the Bluetooth radio and the fast flash (docs/screen-bluetooth.md 8.13). It holds no key (the PC makes one
    # when it is paired) and no radio words: their block is empty, and the PC app fills it from the user's own module or backup when it writes the image.
    # The build below it is the older, smaller one without both.
    $CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -ffunction-sections -fdata-sections -DBLE -DOZ_MTU=247u -DOZL_MSG=512u -T screen_ble.ld -o screen_ble.elf screen.c
    $OBJCOPY -O binary --gap-fill 0xff screen_ble.elf screen_ble_raw.bin
    $PYTHON -c "
d = open('screen_ble_raw.bin', 'rb').read()
assert len(d) <= 0xB40000, 'image reaches the animations'
if len(d) > 0x2FF00:
    assert d[0x2FF00:0x30000] == b'\xff' * 256, 'image content reaches the radio-words block'
size = max(0x30000, (len(d) + 0xFFF) & ~0xFFF)
open('screen_ble.bin', 'wb').write(d + b'\xff' * (size - len(d)))
print('screen_ble.bin: %d bytes of image, padded to 0x%X' % (len(d), size))
"
    exit 0
fi
$CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -T screen.ld -o screen.elf screen.c
$OBJCOPY -O binary screen.elf screen_raw.bin
$PYTHON -c "
d = open('screen_raw.bin', 'rb').read()
assert len(d) <= 0x26000
open('screen.bin', 'wb').write(d + b'\xff' * (0x26000 - len(d)))
print('screen.bin: %d bytes of image, padded to 0x26000' % len(d))
"
