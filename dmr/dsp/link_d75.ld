/* TH-D75 V1.03 DSP patch layout (re/d75_dsp_notes.md, measured free in idle, DV/FM RX and TX).
 *  L2FREE  0x1183ED00-0x1183FFFF : 4.8 KB of L2 (the D74 has 48 KB) -> entry stubs and the front end's per-sample loop (fe_samples, 4.0 KB)
 *  DDRFREE 0xC203A000-0xC209FFDF : unused tail of the DSP image window
 * Cross-region calls use -mlong-calls. */
MEMORY
{
  L2FREE  (rwx) : ORIGIN = 0x1183ED00, LENGTH = 0x1300
  DDRFREE (rwx) : ORIGIN = 0xC203A000, LENGTH = 0x65FE0
}
ENTRY(dmr_hook)
orig_feeder = 0x11820A20;
SECTIONS
{
  .l2text : { *entry_d75.o(.text) *dmr_rx.o(.l2text) } > L2FREE
  .l2data   : { } > L2FREE
  /* data placement (L2 vs DDR) measured to make no difference (2026-12-11); L2 is kept for per-block code */
  .l2bss (NOLOAD) : { } > L2FREE                 /* the entry's saved-SP words are in DDR here */
  __l2_end = .;

  .ddrtext   : { *(.ddrtext) *(.l2text) *(.text .text.*) } > DDRFREE
  .ddrrodata : { *(.rodata .rodata.* .const .const.*) } > DDRFREE
  .ddrdata   : { *(.data .data.* .neardata .neardata.* .fardata .fardata.*) } > DDRFREE
  .ddrbss (NOLOAD) : { *(.ddrbss) *(.l2bss) *(.bss .bss.* .far .far.* COMMON) } > DDRFREE
  __ddr_end = .;
  dmr_stack_top = dmr_stack + 0x4000;
  dmr_txstack_top = dmr_txstack + 0x4000;
  /DISCARD/ : { *(.comment) *(.c6xabi.attributes) *(.note*) }
}
