/* Own implementation of the FR800x RAM vector table (layout from the SDK's boot_vectors.s facts) */
    .syntax unified
    .cpu cortex-m3
    .thumb
    .section .boot_vectors,"a"
    .word 0x1100c000
    .word Reset_Handler
    .word NMI_Handler
    .word HardFault_Handler
    .word MemManage_Handler
    .word BusFault_Handler
    .word UsageFault_Handler
    .word 0,0,0,0
    .word SVC_Handler
    .word DebugMon_Handler
    .word 0
    .word PendSV_Handler
    .word SysTick_Handler
    .word rwble_isr
    .word dma_isr
    .word timer0_handler
    .word timer1_handler
    .word i2c_isr0
    .word i2c_isr1
    .word spim0_isr
    .word spim1_isr
    .word 0
    .word uart0_isr_rom
    .word uart1_isr_rom
    .word 0,0,0
    .word exti_isr_ram
    .word pmu_isr
    .word 0,0
    .word pwm_isr
    .word USB_IRQHandler
    .word 0
    .word lcd_isr
    .text
    .thumb_func
    .weak Default_Handler
Default_Handler: b .
    .macro wk n
    .weak \n
    .thumb_set \n, Default_Handler
    .endm
    wk NMI_Handler
    wk HardFault_Handler
    wk MemManage_Handler
    wk BusFault_Handler
    wk UsageFault_Handler
    wk DebugMon_Handler
    wk PendSV_Handler
    wk SysTick_Handler
    wk dma_isr
    wk timer0_handler
    wk timer1_handler
    wk i2c_isr0
    wk i2c_isr1
    wk spim0_isr
    wk spim1_isr
    wk uart0_isr_rom
    wk uart1_isr_rom
    wk exti_isr_ram
    wk pmu_isr
    wk pwm_isr
    wk USB_IRQHandler
    wk lcd_isr
    .thumb_func
    .global SVC_Handler
SVC_Handler:
    push {lr}
    ldr r0, [sp, #0x1c]
    ldr r1, =svc_exception_handler
    ldr r1, [r1]
    blx r1
    str r0, [sp, #0x1c]
    pop {pc}
    .ltorg
