@ TH-D75 V1.03: region-select variant of thd75-fw's normal-gm-ddr-read patch.
@ "GM ROOOOO,LL": R = region (top hex digit of the 24-bit offset), OOOOO = offset in the region (1 MiB each).
@ build.py replaces the 16 bytes of that patch's edit B at 0xC006F8A0 with: ldr r1,[sp,#4]; bl gm_addr;
@ add r0,sp,#8; ldr r2,[sp,#0]; bl memcpy; nop.  gm_addr is new code in the FIRMWARE padding (0xFF in flash and, checked on the radio, in RAM).
        .syntax unified
        .thumb
        .text
        .thumb_func
gm_addr:
        lsrs    r3, r1, #20
        cmp     r3, #0xE
        beq     poke
        lsls    r3, r3, #2
        adr     r2, table
        ldr     r3, [r2, r3]
        lsls    r1, r1, #12
        lsrs    r1, r1, #12
        adds    r1, r1, r3
        bx      lr
@ "GM E0AAVV,01": write byte VV to 0x80001F00 + AA (the OpenD74 ARM-to-DSP config page, nothing else is reachable),
@ then read it back as the reply.
poke:   ldr     r2, page
        lsls    r3, r1, #16
        lsrs    r3, r3, #24
        adds    r2, r2, r3
        strb    r1, [r2]
        movs    r1, r2
        bx      lr
        .align  2
page:   .word   0x80001F00
table:  .word   0xC0000000, 0xC0100000, 0xC0200000      @ 0-2 ARM image
        .word   0x11800000                              @ 3   DSP L2 (only 0x40000 is real)
        .word   0x80000000                              @ 4   shared RAM (only 0x20000 is real)
        .word   0xC2000000, 0xC2100000                  @ 5-6 DSP DDR window and above
        .word   0xC2200000, 0xC2300000, 0xC2400000      @ 7-9 ARM data / bss
        .word   0xC2A00000                              @ A   referenced by the DSP
        .word   0xC3D00000, 0xC3E00000                  @ B-C DSP/ARM rings, DMA buffers
        .word   0x01E00000, 0xC2600000, 0xC0C00000      @ D-F (D = SoC peripherals incl. GPIO 0x01E26000; E is the poke command, its entry is unused; F = settings mirror)
