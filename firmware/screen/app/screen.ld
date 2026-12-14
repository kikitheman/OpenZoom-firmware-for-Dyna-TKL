/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Header and start-up in flash (mapped at 0x10000000); code and data are copied to RAM and run there. */
MEMORY {
    FLASH (rx) : ORIGIN = 0x10000000, LENGTH = 0x26000
    RAM (rwx)  : ORIGIN = 0x11003000, LENGTH = 0x2400   /* below the stack at 0x11005C00 */
}
SECTIONS {
    .header : { KEEP(*(.header)) } > FLASH
    .boot 0x10000100 : { *(.boot*) } > FLASH
    .ram : ALIGN(4) {
        __ram_start = .;
        *(.text*) *(.rodata*) *(.data*)
        . = ALIGN(4);
        __ram_end = .;
    } > RAM AT > FLASH
    __ram_load = LOADADDR(.ram);
    .bss (NOLOAD) : ALIGN(4) {
        __bss_start = .;
        *(.bss*) *(COMMON)
        . = ALIGN(4);
        __bss_end = .;
    } > RAM
    /DISCARD/ : { *(.ARM.*) *(.comment) }
}
