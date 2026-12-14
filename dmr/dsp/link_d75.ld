/* TH-D75 V1.03 DSP patch layout (re/d75_dsp_notes.md, measured free in idle, DV/FM RX and TX).
 *  L2FREE  0x1183ED00-0x1183FFFF : 4.8 KB of L2 (the D74 has 48 KB) -> entry stubs and the front end's per-sample loop (fe_samples, 4.0 KB)
 *  DDRFREE 0xC203A000-0xC209FFDF : unused tail of the DSP image window
 *  LOWFREE 0xC2020000-0xC202FFFF : inside the image window (zero in the file, so zero at boot), zero in every
 *          memory watch pass across idle, DV/FM RX and FM/DV TX and again after hours of use -> overflow bss.
 *          0xC2000000-0xC201FFFF is NOT free: it holds static data at run time although the file is zero there.
 *  HIBSS / HIFREE 0xC20B0000 / 0xC20B8000 : above the image window as on the D74 (link.ld). On the D75 the whole
 *          0xC20A0000-0xC20C7FFF still reads as its power-up pattern (0xAA with scattered single-bit differences)
 *          after hours of use -> Codec2 arena and the two stacks (no load, no zeroing needed).
 * Cross-region calls use -mlong-calls. */
MEMORY
{
  L2FREE  (rwx) : ORIGIN = 0x1183ED00, LENGTH = 0x1300
  DDRFREE (rwx) : ORIGIN = 0xC203A000, LENGTH = 0x65FE0
  LOWFREE (rw)  : ORIGIN = 0xC2020000, LENGTH = 0x10000
  HIBSS   (rw)  : ORIGIN = 0xC20B0000, LENGTH = 0x8000
  HIFREE  (rw)  : ORIGIN = 0xC20B8000, LENGTH = 0x8000
  /* -DSLED benchmark only (hook.c): two 8 KB code sleds on the same L1P sets (both 0x6000 mod 32 KB), one in DDR
     and one in the on-chip shared RAM, to compare the cost of fetching code from each */
  /* SHFREE: top of the on-chip shared RAM, zero in the image and in 193 read passes across receive, transmit, menus
     and display modes (re/d75_dsp_notes.md). A cache miss costs 31 cycles per 32-byte line from here against 58
     from DDR (-DSLED benchmark below), so the per-block code that has no room in L2 goes here. */
  SHFREE  (rwx) : ORIGIN = 0x8000E100, LENGTH = 0x11E00
  SLEDD   (rwx) : ORIGIN = 0xC2096000, LENGTH = 0x2000
  SLEDS   (rwx) : ORIGIN = 0x80016000, LENGTH = 0x2000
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
  .sled_d : { *(.sled_d) } > SLEDD
  .sled_s : { *(.sled_s) } > SLEDS

  .shtext    : {
    /* the D74's L2 set (link.ld), without the pager's sample loop (first feature to give way) */
    *hook.o(.text .text.*) *dmr_rx.o(.text .text.*) EXCLUDE_FILE(*pocsag_rx.o) *(.l2text)
    /* per-frame stages. Only what the AMBE decode path calls: the rest of mbelib is never run */
    *voc.o(.text .text.*) *mini_libc.o(.text .text.*)
    *ambe3600x2450.o(.text.mbe_decodeAmbe2450Parms .text.mbe_demodulateAmbe3600x2450Data .text.mbe_eccAmbe3600x2450C0 .text.mbe_eccAmbe3600x2450Data)
    *mbelib.o(.text.mbe_initMbeParms .text.mbe_moveMbeParms .text.mbe_spectralAmpEnhance .text.mbe_useLastMbeParms)
    *ecc.o(.text.mbe_golay2312)
    *ysf_rx.o(.text .text.* .ddrtext)
    *dmr_rx.o(.ddrtext)                                   /* DMR burst and LC decode */
  } > SHFREE
  __sh_end = .;
  .ddrtext   : { *(.ddrtext) *(.l2text) *(.text .text.*) } > DDRFREE
  .ddrrodata : { *(.rodata .rodata.* .const .const.*) } > DDRFREE
  .ddrdata   : { *(.data .data.* .neardata .neardata.* .fardata .fardata.*) } > DDRFREE
  .lowbss (NOLOAD) : { *hook.o(.ddrbss) } > LOWFREE          /* 56 KB of hook.c state (P25 did not fit otherwise) */
  __low_end = .;
  .ddrbss (NOLOAD) : { *(.ddrbss) *(.l2bss) *(.bss .bss.* .far .far.* COMMON) } > DDRFREE
  __ddr_end = .;
  .hibss (NOLOAD) : { *(.hibss) } > HIBSS
  .histack (NOLOAD) : { *(.histack) } > HIFREE
  dmr_stack_top = dmr_stack + 0x4000;
  dmr_txstack_top = dmr_txstack + 0x4000;
  /DISCARD/ : { *(.comment) *(.c6xabi.attributes) *(.note*) }
}
