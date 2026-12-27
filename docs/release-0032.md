# maru v0.0032 — VeIR metaprogramming hardening (items 1-5)

Base: `maru_v0.0031`; core `src/maru/source/veir-ir.l` byte-identical to v0.0029. `src/maru/source/veir-meta.l` extended; compiler image links `source/veir-meta.l` after `source/veir-ir.l`.

## Implemented (prior 1-5)
1. **Compiler image / self-host linkage**: `src/maru/tools-for-build/build-compiler-image.sh` loads `source/veir-meta.l`. Rebuilt `runtime/maru-socket`; `tools/selfhost_fixedpoint.sh`: PASS at generation 2 (`out/selfhost_0032.log`). DLM `dlm_v0.0829` links to `maru_v0.0032` and passes 26/26 deterministic gate.
2. **Trusted certificate verification**: rewrite checker uses immutable `vm-trusted-rule-kind` table instead of mutable `*vm-rules*`; rejects untrusted/fake rules. Branch certificate checks target block existence and post-fold `cf.br` operand/parameter arity. Post-gate fix: trusted `sub-zero` = `rhs_zero` (only `x - 0 -> x`), and `vm-find-rule` skips rules not in trusted table, preventing mutable/fake rules from modifying IR.
3. **Meta text parser**: `vm-parse-text`/`vm-parse-file` preprocess registered meta ops (inc/dec/double) into core VeIR text and call core parser; unknown meta op returns error; parse -> verify -> run(4)=5 -> print -> reparse -> verify/run=5.
4. **Registry/builder stability**: fresh `vm-fresh` SSA temp allocator (`%vm_f1`, deterministic); `vm-rule-put` validates op/kind, rejects conflicting duplicate (`duplicate_rule`) and invalid rules (`invalid_rule`), identical repeat idempotent; builder helpers `vm-op-br`, `vm-op-cond-br`, `vm-op-return` tested.
5. **Transaction pipeline + fingerprint**: `vm-ir-fingerprint` FNV hash over canonical IR text; `vm-run-pass-tx`/`vm-run-pipeline-tx` snapshot and rollback on failure; fold changes fingerprint, failed pipeline restores identical fingerprint and run result.

## Gate `G-MARU-VEIR-META-0032`: 49/49 PASS

Command `./verify.sh`; manifest `1cb22b9db91e4de3e5d7ce2b964104bc602f575b69505fd75a77b34e21c676e7`; suite `V0032-MARU-META-ALL-PASS`. Includes v0032 meta parser/trusted/fresh/builder/transaction markers (plus `sz` 0-x regression), v0031 rule/rewrite/branch regression, v0030 builder/certfold regression, v0029 core regression, deterministic replay, manifest hashes. Self-host fixed point separately verified (`out/selfhost_0032.log`).

## Remaining limits
- Rule registry covers trusted local arithmetic identities/constant branch folding; arbitrary pattern DSL/E-graph/equality saturation remains future work.
- Certificate format checks semantic rule truth and postconditions; full typed proof-term reconstruction/dominance-certificate integration not yet formalized.
- DLM linkage updated to maru_v0.0032; no fresh Turing rerun claimed for v0829.
