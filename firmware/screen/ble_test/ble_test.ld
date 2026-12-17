/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Code and constants run in place from the module's flash, mapped at 0x10000000 (as firmware/screen/hello). Variables live in
   RAM at 0x11003000 (zeroed by the start-up code), below the stack at 0x11005C00. No initialised data is used. */
MEMORY {
    FLASH (rx) : ORIGIN = 0x10000000, LENGTH = 0x26000
    RAM (rwx)  : ORIGIN = 0x11003000, LENGTH = 0x1000
}
SECTIONS {
    .header : { KEEP(*(.header)) } > FLASH
    .boot 0x10000100 : { *(.boot*) } > FLASH
    .text : ALIGN(4) { *(.text*) *(.rodata*) } > FLASH
    .bss (NOLOAD) : ALIGN(4) {
        __bss_start = .;
        *(.bss*) *(COMMON)
        . = ALIGN(4);
        __bss_end = .;
    } > RAM
    /DISCARD/ : { *(.data*) *(.ARM.*) *(.comment) }
}
