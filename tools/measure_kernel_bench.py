#!/usr/bin/env python3
"""Wall-clock comparison: Maru v0.0003 C Q16 matvec vs interpreted <array> matvec."""
import subprocess, tempfile, time, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BIN = str(ROOT / "runtime/maru-socket")
FILES = (ROOT / "channel.lst").read_text().split() + ["tests/support.l"]
def run(script, reps=2):
    best = None
    for _ in range(reps):
        t0 = time.perf_counter()
        p = subprocess.run([BIN] + [str(ROOT / f) for f in FILES] + [str(ROOT / script)],
                           cwd=ROOT, capture_output=True, text=True, timeout=120)
        dt = time.perf_counter() - t0
        if p.returncode != 0:
            raise SystemExit(p.stdout + p.stderr)
        if best is None or dt < best: best = dt
    return best
with tempfile.NamedTemporaryFile("w", suffix=".l", delete=False) as f:
    f.write('(emit "BASE" 1)\n'); tmp = f.name
try:
    base = run(tmp, 2)
finally:
    os.unlink(tmp)
tc = run("tests/bench_kernel_c.l")
ti = run("tests/bench_kernel_interp.l")
mc = max(0.0, tc - base) * 1000.0 / 100.0
mi = max(0.0, ti - base) * 1000.0
print("KERNEL-BENCH base_ms=%.1f c_ms=%.2f interp_ms=%.2f speedup=%.1fx" % (base*1000, mc, mi, mi/mc if mc > 0 else 0))
