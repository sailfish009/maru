#!/usr/bin/env python3
"""G-STORE-I8-ALIAS-B4: all residual inttoptr->ptrtoint pairs == 0."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
text = (ROOT / 'runtime/maru-socket.ll').read_text()
lines = text.split('\n')
line_count = len(text.splitlines())
ptr_rows = sum(1 for l in lines if ' = ptrtoint %oop' in l)
tok_re = re.compile(r'%[A-Za-z0-9_.$-]+')
lit_i_re = re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*inttoptr\s+%word\s+(-?[0-9]+)\s+to\s+%oop')
any_i_re = re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*inttoptr\s+(\S+)\s+(\S+)\s+to\s+%oop')
pat_p = re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*ptrtoint\s+%oop\s+(%[A-Za-z0-9_.$-]+)\s+to\s+(\S+)')
dead_lit = 0; dead_all = 0; pairs = 0; inttop = {}
in_fn = False; body_lines = []; toks_lines = []
def flush():
    global dead_lit, dead_all
    cnt = {}
    for toks in toks_lines:
        for t in toks: cnt[t] = cnt.get(t, 0) + 1
    for l in body_lines:
        m = lit_i_re.match(l)
        if m and cnt.get(m.group(1), 0) == 1: dead_lit += 1
        m2 = any_i_re.match(l)
        if m2 and cnt.get(m2.group(1), 0) == 1: dead_all += 1
for l in lines:
    if l.startswith('define '):
        in_fn = True; body_lines = []; toks_lines = []; inttop = {}; continue
    if l.startswith('}'):
        if in_fn: flush()
        in_fn = False; body_lines = []; toks_lines = []; inttop = {}; continue
    if not in_fn: continue
    body_lines.append(l); toks_lines.append(tok_re.findall(l))
    m = any_i_re.match(l)
    if m:
        lhs, ty, val = m.groups(); inttop[lhs] = (ty, val); continue
    m = pat_p.match(l)
    if m:
        res, arg, dst = m.groups()
        if arg in inttop: pairs += 1
ok = (line_count == 51835 and ptr_rows == 2172 and dead_lit == 0 and dead_all == 345 and pairs == 0)
print(f'MARU0023-B4 lines={line_count} ptrtoint_rows={ptr_rows} dead_lit={dead_lit} dead_all={dead_all} pairs={pairs}')
print('G-STORE-I8-ALIAS-B4', 'PASS' if ok else 'FAIL')
if not ok: sys.exit(1)
