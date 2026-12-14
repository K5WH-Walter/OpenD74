#!/usr/bin/env python3
"""Read TH-D75 memory through the patched CAT command GM (thd75-fw patch normal-gm-ddr-read or a variant).

  thd75mem.py [--port P] [--base HEX] read ADDR N [out.bin]   hex dump, or save N bytes
  thd75mem.py [--port P] probe                                 1 / 16 / 256-byte reads, then an out-of-range request

The radio answers "GM OOOOOO,LL\\r" (LL = 00 means 256) with the request echoed and two hex digits per byte.
ADDR is absolute; --base is the base address the flashed patch reads from (default 0xC0000000, 16 MiB window).
--regions: the radio runs d75/gmread (top offset digit selects a 1 MiB region); ADDR is translated with its table.
"""
import argparse, sys, time
import serial


REGIONS = [0xC0000000, 0xC0100000, 0xC0200000, 0x11800000, 0x80000000, 0xC2000000, 0xC2100000, 0xC2200000,
           0xC2300000, 0xC2400000, 0xC2A00000, 0xC3D00000, 0xC3E00000, 0xC2500000, 0xFFFFFFFF, 0xC0C00000]    # E is the poke command, never a read region


class Mem:
    def __init__(self, port, base):
        self.s = serial.Serial(port, 115200, timeout=2); self.base = base

    def raw(self, off, n):
        req = b'GM %06X,%02X\r' % (off, n & 0xFF)
        self.s.reset_input_buffer(); self.s.write(req)
        r = self.s.read_until(b'\r')
        if not r.startswith(req[:10]) or len(r) != 11 + 2 * n:
            raise IOError('bad reply to %r: %r' % (req, r[:40]))
        return bytes.fromhex(r[10:-1].decode())

    def read(self, addr, n, progress=False):
        out = bytearray(); off = 0 if self.base is None else addr - self.base
        if self.base is None:
            r = [i for i, b in enumerate(REGIONS) if b <= addr and addr + n <= b + 0x100000]
            if not r:
                raise SystemExit('%#x..+%#x is not inside one region of d75/gmread' % (addr, n))
            off = (r[0] << 20) | (addr - REGIONS[r[0]])
        while len(out) < n:
            out += self.raw(off + len(out), min(256, n - len(out)))
            if progress and len(out) % 0x10000 == 0:
                print('\r%d / %d' % (len(out), n), end='', file=sys.stderr, flush=True)
        if progress: print(file=sys.stderr)
        return bytes(out)


    def poke(self, addr, data):
        """Write bytes to the OpenD74 config page 0x80001F00..FF (d75/gmread poke command, region E)."""
        if not (0x80001F00 <= addr and addr + len(data) <= 0x80002000):
            raise SystemExit('poke only reaches 0x80001F00..0x80001FFF')
        for i, v in enumerate(data):
            got = self.raw(0xE00000 | ((addr + i) & 0xFF) << 8 | v, 1)
            if got[0] != v:
                raise IOError('poke %#x: wrote %02x, read back %02x (reader without the poke command?)' % (addr + i, v, got[0]))


    def setw(self, addr, data):
        """Persistent settings write through the ARM hook (callerid.c setw_poll): free bytes 0x10E4..0x10FF only."""
        import struct, time
        assert 0x10E4 <= addr and addr + len(data) <= 0x1100 and len(data) <= 16
        self.poke(0x80001F44, struct.pack('<II', addr, len(data)) + bytes(data).ljust(16, b'\0'))
        self.poke(0x80001F40, b'SETW')
        for _ in range(40):                  # the hook runs on the DSP's idle tick, about 4 times a second
            time.sleep(0.1)
            if self.read(0x80001F40, 4) == bytes(4): return
        raise IOError('settings write not taken (ARM image without setw_poll?)')


RXM = ['auto', 'dmr', 'ysf', 'nxdn', 'm17', 'dstar', 'fm', 'p25']     # dmr/dsp/hook.c RXM_*


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', default='/dev/ttyACM0'); ap.add_argument('--base', default='c0000000')
    ap.add_argument('--regions', action='store_true')
    ap.add_argument('cmd', choices=['read', 'probe', 'poke', 'rxmode', 'txcfg', 'dmrset']); ap.add_argument('args', nargs='*')
    a = ap.parse_args(); m = Mem(a.port, None if a.regions else int(a.base, 16))
    if a.cmd == 'probe':
        for n in (1, 16, 256):
            print('%3d bytes @ base: %s' % (n, m.raw(0, n)[:16].hex(' ')))
        m.s.reset_input_buffer(); m.s.write(b'GM FFFFFF,02\r'); time.sleep(0.5)
        print('out of range (FFFFFF,02) ->', m.s.read(64))
        return
    if a.cmd == 'poke':                     # poke ADDR HEXBYTES
        m.poke(int(a.args[0], 16), bytes.fromhex(a.args[1])); return
    if a.cmd == 'rxmode':                   # rxmode A B (auto dmr ysf nxdn m17 dstar fm): RXCFG, magic last
        import struct
        m.poke(0x80001FC4, struct.pack('<II', RXM.index(a.args[0]), RXM.index(a.args[1])))
        m.poke(0x80001FC0, b'RXMD'); return
    if a.cmd == 'dmrset':                   # dmrset ID TRIM_HZ simplex|duplex: stored in the radio (D74 formats)
        import struct
        dmrid, hz, hs = int(a.args[0]), int(a.args[1]), a.args[2]
        assert 0 < dmrid <= 16777215 and -2000 <= hz <= 2000 and hs in ('simplex', 'duplex')
        sel = 0x80 if hs == 'simplex' else 0  # sel bits 0..5 = 0: use the "learned" trim value
        m.setw(0x10EC, struct.pack('<BBh', sel, sel ^ 0xFF, hz))
        m.setw(0x10F0, struct.pack('<II', dmrid, dmrid ^ 0xFFFFFFFF)); return
    if a.cmd == 'txcfg':                    # txcfg off | txcfg dmr DST SRC pc|tg CC simplex|duplex [SLOT]
        import struct                       # TXCFG (dmr/dsp/hook.c txcfg_t), magic last; lost at power-off
        m.poke(0x80001F80, bytes(4))
        if a.args[0] == 'off': return
        kind, dst, src, flco, cc, mode = a.args[:6]
        assert kind == 'dmr' and flco in ('pc', 'tg') and mode in ('simplex', 'duplex')
        slot = int(a.args[6]) if len(a.args) > 6 else 2
        w = 1 | (3 if flco == 'pc' else 0) << 8 | slot << 16 | int(cc) << 24 | (0x80000000 if mode == 'simplex' else 0)
        m.poke(0x80001F84, struct.pack('<IIII', w, int(dst), int(src), 0) + b' ' * 12)
        m.poke(0x80001F80, b'DMRT'); return
    addr, n = int(a.args[0], 16), int(a.args[1], 0)
    d = m.read(addr, n, progress=len(a.args) > 2)
    if len(a.args) > 2:
        open(a.args[2], 'wb').write(d)
    else:
        for i in range(0, len(d), 16):
            print('%08x  %s' % (addr + i, d[i:i + 16].hex(' ')))


if __name__ == '__main__':
    main()
