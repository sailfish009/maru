# maru v0.0033 — VeIR meta fuel/cycle guard, typed certificates, core-verify enforcement

Base `maru_v0.0032`; reference untouched; core `veir-ir.l` byte-identical to v0.0029. New functionality in `src/maru/source/veir-meta.l`.

## Added

- **Rewrite fuel/cycle guard**: `vm-rewrite-functions-fuel (fns fuel)` iterates rewrite passes up to fuel, stops at structural fixed point, detects repeated IR snapshots (`cycle_detected`), reports `fuel_exhausted`; `vm-rewrite-functions` wrapper uses fuel=16.
- **Typed rewrite certificates**: rewrite certificates include result type; `vm-id-type` and `vm-fn-has-const-typed` verify replacement/constant type matches original op result type; mismatch returns `bad_type_cert`.
- **Core verifier enforcement**: `vm-cert-rewrite-fold` and `vm-cert-verify-all` call core `veir-verify` after transform and require `irverify|ok`; otherwise `cert-error|core_verify_failed`.
- New tests `tests/test_veir_meta3.l`.

## Gate `G-MARU-VEIR-META-0033`: 40/40 PASS

Command `./verify.sh`; manifest `e6196e039dca9c4019481d8635bd0674541847a6ed351ba73e49c1367197a9b7`; suite `V0033-MARU-META-ALL-PASS`. Also rebuilt runtime/maru-socket and self-host fixed point generation 2 PASS (`out/selfhost_0033.log`).

Observed markers:
- `fuel0` -> pass 0 / `fuel_exhausted` and IR unchanged; normal rewrite converges (`8conv|2|` = pass 2, no error);
- rewrite fold -> `(vm-cert-rewrite-fold 1 1 0 cert-ok|1)`; core verify true; typed tamper -> `cert-error|bad_type_cert`; run x=5 -> 5.
- v0032 meta parser/trusted/fresh/builder/transaction + `sz` regression, v0031 rule/branch, v0030 certfold, v0029 core all pass; deterministic/manifest hashes pass.

## Interpretation/limits

Fuel exhaustion, structural cycle detection, result-type certificate checking, and core verifier admission are now explicit in the meta layer. Remaining gaps: arbitrary user-defined rewrite pattern schema (currently trusted named arithmetic rules), full proof-term/dominance reconstruction, DLM proof pipeline large-scale use of meta rewrite certificates.
