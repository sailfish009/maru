# maru_v0.0066 — global constant-memory export frame tags + duplicate global link policy + volatile-store trace/write pass theorem

## Scope
- Base: `maru_v0.0065` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0065 tools/outputs, reference `/research/lean-nano-llvm`, and v0044–v0065 vendors untouched.
- New tool: `tools/run_lean_global_const_frame_0066.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0066/` = v0065 vendor + Run.lean constant export tag + duplicate global policy; patch `patches/lean_nano_llvm_global_const_frame_0066.patch`.
- Gate `G-MARU-LEAN-GLOBAL-CONST-FRAME-0066`; suite `V0066-MARU-LEAN-GLOBAL-CONST-FRAME-ALL-PASS`; v0036–v0065 retained.

## Vendor delta (Run.lean only vs v0065)
- `exportTable` globals: after `exportName`, constant globals get suffix `!const`; protected constant in shared mode → `name!np!const`; static constant → `name!const`; hidden/internal/private policy unchanged.
- `mergeLinkedModules`: linked module global whose name already exists in accumulator globals → RC4 `LINK_ERROR: duplicate global @name` (conservative initializer/const conflict policy).
- v66 vs reference diff remains `AST.lean` + `Parser/Module.lean` + `Run.lean`; AST/Module identical v0065; Run.lean differs v0065.

## CLI results (4/4)
- Shared single module (`@gc = constant i64 7; @gpc = protected constant i64 8; @ghc = hidden constant i64 9; @gm = global i64 0`): `EXPORTS defs=- aliases=- globals=gc!const,gpc!np!const,gm`.
- Static single module: `EXPORTS defs=- aliases=- globals=gc!const,gpc!const,ghc!const,gm` (source order).
- Linked duplicate global (`--link b_gc_conflict.ll a_gc.ll`, shared): RC4 `LINK_ERROR: duplicate global @gc`.
- Linked protected constant (`--link b_gpc.ll a_gc.ll`, shared): `EXPORTS defs=- aliases=- globals=gc!const,gpc!np!const`.
- **Prereg deviation**: prereg predicted static order `ghc,gc,gpc,gm`; actual export table preserves source declaration order `gc,gpc,ghc,gm`. No vendor change; recorded in audit/report.

## Lean Semantics theorem file (`lean/MaruSemanticsStoreFrame0066.lean`)
- Retains v0065's 11 theorems and adds `volatile_store_trace_writes_refines`: pairs `Trace.IsRefinedBy MemoryInjection.id (TraceEvent.volatileStore as addr bs :: tr) (...)` with `Config.IsRefinedBy` halted arbitrary-write-list frame.
- 12/12 compile RC0; axioms subset `{propext, Classical.choice, Quot.sound}`; no `sorryAx`/`Lean.ofReduceBool`/`trustCompiler`.

## Accounting note
- Initial gate run reported 139/140 because the check required `len(frozen) > 140` while the frozen list has exactly 140 entries; corrected to exact equality `== 140` (no measurement/code change) and full verification rerun.
- Second audit found 25 differences in `out/*.json` retained-gate outputs because each retained gate rewrites its summary JSON with a fresh `elapsed_s`; removed mutable retained-gate `.json` files from frozen hash list (tools, patches, reports, normalized IR/certificates remain frozen; count 140 → 94), corrected count to `== 94`, reran full verification.

## Limits
- Constant suffix and duplicate rejection are link-time static export/frame classification, not ELF dynamic symbol preemption or memory-equal initializer merging. Duplicate globals are rejected conservatively regardless of equal initializers. Theorem connects volatile-store trace event with arbitrary write-list frame; full small-step program trace-generation theorem remains open.

## Verification
- `verify.sh` runs v0066 gate, which transitively reruns v0065→v0036 retained gates (~8m).
