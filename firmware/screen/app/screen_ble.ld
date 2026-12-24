/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Link script of the BLE=1 test image (screen_ble.bin, docs/screen-bluetooth.md section 8.13). The normal image uses screen.ld and is not changed by it.
   Differences to screen.ld:
   - the radio code and its read-only data run in place from flash (the .xip rules match the names of the radio files: ble_*, oz_*, oza_*, ozw_*; the build
     uses -ffunction-sections -fdata-sections); a few tiny functions that the radio interrupt could reach while the flash is being written are named bhk_*
     and stay in RAM with the rest of the RAM code.
   - the stack moves out of the firmware's window into the radio area (8 KB instead of 2 KB), and the RAM window may use the old stack's space.
   - the radio area 0x11006000 to 0x1100C000 (the one the beacon images proved) holds: the stack, the radio's variables, then the controller's arrays and
     heap (what is left). The album cover is therefore in the PSRAM, the PC pages are ordinary variables, and the self-test stops at 0x11006000
     (screen.c, BLE). The notification store at 0x1100C000 is untouched. */
MEMORY {
    FLASH (rx) : ORIGIN = 0x10000000, LENGTH = 0x30000
    FAR (r)    : ORIGIN = 0x10030000, LENGTH = 0x1CF000  /* large read-only data, after the radio-words block; a firmware has 2 MB less a sector (oza_upload.h) */
    RAM (rwx)  : ORIGIN = 0x11003000, LENGTH = 0x2C00   /* up to 0x11005C00, where the clock code sits */
    LOWRAM (rwx) : ORIGIN = 0x11001000, LENGTH = 0x2000  /* only the test build of the page menu (menu_hw.h) puts something here */
    HIRAM (rwx) : ORIGIN = 0x11005C00, LENGTH = 0x400
    RADIO (rw) : ORIGIN = 0x11006000, LENGTH = 0x6000
    FWUP (rwx) : ORIGIN = 0x1100C000, LENGTH = 0x1000    /* the copy of a new firmware (fwup.h), over the notifications, just before the restart */
}
SECTIONS {
    .header : { KEEP(*(.header)) } > FLASH
    .boot 0x10000100 : { *(.boot*) } > FLASH
    .fwup : ALIGN(4) { __fwup_start = .; *(.fwup.text*) . = ALIGN(4); __fwup_end = .; } > FWUP AT > FLASH
    __fwup_load = LOADADDR(.fwup);
    ASSERT(LOADADDR(.fwup) + SIZEOF(.fwup) <= 0x10001000, "the copy of a new firmware must be in the first 4 KB: they are replaced last")
    .xip : ALIGN(4) {
        *(.xip.text*) *(.xip.rodata*)
        *(.text.ble_*) *(.text.br_*) *(.text.oz_*) *(.text.ozl_*) *(.text.ozw_*) *(.text.oks_*) *(.text.oprx_*)
        *(.rodata.ble_*) *(.rodata.br_*) *(.rodata.oz_*) *(.rodata.ozl_*) *(.rodata.ozw_*) *(.rodata.oks_*) *(.rodata.oprx_*)
    } > FLASH
    ASSERT(. <= 0x1002FF00, "image content reaches the radio-words block at 0x2FF00")
    .far : ALIGN(4) { KEEP(*(.far*)) } > FAR
    .vtab (NOLOAD) : ALIGN(256) { *(.vtab) } > RAM
    .ram : ALIGN(4) {
        __ram_start = .;
        *(.text*) *(.rodata*) *(.data*)
        . = ALIGN(4);
        __ram_end = .;
    } > RAM AT > FLASH
    __ram_load = LOADADDR(.ram);
    .hi : ALIGN(4) { __hi_start = .; *(.hi.text*) . = ALIGN(4); __hi_end = .; } > HIRAM AT > FLASH
    __hi_load = LOADADDR(.hi);
    .low : ALIGN(4) { __low_start = .; *(.low.text*) *(.low.rodata*) . = ALIGN(4); __low_end = .; } > LOWRAM AT > FLASH
    __low_load = LOADADDR(.low);
    .low_bss (NOLOAD) : ALIGN(4) { *(.low_bss*) } > LOWRAM
    .ble_stack (NOLOAD) : ALIGN(8) {
        __ble_stack_low = .;
        . += 0x2000;
        __ble_stack_top = .;
    } > RADIO
    .ble_hot : ALIGN(4) {
        __hot_start = .;
        *(.ble_hot*)
        . = ALIGN(4);
        __hot_end = .;
    } > RADIO AT > FLASH
    __hot_load = LOADADDR(.ble_hot);
    .ble_bss (NOLOAD) : ALIGN(4) {
        __ble_bss_start = .;
        *(.bss.ble_*) *(.bss.oz_*)
        . = ALIGN(4);
        __ble_mem_start = .;
    } > RADIO
    .bss (NOLOAD) : ALIGN(4) {
        __bss_start = .;
        *(.bss*) *(COMMON)
        . = ALIGN(4);
        __bss_end = .;
    } > RAM
    __ble_mem_end = ORIGIN(RADIO) + LENGTH(RADIO);
    ASSERT(__ble_stack_top == 0x11008000, "the header's stack top is 0x11008000")
    ASSERT(__ble_mem_end - __ble_mem_start >= 0x2800, "the controller needs at least 10 KB (arrays and heap)")
    /DISCARD/ : { *(.ARM.*) *(.comment) }
}
