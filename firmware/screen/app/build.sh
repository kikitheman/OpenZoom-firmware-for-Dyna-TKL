#!/bin/sh
# Build the OpenZoom screen firmware image: screen.bin (padded with 0xFF to the 0x26000-byte firmware area).
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
$PYTHON font_gen.py
if [ -n "$BLE" ]; then
    # BLE=1: the test image with the Bluetooth radio inside the real firmware (docs/screen-bluetooth.md 8.13). LOCAL ONLY: it contains the test key of
    # ble_key_private.h (git-ignored, never printed) and needs the radio words block (tools/radiowords_patch.py). The normal build below is untouched.
    $CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -ffunction-sections -fdata-sections -DBLE -DOZ_MTU=247u -DOZL_MSG=512u -T screen_ble.ld -o screen_ble.elf screen.c
    $OBJCOPY -O binary screen_ble.elf screen_ble_raw.bin
    $PYTHON -c "
d = open('screen_ble_raw.bin', 'rb').read()
assert len(d) <= 0x2FF00, 'image content reaches the radio-words block'
open('screen_ble.bin', 'wb').write(d + b'\xff' * (0x30000 - len(d)))
print('screen_ble.bin: %d bytes of image, padded to 0x30000' % len(d))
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
