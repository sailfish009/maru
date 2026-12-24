#!/usr/bin/env python3
"""G-NOT-COND-B8: (not X) if/while condition direct branch; baseline differential."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BASE = Path('/research/maru_v0.0026/runtime/maru-socket.ll')
CUR = ROOT / 'runtime/maru-socket.ll'

def metrics(path):
    text = path.read_text(); lines = text.split('\n'); lc = len(text.splitlines())
    ptr = sum(1 for l in lines if ' = ptrtoint %oop' in l)
    icmp_eq0 = sum(1 for l in lines if 'icmp eq %word 0,' in l)
    icmp_ne = sum(1 for l in lines if 'icmp ne %oop' in l)
    int_i1 = sum(1 for l in lines if 'inttoptr i1' in l)
    chain = 0
    for i, l in enumerate(lines):
        m = re.match(r'\s*(%[A-Za-z0-9_.$-]+)\s*=\s*icmp eq %oop\s+(%[A-Za-z0-9_.$-]+),\s*null', l)
        if m:
            n1 = lines[i+1].strip() if i+1 < len(lines) else ''
            n2 = lines[i+2].strip() if i+2 < len(lines) else ''
            if re.match(r'.*zext i1 ' + m.group(1) + r' to %word', n1) and 'inttoptr %word' in n2:
                chain += 1
    # residual scanner from B7 audit
    tok_re = re.compile(r'%[A-Za-z0-9_.$-]+')
    lit_i_re = re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*inttoptr\s+%word\s+(-?[0-9]+)\s+to\s+%oop')
    any_i_re = re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*inttoptr\s+(\S+)\s+(\S+)\s+to\s+%oop')
    pat_p = re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*ptrtoint\s+%oop\s+(%[A-Za-z0-9_.$-]+)\s+to\s+(\S+)')
    dead_lit = dead_all = pairs = 0
    in_fn = False; body = []; toks_lines = []; inttop = {}
    def flush():
        nonlocal dead_lit, dead_all
        cnt = {}
        for toks in toks_lines:
            for t in toks: cnt[t] = cnt.get(t, 0) + 1
        for l in body:
            m = lit_i_re.match(l)
            if m and cnt.get(m.group(1), 0) == 1: dead_lit += 1
            m2 = any_i_re.match(l)
            if m2 and cnt.get(m2.group(1), 0) == 1: dead_all += 1
    for l in lines:
        if l.startswith('define '):
            in_fn = True; body = []; toks_lines = []; inttop = {}; continue
        if l.startswith('}'):
            if in_fn: flush()
            in_fn = False; body = []; toks_lines = []; inttop = {}; continue
        if not in_fn: continue
        body.append(l); toks_lines.append(tok_re.findall(l))
        m = any_i_re.match(l)
        if m:
            lhs, ty, val = m.groups(); inttop[lhs] = (ty, val); continue
        m = pat_p.match(l)
        if m and m.group(2) in inttop: pairs += 1
    return dict(lines=lc, ptrtoint_rows=ptr, icmp_eq_word0=icmp_eq0,
                icmp_ne_oop=icmp_ne, inttoptr_i1=int_i1,
                logicnot_chains=chain, dead_lit=dead_lit, dead_all=dead_all,
                pairs=pairs)

def main():
    b = metrics(BASE); c = metrics(CUR)
    ok = (c['lines'] < b['lines'] and c['logicnot_chains'] < b['logicnot_chains'] and
          c['inttoptr_i1'] <= b['inttoptr_i1'] and c['icmp_ne_oop'] <= b['icmp_ne_oop'] and
          c['ptrtoint_rows'] <= b['ptrtoint_rows'] and c['icmp_eq_word0'] <= b['icmp_eq_word0'] and
          c['dead_lit'] == 0 and c['dead_all'] == 0 and c['pairs'] == 0)
    print(f"B8-BASE lines={b['lines']} ptrtoint_rows={b['ptrtoint_rows']} icmp_eq_word0={b['icmp_eq_word0']} icmp_ne_oop={b['icmp_ne_oop']} inttoptr_i1={b['inttoptr_i1']} logicnot_chains={b['logicnot_chains']}")
    print(f"B8-CUR  lines={c['lines']} ptrtoint_rows={c['ptrtoint_rows']} icmp_eq_word0={c['icmp_eq_word0']} icmp_ne_oop={c['icmp_ne_oop']} inttoptr_i1={c['inttoptr_i1']} logicnot_chains={c['logicnot_chains']} dead_lit={c['dead_lit']} dead_all={c['dead_all']} pairs={c['pairs']}")
    print('G-NOT-COND-B8', 'PASS' if ok else 'FAIL')
    if not ok: sys.exit(1)
if __name__ == '__main__': main()
