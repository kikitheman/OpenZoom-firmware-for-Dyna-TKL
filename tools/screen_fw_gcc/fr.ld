MEMORY { FLASH (rx) : ORIGIN = 0x10000000, LENGTH = 512K
         SRAM (rwx) : ORIGIN = 0x11000000, LENGTH = 48K }
INCLUDE rom.ld
ENTRY(app_main)
SECTIONS {
  ER_TABLE 0x10000000 : { KEEP(*(jump_table_0)) KEEP(*(jump_table_1)) KEEP(*(jump_table_2)) KEEP(*(jump_table_3)) KEEP(*(jump_table_4)) } > FLASH
  ER_RO 0x10002000 : { *(i.*) *(.rev16_text) *(.revsh_text) *(.rrx_text) *(.constdata*) *(.conststring*) *(.text*) *(.rodata*) *(.glue_7*) *(.vfp11_veneer) *(.v4_bx) KEEP(*(.init*)) . = ALIGN(4); } > FLASH
  ER_BOOT 0x11000000 : { "Image$$ER_BOOT$$Base" = .; KEEP(*(.boot_vectors)) } > SRAM AT> FLASH
  "Load$$ER_BOOT$$Base" = LOADADDR(ER_BOOT);
  "Load$$ER_BOOT$$Limit" = LOADADDR(ER_BOOT) + SIZEOF(ER_BOOT);
  USER_RE_RAM 0x11001000 : { "Image$$USER_RE_RAM$$Base" = .; *(ram_code) } > SRAM AT> FLASH
  "Load$$USER_RE_RAM$$Base" = LOADADDR(USER_RE_RAM);
  "Load$$USER_RE_RAM$$Limit" = LOADADDR(USER_RE_RAM) + SIZEOF(USER_RE_RAM);
  ER_RW : { "Image$$ER_RW$$RW$$Base" = .; *(.data*) } > SRAM AT> FLASH
  "Load$$ER_RW$$RW$$Base" = LOADADDR(ER_RW);
  "Load$$ER_RW$$RW$$Limit" = LOADADDR(ER_RW) + SIZEOF(ER_RW);
  ER_STACK : { . = ALIGN(8); *(stack_section) } > SRAM
  ER_ZI (NOLOAD) : { "Image$$ER_ZI$$ZI$$Base" = .; *(.bss*) *(COMMON) *(.arm_vfe_header) . = ALIGN(4); "Image$$ER_ZI$$ZI$$Limit" = .; } > SRAM
  HEAP_KE (NOLOAD) : { *(heap_ke) } > SRAM
  /DISCARD/ : { *(.arm_vfe_header) *(.debug_frame*) *(.ARM.exidx*) *(.ARM.extab*) *(.comment) }
}
