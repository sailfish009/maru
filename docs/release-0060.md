# maru_v0.0060 — link visibility shared/static policy + actual Lean Semantics framed-memory AgreesOutsideMem theorems

## Scope
- Base: `maru_v0.0059` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0059 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0059 vendors untouched.
- New tool: `tools/run_lean_link_visibility_semantics_0060.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0060/` = v0059 vendor + Run.lean `--link-visibility` policy; patch `patches/lean_nano_llvm_link_visibility_policy_0060.patch`.
- Gate `G-MARU-LEAN-LINK-VISIBILITY-SEMANTICS-0060`: **113/113 PASS**; suite `V0060-MARU-LEAN-LINK-VISIBILITY-SEMANTICS-ALL-PASS`; v0036–v0059 retained.

## Vendor delta: `--link-visibility`
- `Options.linkVisibility : String := "static"`; `--link-visibility=shared|static` accepted (invalid value errors).
- `checkLinkSignatures` mode parameter:
  - linkage internal/private definitions always rejected as not exported across linked modules;
  - mode `shared`: definition visibility `hidden` or `protected` matching a declaration/definition in another linked module rejected with `LINK_ERROR: definition @name is not exported (visibility hidden|protected)` RC4;
  - mode `static` (default): hidden/protected definitions remain linkable (v0059 behavior); default visibility links in both modes.
- v60 vendor diff vs reference remains `AST.lean` + `Module.lean` + `Run.lean` (Run differs v59, AST/Module same); build RC0.

## Parser linkage/visibility
- Parser script output: `LINKVIS f:internal:default,g:external:hidden,h:private:default,p:external:protected` (protected now verified).

## CLI visibility-mode cases (5/5)
- static hidden B+A → **42** (`--link-visibility=static`).
- shared hidden B+A → **RC4 `LINK_ERROR: definition @ext is not exported (visibility hidden)`**.
- shared protected B+A → **RC4 `... (visibility protected)`**.
- shared default B+A → **42**.
- shared internal B+A → **RC4 `... (linkage internal)`**.
- Total Lean CLI executions: **5**.

## Actual Lean Semantics framed-memory theorems (`lean/MaruSemanticsFrame0060.lean`)
- Imports `LeanNanoLlvm.Semantics` and proves against actual `MemoryState`:
  - `writeObjectBytes_outside_lookup`: for `aid ≠ id`, object lookup of `id` after `writeObjectBytes aid offset bs` equals before (uses `MemoryState.objects_get?_writeObjectBytes_ne`);
  - `writeObjectBytes_preserves_allocator_meta`: `nextAllocId`, `nextAddr`, `usedMem` preserved by `writeObjectBytes`;
  - `writeObjectBytes_wf`: `MemoryState.WellFormed` preserved via `MemoryState.writeObjectBytes_preserves_wf`.
- 3/3 compile RC0; axioms: `propext`, `Quot.sound` only (standard); no `sorryAx`/`Lean.ofReduceBool`/`trustCompiler`.
- These connect the abstract `AgreesOutsideMem` frame notion to actual Lean Semantics memory state object-lookup/metadata/wf behavior.

## Limits
- `protected`/`hidden` shared-mode policy is link-time export gating in our runner, not full ELF symbol preemption/shared library runtime semantics. Semantics theorems cover `writeObjectBytes` outside lookup/metadata/wf, not full IR refinement or all memory operations.

## Files / manifests
- `out/lean_link_visibility_semantics_0060.json`, `out/lean_link_visibility_semantics_0060_report.txt`, `out/lean_link_visibility_semantics_0060_manifest.json`, `out/lean_link_visibility_semantics_0060_audit.json`, `lean/ParseLinkageVisibility0060.lean`, `lean/MaruSemanticsFrame0060.lean`, `lean/link_visibility_semantics_0060/*.ll`, patch file.
- Root copies: `/research/maru_lean_link_visibility_semantics_0060_report.txt`, `/research/maru_lean_link_visibility_semantics_0060.json`.

## Verification
- `verify.sh` runs `tools/run_lean_link_visibility_semantics_0060.py`; that gate transitively invokes v0059, which re-runs v0058…v0036 retained gates. Runtime ~7m23s.
