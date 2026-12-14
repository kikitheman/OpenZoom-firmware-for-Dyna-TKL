/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Code runs in place from the module's flash, mapped at 0x10000000. No initialised data or bss is used. */
MEMORY { FLASH (rx) : ORIGIN = 0x10000000, LENGTH = 0x26000 }
SECTIONS {
    .header : { KEEP(*(.header)) } > FLASH
    .text 0x10000100 : { *(.text*) *(.rodata*) } > FLASH
    /DISCARD/ : { *(.data*) *(.bss*) *(COMMON) *(.ARM.*) *(.comment) }
}
