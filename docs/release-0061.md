# maru_v0.0061 — declaration-side link visibility/linkage policy + `MemoryState.IsRefinedBy` framed-memory theorem

## Scope
- Base: `maru_v0.0060` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0060 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0060 vendors untouched.
- New tool: `tools/run_lean_link_decl_visibility_0061.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0061/` = v0060 vendor + Run.lean declaration-side linkage/visibility checks; patch `patches/lean_nano_llvm_decl_visibility_0061.patch`.
- Gate `G-MARU-LEAN-LINK-DECL-VISIBILITY-0061`: **117/117 PASS**; suite `V0061-MARU-LEAN-LINK-DECL-VISIBILITY-ALL-PASS`; v0036–v0060 retained.

## Vendor delta: declaration-side export policy
- `checkLinkSignatures` now also checks declaration attributes when matched cross-module:
  - declaration linkage `internal`/`private` → `LINK_ERROR: declaration @name is not exported (linkage internal|private)` RC4 (any mode);
  - `shared` mode declaration visibility `hidden`/`protected` → `LINK_ERROR: declaration @name is not exported (visibility hidden|protected)` RC4;
  - `static` mode hidden/protected declarations remain linkable; default declarations link normally; definition-side policies from v0059/v0060 retained.
- v61 vendor diff vs reference remains `AST.lean` + `Module.lean` + `Run.lean` (Run differs v60; AST/Module same); build RC0.

## Parser declaration linkage/visibility
- Parser script output: `DECL_LINKVIS di:internal:default,dh:external:hidden,dp:external:protected`.

## CLI cases (4/4)
- static hidden declaration B + default definition/main C → **42** (1/1).
- shared hidden declaration B + C → **RC4 `LINK_ERROR: declaration @ext is not exported (visibility hidden)`**.
- internal declaration B + C (`static`) → **RC4 `LINK_ERROR: declaration @ext is not exported (linkage internal)`**.
- shared default declaration B + C → **42** (1/1).
- Total Lean CLI executions: **4**.

## Actual Lean Semantics framed-memory refinement theorem (`lean/MaruSemanticsRefines0061.lean`)
- Imports `LeanNanoLlvm.Semantics` + `LeanNanoLlvm.Refinement.Memory`.
- Proves `writeObjectBytes_refines_outside`:
  for `aid ∉ callerIds`, `MemoryState.IsRefinedBy MemoryInjection.id callerIds mem (mem.writeObjectBytes aid offset bs)`.
  Proof uses `MemoryState.objects_get?_writeObjectBytes_ne` + `MemoryState.IsRefinedBy.refl`.
- Retains `writeObjectBytes_outside_lookup`, `writeObjectBytes_preserves_allocator_meta`, `writeObjectBytes_wf`.
- 4/4 compile RC0; axioms `{propext, Quot.sound}` only (standard); no `sorryAx`/`Lean.ofReduceBool`/`trustCompiler`.

## Limits
- Declaration link policy covers parsed declaration linkage/visibility fields; alias visibility attributes are not parsed. Refinement theorem covers `writeObjectBytes` writes outside callerIds preserving `MemoryState.IsRefinedBy`; not full IR refinement or writes to caller-owned objects.

## Files / manifests
- `out/lean_link_decl_visibility_0061.json`, `out/lean_link_decl_visibility_0061_report.txt`, `out/lean_link_decl_visibility_0061_manifest.json`, `out/lean_link_decl_visibility_0061_audit.json`, `lean/ParseDeclLinkage0061.lean`, `lean/MaruSemanticsRefines0061.lean`, `lean/link_decl_visibility_0061/*.ll`, patch file.
- Root copies: `/research/maru_lean_link_decl_visibility_0061_report.txt`, `/research/maru_lean_link_decl_visibility_0061.json`.

## Verification
- `verify.sh` runs `tools/run_lean_link_decl_visibility_0061.py`; that gate transitively invokes v0060, which re-runs v0059…v0036 retained gates. Runtime ~7m25s.
