# maru_v0.0059 — parser linkage/visibility + link export policy + abstract framed-memory theorems

## Scope
- Base: `maru_v0.0058` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0058 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0058 vendors untouched.
- New tool: `tools/run_lean_link_visibility_frame_0059.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0059/` = v0058 vendor + `AST.lean` Declaration linkage/visibility fields + `Parser/Module.lean` `takeLinkageVis` + `Run.lean` visibility export check; combined patch `patches/lean_nano_llvm_link_visibility_0059.patch`.
- Gate `G-MARU-LEAN-LINK-VISIBILITY-0059`: **111/111 PASS** (after theorem field fix; see accounting note); suite `V0059-MARU-LEAN-LINK-VISIBILITY-ALL-PASS`; v0036–v0058 retained.

## Parser linkage/visibility + link export policy
- `Declaration` adds `linkage : String := "external"`, `visibility : String := "default"`; `parseFnHeader` calls `takeLinkageVis` around calling conv to capture tokens.
- Parser script output: `LINKVIS f:internal:default,g:external:hidden,h:private:default`; full normalized IR still parses with `entities=3516 definitions=509 declarations=191 globals=2816 aliases=2 alias_types=2 tokens=344639`.
- `checkLinkSignatures` in Run.lean rejects cross-module matches where a definition has linkage `internal` or `private`:
  - `LINK_ERROR: definition @ext is not exported (linkage internal)` / `(linkage private)` RC4.
  - external/default and `hidden` visibility definitions link as before; existing duplicate-definition, declaration/signature mismatch, alias conflict checks retained.
- v59 vendor diff vs reference is `AST.lean` + `Module.lean` + `Run.lean` (all 3 differ from v58); build RC0.

## CLI cases (6/6)
- Direct internal module `define internal ptr @ext(ptr)` + main → **42**.
- Direct private module `define private ptr @ext(ptr)` + main → **43**.
- Linked internal definition B + external declaration/alias/main A → **RC4 `LINK_ERROR: definition @ext is not exported (linkage internal)`**.
- Linked private definition B + A → **RC4 `LINK_ERROR: definition @ext is not exported (linkage private)`**.
- Linked external default definition B + A → **42**.
- Linked hidden visibility definition B + A → **42**.
- Total Lean CLI executions: **6**.

## Abstract framed-memory Lean theorems (`lean/MaruFrameAgree0059.lean`)
- `FrameMem` with `localMem`/`outside`, `ExtFrameAction` noWrite/write w; `frameWrite` updates `localMem` only; `frameDiag` returns updated memory and result.
- 6 theorems compile RC0, **no axioms** (`does not depend on any axioms`):
  - `frameWrite_agrees_outside`
  - `frameDiag_noWrite_local_preserved`
  - `frameDiag_write_local_equals_w`
  - `frameDiag_outside_preserved`
  - `frameDiag_result_noWrite`
  - `frameDiag_result_write`
- Scope: abstract Nat frame model of `AgreesOutsideMem` and write-result behavior, not full Lean IR refinement.

## Prereg deviation / accounting
- Prereg named FrameMem field `local`; Lean reserves `local` as a keyword, so implementation/theorems use `localMem` (equivalent). Disclosed in audit `prereg_deviations`.
- Initial theorem file failed to compile due reserved field name; fixed and verified all 6 theorems zero-axiom; no CLI measurement change.

## Files / manifests
- `out/lean_link_visibility_frame_0059.json`, `out/lean_link_visibility_frame_0059_report.txt`, `out/lean_link_visibility_frame_0059_manifest.json`, `out/lean_link_visibility_frame_0059_audit.json`, `lean/ParseLinkageVisibility0059.lean`, `lean/MaruFrameAgree0059.lean`, `lean/link_visibility_frame_0059/*.ll`, patch files.
- Root copies: `/research/maru_lean_link_visibility_frame_0059_report.txt`, `/research/maru_lean_link_visibility_frame_0059.json`.

## Verification
- `verify.sh` runs `tools/run_lean_link_visibility_frame_0059.py`; that gate transitively invokes v0058, which re-runs v0057…v0036 retained gates. Runtime ~7m.
