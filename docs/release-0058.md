# maru_v0.0058 — link declaration/signature compatibility policy + quantified external-frame precondition Lean theorems

## Scope
- Base: `maru_v0.0057` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0057 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0057 vendors untouched.
- New tool: `tools/run_lean_link_policy_frame_theorem_0058.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0058/` = v0057 vendor + Run.lean `checkLinkSignatures`; patch `patches/lean_nano_llvm_link_signature_policy_0058.patch`.
- Gate `G-MARU-LEAN-LINK-POLICY-FRAME-THEOREM-0058`: **106/106 PASS**; suite `V0058-MARU-LEAN-LINK-POLICY-FRAME-THEOREM-ALL-PASS`; v0036–v0057 retained.

## Vendor link signature policy
- `checkLinkSignatures`:
  - same function declared in two linked modules with different types → `LINK_ERROR: conflicting declaration @name` RC4;
  - definition type differs from declaration type of same name across modules → `LINK_ERROR: definition/declaration signature mismatch @name` RC4;
  - matching declaration+definition allowed; duplicate definition, alias target/type conflicts and identical alias dedup retained.
- v58 vendor diff vs reference remains `Module.lean` + `Run.lean`; Run differs v57, Module same; build RC0.

## Quantified external-frame Lean theorems (`lean/MaruFrameModel0058.lean`)
- `ExtFrameAction := noWrite | write (value : Nat)`; `diagFrameModel input extReturn action` = input for noWrite, value for write.
- 3 theorems compile RC0, **no axioms at all** (`does not depend on any axioms`):
  - `diag_no_write_ignores_ext_return (input extReturn) : model input extReturn .noWrite = input`;
  - `diag_write_returns_written_value (input extReturn w) : model input extReturn (.write w) = w`;
  - `diag_result_independent_of_ext_return (input extReturn1 extReturn2 action) : model input extReturn1 action = model input extReturn2 action`.
- These quantify over all Nat external returns and frame actions in the abstract frame model; actual linked diag IR execution evidence remains the bounded memory matrix in v0057.

## CLI link policy / frame cases
- Positive matching declaration+definition linked: A declare `ptr @ext(ptr)`+alias+main, B define `@ext` returns42 → **42** (1/1 exact).
- Negative conflicting declaration: B `declare ptr @ext(ptr)`, C `declare ptr @ext()` → **RC4 `LINK_ERROR: conflicting declaration @ext`**.
- Negative signature mismatch: B `declare ptr @ext()`, C `define ptr @ext(ptr)` → **RC4 `LINK_ERROR: definition/declaration signature mismatch @ext`**.
- Linked actual diag frame positive after policy: B actual diag body + stub write0 → **0**; write555 → **555** (2/2 exact).
- Total Lean CLI executions: **5** = 1 matching + 2 negative + 2 linked diag frames (plus 1 theorem compile).

## Accounting note
- First run parsed axioms as empty because `#print axioms` emits "does not depend on any axioms"; parser fixed to treat this as empty axiom set; theorem compile/behavior unchanged.

## Limits
- Link policy covers declaration type compatibility and definition/declaration signature compatibility; no explicit linkage/visibility attributes parsed. Frame theorems are an abstract Nat model of noWrite/write actions and return independence, not full LLVM IR refinement proofs.

## Files / manifests
- `out/lean_link_policy_frame_theorem_0058.json`, `out/lean_link_policy_frame_theorem_0058_report.txt`, `out/lean_link_policy_frame_theorem_0058_manifest.json`, `out/lean_link_policy_frame_theorem_0058_audit.json`, `lean/MaruFrameModel0058.lean`, `lean/link_policy_frame_0058/*.ll`, patch file.
- Root copies: `/research/maru_lean_link_policy_frame_theorem_0058_report.txt`, `/research/maru_lean_link_policy_frame_theorem_0058.json`.

## Verification
- `verify.sh` runs `tools/run_lean_link_policy_frame_theorem_0058.py`; that gate transitively invokes v0057, which re-runs v0056…v0036 retained gates. Runtime ~7m.
