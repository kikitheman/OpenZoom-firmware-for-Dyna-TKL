/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Flash build: code and constants run in place from the module's flash, mapped at 0x10000000 (as firmware/screen/hello and
   psram_fb2). Variables live in RAM at 0x11003000 (zeroed by the start-up code), below the stack at 0x11005C00. The window is
   0x2400 bytes: the range 0x11003000 to 0x11005400 that the screen firmware itself uses. No initialised data is used. */
MEMORY {
    FLASH (rx) : ORIGIN = 0x10000000, LENGTH = 0x26000
    RAM (rwx)  : ORIGIN = 0x11003000, LENGTH = 0x2400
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
    __ram_start = 0; __ram_end = 0; __ram_load = 0; __stack_new = 0x11005C00; /* no RAM copy; the start-up code sets sp to this, the value the header already gives */
    /DISCARD/ : { *(.data*) *(.ARM.*) *(.comment) }
}
