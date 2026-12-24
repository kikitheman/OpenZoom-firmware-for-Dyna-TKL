#!/bin/sh
# Build the OpenZoom screen firmware image: screen.bin (padded with 0xFF to the 0x26000-byte firmware area).
set -e
cd "$(dirname "$0")"
CC=${CC:-arm-none-eabi-gcc}
OBJCOPY=${OBJCOPY:-arm-none-eabi-objcopy}
PYTHON=${PYTHON:-python3}
$PYTHON font_gen.py
if [ -n "$PERF" ]; then
    # PERF=1 BLE=1: the measuring build (perf.h), written to screen_perf_local.bin; never for a release.
    [ -n "$BLE" ] || { echo "PERF=1 needs BLE=1" >&2; exit 1; }
    PERF_FLAGS="-DOZ_PERF"
    OUT=screen_perf_local
fi
if [ -n "$MENU" ]; then
    # MENU=1 BLE=1: the test build of the page menu (menu.h, docs/ux-screen-menus.md), written to screen_menu_local.bin; not for a release yet.
    [ -n "$BLE" ] && [ -z "$PERF" ] || { echo "MENU=1 needs BLE=1 and no PERF" >&2; exit 1; }
    PERF_FLAGS="-DOZ_MENU -DOZ_FWUP" # and a new firmware sent while this one runs (fwup.h)
    OUT=${OUT:-screen_menu_local}
fi
OUT=${OUT:-screen_ble}
if [ -n "$BLE" ]; then
    # Command 0x7E, into the boot ROM without cutting the power (to_rom.h); ROMUPD=no leaves it out.
    [ "$ROMUPD" = no ] || PERF_FLAGS="$PERF_FLAGS -DOZ_ROMUPD"
    # BLE=1: the firmware of the releases, with the Bluetooth radio and the fast flash (docs/screen-bluetooth.md 8.13). It holds no key (the PC makes one
    # when it is paired) and no radio words: their block is empty, and the PC app fills it from the user's own module or backup when it writes the image.
    # The build below it is the older, smaller one without both.
    $CC -mcpu=cortex-m3 -mthumb -Os -Wall -Wextra -Werror -ffreestanding -nostdlib -fno-common -ffunction-sections -fdata-sections -DBLE $PERF_FLAGS -DOZ_MTU=247u -DOZL_MSG=512u -T screen_ble.ld -o $OUT.elf screen.c
    $OBJCOPY -O binary --gap-fill 0xff $OUT.elf ${OUT}_raw.bin
    $PYTHON -c "
d = open('${OUT}_raw.bin', 'rb').read()
assert len(d) <= 0x1FF000, 'the image is too large for the area a new firmware is sent to (oza_upload.h)'
if len(d) > 0x2FF00:
    assert d[0x2FF00:0x30000] == b'\xff' * 256, 'image content reaches the radio-words block'
size = max(0x30000, (len(d) + 0xFFF) & ~0xFFF)
open('$OUT.bin', 'wb').write(d + b'\xff' * (size - len(d)))
print('$OUT.bin: %d bytes of image, padded to 0x%X' % (len(d), size))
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
