orig_feeder = 0x11820A20;   /* TH-D75 V1.03 feeder; 0x1183F000 is above the last referenced L2 address 0x1183EC70 (not proven free) */
SECTIONS
{
  . = 0x1183F000;
  .text : { *(.text) }
  . = 0x1183F100;
  .data : { *(.data) }
}
