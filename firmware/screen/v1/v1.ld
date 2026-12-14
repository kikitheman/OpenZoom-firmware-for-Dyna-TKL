/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Header and start-up code in flash (mapped at 0x10000000); the rest is copied to RAM and runs there. */
MEMORY {
    FLASH (rx) : ORIGIN = 0x10000000, LENGTH = 0x26000
    RAM (rwx)  : ORIGIN = 0x11003000, LENGTH = 0x2000   /* below the stack at 0x11005C00 */
}
SECTIONS {
    .header : { KEEP(*(.header)) } > FLASH
    .text 0x10000100 : { *(.text*) *(.rodata*) } > FLASH
    .ram : ALIGN(4) {
        __ram_start = .;
        *(.ramtext*) *(.ramdata*)
        . = ALIGN(4);
        __ram_end = .;
    } > RAM AT > FLASH
    __ram_load = LOADADDR(.ram);
    /DISCARD/ : { *(.data*) *(.bss*) *(COMMON) *(.ARM.*) *(.comment) }
}
