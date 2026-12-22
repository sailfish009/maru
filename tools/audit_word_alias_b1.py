#!/usr/bin/env python3
"""G-WORD-ALIAS-B1: non-literal %word inttoptr producers aliased, residual word_reg pairs == 0."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
text = (ROOT / 'runtime/maru-socket.ll').read_text()
lines = text.split('\n')
ptr_rows = sum(1 for l in lines if ' = ptrtoint %oop' in l)
pat_i = re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*inttoptr\s+(%\S+)\s+(\S+)\s+to\s+%oop')
pat_p = re.compile(r'^\s*(%[A-Za-z0-9_.$-]+)\s*=\s*ptrtoint\s+%oop\s+(%[A-Za-z0-9_.$-]+)\s+to\s+(\S+)')
wr = 0; small = 0; in_fn = False; inttop = {}
for l in lines:
    if l.startswith('define '):
        in_fn = True; inttop = {}; continue
    if l.startswith('}'):
        in_fn = False; inttop = {}; continue
    if not in_fn: continue
    m = pat_i.match(l)
    if m:
        lhs, ty, val = m.groups()
        if ty == '%word' and not re.match(r'^-?[0-9]+$', val):
            inttop[lhs] = val
        continue
    m = pat_p.match(l)
    if m:
        res, arg, dst = m.groups()
        if arg in inttop:
            wr += 1  # non-literal %word producer pair (INTTOPTR/NEG/LOGIC-NOT class)
        elif 'i1' in l or 'i8' in l:
            small += 1
line_count = len(text.splitlines())
ok = (wr == 0 and line_count == 54266 and ptr_rows == 2420)
print(f'MARU0020-B1 lines={line_count} ptrtoint_rows={ptr_rows} word_reg_pairs={wr}')
print('G-WORD-ALIAS-B1', 'PASS' if ok else 'FAIL')
if not ok: sys.exit(1)
