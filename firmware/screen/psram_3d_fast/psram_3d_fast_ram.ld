/* SPDX-License-Identifier: GPL-3.0-or-later */
/* RAM-code build (-DRAMCODE): all code and constants are copied from flash to RAM at 0x11003000 by the start-up code and run
   there; the variables follow, then the stack. The range above 0x11005C00 is tested by the start-up code first (it passed the
   owner's RAM test with the screen firmware, docs/screen-ram-clock.md section 3). RAM window 0x8400 = 0x11003000 to 0x1100B400, the
   stack gets 0x1100B400 to 0x1100C000 (3 KB; the deepest call chain needs about 1.2 KB, and the image paints and reports the unused
   part, "STK" on the screen and "stk=" on the UART). psram_3d_fast: RAM-code build only. */
MEMORY {
    FLASH (rx) : ORIGIN = 0x10000000, LENGTH = 0x26000
    RAM (rwx)  : ORIGIN = 0x11003000, LENGTH = 0x8400
}
SECTIONS {
    .header : { KEEP(*(.header)) } > FLASH
    .boot 0x10000100 : { *(.boot*) } > FLASH
    .ram : ALIGN(4) {
        __ram_start = .;
        *(.text*) *(.rodata*)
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
    __stack_new = 0x1100C000;
    /DISCARD/ : { *(.data*) *(.ARM.*) *(.comment) }
}
