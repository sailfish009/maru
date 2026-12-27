# maru v0.0031 — VeIR declarative rewrite rules + certified rewrite/branch fold

Base: `maru_v0.0030`. Core `src/maru/source/veir-ir.l` remains byte-identical to v0.0029 (checked by gate). New functionality is appended to optional runtime library `src/maru/source/veir-meta.l`; targeted runtime gate, no compiler-image/self-host rebuild claim.

## Added

- **Declarative rewrite-rule registry**: `define-veir-rule` macro -> `vm-rule-put`, `vm-rule-list`, `vm-rule-lookup`; registered rules: `add-zero` (`arith.addi`, zero_side), `mul-one` (`arith.muli`, one_side), `mul-zero` (`arith.muli`, zero_result), `sub-self` (`arith.subi`, self_zero).
- **Rewrite pass**: `vm-rewrite-functions` resolves SSA operands through replacements, tracks constants, emits rewrite certificate entries `(rewrite result rule replacement op a b const-id const-val)`; identity rewrites remove the op and redirect uses, constant-result rewrites replace with a folded constant op.
- **Certified rewrite+branch fold**: `vm-cert-rewrite-fold` runs rewrite pass, records constant `cf.cond_br` branch certificates `(branch block cond-id cond-val target true-label false-label)`, calls core `veir-fold`, then verifies with independent `vm-verify-cert`: rule semantics/constant/replacement liveness/post-fold constant existence and post-fold `cf.br` target. Tampered rewrite/branch certificates are rejected.
- Tests: `tests/test_veir_meta_rules.l`; existing v0030 meta tests and v0029 core regression still pass.

## Gate `G-MARU-VEIR-META-0031`: 31/31 PASS

Command `./verify.sh`; manifest `f7a937e7bd585204e236fb1f66a7d4c3071861f8e1a39366457bd4ee06e3bdef`; suite `V0031-MARU-META-ALL-PASS`.

Observed markers:
- rewrite function: verify `irverify|ok|1|1|7`, run 0 before; `vm-cert-rewrite-fold` -> `4 4 0 cert-ok|4`; verify post `ok|1|1|5`, run 0; cert verify `cert-ok|4`; tamper `cert-error|bad_zero_side`.
- branch function: verify `ok|1|3|6`, run `(ok 222)`; certfold `1 0 1 cert-ok|1`; post verify `ok|1|2|4`; run `(ok 222)`; cert verify `cert-ok|1`; tamper `cert-error|bad_branch_cert:^bb0`.
- v0030 meta registry/builder/certfold markers and v0029 core markers unchanged; deterministic replay and manifest hashes pass.

## Limits

- Rule registry currently targets local arithmetic identities and constant branch folding; no general E-graph/equality saturation or arbitrary pattern DSL yet.
- Meta text parsing (`vm-parse-text` preprocessing) not added; meta ops/builder still lower programmatically before core verifier.
- Targeted runtime gate; full self-host/compiler-image rebuild is not part of this release claim.
