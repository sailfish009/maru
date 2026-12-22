# maru v0.0011 — lean-mlir-inspired lowering certificates

Base: maru_v0.0010. Adds an explicit certificate layer for the two compiler
lowering changes (BRIF and LOGIC-NOT), borrowing four concepts from
`/research/lean-mlir`: refinement obligation, effect kind, explicit assumption
audit, and bounded semantics/counterexample checking.

## Added
- `data/compiler_lowering_certificates.json`:
  - certificate for `brif-opaque-null`: pure, old/new IR, typed abstract domain
    p∈0..15, observable branch-taken bit, explicit assumptions;
  - certificate for `logic-not-opaque-null`: pure, old/new IR, observable result
    `%oop` boolean word, explicit assumptions;
  - assumption registry + forbidden `sorry`/`unchecked-axiom`.
- `tools/check_lowering_certificates.py`:
  - bounded bitwidth-4 exhaustive check that old/new observable semantics agree;
  - effect purity and impure-op rejection;
  - assumption registry audit (unknown assumption rejected; no `sorry`);
  - source pattern presence check and certificate hashes;
  - `--selftest` tampered certificate rejection.
- `verify.sh`: `G-LOWERING-CERTIFICATES`; marker `V0011-MARU-ALL-PASS`.

## Recorded results
- `brif-opaque-null`: effect=pure, assumptions=4, hash=dd08d7879aa83884, errors=[]
- `logic-not-opaque-null`: effect=pure, assumptions=5, hash=fd76f9428fae04a2, errors=[]
- unregistered assumption rejected=True; source patterns present=True.
- `CERT-AUDIT PASS`; full `bash verify.sh` -> `V0011-MARU-ALL-PASS`;
  self-host fixed point generation 2; `verify_all.sh` ->
  `V0011-ALL-SUITES-PASS`.

## Honest limits
- The refinement model is an explicit bounded abstraction (bitwidth 4,
  pointer/null, no UB/poison in domain), not full LLVM semantics. Proofs are
  conditional on the listed assumptions; no world-truth claim.
- Only the two already-applied lowering rules are certified here. Extending
  this to NEG, typed-pointer memory ops, FFI/ABI, GC roots and the whole
  compiler IR remains future work.
