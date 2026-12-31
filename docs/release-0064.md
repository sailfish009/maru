# maru_v0.0064 — ELF-like protected export/preemption table + protected shared link + two-write pass theorem

## Scope
- Base: `maru_v0.0063` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0063 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0063 vendors untouched.
- New tool: `tools/run_lean_export_preemption_trace_0064.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0064/` = v0063 vendor + Run.lean protected visibility preemption/export table; patch `patches/lean_nano_llvm_export_preemption_0064.patch`.
- Gate `G-MARU-LEAN-EXPORT-PREEMPTION-PASS-0064`: **129/129 PASS**; suite `V0064-MARU-LEAN-EXPORT-PREEMPTION-PASS-ALL-PASS`; v0036–v0063 retained.

## Vendor delta: protected visibility + export table
- Shared mode link policy narrowed: `hidden` visibility rejected across modules; `protected` visibility definitions/declarations/aliases allowed (non-preemptible); linkage internal/private still rejected; static mode unchanged.
- `--exports` output changed to:
  `EXPORTS defs=<list> aliases=<list> globals=<list>` (entity order, `-` if empty).
  - shared: protected symbols suffixed `!np` (non-preemptible), default exported as `name`, hidden omitted, internal/private linkage omitted, aliases via aliasLinkageVis, globals from `.global` entities.
  - static: hidden/protected included with no `!np`, internal/private linkage omitted.
- v64 vendor diff vs reference remains `AST.lean` + `Module.lean` + `Run.lean` (Run differs v63, AST/Module same); build RC0.

## Export/preemption cases (5/5)
- Single module:
  - shared → `EXPORTS defs=prot!np,pub aliases=a_prot!np,a_pub globals=g`
  - static → `EXPORTS defs=hid,prot,pub aliases=a_hid,a_prot,a_pub globals=g`
- Linked shared protected definition B (`define protected ptr @ext`) + A declaration/main → **42**.
- Linked shared protected alias B (`@ap = protected alias ptr (ptr), ptr @ext`) + A main → **42**.
- Linked shared hidden definition B + A → **RC4 `LINK_ERROR: definition @ext is not exported (visibility hidden)`**.
- Total Lean CLI executions: **5**.

## Actual Lean Semantics two-write pass theorem (`lean/MaruSemanticsTwoWrites0064.lean`)
- Retains 6 v0063 theorems and adds:
  - `two_writes_outside_refines`: two `MemoryState.writeObjectBytes` calls with both `aid ∉ callerIds` preserve `MemoryState.IsRefinedBy MemoryInjection.id callerIds` via `MemoryState.IsRefinedBy.trans` with `simpa [MemoryInjection.comp]`.
  - `halted_two_writes_outside_refines`: lifts the two-write memory refinement to `Config.IsRefinedBy` for halted configurations.
- 8/8 compile RC0; axioms subset `{propext, Classical.choice, Quot.sound}` (standard); no `sorryAx`/`Lean.ofReduceBool`/`trustCompiler`.

## Limits
- Shared export table is link-time static/shared symbol classification (protected `!np` non-preemptible marker), not full ELF dynamic/symbol preemption runtime. Two-write theorem covers halted two-write outside callerIds; arbitrary program trace-transformation pass obligations remain open.

## Files / manifests
- `out/lean_export_preemption_trace_0064.json`, `out/lean_export_preemption_trace_0064_report.txt`, `out/lean_export_preemption_trace_0064_manifest.json`, `out/lean_export_preemption_trace_0064_audit.json`, `lean/MaruSemanticsTwoWrites0064.lean`, `lean/export_preemption_0064/*.ll`, patch file.
- Root copies: `/research/maru_lean_export_preemption_trace_0064_report.txt`, `/research/maru_lean_export_preemption_trace_0064.json`.

## Verification
- `verify.sh` runs `tools/run_lean_export_preemption_trace_0064.py`; that gate transitively invokes v0063, which re-runs v0062…v0036 retained gates. Runtime ~7m43s.
