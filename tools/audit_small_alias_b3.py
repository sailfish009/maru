#!/usr/bin/env python3
"""G-SMALL-ALIAS-B3: i1/i8 small aliases use zext, residual pairs == 3 same_i8."""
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
dead_lit = 0; inttop = {}; pairs_i1 = 0; pairs_i8 = 0; pairs_same_i8 = 0; pairs_word = 0
in_fn = False; body_lines = []; toks_lines = []
def flush():
    global dead_lit
    cnt = {}
    for toks in toks_lines:
        for t in toks: cnt[t] = cnt.get(t, 0) + 1
    for l in body_lines:
        m = lit_i_re.match(l)
        if m and cnt.get(m.group(1), 0) == 1: dead_lit += 1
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
        if arg in inttop:
            ity, ival = inttop[arg]
            if ity == 'i1': pairs_i1 += 1
            elif ity == 'i8' and dst == 'i8': pairs_same_i8 += 1
            elif ity == 'i8': pairs_i8 += 1
            elif ity == '%word' and not re.match(r'^-?[0-9]+$', ival): pairs_word += 1
zext_rows = sum(1 for l in lines if ' = zext i1 ' in l or ' = zext i8 ' in l)
ok = (line_count == 51838 and ptr_rows == 2175 and dead_lit == 0 and
      pairs_i1 == 0 and pairs_i8 == 0 and pairs_same_i8 == 3 and pairs_word == 0)
print(f'MARU0022-B3 lines={line_count} ptrtoint_rows={ptr_rows} dead_lit={dead_lit} pairs_i1={pairs_i1} pairs_i8={pairs_i8} pairs_same_i8={pairs_same_i8} pairs_word={pairs_word} zext_rows={zext_rows}')
print('G-SMALL-ALIAS-B3', 'PASS' if ok else 'FAIL')
if not ok: sys.exit(1)
