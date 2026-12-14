/* TH-D75 V1.03: FIRMWARE padding after the gmread cave (0xC019D000..0xC019D0FF reserved for it).
 * 0xFF in flash and in RAM up to 0xC0280000 (checked on the radio to 0xC01A0000). */
MEMORY { PAD (rwx) : ORIGIN = 0xC019D100, LENGTH = 0x20000 }
ENTRY(dmr_dsp_handler)
SECTIONS
{
  .text : { *(.text .text.*) } > PAD
  .rodata : { *(.rodata .rodata.*) } > PAD
  .data : { *(.data .data.*) } > PAD
  .bss : { *(.bss .bss.* COMMON) } > PAD
  /DISCARD/ : { *(.comment) *(.ARM.attributes) *(.note*) }
}
