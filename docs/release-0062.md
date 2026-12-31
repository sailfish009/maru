# maru_v0.0062 — alias linkage/visibility parsing + linked alias export policy + `Config.IsRefinedBy` pass-obligation theorem

## Scope
- Base: `maru_v0.0061` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0061 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0061 vendors untouched.
- New tool: `tools/run_lean_alias_visibility_refines_0062.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0062/` = v0061 vendor + parser alias linkage/visibility attrs + Run.lean linked alias export policy; patch `patches/lean_nano_llvm_alias_visibility_0062.patch`.
- Gate `G-MARU-LEAN-ALIAS-VISIBILITY-REFINES-0062`: **122/122 PASS**; suite `V0062-MARU-LEAN-ALIAS-VISIBILITY-REFINES-ALL-PASS`; v0036–v0061 retained.

## Parser alias linkage/visibility
- `ParsedModule.aliasLinkageVis : List (RawId × String × String)` records `(alias, linkage, visibility)` via `takeLinkageVis` before `alias`.
- Parser script: `ALIAS_LINKVIS ad:external:default,ai:internal:default,ah:external:hidden`.
- Full normalized IR still parses: `FULL_PARSE_OK entities=3516 definitions=509 declarations=191 globals=2816 aliases=2 alias_types=2 tokens=344639`.
- v62 vendor diff vs reference remains `AST.lean` + `Module.lean` + `Run.lean` (Module/Run differ v61, AST same); build RC0.

## Linked alias export policy
- `mergeLinkedModules` checks linked module alias attrs:
  - alias linkage `internal`/`private` → `LINK_ERROR: alias @name is not exported (linkage internal|private)` RC4;
  - shared mode alias visibility `hidden`/`protected` → `LINK_ERROR: alias @name is not exported (visibility hidden|protected)` RC4;
  - static mode hidden alias allowed; default alias allowed; aliasLinkageVis merged/deduped by alias name; existing definition/declaration/signature/alias conflicts retained.
- CLI cases 4/4:
  - static hidden linked alias B+A → **42**;
  - shared hidden linked alias B+A → **RC4 `LINK_ERROR: alias @ah is not exported (visibility hidden)`**;
  - internal linked alias B+A → **RC4 `LINK_ERROR: alias @ai is not exported (linkage internal)`**;
  - shared default linked alias B+A → **42**.
- Total Lean CLI executions: **4**.

## Actual Lean Semantics pass-obligation theorem (`lean/MaruSemanticsPassObligation0062.lean`)
- Imports `LeanNanoLlvm.Semantics`, `LeanNanoLlvm.Refinement.Memory`, `LeanNanoLlvm.Refinement.Refinement`.
- Retains outside lookup/meta/wf/refines theorems.
- New `halted_write_outside_refines`: for `aid ∉ callerIds` and refined return values, proves
  `Config.IsRefinedBy callerIds (.halted retX mem) (.halted retY (mem.writeObjectBytes aid offset bs))`
  using `Config.IsRefinedBy.of_halted` + `writeObjectBytes_refines_outside`.
- 5/5 compile RC0; axioms subset `{propext, Classical.choice, Quot.sound}` (standard); no `sorryAx`/`Lean.ofReduceBool`/`trustCompiler`.

## Limits
- Alias attr policy rejects non-exported linked module aliases conservatively; base module internal aliases are not restricted. `Config.IsRefinedBy` theorem covers halted write outside callerIds; full program pass refinement for arbitrary traces remains open.

## Files / manifests
- `out/lean_alias_visibility_refines_0062.json`, `out/lean_alias_visibility_refines_0062_report.txt`, `out/lean_alias_visibility_refines_0062_manifest.json`, `out/lean_alias_visibility_refines_0062_audit.json`, `lean/ParseAliasVisibility0062.lean`, `lean/MaruSemanticsPassObligation0062.lean`, `lean/alias_visibility_refines_0062/*.ll`, patch file.
- Root copies: `/research/maru_lean_alias_visibility_refines_0062_report.txt`, `/research/maru_lean_alias_visibility_refines_0062.json`.

## Verification
- `verify.sh` runs `tools/run_lean_alias_visibility_refines_0062.py`; that gate transitively invokes v0061, which re-runs v0060…v0036 retained gates. Runtime ~7m30s.
