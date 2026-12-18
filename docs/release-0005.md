# maru v0.0005 — adaptive scale-invariant Q16 Adam kernel

Base: maru_v0.0004. Measured gap: Q16 Adam was not gradient-scale
invariant in practice. Loop-averaged LDT training collapses at T>=2 because
1/T scaling combined with Q16 second-moment truncation / per-array gradient
scale mismatch changes updates (one-step Wq update differed ~10% when
gradients were halved; layer gradients are ~300 raw while head gradients are
~700k raw).

## Kernel
`maru_q16_adam_step_hi(w,m,v,g,sc,gmax)`: per-array adaptive power-of-two
gradient normalization.
- Scan maxabs gradient of the array; choose exponent e so max scaled
  gradient lands in [2^23, 2^24); per-element clamp at gmax.
- Store e (Q16 scale exponent) in a 1-word scale memory-block `sc`
  (one per parameter array in neural state).
- Rescale stored m/v moments by 2^de (and 2^(2de) for v) on exponent change.
- m/v update uses full-width products; sqrt uses scaled integer Newton
  (avoids overflow for large moments).
- Preserves the existing kernel (`maru_q16_adam_step`) bit-for-bit for old
  gates.

## Gates
- `tests/test_adam_hi.l` + `G-Q16-ADAM-HI`: constant-gradient scale sweep
  100 / 1e3 / 1e5 / 345e3 / 1e6 gives identical weights (868620/868621).
- `bash verify.sh` -> `V0005-MARU-ALL-PASS`.
- self-host fixed point gen 2 (`out/selfhost5.log`).

## Neural integration / diagnosis result
- `lat-adam-init`/`lat-adam-step!` carry per-array scale blocks and call
  `mb-q16-adam-step-hi!` when `*lat-adam-hi*=1` (default).
- With adaptive Adam, removing 1/T gradient truncation from training
  (`*lat-loop-avg* 0` or `*lat-bwd-no-avg* 1`) removes the 16-train T2
  collapse: at lr164/1200 steps scaled moments/gmax580k gave deduced439/unsound74/
  blank54/128; with gmax2.5M (no clipping) deduced416/unsound59/
  blank67/128, vs all-negative collapse (ded512/uns128/blank0) with
  1/T-truncated gradients. Collapse is prevented; loop-scaling accuracy is
  still partial and needs a pre-registered v7 with unscaled gradients +
  adaptive Adam + clipping/wd/warmup.
- Architecture: adaptive Maru kernel is necessary for scale/overflow
  robustness; the remaining trigger was neural `tf-qmul(d0, 1/T)` Q16
  truncation before Adam (halving loses LSBs on small layer gradients).
  Averaging forward loss alone is harmless.
