# maru v0.0030 — VeIR metaprogramming layer (op registry, builder/lowering, pass manager, certified fold)

Base: `maru_v0.0029`; reference untouched. Core `src/maru/source/veir-ir.l` is byte-identical to v0.0029 (checked in gate). New optional runtime library: `src/maru/source/veir-meta.l`, loaded last in `channel.lst`.

## What was added

- **Declarative op registry**: `define-veir-op` macro -> `vm-register-op` (name, arity, lowering kind); tested with `meta.inc` (lowered to constant 1 + `arith.addi`) and `meta.double` (lowered to `arith.addi x,x`). Reflection: `vm-op-list`, `vm-op-count`, `vm-op-lookup`.
- **Programmatic IR builder**: `vm-op-const`, `vm-op-bin`, `vm-op-meta`, `vm-mk-block`, `vm-build-fn`, `vm-install-functions`; `vm-lower-install` lowers registered meta ops to trusted core VeIR ops and rejects unknown meta ops with `unknown_op:<name>`.
- **Pass registry/pipeline**: `define-veir-pass` macro -> `vm-register-pass`, `vm-run-pass`, `vm-run-pipeline` supporting `fold` and `certfold`.
- **Certified fold**: `vm-cert-fold` collects rewrite certificates `(res, op, a, b, result)`, runs core `veir-fold`, and `vm-verify-fold-cert` independently recomputes each certificate and checks the folded constant exists. Tampering a certificate returns `cert-error|cert_mismatch:...`.

## Gate `G-MARU-VEIR-META-0030`: 28/28 PASS

Command: `./verify.sh` (~targeted runtime gate; includes v0029 core regression). Manifest `2a1465e4b4be5ea09cdf667a685d38539541d90b81604dd9fdcdaa2ead879e8f`; suite `V0030-MARU-META-ALL-PASS`.

Verified observations:
- registry contains meta.double/meta.inc; builder lowering + verifier:
  - `meta_inc` verify `irverify|ok|1|1|3`, run(4)=`(ok 5)`;
  - `meta_double` verify ok, run(6)=`(ok 12)`;
  - `meta_cfold` verify `ok|1|1|9`, run(2)=72 before and after fold;
  - certified fold: `3` certificates, `cert-ok|3`, post-fold run 72; tampered cert rejected;
  - pass pipeline `fold` returns `irfold 0|1`;
  - unknown meta op lowering rejected; both meta test runs identical.
- Existing v0029 `test_veir_core.l` regression passes (loop verify/run/fold/branch/divub/bad signs).
- Manifest hashes verified.

## Scope/caveats

- This is a **targeted runtime-library experiment**: `veir-ir.l` and compiler-image build/self-host were not changed/rebuilt; full v0029 self-host fixed point is not claimed in this gate.
- Registered ops are **meta-level** ops lowered to core op sequences before verifier/runner; parser does not directly parse `meta.*` text syntax yet.
- Certified fold implements constant arithmetic rewrite certificates; not yet a general pattern-rewrite/equality-saturation certificate or branch certificate.
- Pass outputs remain uncertified for transforms beyond the tested fold certificate; trusted core verifier remains the admission gate.
