#!/usr/bin/env python3
"""G-ANDOR-DIRECT-B7: and-or direct truthiness branch; residual invariants."""
import re,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
text=(ROOT/'runtime/maru-socket.ll').read_text(); lines=text.split('\n'); lc=len(text.splitlines())
ptr=sum(1 for l in lines if ' = ptrtoint %oop' in l)
icmp_eq0=sum(1 for l in lines if 'icmp eq %word 0,' in l)
icmp_ne=sum(1 for l in lines if 'icmp ne %oop' in l)
int_i1=sum(1 for l in lines if 'inttoptr i1' in l)
tok_re=re.compile(r'%[A-Za-z0-9_.$-]+')
lit_i_re=re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*inttoptr\s+%word\s+(-?[0-9]+)\s+to\s+%oop')
any_i_re=re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*inttoptr\s+(\S+)\s+(\S+)\s+to\s+%oop')
pat_p=re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*ptrtoint\s+%oop\s+(%[A-Za-z0-9_.$-]+)\s+to\s+(\S+)')
dead_lit=dead_all=pairs=0; inttop={}
in_fn=False; body=[]; toks_lines=[]
def flush():
    global dead_lit,dead_all
    cnt={}
    for toks in toks_lines:
        for t in toks: cnt[t]=cnt.get(t,0)+1
    for l in body:
        m=lit_i_re.match(l)
        if m and cnt.get(m.group(1),0)==1: dead_lit+=1
        m2=any_i_re.match(l)
        if m2 and cnt.get(m2.group(1),0)==1: dead_all+=1
for l in lines:
    if l.startswith('define '):
        in_fn=True; body=[]; toks_lines=[]; inttop={}; continue
    if l.startswith('}'):
        if in_fn: flush()
        in_fn=False; body=[]; toks_lines=[]; inttop={}; continue
    if not in_fn: continue
    body.append(l); toks_lines.append(tok_re.findall(l))
    m=any_i_re.match(l)
    if m:
        lhs,ty,val=m.groups(); inttop[lhs]=(ty,val); continue
    m=pat_p.match(l)
    if m and m.group(2) in inttop: pairs+=1
ok=(lc<=48640 and ptr<=1704 and icmp_eq0<=34 and icmp_ne<=1586 and int_i1<=332 and
    dead_lit==0 and dead_all==0 and pairs==0)
print(f'MARU0026-B7 lines={lc} ptrtoint_rows={ptr} icmp_eq_word0={icmp_eq0} icmp_ne_oop={icmp_ne} inttoptr_i1={int_i1} dead_lit={dead_lit} dead_all={dead_all} pairs={pairs}')
print('G-ANDOR-DIRECT-B7','PASS' if ok else 'FAIL')
if not ok: sys.exit(1)
