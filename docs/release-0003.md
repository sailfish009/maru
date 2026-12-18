# maru v0.0003 — Q16 tensor kernels for variant sweeps

## What changed
- `src/maru/source/c/maru_packed.c`: 7 Q16 tensor kernels over opaque
  `<memory-block>` contiguous **i64** elements (chosen over int32 to avoid Q16
  Adam second-moment overflow; offsets are element indices):
  - `maru_q16_matvec` (optional bias via negative boff)
  - `maru_q16_linear_bwd` (accumulates dW and dx)
  - `maru_q16_topk` (deterministic O(n*k) top-K; ties smaller index first)
  - `maru_q16_softmax` (matches Maru tf-softmax exp/clamp/sum semantics)
  - `maru_q16_layernorm` (matches tf-layernorm mean/var/sqrt/affine semantics)
  - `maru_q16_adam_step` (matches Q16 Adam with gradient scale 256 and ratio
    clamp +/-4.0 Q16)
  - `maru_q16_sign_step` (3-value discrete **loss-gradient descent** update:
    w -= lr if g>thresh, w += lr if g<-thresh; matches Adam descent sign)
    [review patch: sign convention unified to descent]
- `src/maru/source/evaluator/arrays.l`: C FFI bindings and vm-functions
  `mb-q16-matvec`, `mb-q16-linear-bwd`, `mb-q16-topk`, `mb-q16-softmax`,
  `mb-q16-layernorm`, `mb-q16-adam-step!`, `mb-q16-sign-step!`.
- `tests/test_tensor_kernels.l`, `tests/bench_kernel_c.l`,
  `tests/bench_kernel_interp.l`, `tools/measure_kernel_bench.py`.

## Verification
- `G-Q16-KERNELS` exact hand values:
  - `K-MV (2 (81920 65536))`, bias `(147456 65536)`
  - `K-BWD ((98304 131072) (32768 65536))`
  - `K-SOFT (131072 (32768 32768))`
  - `K-LN (65410 -65410 65410 -65410)`
  - `K-TOPK (3 (1 1966080 3 1966080 2 1310720))`
  - `K-ADAM (-655 1677824 4325376)` (one-step reference)
  - `K-SIGN (2 (-655 655 0))`
- `G-Q16-KERNEL-BENCH` observed (best-of-2, startup subtracted, 32x32 x200
  calls): latest build `base_ms=104.5 c_ms=0.28 interp_ms=190.28 speedup=668.6x` (earlier 774x run; timing varies).
  Caveat: interpreted baseline calls C `mb-q16-mul` per element, isolating loop
  overhead; full transformer step also includes attention/backward/Adam and will
  show lower but still large speedup once refactored.
- Gate threshold update: `G-ARITH-PEEP` ptrtoint %oop 6190 -> 6882 because 7 new
  C FFI bindings add ptrtoint sites; threshold 6300 -> 7200 documented.
- `bash verify.sh` -> **`V0003-MARU-ALL-PASS`** (observed ~10s).
- `bash tools/selfhost_fixedpoint.sh` -> **PASS: self-host fixed point at
  generation 2** (re-verified after sign patch: 1m55s).
- Review patch: `G-ARITH-PEEP` failure message now prints `> 7200` matching the
  updated threshold; `K-SIGN` expected descent output `(2 (-655 655 0))`.

## Limits / next
- Kernels operate on i64 memory-block elements; transformer_v0.0003 still uses
  `<array>` tensors. Refactoring tensor/model/backward into the variant lab
  (`transformer_v0.0004`) is the next step.
- `mb-q16-topk` and kernels need a full attention/training integration gate
  against the current Q16 finite-difference gradcheck in transformer_v0.0004.
