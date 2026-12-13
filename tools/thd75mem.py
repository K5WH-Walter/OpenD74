#!/usr/bin/env python3
"""Read TH-D75 memory through the patched CAT command GM (thd75-fw patch normal-gm-ddr-read or a variant).

  thd75mem.py [--port P] [--base HEX] read ADDR N [out.bin]   hex dump, or save N bytes
  thd75mem.py [--port P] probe                                 1 / 16 / 256-byte reads, then an out-of-range request

The radio answers "GM OOOOOO,LL\\r" (LL = 00 means 256) with the request echoed and two hex digits per byte.
ADDR is absolute; --base is the base address the flashed patch reads from (default 0xC0000000, 16 MiB window).
"""
import argparse, sys, time
import serial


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
        out = bytearray(); off = addr - self.base
        while len(out) < n:
            out += self.raw(off + len(out), min(256, n - len(out)))
            if progress and len(out) % 0x10000 == 0:
                print('\r%d / %d' % (len(out), n), end='', file=sys.stderr, flush=True)
        if progress: print(file=sys.stderr)
        return bytes(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--port', default='/dev/ttyACM0'); ap.add_argument('--base', default='c0000000')
    ap.add_argument('cmd', choices=['read', 'probe']); ap.add_argument('args', nargs='*')
    a = ap.parse_args(); m = Mem(a.port, int(a.base, 16))
    if a.cmd == 'probe':
        for n in (1, 16, 256):
            print('%3d bytes @ base: %s' % (n, m.raw(0, n)[:16].hex(' ')))
        m.s.reset_input_buffer(); m.s.write(b'GM FFFFFF,02\r'); time.sleep(0.5)
        print('out of range (FFFFFF,02) ->', m.s.read(64))
        return
    addr, n = int(a.args[0], 16), int(a.args[1], 0)
    d = m.read(addr, n, progress=len(a.args) > 2)
    if len(a.args) > 2:
        open(a.args[2], 'wb').write(d)
    else:
        for i in range(0, len(d), 16):
            print('%08x  %s' % (addr + i, d[i:i + 16].hex(' ')))


main()
