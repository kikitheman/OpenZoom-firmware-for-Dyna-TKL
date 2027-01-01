/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Header, start-up and the theme code in flash (mapped at 0x10000000); the rest is copied to RAM and runs there. */
MEMORY {
    FLASH (rx) : ORIGIN = 0x10000000, LENGTH = 0x26000
    RAM (rwx)  : ORIGIN = 0x11003000, LENGTH = 0x2400   /* below the stack at 0x11005C00 */
    HIRAM (rwx) : ORIGIN = 0x11005C00, LENGTH = 0x150   /* above the stack: only after its RAM test; the album cover follows (screen.c COVER_RAM) */
}
SECTIONS {
    .header : { KEEP(*(.header)) } > FLASH
    .boot 0x10000100 : { *(.boot*) } > FLASH
    .xip : ALIGN(4) { *(.xip.text*) *(.xip.rodata*) *(.far*) } > FLASH   /* runs and is read in place (theme code) */
    .vtab (NOLOAD) : ALIGN(256) { *(.vtab) } > RAM   /* interrupt vectors (VTOR): first in RAM, 0x11003000 */
    .ram : ALIGN(4) {
        __ram_start = .;
        *(.text*) *(.rodata*) *(.data*)
        . = ALIGN(4);
        __ram_end = .;
    } > RAM AT > FLASH
    __ram_load = LOADADDR(.ram);
    .hi : ALIGN(4) { __hi_start = .; *(.hi.text*) . = ALIGN(4); __hi_end = .; } > HIRAM AT > FLASH   /* clock self-test */
    __hi_load = LOADADDR(.hi);
    .bss (NOLOAD) : ALIGN(4) {
        __bss_start = .;
        *(.bss*) *(COMMON)
        . = ALIGN(4);
        __bss_end = .;
    } > RAM
    /DISCARD/ : { *(.ARM.*) *(.comment) }
}
