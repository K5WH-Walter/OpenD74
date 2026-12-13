#!/usr/bin/env python3
"""Match Thumb functions between two TH-D7x FIRMWARE images of the same code base.

  thumb_match.py <a.bin> <a.funcs> <b.bin> <b.funcs> <out.json> [addr_hex ...]

.funcs files come from re/ghidra_scripts/DumpFuncs.java. A function's signature is its halfword stream with
position-dependent fields masked (BL displacements, pc-relative literal and ADR offsets). Pass 1 pairs signatures
that are unique in both images (12 halfwords or longer). Pass 2 walks outwards from each pair and accepts neighbours in address order while
their signatures stay equal. Pass 3 repeats: in a matched pair the instruction streams are equal, so the n-th BL
target of one corresponds to the n-th of the other, and likewise the n-th pc-relative literal. BL targets join the
function map. Literals that are RAM or image addresses are written to <out.json> under "data". Prints the mapping of each addr_hex (an address in image a, Thumb bit ignored): a function start, a literal
value seen in matched code, or an address inside a matched function (same offset in its twin).
"""
import collections, hashlib, json, struct, sys

BASE = 0xC0000000


def load(binp, funcp):
    d = open(binp, 'rb').read()
    F = {}; R = {}
    for l in open(funcp):
        p = l.split(' ')
        lo, hi = int(p[1], 16), int(p[2], 16)
        e = int(p[0], 16)
        if not (BASE <= lo <= e <= hi < BASE + len(d)) or hi - e < 5 or hi - e > 0x4000:
            continue
        hw = list(struct.unpack_from('<%dH' % ((hi + 1 - e) // 2), d, e - BASE))
        out, i, bls, lits = [], 0, [], []
        while i < len(hw):
            h = hw[i]
            if h & 0xF800 == 0xF000 and i + 1 < len(hw) and hw[i + 1] & 0xE800 == 0xE800:
                off = ((h & 0x7FF) << 12) | ((hw[i + 1] & 0x7FF) << 1)
                bls.append((e + 2 * i + 4 + (off - 0x800000 if off & 0x400000 else off)) & ~1)
                out.append(0xF000); i += 2; continue          # BL / BLX pair
            if h & 0xF800 == 0x4800:
                lo_ = ((e + 2 * i + 4) & ~3) + (h & 0xFF) * 4 - BASE
                lits.append(struct.unpack_from('<I', d, lo_)[0] if lo_ + 4 <= len(d) else 0)
            if h & 0xF800 == 0x4800 or h & 0xF800 == 0xA000:
                h &= 0xFF00                                   # ldr rX,[pc] / adr
            out.append(h); i += 1
        R[e] = (bls, lits, hi + 1 - e)
        F[e] = hashlib.md5(struct.pack('<%dH' % len(out), *out)).digest() + bytes([min(len(out), 255)])
    return F, R


def mask16(d, addr):
    if not 0 <= addr - BASE <= len(d) - 32: return addr          # outside the image: never equal
    hw = struct.unpack_from('<16H', d, addr - BASE)
    return [h & 0xF800 if h & 0xF000 == 0xF000 or h & 0xE800 == 0xE800 else h & 0xFF00 if h & 0xF800 in (0x4800, 0xA000) else h
            for h in hw]


def main():
    da = open(sys.argv[1], 'rb').read(); db = open(sys.argv[3], 'rb').read()
    a, ra = load(sys.argv[1], sys.argv[2]); b, rb = load(sys.argv[3], sys.argv[4])
    ca = collections.Counter(a.values()); cb = collections.Counter(b.values())
    inv = {s: e for e, s in b.items() if cb[s] == 1 and s[-1] >= 12}   # short bodies are not distinctive
    M = {e: inv[s] for e, s in a.items() if ca[s] == 1 and s in inv}
    n1 = len(M)
    ea, eb = sorted(a), sorted(b)
    ia = {e: i for i, e in enumerate(ea)}; ib = {e: i for i, e in enumerate(eb)}
    used = set(M.values())
    for e in sorted(M):
        for step in (1, -1):
            i, j = ia[e] + step, ib[M[e]] + step
            while 0 <= i < len(ea) and 0 <= j < len(eb) and ea[i] not in M and eb[j] not in used \
                    and a[ea[i]] == b[eb[j]]:
                M[ea[i]] = eb[j]; used.add(eb[j]); i += step; j += step
    n2 = len(M)
    todo = list(M.items()); D = {}; clash = 0
    while todo:
        x, y = todo.pop()
        if x not in ra or y not in rb or (x in a and y in b and a[x] != b[y]):
            continue
        for p, q in zip(ra[x][0], rb[y][0]):                  # BL targets, in order
            if p not in M:
                M[p] = q; todo.append((p, q))
            elif M[p] != q:
                clash += 1
        for p, q in zip(ra[x][1], rb[y][1]):                  # literals, in order
            if p >> 24 in (0xC0, 0xC1, 0xC2, 0xC3) and q >> 24 in (0xC0, 0xC1, 0xC2, 0xC3):
                if (p & 1) and p >> 24 in (0xC0, 0xC1) and (p & ~1) not in M:
                    M[p & ~1] = q & ~1; todo.append((p & ~1, q & ~1))   # Thumb function pointer
                D.setdefault(p, q)
    print('functions: a %d, b %d; unique-signature pairs %d; with neighbours %d; with BL/literal propagation %d '
          '(%d conflicts); data addresses %d' % (len(a), len(b), n1, n2, len(M), clash, len(D)))
    json.dump({'func': {'%x' % k: '%x' % v for k, v in sorted(M.items())},
               'data': {'%x' % k: '%x' % v for k, v in sorted(D.items())}}, open(sys.argv[5], 'w'), indent=0)
    dd = {'%x' % k: '%x' % v for k, v in D.items()}
    for q in sys.argv[6:]:
        x = int(q, 16) & ~1
        if x in M:
            print('%x -> %x' % (x, M[x])); continue
        if q.lower() in dd or '%x' % x in dd:
            print('%s -> %s (literal)' % (q, dd.get(q.lower()) or dd['%x' % x])); continue
        e = max((k for k in ea if k <= x), default=None)       # inside a function whose twin has the same stream:
        if e is not None and e in M and M[e] in b and a[e] == b[M[e]]:   # same offset (a pool slot after it: check)
            if x - e < ra[e][2]:
                print('%x -> %x (%x + %#x)' % (x, M[e] + x - e, M[e], x - e)); continue
        if e is not None and e in M:                           # past that function: accept its shift only if the
            y = M[e] + x - e                                   # next 16 halfwords agree (BL / literal fields masked)
            m = mask16(da, x)
            hits = [c for c in [y] + list(range(y - 0x1000, y + 0x1000, 2)) if mask16(db, c) == m]
            if hits and (hits[0] == y or len(hits) == 1):
                print('%x -> %x (%s, 16 halfwords agree)' % (x, hits[0], 'shift of %x' % e if hits[0] == y else 'search near %x' % y))
                continue
        lo = max((k for k in M if k < x), default=None); hi = min((k for k in M if k > x), default=None)
        print('%x -> %s; neighbours %s' % (x, 'unmatched' if x in a else 'not a known function start', ', '.join(
            '%x -> %x (shift %+x)' % (k, M[k], M[k] - k) for k in (lo, hi) if k is not None)))

main()
