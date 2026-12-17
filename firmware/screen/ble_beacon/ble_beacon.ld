/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Code and constants run in place from the module's flash, mapped at 0x10000000 (as firmware/screen/ble_test). Variables live in
   RAM at 0x11003000 (zeroed by the start-up code), below the stack at 0x11005C00. The radio's own memory (the controller's
   arrays and the kernel heap, 24 KB) is a separate area at 0x11006000 up to 0x1100C000, which the stock image also keeps for
   the stack. RAM above 0x1100C000 is not used except the two-word stage marker at 0x1100DFF8. No initialised data is used. */
MEMORY {
    FLASH (rx) : ORIGIN = 0x10000000, LENGTH = 0x26000
    RAM (rwx)  : ORIGIN = 0x11003000, LENGTH = 0x1800
    RADIO (rw) : ORIGIN = 0x11006000, LENGTH = 0x6000
}
SECTIONS {
    .header : { KEEP(*(.header)) } > FLASH
    .boot 0x10000100 : { *(.boot*) } > FLASH
    .text : ALIGN(4) { *(.text*) *(.rodata*) } > FLASH
    ASSERT(. <= 0x10025F00, "image content reaches the radio-words block at 0x25F00")
    .bss (NOLOAD) : ALIGN(4) {
        __bss_start = .;
        *(.bss*) *(COMMON)
        . = ALIGN(4);
        __bss_end = .;
    } > RAM
    .radio_ram (NOLOAD) : ALIGN(4) {
        __radio_start = .;
        *(.radio_ram*)
        . = ALIGN(4);
        __radio_end = .;
    } > RADIO
    /DISCARD/ : { *(.data*) *(.ARM.*) *(.comment) }
}
