# maru v0.0004 — C Q16 attention/batch-row kernels (measured bottleneck)

Base: maru_v0.0003 (41 gates, self-host gen 2). New tree: `/research/maru_v0.0004`.
Motivation: in maru_neural_v0.0006 lattice-deduction training, T=8 backward
step ~0.9 s in Maru; profiling showed per-token FFI/Lisp loops around
attention/LN/projections dominate (model S=16, D=12, FF=24, T=8).

## Added C kernels (`src/maru/source/c/maru_packed.c`)
- `maru_q16_attn_fwd` / `maru_q16_attn_bwd`: single-head Q16 attention over
  `seq x D` rows (`DH` slice, `head_off`, causal/bidirectional) + softmax
  forward and full softmax backward (dQ,dK,dV) for one head.
- `maru_q16_ln_bwd`: LayerNorm backward row kernel.
- Batch row kernels (seq rows in one FFI call):
  - `maru_q16_matvec_rows` (W*x+bias over seq rows)
  - `maru_q16_linear_bwd_rows` (dW/dx accumulation over seq rows)
  - `maru_q16_layernorm_rows`, `maru_q16_ln_bwd_rows`
  - `maru_q16_relu_rows`, `maru_q16_relu_bwd_rows`
  - `maru_q16_add_rows`, `maru_q16_sum_rows`
- FFI declarations/vm-functions in `src/maru/source/evaluator/arrays.l`:
  `mb-q16-{ln-bwd,attn-fwd,attn-bwd}` and
  `mb-q16-{matvec,linear-bwd,layernorm,ln-bwd,relu,relu-bwd,add,sum}-rows`.

## Platform defect found/fixed (D-note)
First batch kernel build segfaulted only for n=12/seq16 due clang
auto-vectorized aligned `movdqa` stack spill under the Maru C-FFI call ABI
(stack alignment not 16-byte at the stub). Fixed by compiling
`maru_packed.c` with `-mstackrealign` in
`src/maru/tools-for-build/build-compiler-image.sh` (same flag already used
for BearSSL C sources). Verified with `n=12 seq=16` LN-backward call and all
batch kernel gates.

## Gates
- New `G-Q16-ATTN-KERNELS`: `tests/test_attn_kernels.l` hardcoded Q16
  reference outputs (causal/full forward, backward dQ/dK/dV, LN backward).
- New `G-Q16-BATCH-KERNELS`: `tests/test_batch_kernels.l` hardcoded Q16
  reference outputs for all batch row kernels.
- `G-ARITH-PEEP` threshold 7200 -> 9000 (8 additional C-FFI bindings raise
  ptrtoint %oop 7372 -> 8090; hygiene threshold tracking only).
- `bash verify.sh` -> `V0004-MARU-ALL-PASS` (43 gates incl. G-UNIQUE).
- `bash tools/selfhost_fixedpoint.sh` -> pass at generation 2 (see log).

## Measured effect in maru_neural_v0.0006 (S=16 D=12 FF=24 T=8)
`tests/test_lat_grad.l` finite-difference gate exact parity with flag
`*tf-c-attn* 0/1`: `LAT-FD-MAX 1791` both; loss exact 35033513.
Approx 10x `lat-backward` T=8 timing in this environment: Lisp path ~9.7 s
vs C batch path ~1.85 s (~5.2x wall including startup; per-call ~0.94 s ->
~0.15 s, ~6x). Forward T=8 ~0.35 s -> ~0.05 s (layer forward 80 calls
3.28 s -> 0.47 s, ~7x). Exact attention-only kernels gave only ~5% alone;
batch row kernels were the needed primitive.
