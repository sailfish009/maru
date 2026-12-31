# maru_v0.0065 — global linkage/visibility parse/link/export policy + arbitrary-write-list `MemoryState.IsRefinedBy` theorems

## Scope
- Base: `maru_v0.0064` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0064 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0064 vendors untouched.
- New tool: `tools/run_lean_global_visibility_writes_0065.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0065/` = v0064 vendor + GlobalVariable linkage/visibility + export/link checks; patch `patches/lean_nano_llvm_global_visibility_0065.patch`.
- Gate `G-MARU-LEAN-GLOBAL-VISIBILITY-WRITES-0065`: **133/133 PASS** (after script patch-check string fix; see accounting note); suite `V0065-MARU-LEAN-GLOBAL-VISIBILITY-WRITES-ALL-PASS`; v0036–v0064 retained.

## Vendor delta: global linkage/visibility
- `AST.lean`: `GlobalVariable` gains `linkage : String := "external"`, `visibility : String := "default"`.
- `Parser/Module.lean`: global entities record `aliLinkage`/`aliVisibility` captured by `takeLinkageVis`.
- `Run.lean`:
  - `exportTable` globals use `exportName` with global linkage/visibility (shared protected → `!np`, hidden/internal/private omitted; static hidden/protected included).
  - `mergeLinkedModules` checks linked module globals: internal/private linkage → `LINK_ERROR: global @name is not exported (linkage internal|private)` RC4; shared hidden visibility → `LINK_ERROR: global @name is not exported (visibility hidden)` RC4; protected allowed non-preemptible.
- v65 vendor diff vs reference is `AST.lean` + `Module.lean` + `Run.lean` (all 3 differ v64); build RC0.

## Parser/CLI results
- Parser script: `GLOBAL_LINKVIS g_hid:external:hidden,g_prot:external:protected,g_int:internal:default,g_priv:private:default,g_pub:external:default`.
- Full normalized IR still parses: `FULL_PARSE_OK entities=3516 definitions=509 declarations=191 globals=2816 aliases=2 alias_types=2 tokens=344639`.
- Export/policy cases 4/4:
  - single shared → `EXPORTS defs=pub aliases=a_pub globals=g_prot!np,g_pub`
  - single static → `EXPORTS defs=pub aliases=a_pub globals=g_hid,g_prot,g_pub`
  - linked shared protected global B + A → `EXPORTS defs=pub_main aliases=- globals=g_prot!np`
  - linked shared hidden global B + A → **RC4 `LINK_ERROR: global @g_hid is not exported (visibility hidden)`**
- Total Lean CLI executions: **4**.

## Arbitrary-write-list Lean Semantics theorems (`lean/MaruSemanticsWrites0065.lean`)
- Defines `applyWrites : MemoryState → List (AllocId × Nat × Array MemByte) → MemoryState`.
- Retains v0064's 8 theorems and adds:
  - `writes_outside_refines`: for a list of writes with all `aid ∉ callerIds`, preserves `MemoryState.IsRefinedBy MemoryInjection.id callerIds mem (applyWrites mem writes)` by induction using `MemoryState.IsRefinedBy.trans` and `simpa [MemoryInjection.comp, applyWrites]`.
  - `halted_writes_outside_refines`: lifts arbitrary-write list to `Config.IsRefinedBy` halted.
  - `trace_pass_writes_outside_refines`: combines `Trace.IsRefinedBy.refl tr` with halted arbitrary-write `Config.IsRefinedBy`.
- 11/11 compile RC0; axioms subset `{propext, Classical.choice, Quot.sound}` standard; no `sorryAx`/`Lean.ofReduceBool`/`trustCompiler`.

## Accounting note
- Initial gate check searched patch text for `GlobalVariable` literally; diff hunk had only added fields/context lines, so check failed despite correct patch. Fixed check to search `Global linkage keyword`; no code/measurement change.

## Limits
- Global linkage/visibility policy is link-time static/shared symbol classification; not full ELF dynamic linker. Arbitrary-write theorems cover halted configs/reflexive trace with writes outside callerIds; full trace-generating program transformation pass obligations remain open.

## Files / manifests
- `out/lean_global_visibility_writes_0065.json`, `out/lean_global_visibility_writes_0065_report.txt`, `out/lean_global_visibility_writes_0065_manifest.json`, `out/lean_global_visibility_writes_0065_audit.json`, `lean/ParseGlobalLinkage0065.lean`, `lean/MaruSemanticsWrites0065.lean`, `lean/global_visibility_writes_0065/*.ll`, patch file.
- Root copies: `/research/maru_lean_global_visibility_writes_0065_report.txt`, `/research/maru_lean_global_visibility_writes_0065.json`.

## Verification
- `verify.sh` runs `tools/run_lean_global_visibility_writes_0065.py`; that gate transitively invokes v0064, which re-runs v0063…v0036 retained gates. Runtime ~7m40s.
