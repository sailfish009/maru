# Maru v0.0035 — PEQC-inspired restricted hybrid concrete-symbolic equivalence verifier

Base `maru_v0.0034` untouched; `veir-ir.l`, `veir-meta.l`, `veir-lang.l` byte-identical to v0.0034; new `src/maru/source/peqc.l` loaded after `veir-lang.l` in `channel.lst` and linked into the compiler image (`build-compiler-image.sh` appends `source/peqc.l`). Runtime rebuilt and self-host fixed point generation 2 PASS (`out/selfhost_0035.log`).

## What was implemented

`src/maru/source/peqc.l` is a **restricted native Maru prototype** inspired by PEQC-MLIR's hybrid concrete-symbolic equivalence approach (not upstream PEQC-MLIR, not full MLIR/LLVM):

- small imperative AST statements: `alloc`, `input-arr`, `set`, `store`, `if`, `repeat`;
- expressions: concrete literals, symbolic leaves `(sym name)`, `var`, `load`, binary `add/sub/mul/lt/eq`;
- hybrid evaluator: concrete values evaluate immediately; symbolic values build normalized expressions (concrete folding, commutative add/mul canonical order, zero/one identities, `sub` identities); arrays support concrete indices; symbolic control-flow/index/loop-bound rejected explicitly (`symbolic_control_flow`, `symbolic_index`, `symbolic_loop_bound`);
- program-pair equivalence over liveout scalars/arrays with normalized symbolic values; mismatch witness reports differing values; deterministic program fingerprints (`pq-program-fp`), result certificate `pq-cert`, independent `pq-verify-cert` with tamper rejection.

## Tests / gate `G-MARU-PEQC-0035`: 43/43 PASS

`tests/test_peqc.l` covers:
- normalization: `add 0 (mul a 1)` -> `s:a`; commutative `mul b a` -> `(mul s:a s:b)`; `mul 0 a` -> `c:0`;
- symbolic loop vs unrolled/reordered stores over `C[i]=A[i]+B[i]` -> `equivalent`;
- loop vs reverse-order tiled loop -> `equivalent`;
- subtract variant `A[i]-B[i]` -> `mismatch` with explicit witness;
- normalized program equivalence `(a*b)+0` vs `b*a` -> `equivalent`;
- concrete conditional equivalence; symbolic `if` -> `symbolic_control_flow`; symbolic array index -> `symbolic_index`; symbolic loop bound -> `symbolic_loop_bound`;
- certificate verify `cert-ok` and tamper `cert-error|field_mismatch`; fingerprints;
- deterministic replay; regressions v0034 language, v0033 meta3, v0029 core.

Manifest: `out/peqc_0035_manifest.json`; audit: `out/peqc_0035_audit.json`; suite `V0035-MARU-PEQC-ALL-PASS`. Build log `out/build_peqc_0035.log`; selfhost log `out/selfhost_0035.log`.

## Honest limits

- This is a **restricted imperative model** with fixed/repeat loops and concrete control flow; it does not implement PEQC-MLIR's async/parallel task semantics, counting/binary semaphores, symbolic conditional CDAGs, MLIR-AIR/AIE lowering, or C/MLIR front-end.
- It is a proof-of-concept native Maru inclusion of the hybrid concrete-symbolic equivalence idea; the certificate is a fingerprint/result certificate, not a mechanized soundness proof of the evaluator.
- Next extensions (future): semaphore/async deterministic subset, conditional CDAG state, integration with VeIR rewrite certificates, and independent Python oracle for symbolic normalization/evaluator soundness.
