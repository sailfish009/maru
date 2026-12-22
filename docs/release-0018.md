# maru v0.0018 — G2 segregated free-list candidate probe (PREREG-MISS, retracted)

Base: `maru_v0.0017` (G1 adaptive GC k=2, STORE-OOP guard cleanup).
Prereg: `00-prereg-0018.sh` (sha256 `fbef51dc6672a1474bb34d16ab7ee0c3e063f510bdc3bfc4741d4a145202a29e`).

## What was tested (candidate G2, single variable)

Separate free lists with 512 exact-size bins (raw bin table allocated
outside GC heap) + general bin >4096B; `<header>-type` used as free-list next
pointer for free chunks; sweep coalesces adjacent free chunks and rebuilds
bin heads; `gc/allocate` searches only free bins (no live-chunk ring scan).
Multiple implementation iterations (single list -> exact small bins ->
raw 512-bin table with summary bitset + inlined hot path) were measured;
best probe result is recorded in `out/g2_probe_summary.json`.

## Observed probe results vs prereg expectations

- cfgfix: wall 5.552/5.615 s (v0017 best 4.829 s; prereg <=4.64 **MISS P2**),
  GC 100 (pass), RSS 33,576 KB (pass), heap free 23,040,784 B vs v0017
  11,109,520 B (allocation path retains a larger free span).
- module-M: wall **164.689 s** vs v0017 110.714 s (prereg <=100 s **MISS P3**),
  GC 1445 (pass), RSS 76,932 KB (pass), heap free 53,928,088 B vs v0017
  35,815,608 B.
- Native profile module-M: 162,943 samples vs v0017 114,149; GC 66.70%
  vs 52.74%; allocate 64,961 samples (39.87%, prereg <=10,000 **MISS P4**),
  sweep 15,647 (9.60%), combined allocate+sweep 49.47% (prereg <=22% **MISS**);
  total samples 162,943 (prereg <=105,000 **MISS**); mark 28,068 vs 25,336.
- Candidate verify probe (`out/verify18_g2_probe.log`): semantic cfgfix
  passed; G-BRIF-LOWERING exact-metric gate failed only due source-size change
  (null_pairs 2085/branches 2087 vs v0017 gate 2055/2057) — recorded as
  P1 gate-miss disclosure rather than semantic failure.
- Diagnosis: G2 was intended to remove `gc/allocate` live-ring scan, but
  exact-bin distribution in DLM workloads is dominated by splitting large
  coalesced free chunks; bin lookup/bitset/split bookkeeping and extra
  retained-free span increased allocator cost (profile allocate 39.87% vs
  v0017 19.86%), and mark/sweep also rose with heap span. G2 is **retracted**.

## Final tree decision

`src/maru/source/evaluator/gc.l` is restored to the v0.0017 G1 adaptive-GC
baseline (single-variable retraction). Runtime `.ll` sha256
`938120e6…` (same as v0017), lines 54377, ptrtoint rows 2530, word_const 0;
STORE-OOP guard cleanup remains. `verify_all.sh` rc=0 `V0018-ALL-SUITES-PASS`,
selfhost generation 2, `out/selfhost18_image0.ll` == runtime `.ll`.
No performance regression ships; G2 artifacts retained for audit.

Caveats: G2 was probed with several internal variants; only the best probe
is summarized; it is not adopted and DLM gates record the misses explicitly.
