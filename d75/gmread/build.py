#!/usr/bin/env python3
"""Build the region-select GM memory reader for TH-D75 V1.03: build/d75_fw_gmread.bin (+ .KEX via tools/thd75kex.py).

Starts from stock FIRMWARE, applies edits A and C of thd75-fw's normal-gm-ddr-read patch unchanged, replaces its
edit B with a call into gm_addr (gmread.S), and puts gm_addr in the padding at 0xC019D000.
"""
import struct, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parents[2]; B = R / 'build'; BASE = 0xC0000000
CAVE, STUB, MEMCPY = 0xC019D000, 0xC006F8A0, 0xC00113CA


def bl(at, to):
    off = to - (at + 4)
    assert -(1 << 22) <= off < (1 << 22) and off % 2 == 0
    return struct.pack('<HH', 0xF000 | ((off >> 12) & 0x7FF), 0xF800 | ((off >> 1) & 0x7FF))


def put(img, addr, new, old):
    o = addr - BASE
    assert bytes(img[o:o + len(old)]) == old, 'unexpected stock bytes at %x' % addr
    img[o:o + len(new)] = new


subprocess.run(['arm-none-eabi-gcc', '-mcpu=arm926ej-s', '-mthumb', '-c', str(R / 'd75/gmread/gmread.S'), '-o', str(B / 'gmread.o')], check=True)
subprocess.run(['arm-none-eabi-ld', '-Ttext', hex(CAVE), '-o', str(B / 'gmread.elf'), str(B / 'gmread.o')], check=True, stderr=subprocess.DEVNULL)
subprocess.run(['arm-none-eabi-objcopy', '-O', 'binary', '-j', '.text', str(B / 'gmread.elf'), str(B / 'gmread_cave.bin')], check=True)
cave = (B / 'gmread_cave.bin').read_bytes()
img = bytearray((R / 're/archive_fw/d75_v103/seg/FIRMWARE_0x00200000.bin').read_bytes())
h = bytes.fromhex
put(img, 0xC006F85C, h('80267604'), h('A026F602'))                                   # A: window 0x1000000
put(img, 0xC002EC00, h('10B5140040F00FFE0220207010BD'), h('70B506000D001400FBF752FF0100'))  # C: GM -> reader adapter
stub = h('0199') + bl(STUB + 2, CAVE) + h('02A8') + h('009A') + bl(STUB + 10, MEMCPY) + h('C046')
assert len(stub) == 16
put(img, STUB, stub, h('02AA0904090C0198A1F7B2FE012805D1'))                          # B': address via gm_addr
put(img, CAVE, cave, b'\xff' * len(cave))
(B / 'd75_fw_gmread.bin').write_bytes(img)
print('stub', stub.hex(' '), '| cave', len(cave), 'bytes at %x' % CAVE)
