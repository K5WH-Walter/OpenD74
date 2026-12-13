#!/usr/bin/env python3
"""Build a patched TH-D74 DSP image (DATA_00E0) from a linked tic6x ELF.

  dsp_patch.py <stock_dsp.bin> <patch.elf> <out.bin> [--callp SITE=TARGET ...]

- Every allocatable ELF section is copied into the image at the file offset
  corresponding to its run address (L2 0x118xxxxx -> file 0x0xxxxx,
  shared RAM 0x8000xxxx -> file 0x40000+, DDR 0xC20xxxxx -> file 0x60000+).
  Refuses to overwrite non-zero stock bytes (patches must go into free space).
- --callp SITE=TARGET re-encodes an existing CALLP at SITE (must decode as
  CALLP) so it calls TARGET (symbol name from the ELF, or hex address).
- --b SITE=TARGET does the same for an unconditional `B label` (the TH-D75 reaches its TX pack that way).
- --bytes FILEOFF=HEX:EXPECTHEX replaces bytes at a file offset, checking the old bytes (same length; e.g. the
  TH-D75 version field at 0x5fff0, which must change or the D75 loader skips the segment).
- Verifies the result with tic6x objdump and prints the patched instructions.
"""
import os
import struct
import subprocess
import sys

TOOLS = os.environ.get('TIC6X_PREFIX', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'toolchain', 'bin', 'tic6x-elf-'))
REGIONS = [(0x11800000, 0x11840000, 0x00000), (0x80000000, 0x80020000, 0x40000),
           (0xC2000000, 0xC20A0000, 0x60000)]


def file_off(addr):
    for lo, hi, off in REGIONS:
        if lo <= addr < hi:
            return addr - lo + off
    raise ValueError(f'{addr:#x} is not in a loaded DSP region')


def elf_sections(elf):
    out = subprocess.run([TOOLS + 'readelf', '-S', '-W', elf], capture_output=True, text=True, check=True).stdout
    secs = []
    for line in out.splitlines():
        p = line.replace('[ ', '[').split()
        if len(p) > 7 and p[0].startswith('[') and p[2] in ('PROGBITS',) and 'A' in (p[7] if len(p) > 7 else ''):
            secs.append((p[1], int(p[3], 16), int(p[4], 16), int(p[5], 16)))
    return secs


def elf_symbols(elf):
    out = subprocess.run([TOOLS + 'nm', elf], capture_output=True, text=True, check=True).stdout
    return {p[2]: int(p[0], 16) for p in (l.split() for l in out.splitlines()) if len(p) == 3}


def encode_callp(word, site, target, kind=0x1):
    # CALLP and unconditional B share the layout: top nibble 1 / 0, cst21 at bit 7, PC-relative to the fetch packet
    if (word >> 28) & 0xF != kind or (word >> 2) & 0x1F != 0b00100:
        raise ValueError(f'instruction at {site:#x} ({word:#010x}) is not a {"CALLP" if kind else "B"}')
    disp = (target - (site & ~0x1F)) >> 2
    if not -(1 << 20) <= disp < (1 << 20):
        raise ValueError(f'CALLP target {target:#x} out of range from {site:#x}')
    return (word & ~(0x1FFFFF << 7)) | ((disp & 0x1FFFFF) << 7)


def main():
    stock, elf, outp = sys.argv[1:4]
    img = bytearray(open(stock, 'rb').read())
    raw = open(elf, 'rb').read()
    syms = elf_symbols(elf)
    for name, addr, off, size in elf_sections(elf):
        fo = file_off(addr)
        data = raw[off:off + size]
        if any(img[fo:fo + size]):
            raise SystemExit(f'section {name} @ {addr:#x} would overwrite non-zero stock bytes')
        img[fo:fo + size] = data
        print(f'placed {name:8} {size:5} bytes @ {addr:#010x} (file {fo:#07x})')
    args = sys.argv[4:]
    sites = []
    for i, a in enumerate(args):
        if a in ('--callp', '--b'):
            site_s, tgt_s = args[i + 1].split('=')
            site = int(site_s, 16)
            tgt = syms[tgt_s] if tgt_s in syms else int(tgt_s, 16)
            fo = file_off(site)
            w = struct.unpack_from('<I', img, fo)[0]
            nw = encode_callp(w, site, tgt, 1 if a == '--callp' else 0)
            struct.pack_into('<I', img, fo, nw)
            sites.append(site)
            print(f'{a[2:]:5} @ {site:#010x}: {w:#010x} -> {nw:#010x} (-> {tgt:#x})')
        elif a == '--bytes':
            off_s, val = args[i + 1].split('=')
            new, old = (bytes.fromhex(x) for x in val.split(':'))
            fo = int(off_s, 16)
            if len(new) != len(old) or bytes(img[fo:fo + len(old)]) != old:
                raise SystemExit(f'--bytes {off_s}: expected {old.hex()}, found {bytes(img[fo:fo + len(old)]).hex()}')
            img[fo:fo + len(new)] = new
            print(f'bytes @ file {fo:#07x}: {old!r} -> {new!r}')
    print(f'$CA (sum16le) = {sum(struct.unpack("<%dH" % (len(img) // 2), img)) & 0xFFFF:#06x}')
    open(outp, 'wb').write(img)
    # verify by disassembly of each patched fetch packet
    for site in sites:
        base = site & ~0x1F
        d = subprocess.run([TOOLS + 'objdump', '-D', '-b', 'binary', '-m', 'tic6x', '-EL',
                            f'--adjust-vma={0x11800000:#x}', f'--start-address={base:#x}',
                            f'--stop-address={base + 0x20:#x}', outp], capture_output=True, text=True).stdout
        for l in d.splitlines():
            if l.strip().startswith(f'{site:08x}:'):
                print('  verify:', l.strip())


if __name__ == '__main__':
    main()
