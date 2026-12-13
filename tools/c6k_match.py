#!/usr/bin/env python3
"""Match DSP functions between two TH-D7x images by their numeric constants, then by call graph.

  c6k_match.py <dir> <a> <b> [func_hex ...]

Needs <dir>/<a>.funcs and <dir>/<b>.funcs (re/ghidra_scripts/DumpFuncs.java) and <dir>/<a>.kp, <dir>/<b>.kp
(tools/c6k_pairs.py). Writes <dir>/dspmap.json and prints the match for each func_hex of image <a>.
Pointer-like constants are ignored. A match needs a weighted overlap of 0.5 and a clear margin.
"""
import sys, bisect, collections
S=sys.argv[1].rstrip('/')+'/'
def load(k):
    F={}
    for l in open(S+k+'.funcs'):
        p=l.split(' ')
        e=int(p[0],16)
        if not 0x11800000<=e<0x11840000: continue
        F[e]=dict(lo=int(p[1],16),hi=int(p[2],16),n=int(p[3]),callers=int(p[4]),callees=[int(x,16) for x in p[5].strip().split(',') if x],c=collections.Counter())
    ents=sorted(F)
    for l in open(S+k+'.kp'):
        a,v=l.split(); a=int(a,16); v=int(v,16)
        if 0x11800000<=v<0x11840000 or 0xC2000000<=v<0xC4000000 or v<0x10000 or v>=0xFFFF0000: continue
        i=bisect.bisect_right(ents,a)-1
        if i>=0 and a<=F[ents[i]]['hi']+64: F[ents[i]]['c'][v]+=1
    return F
A=load(sys.argv[2]); B=load(sys.argv[3])
# rarity weights
cntA=collections.Counter(v for f in A.values() for v in f['c']); cntB=collections.Counter(v for f in B.values() for v in f['c'])
def score(fa,fb):
    ca,cb=fa['c'],fb['c']; s=0; tot=0
    for v in set(ca)|set(cb):
        w=1.0/(cntA.get(v,0)+cntB.get(v,0))
        tot+=w
        if v in ca and v in cb: s+=w
    return s/tot if tot else 0
M={}
for a,fa in A.items():
    if not fa['c']: continue
    best=sorted(((score(fa,fb),b) for b,fb in B.items() if fb['c']),reverse=True)[:2]
    if best and best[0][0]>=0.5 and (len(best)<2 or best[0][0]>best[1][0]+0.1): M[a]=best[0][1]
# mutual check
inv=collections.defaultdict(list)
for a,b in M.items(): inv[b].append(a)
M={a:b for a,b in M.items() if len(inv[b])==1}
print('const-matched functions:',len(M),'of',len(A),'/',len(B))
# propagate through callee lists when counts equal and order is preserved
changed=True
while changed:
    changed=False
    for a,b in list(M.items()):
        ca=A[a]['callees']; cb=B[b]['callees']
        ua=[x for x in ca if x in A and x not in M]; ub=[x for x in cb if x in B and x not in M.values()]
        if len(ua)==1 and len(ub)==1: M[ua[0]]=ub[0]; changed=True
print('after call-graph propagation:',len(M))
import json; json.dump({'%x'%a:'%x'%b for a,b in M.items()},open(S+'dspmap.json','w'),indent=0)
for q in sys.argv[4:]:
    a=int(q,16); fa=A.get(a)
    if not fa: print(q,'not a D74 function'); continue
    print('%x size %d callers %d ->'%(a,fa['n'],fa['callers']), ('%x size %d callers %d'%(M[a],B[M[a]]['n'],B[M[a]]['callers']) if a in M else 'UNMATCHED'),
          '| callees:',' '.join('%x>%s'%(x,'%x'%M[x] if x in M else '?') for x in fa['callees'][:14]))
