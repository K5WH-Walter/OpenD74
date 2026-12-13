# TH-D75 V1.03: port investigation notes (DSP side)

Status: static analysis only. Nothing here has been run on a radio. Addresses are TH-D75 V1.03
(`TH-D75_V103_e.exe`, DSP version string `Dp1.01.00R00`). D74 addresses are V1.08, whose `DATA_00E0` has the same
checksum (0x405E) and the same six patch sites as V1.11.

Confidence: H = same instruction sequence or direct evidence, M = inferred from structure.

## Inputs and tools

- Extracts (gitignored): `re/archive_fw/d74_v108/seg/`, `re/archive_fw/d75_v103/seg/`. D74 via
  `tools/thd74fw.py extract`, D75 via `thd75-extract` from `ref/thd75-fw` (swiftraccoon/thd75-fw).
- Ghidra 12.2 projects in `re/ghidra_proj/` (gitignored): `DSP` (both DSP images), `THD75_V103`, `THD74_V108`
  (ARM, `ARM:LE:32:v5t` at 0xC0000000). DSP needs the geepot/ghidra-c6000 v1.3.0 extension.
- DSP import (L2 block from the loader, the other two regions from a pre-script):
  ```sh
  python3 tools/c6k_calls.py IMG 11800000 0 29c00 entries.txt
  ghidra-analyzeHeadless $PWD/re/ghidra_proj DSP -import IMG -loader BinaryLoader -loader-baseAddr 0x11800000 \
      -loader-length 0x40000 -processor C6000:LE:32:default -scriptPath "re/ghidra_scripts;<C6000 ext>/ghidra_scripts" \
      -preScript C6kAddBlocks.java $PWD/IMG -preScript C6000SetEntry.java 11800000 -postScript C6kSeed.java entries.txt
  ```
- Function matching between the two DSP images: `DumpFuncs.java` (function table) + `tools/c6k_pairs.py`
  (constants) + `tools/c6k_match.py`. It matches 51 of 850 D74 functions. The rest was done by hand from those anchors.
- `DecompAt.java OUT ADDR...` decompiles by address, headless, with `-process NAME -noanalysis -readOnly`.

## What is the same as the D74 (H)

- SoC and segment layout: `FIRMWARE` 0x200000 (2.5 MB), `DATA_00E0` 0xE00000 (1 MB).
- ARM DSP loader (D75 call at 0xC00BCE5E, image base getter 0xC002AB30 returns 0x60E00000): copies 0x40000 to L2
  0x11800000, 0x20000 to 0x80000000, 0xA0000 to 0xC2000000. No checksum in the copy path.
- ARM/DSP mailbox at 0x80000000 (bit 7 busy, 20-byte messages, `CHIPSIG`). D75 send function 0xC00BD0F0.
- Same source code, rebuilt: 174 of the D74's 192 distinct non-pointer constants also occur in the D75.
  D-STAR frame sync 0xAAB468 is at D75 0x11800804 and 0x11814DD4 (D74 0x11800638, 0x11808384).
- Peripherals used by the DSP: McASP0, EDMA3 CC0, rings 0xC3D17D00 / 0xC3D41000.

## What differs

- Build options. The D75 image inlines heavily and uses `ADDKPC` + `B` for many calls: 505 `CALLP` against 1486.
  L2 code ends at 0x11829B00 (D74: 0x1181FF00). Only 14% of 16-byte windows match the D74.
- No code in DDR. D74 has DSP code at 0xC2000000 to 0xC2025B00. D75 DDR holds data only, 0xC2030000 to 0xC203A000.
- Stack pointer 0x1183E60C, data page (B14) 0x1183EB20 (D74: 0x11833334, 0x11833808).

## Address map

| Role | D74 | D75 V1.03 | Conf. |
|---|---|---|---|
| Swi body, once per 0.5 ms block | 0x11814E20 | 0x11814AC0 to 0x11814D6B | H |
| Frame struct (channel pointers) | 0x118273F0 | 0x1182D1B8 (A11 in the Swi body) | H |
| RX unpack (frame, pingpong) | 0x11812D00 | 0x118222A0, `CALLP` at 0x11814BD0 | M |
| TX pack (frame, pingpong) | 0x11815120 | 0x11818E80 | H |
| TX pack call | `CALLP` 0x11814EC0 | plain `B` at 0x11814D2C and 0x11814D38 | H / M |
| USB feeder (ring, 24 x s16) | 0x11815420 | 0x11820A20 | H |
| Feeder call sites | 0x11804C54, 0x1180B790 | 0x11808CC0, 0x11813CDC (both `CALLP`) | H |
| RX-only path | 0x1180B5A0 | 0x118138E0 (tail-branched from 0x11814D00) | H |
| Audio/TX mixer (frame) | 0x118047C0 | 0x11808220, `CALLP` at 0x11814D24 | H |
| Path select byte (0 = TX-capable path) | 0x11826712 | 0x118335BA | M |
| Feeder ring descriptor | 0x11826864 | 0x1183370C | M |
| D-STAR sync init | 0x11808340 | 0x11814D80 | M |
| D-STAR frame decoder | 0x118077E0, `CALLP` 0x1180BB34 | inlined, code near 0x11809C40 | M |
| Analog TX modulator | 0x118067C0, `CALLP` 0x1180BD8C | inlined, code near 0x1180BF60 | M |
| DV (GMSK) TX modulator | 0x1180D620, `CALLP` 0x1180BD78 | inlined, code near 0x11812BE0 | M |
| TX dispatcher | 0x1180BBE0 | around 0x11806980 to 0x11806C20 | M |

Swi body call order on the TX-capable path (D75): 0x11819AA0, 0x1181AEA0, 0x11807640(frame), 0x118279A0,
0x118287C0, 0x11808220(frame), then TX pack, then 0x11827AE0(0).

TX pack reads frame offsets +24, +28, +32, +36, as on the D74. Not yet confirmed: that channels 0 and 1 of the
frame struct are the band A and band B discriminators.

## Consequences for the port

- The per-block hook (`dmr_hook` on the two feeder call sites) carries over with `tools/dsp_patch.py --callp` as is.
  That is enough for a null patch, the `dsp_patches/usbtone` test and receive-only decoding.
- `dmr_txpack` needs a `B` retarget option in `dsp_patch.py` (same displacement field as `CALLP`), for two sites.
- `dstar_dec_a`, `dmr_txmod` and `dmr_txmod_dv` have no call site to redirect. They need a branch patched inside a
  function. Patch points not chosen yet.
- A patched `DATA_00E0` must change the 12 version bytes at file 0x5FFF0 (`$VS=0x5FFF0`, `$VL=12`), or the D75
  loader skips the segment. `$CA` (sum of 16-bit LE words, stock 0xE7A7) must be recomputed.

## Memory

- L2: OpenD74's 0x11834000 to 0x1183FFFF is in use on the D75. References are dense up to 0x1183625C and again from
  0x1183A0A0. The 15.9 KB between has one reference (data word pointing at 0x11839260, probably a stack base).
  Whether any of it is free needs a live read from the radio. OpenD74 uses about 47 KB of L2 on the D74.
- DDR: the image is zero from 0xC2000000 to 0xC2030000 and from 0xC203A000 to 0xC20A0000. The DSP references
  0xC2030000 to 0xC2039FD0, plus 0xC29FFFFF, 0xC2A00020 and 0xC2A00040 (purpose unknown). Free space not proven.
- Stock CPU load per block is unknown.

## ARM side (so far)

- `FIRMWARE` padding (0xFF) runs from file 0x19C345 to 0x280000. OpenD74's 0xC0170000 is live code on the D75.
- State-machine handler table (found by matching the pattern of repeated entries over indices 60 to 155):
  V1.11 0xC0119EE8, V1.08 0xC0119BE8, D75 0xC0140224 (H).
  - Entry 92, DSP-message handler: D75 slot 0xC0140394, value 0xC00D37E1 (V1.11 0xC00C2CC9). The first 0x90 bytes
    equal V1.08's handler except literal offsets and `BL` displacements (H).
  - Entries 151 / 152, tone on / off: D75 slots 0xC0140480 / 0xC0140484, values 0xC00D3839 / 0xC00D384B. Same
    +0x58 / +0x6A spacing from entry 92 as on the D74 (H).
- 35% of 16-byte windows match D74 V1.08. Other patch sites not mapped yet. The repo's ARM addresses are D74 V1.11, and
  no V1.11 image is available here, so mapping goes from the `re/` notes to the D75 directly.

## Flashing

- `thd75-flash` (ref/thd75-fw) writes only seven hash-pinned artifacts. A custom image needs its admission list
  changed in a checkout, or `thd75-repack` and Kenwood's Windows updater. USB ID 2166:9023, 576000 baud cleartext.
- Neither path writes below flash 0x200000.

## Open

1. Live L2 and DDR occupancy, and stock DSP load (needs the radio, via thd75-fw's DDR-reader patch).
2. Patch points for the inlined D-STAR decoder and the two modulators.
3. Which frame channels carry the discriminators. D75 service manual for the RX signal path.
4. ARM patch sites.
