#!/bin/bash
# EXPERIMENT (host build only, nothing is flashed): builds the Freqchip SDK's ble_simple_peripheral example with GNU tools.
# Needs the FR800x SDK that you downloaded yourself (not in this repository, no licence declared) and arm-none-eabi-gcc.
# Usage: build.sh <path-to-FR8000-SDK> <output-dir>
set -e
SDK=$(cd "$1" && pwd); OUT=$2; HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT/lib" "$OUT/obj" && cd "$OUT"
# 1. the closed stack library: armcc symbol tables are rejected by GNU ld; objcopy rewrites them
(cd lib && arm-none-eabi-ar x "$SDK/components/ble/library/fr8000_stack.lib")
mkdir -p fixed; for f in lib/*.o; do arm-none-eabi-objcopy "$f" fixed/$(basename "$f"); done
rm -f stack.a; arm-none-eabi-ar rcs stack.a fixed/*.o
# 2. ROM symbols
python3 "$HERE/make_rom_ld.py" "$SDK/components/ble/library/syscall.txt" rom.ld
cp "$HERE/fr.ld" fr.ld
# 3. compile
C="$SDK/components"
INC="-I$SDK/examples/none_evm/ble_simple_peripheral/code -I$C/ble/include -I$C/ble/include/gap -I$C/ble/include/gatt -I$C/ble/include/mesh -I$C/ble/profiles/ble_simple_profile -I$C/driver/include -I$C/driver/drv_common -I$C/modules/os/include -I$C/modules/sys/include -I$C/modules/platform/include -I$C/modules/platform/include/cmsis -I$C/modules/common/include -I$C/modules/button -I$C/modules/lowpow/include"
F="-mcpu=cortex-m3 -mthumb -Os -ffunction-sections -fdata-sections -fsigned-char -std=gnu11 -w"
for f in "$SDK"/examples/none_evm/ble_simple_peripheral/code/*.c "$C/ble/profiles/ble_simple_profile/simple_gatt_service.c" "$C/modules/button/button.c" "$C/driver/driver_pmu.c" "$C/driver/driver_system.c" "$C/driver/driver_gpio.c"; do
  arm-none-eabi-gcc $F $INC -c "$f" -o obj/$(basename "$f" .c).o
done
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -c "$HERE/boot.S" -o obj/boot.o
# 4. link
arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -specs=nano.specs -specs=nosys.specs -nostartfiles -Wl,-T,fr.ld -Wl,--gc-sections \
  -Wl,--no-warn-rwx-segments -Wl,-Map,fw.map obj/*.o -Wl,--start-group stack.a -Wl,--end-group -lc -lgcc -o fw.elf
arm-none-eabi-objcopy -O binary fw.elf fw.bin
arm-none-eabi-size fw.elf
