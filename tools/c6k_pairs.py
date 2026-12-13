#!/usr/bin/env python3
"""All MVK/MVKH constant pairs in the L2 code of a TH-D7x DSP image, one "site value" per line.

  c6k_pairs.py <dsp.bin> <code_end_off_hex> > out.kp
"""
import struct,sys
d=open(sys.argv[1],'rb').read(); hi=int(sys.argv[2],16); base=0x11800000
last={}
for off in range(0,hi,4):
    w=struct.unpack_from('<I',d,off)[0]
    if (w>>2)&0xF!=0b1010: continue
    reg=((w>>23)&0x1F,(w>>1)&1); c=(w>>7)&0xFFFF
    if (w>>6)&1==0: last[reg]=(off,c)
    elif reg in last and off-last[reg][0]<=64:
        print('%08x %08x'%(base+off,(c<<16)|last[reg][1]))
