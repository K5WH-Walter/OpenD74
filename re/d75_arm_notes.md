# TH-D75 V1.03 ARM notes

Addresses for `dmr/arm` on the D75. Method: `tools/thumb_match.py` against D74 V1.11 (`re/d75_arm_map.txt`),
then each one checked by reading both disassemblies. "Identical" means the instruction streams agree apart from
branch and literal offsets.

## Caller-ID pop-up (`callerid.c`, `make -C dmr/arm d75`)

| what | D74 V1.11 | D75 V1.03 | check |
|---|---|---|---|
| DSP-message handler | 0xC00C2CC8 | 0xC00D37E0 | identical |
| its handler-table entry | 0xC011A058 | 0xC0140394 | only word holding 0xC00D37E1; same value in RAM |
| message buffer base (+0x24 header, +0x28 data) | 0xC235CB10 | 0xC23E4558 | handler literal; live read shows `00 5a 06 0c` and the DMR payload |
| widget init | 0xC00304EC | 0xC0034320 | identical (14 halfwords) |
| widget post | 0xC0038264 | 0xC003C694 | identical |
| display refresh | 0xC0037D4C | 0xC003C180 | identical |
| region lookup | 0xC00789C8 | 0xC00844A8 | identical |
| pop-up flag get / set | 0xC0033CE8 / CEE | 0xC0037F1C / F22 | identical |
| screen id getters A / B | 0xC002FDCE / FDE6 | 0xC0033C02 / C1A | same code, struct offsets 20/21 became 28/29 |
| screen id getters C / D | 0xC002FA28 / FA34 | 0xC0033820 / 382C | thumb_match |
| backlight request | 0xC003975C (2 args) | 0xC003DB72 (3 args) | changed: new third argument, 0 makes it ask the stock state |
| glyph tables freq / normal / small | 0xC012DCFC / 0xC0128E1C / 0xC012E1D8 | 0xC015F534 / 0xC015A5A0 / 0xC015FA10 | same layout in the first entries |
| display mode / select / gate | 0xC235E2FC / F8 / FA | 0xC23E5E82 / 7E / 80 | literal map |
| layout A / B | 0xC235E1C0 / C1 | 0xC23E5D40 / 41 | literal map; live read 02 02 |

- Not checked: the renderer's choice of glyph set (D74 FUN_c0077924), which `freq_set()` mirrors. A wrong guess
  shows as missing characters.
- Code goes at 0xC019D100 (`link_d75.ld`), after the gmread cave. The padding is 0xFF in RAM from 0xC019D068
  to at least 0xC01A0000 (live read).
- The repeater walk (`walk.c`) is left out of the D75 build.

## DSP commands

- 0xC00BD024(&payload, class, cmd, len) builds a command, 0xC00BD088 sends it. D74: 0xC00A6B38 / 0xC00A6B94.
- 0xC00BDAA0(idx, v) writes the per-band audio flag to shared 0x80000479 + idx (class 1 cmd 8), see
  `re/d75_dsp_notes.md`.

## Caller-ID pop-up on hardware (image `cid1`)

- Boots, normal operation without a DMR signal. During DMR traffic on band B (single band) the pop-up shows at
  the bottom of the screen, alternating "#91" and the DMR ID. That is `show_dmr`'s fallback: the combined text
  does not fit any region of that side, and the font in use has no 'G'.
- So the handler hook, message buffer, widget calls, region lookup and glyph tables are right on the D75.
