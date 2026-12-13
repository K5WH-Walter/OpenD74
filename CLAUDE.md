# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

OpenD74 patches the stock Kenwood TH-D74 V1.11 firmware to add DMR, YSF, NXDN, M17 and POCSAG. It is not a
standalone firmware. Two stock flash segments are patched locally and flashed as a pair:

- DSP image (`DATA_00E0`, TI C674x): demodulators, modulators, vocoders. Source in `dmr/` and `dmr/dsp/`.
- ARM image (`FIRMWARE`, ARM926EJ-S, Thumb-1 only): UI, menus, SD services. Source in `dmr/arm/`.

No Kenwood code is in the repo. The stock segments are extracted from the official updater into `re/v111/`
(gitignored), and built images in `build/` contain Kenwood code and must never be committed or redistributed.

## Commands

Setup (once), see README "Build" for OS packages:

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
scripts/build_toolchain.sh        # tic6x-elf binutils + GCC into toolchain/ (long build)
.venv/bin/python tools/thd74fw.py extract TH-D74_V111_E/TH-D74_V111_e.exe re/v111
```

`arm-none-eabi-gcc` must be on `PATH`. Without `toolchain/` and `re/v111/` neither image can be built. Only the
host tests work.

Build and flash:

```sh
make                  # build/opend74_dsp.bin + build/opend74_fw.bin
make dsp | make arm   # one of them (dsp always builds clean)
make flash-dsp PORT=/dev/ttyACM0    # radio in programming mode (PTT + 1 at power-on), asks for confirmation
make flash-arm PORT=/dev/ttyACM0
.venv/bin/python tools/thd74flash.py selftest   # flasher self-check, no radio
```

Host tests (`dmr/test/`, no framework, each is its own binary and Makefile target):

```sh
cd dmr/test
make ysf_tx_test && ./ysf_tx_test      # TX encoder -> modulator -> our RX, prints PASS
make nxdn_tx_test && ./nxdn_tx_test
make m17_tx_test && ./m17_tx_test
make hook_sim && ./hook_sim in48k.wav usb.wav spk.wav B   # whole DSP hook on a 48 kHz discriminator WAV
```

- `dmr_tx_test`, `hook_sim`, `nxdn_file`, `pocsag_file` need input files (recordings live in gitignored
  `captures/`; `tools/pocsag_gen.py` and `tools/ysf_gen.py` generate some).
- `mmdvm_check`, `ysf_mmdvm_check`, `nxdn_mmdvm_check`, `m17_ref_check`, `dmr_test`, `ambe_file` need
  third-party clones under gitignored `ref/` (MMDVMHost, libm17, mbelib_src).
- The test Makefile was written on macOS. On Linux with a recent glibc, `hook_sim`, `c2_ref` and `c2s_test` do
  not build: `dmr/codec2/c2s.c` defines `rsqrt`, which clashes with glibc's, and `-Wl,-dead_strip` is a macOS
  linker flag. The three `*_tx_test` targets above build and pass on Linux.

On-radio debugging uses the debug CAT commands (`dmr/arm/debugcat.c`, included in the default ARM image) through
`tools/thd74dbg.py`: `shot` (LCD screenshot), `peek`/`poke`, `key`, SD-card file transfer. DSP status and
profiling records come out in-band on the USB audio stream and are decoded with `tools/dmr_pkt.py`.

## Architecture

### Patching model

Both sides compile freestanding C into an ELF linked at addresses in unused space of the stock image, then a
Python tool splices the ELF into the stock binary and redirects stock call sites or table entries to it.

- `tools/dsp_patch.py`: copies sections into free space and re-encodes existing `CALLP` instructions
  (`--callp SITE=symbol`). Refuses to overwrite non-zero stock bytes.
- `tools/arm_patch.py`: copies sections into 0xFF padding and patches words, halfwords, pointers and Thumb `BL`
  pairs. Every patch carries the expected old value and fails if the stock bytes differ.
- All patch sites (hex addresses with their expected old values) live in `dmr/arm/Makefile` and
  `dmr/dsp/Makefile`, with comments naming the `re/*_notes.md` file that explains them. Stock function and
  variable addresses are `#define`s at the top of each `.c` file. They are valid for V1.11 only.

### DSP side

- `dmr/dsp/entry.S` replaces the stock USB-feeder call sites, switches to a private stack and calls
  `dmr_process` in `dmr/dsp/hook.c`. It runs once per 0.5 ms block (24 samples at 48 kHz) in every radio mode.
- `hook.c` (the largest file) owns everything radio-specific: the two-band front end on the FM discriminator
  channels, mode arbitration, vocoder ownership, the speaker override, the TX modulator hooks (`dmr_txmod`,
  `dmr_txmod_dv`, `dmr_txpack`), beeps, status packets, and messaging to the ARM.
- Protocol code is one `*_rx.c` / `*_tx.c` pair per mode in `dmr/` (plus `golay24.c`, `k5.c` Viterbi, `m17.c`).
  It is portable C with no radio dependencies. `hook.c` and these files compile for the host with `-DHOST`,
  which is what the tests use. DMR, YSF and M17 share the 4800 sym/s front end in `dmr_rx.c`.
- Voice: `dmr/vocoder/` is the AMBE+2 decoder (mbelib, with `mini_libc` standing in for libm) and the
  D-STAR-to-AMBE+2 transcoder (`xcode/`, using the vendored mbelib-neo subset in `neo/`). TX voice goes through
  the stock D-STAR AMBE encoder and is transcoded. `dmr/codec2/` is a vendored Codec2 3200 subset for M17, with
  `c2s.c` splitting encode and decode into stages so no single block overruns.
- Memory (`dmr/dsp/link.ld`): `L2FREE` (fast L2 SRAM, per-block code) and `DDRFREE` (tail of the DSP image
  window, everything else). Both are nearly full, as is the CPU budget (about 139k cycles per block, see
  `research/ROADMAP.md` section 5). The link step prints `__l2_end` and `__ddr_end`. Use the `DDRBSS`, `COLD`
  and `SMALL` macros in `hook.c` to place new data and rarely-run code in DDR.
- Hard constraints enforced by the Makefile: `-msdata=none` and no use of register B14 (it is the stock
  firmware's data-page pointer), `-mlong-calls`, no undefined symbols. The vocoder and Codec2 are partial-linked
  with `--gc-sections` and only the symbols in `XC_KEEP` / `C2_KEEP` survive.
- The top-level `Makefile` holds the on-air-tested `DSP_FLAGS`. Calibration switches (`TX_WAKE_SWEEP`,
  `TX_SHIFT_SWEEP`, `TX_DL_SWEEP`, `TX_B_SWEEP`) must never be added there.
- Always build the DSP clean after header changes. A stale object with an old struct layout has corrupted
  memory on the radio and caused boot loops.

### ARM side

- Code lives at 0xC0170000 in the FIRMWARE padding (`dmr/arm/link.ld`). The debug CAT code is a second ELF at
  0xC01A0000 (`debugcat.ld`) linked against the first with `--just-symbols`.
- It calls stock firmware functions through typed function-pointer `#define`s (widgets, menu editors, FS task,
  backlight) and hooks in by replacing table entries: the DSP-message handler, UI region tables, the menu item
  table (relocated to add items 993 to 997), the FS task dispatcher, the TX frequency call, the version getter.
- Files: `callerid.c` (DSP message handler, pop-ups), `ui.c` (main-screen lines, UR-field target parsing,
  per-channel RX mode), `menu.c` and `trim.c` (menu items, digital TX trim), `walk.c` (DMR repeater walk,
  beeps), `sdlook.c` (SD lookups and logs), `logo.c`, `version.c`.

### ARM / DSP interface

- DSP to ARM: messages through the stock DSP mailbox (0x80000080), class 0, cmd 0x5A to 0x5F (DMR, YSF, call
  end, NXDN, POCSAG chunk, M17). Payload layouts are documented at the top of `dmr/arm/callerid.c`. Stock code
  only acts on cmd >= 0x80, so these pass through it unnoticed.
- ARM to DSP: fixed words in shared RAM at 0x80001F00 to 0x80001FFF (`TXCFG` 0x80001F80, `RXCFG` 0x80001FC0,
  `FOFS` 0x80001FD0, `WALK_ST` 0x80001FF0, `BEEP_SEQ` 0x80001FFC). Each address is defined on both sides
  (`dmr/arm/*.c` and `*_ADDR` in `hook.c`) and must be changed in both.

### Documentation map

- `PLAN.md`: chronological engineering log. Findings and measurements are recorded here as dated entries.
- `research/`: protocol, UI and TX-path research, and `ROADMAP.md` (budgets and the revisit list).
- `re/`: reverse-engineering notes (`*_notes.md`), Ghidra scripts and decompile excerpts for stock V1.11.
  Check here before reverse-engineering a stock function again.

## Rules specific to this project

- Flashing and transmitting need the user and the physical radio. Never run `flash-*` or `thd74flash.py
  ... --execute` unprompted. The flasher refuses to write below flash 0x00200000 (bootloader). Keep that guard.
- Test transmissions go to parrots and echoes (DMR 9990, YSF parrot, NXDN TG 10, M17 echo), not live talkgroups.
- `make` must keep producing images with settings that were tested on the air.
- No encryption support, by design.
- Licences: project is GPL-2.0-or-later. Vendored code keeps its own (mbelib ISC, mbelib-neo GPL-2.0+, Codec2
  LGPL-2.1, `tools/thd74fw.py` GPL-3.0). Do not import mbelib-neo's TETRA tables.
- User-visible changes (menu numbers, UR-field syntax, version string) are documented in `README.md`. Update it with the
  code. The version is in two places: `OPEND74_VERSION` in `dmr/arm/version.c` and the hex `--bytes` header
  patch in `VER_PATCHES` in `dmr/arm/Makefile`.
