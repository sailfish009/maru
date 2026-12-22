# maru v0.0007 — compiler-source lowering audit and duplicate cleanup

Base: maru_v0.0006. Focus shifted from the socket runtime image to the Maru
compiler's low-level implementation (`src/maru/source/compiler/*.l`, `boot.l`,
`bootstrapping/*`, `tools-for-build/*`).

## Change
- `src/maru/source/compiler/emit-llvm.l`: removed the duplicate adjacent
  `%const-true?` definition (now one definition).
- `tools/audit_compiler_lowering.py`: static compiler-source audit:
  - parses top-level define forms with a parenthesis/string/comment scanner;
  - reports same-name overrides and exact-body duplicates separately (the
    intent is to distinguish deliberate cross-env/redefinition overrides from
    accidental duplicate definitions);
  - counts lowering constructs (`ptrtoint`, `inttoptr`, `bitcast`, hand-written
    print/println IR, TODO/FIXME/KLUDGE, `has-stack-addr`) and records candidate
    improvement directions in `out/compiler_audit.json`;
  - `--selftest` verifies duplicate detection is non-vacuous.
- `verify.sh`: `G-COMPILER-AUDIT` gate; marker `V0007-MARU-ALL-PASS`.

## Recorded audit
- 10 compiler/bootstrapping/tooling files scanned.
- 221 unique definitions; 7 same-name overrides across files/expansion phases
  (recorded as informational; not automatically defects); **0 exact-body
  duplicate definitions**; `%const-true?` definition count = 1.
- `emit-llvm.l`: 1737 lines, 13 `ptrtoint` mentions, 17 `bitcast` mentions,
  146 hand `print`/`println` IR-emission calls; 48 TODO/FIXME/KLUDGE across
  scanned files; 3 `has-stack-addr` mentions.

## Improvement candidates (measured patterns / hypotheses, not proven defects)
- SSA-wide word/oop alias tracking beyond the local `*word-alias*` table.
- Typed-pointer `bitcast` elimination / opaque pointer canonicalization.
- Per-call escape analysis for tailcall marking instead of whole-function
  `has-stack-addr` bailout.
- Structured object/constant emitter instead of hand `print` IR in
  `emit-objects-llvm.l`.
- Proof obligations for FFI casts, stack alignment, GC roots and ABI.
- Compiler-only structured IR provenance (the currently built
  `runtime/maru-socket.ll` contains runtime/eval functions; compiler modules
  are embedded/evaluated in the compiler-source image, so a compiler-only IR
  extraction/build path is needed before claiming whole-compiler IR coverage).

## Verification
- `bash verify.sh` -> `V0007-MARU-ALL-PASS` (45 gates + G-COMPILER-AUDIT).
- `bash tools/selfhost_fixedpoint.sh` -> generation 2 fixed point.
- `bash verify_all.sh` -> `V0007-ALL-SUITES-PASS`.
