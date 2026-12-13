orig_feeder = 0x11820A20;   /* TH-D75 V1.03 feeder */
SECTIONS
{
  . = 0x1183F000;
  .text : { *(.text*) }
  . = ALIGN(8);
  .data : { *(.data*) *(.bss*) *(.far*) *(.fardata*) *(.const*) *(.rodata*) *(COMMON) }
  /DISCARD/ : { *(.c6xabi*) *(.comment) }
}
