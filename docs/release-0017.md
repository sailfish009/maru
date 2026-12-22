# maru v0.0017 — G1 adaptive GC threshold (track 2 speed) + STORE-OOP guard cleanup

Base: `maru_v0.0016`. Prereg: `00-prereg-0017.sh` (sha256
`e295637a772766c75877f991b069e31444a5686eb80e392bd7e8b967140b432d`). Single performance variable: G1 adaptive GC
threshold factor k=2, floor 131072, threshold==1 guard.

## Changes

- `src/maru/source/evaluator/gc.l`:
  `gc/min-allocations-until-gc = 131072`, `gc/adaptive-gc-factor = 2`;
  after `gc/sweep()` in `gc/collect`, if `gc/allocations-until-gc > 1` (so
  `quote-literal-test` / GC-stress threshold=1 contract is untouched), set
  `gc/allocations-until-gc = max(131072, 2 * gc/objects-live)`.
- `src/maru/source/compiler/emit-llvm.l`: `STORE-OOP` `define-instruction`
  moved outside `(when-at-expand (feature memory-block) ...)` (STORE-CELL
  remains guarded); no default IR feature change. IR: lines 54377, ptrtoint
  rows 2530, word_const 0, total roundtrip 356, bitcast 17. Selfhost image0
  equals runtime `.ll` (sha256 `938120e6…`), fixed point gen 2.
- `tools/native_profiler.c`: renamed signal macro to SIGPROF=27 /
  ITIMER_PROF=2 and set sample file mode 0644 (hygiene).

## Correctness (P1)

- `bash verify.sh` rc=0 `V0017-MARU-ALL-PASS` (`out/verify17.log`); includes
  G-QUOTE/G-FOLD stress contracts.
- `bash verify_all.sh` rc=0 `V0017-ALL-SUITES-PASS` (`out/verify_all17.log`),
  `selfhost_fixedpoint.sh` generation 2 (`out/selfhost17.log`),
  `out/selfhost17_image0.ll` == `runtime/maru-socket.ll`.
- New branch count +1 from G1 comparison (null_pairs 2054->2055,
  branches 2056->2057) in G-BRIF audit; thresholds updated with note.

## Performance (baseline v0016 measured before candidate; `out/g1_summary.json`)

| workload | v0017 metric | v0016 baseline | prediction |
|---|---|---|---|
| cfgfix | 4.829 s best (runs 5.247/4.905/4.829), GC 100, RSS 34,468 KB | 4.639 s, GC 249, RSS 20,716 KB | wall <=3.8s **PREREG-MISS**, GC<=124 PASS, RSS<=62MB PASS |
| module-M 509 | **110.714 s**, GC **1445**, RSS 81,332 KB | 251.744 s, GC 7325, RSS 46,140 KB | wall<=170 PASS (2.27×), GC<=3600 PASS (5.1× fewer), RSS<=138MB PASS |
| module-M profile | 114,149 samples, GC 52.74%, mark 25,336 | 245,656 samples, GC 77.11%, mark 136,025 | GC<=60% PASS, mark reduction 81.4% PASS |

**PREREG-MISS P3_cfgfix_wall_le_3.8** retained: small cfgfix workload got
slower (4.639 -> 4.829 s best, 4-13% across runs) despite fewer GCs, because
the larger threshold retains a larger heap/free span (allocator linear scan
and cache footprint; heap free 4.6MB -> 11.1MB). Module-M at 509-function
scale gained 2.27× wall, 5.1× fewer collections, RSS 1.76× within bound.
Caveat: one workload family; DLM module-M uses 60s+ of string/list building,
so GC reduction dominates there. Interpretations separated from observed
numbers; no universal speed claim. `out/native_samples_module_m_g1.bin` and
`out/profile_module_m_g1_analysis.txt` record profile. Full DLM verify under
v0017 is recorded in /research/dlm_v0.0604: rc=0, 2342 s,
`V0604-AGENT-ALL-PASS` (v0603 default v0006 run 3199 s; baseline runtime
differs).
