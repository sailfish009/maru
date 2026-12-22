#!/usr/bin/env python3
"""G-B4-SEMANTIC: differential output of pre/post B2 runtimes on Maru tests."""
import subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BASE = Path('/research/maru_v0.0022')
TESTS = ['tests/test_arith_chain.l', 'tests/test_arc.l', 'tests/test_fold.l',
         'tests/test_formeval.l', 'tests/test_letrec.l']
def run(rt, test):
    files = (ROOT / 'channel.lst').read_text().split() + ['tests/support.l']
    p = subprocess.run([str(rt)] + files + [test], cwd=str(ROOT),
                       capture_output=True, text=True, timeout=30)
    return p.returncode, p.stdout, p.stderr
def main():
    new_rt = ROOT / 'runtime/maru-socket'
    old_rt = BASE / 'runtime/maru-socket'
    diffs = 0; lines = []
    for t in TESTS:
        rc1, out1, err1 = run(new_rt, t)
        if old_rt.exists():
            rc0, out0, err0 = run(old_rt, t)
            if (rc0, out0) != (rc1, out1): diffs += 1
        lines.append(f'== {t} rc={rc1}\n{out1}')
        if rc1 != 0: diffs += 1
    text = ''.join(lines)
    (ROOT / 'out/b4_semantic_diff.txt').write_text(text)
    # expected marker outputs preserved across B1/B2
    ok = (diffs == 0 and '@@ARITH (-1 14 299)@@' in text)
    print(f'B4-SEMANTIC tests={len(TESTS)} diffs={diffs}')
    print('G-B4-SEMANTIC', 'PASS' if ok else 'FAIL')
    if not ok: sys.exit(1)
if __name__ == '__main__': main()
