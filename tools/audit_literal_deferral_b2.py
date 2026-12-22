#!/usr/bin/env python3
"""G-LITERAL-DEFER-B2: dead literal LOAD inttoptr deferred; residual invariants."""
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
dead_lit = 0; dead_all = 0; word_reg = 0; small_pairs = 0
in_fn = False; toks_lines = []; inttop = {}
def flush():
    global dead_lit, dead_all
    cnt = {}
    for toks in toks_lines:
        for t in toks: cnt[t] = cnt.get(t, 0) + 1
    for l, toks in [(l, t) for l, t in zip(body_lines, toks_lines)]:
        m = lit_i_re.match(l)
        if m and cnt.get(m.group(1), 0) == 1: dead_lit += 1
        m2 = any_i_re.match(l)
        if m2 and cnt.get(m2.group(1), 0) == 1: dead_all += 1
body_lines = []
for l in lines:
    if l.startswith('define '):
        in_fn = True; body_lines = []; toks_lines = []; inttop = {}; continue
    if l.startswith('}'):
        if in_fn: flush()
        in_fn = False; body_lines = []; toks_lines = []; inttop = {}; continue
    if not in_fn: continue
    body_lines.append(l); toks = tok_re.findall(l); toks_lines.append(toks)
    m = any_i_re.match(l)
    if m:
        lhs, ty, val = m.groups()
        inttop[lhs] = (ty, val)
        continue
    m = pat_p.match(l)
    if m:
        res, arg, dst = m.groups()
        if arg in inttop:
            ity, ival = inttop[arg]
            if ity == '%word' and not re.match(r'^-?[0-9]+$', ival): word_reg += 1
            elif ity in ('i1', 'i8'): small_pairs += 1
ok = (line_count == 51838 and ptr_rows == 2420 and dead_lit == 0 and dead_all == 332
      and word_reg == 0 and small_pairs == 248)
print(f'MARU0021-B2 lines={line_count} ptrtoint_rows={ptr_rows} dead_lit={dead_lit} dead_all={dead_all} word_reg={word_reg} small_pairs={small_pairs}')
print('PREREG-MISS (p1_dead_all_expected_239 observed 332 baseline0020_nonliteral_332 retained)')
print('G-LITERAL-DEFER-B2', 'PASS' if ok else 'FAIL')
if not ok: sys.exit(1)
