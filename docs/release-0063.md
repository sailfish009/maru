# maru_v0.0063 — static/shared exported-symbol table + trace-level `Config.IsRefinedBy` pass-obligation theorem

## Scope
- Base: `maru_v0.0062` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0062 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0062 vendors untouched.
- New tool: `tools/run_lean_export_trace_pass_0063.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0063/` = v0062 vendor + Run.lean `--exports` export table; patch `patches/lean_nano_llvm_export_table_0063.patch`.
- Gate `G-MARU-LEAN-EXPORT-TRACE-PASS-0063`: **123/123 PASS** (after linked export test module fix; see accounting note); suite `V0063-MARU-LEAN-EXPORT-TRACE-PASS-ALL-PASS`; v0036–v0062 retained.

## Exported-symbol table (`--exports`)
- `Options.exports : Bool := false`; flag `--exports`; `exportedSymbols mode top` filters definitions:
  - excludes linkage `internal`/`private` always;
  - shared mode additionally excludes visibility `hidden`/`protected`;
  - static mode includes hidden/protected definitions;
  - prints `EXPORTS name1,name2,...` in entity order and exits 0 before augmentation/execution.
- v63 vendor diff vs reference remains `AST.lean` + `Module.lean` + `Run.lean` (Run differs v62, AST/Module same); build RC0.

## Export table cases (4/4 final)
- Single module definitions source order hidden hid, protected prot, internal intl, private priv, default pub:
  - shared → `EXPORTS pub`;
  - static → `EXPORTS hid,prot,pub`.
- Linked modules (A defines default pub_main; B defines hidden hid_b):
  - shared `--exports --link B A` → `EXPORTS pub_main`;
  - static `--exports --link B A` → `EXPORTS pub_main,hid_b`.
- Total Lean CLI executions: **4**.

## Trace-level pass-obligation theorem (`lean/MaruSemanticsTracePass0063.lean`)
- Imports `LeanNanoLlvm.Semantics`, `Refinement.Memory`, `Refinement.Refinement`, `Refinement.Trace`.
- Retains v0062's 5 theorems and adds:
  - `trace_pass_write_outside_refines`: for `aid ∉ callerIds`, arbitrary trace `tr`, refined returns:
    `Trace.IsRefinedBy MemoryInjection.id tr tr ∧ Config.IsRefinedBy callerIds (.halted retX mem) (.halted retY (mem.writeObjectBytes aid offset bs))`.
- 6/6 compile RC0; axioms subset `{propext, Classical.choice, Quot.sound}` (standard); no `sorryAx`/`Lean.ofReduceBool`/`trustCompiler`.

## Accounting note
- Initial linked shared export case failed because test module A included a declaration of `@hid_b`, which shared link visibility policy correctly rejected as an unexported hidden definition satisfying a cross-module declaration. Test A module corrected to define only default `pub_main`; shared export table then prints only `pub_main`. Measurement semantics of export table unchanged.

## Limits
- Export table is a link-time static/shared symbol list from parsed definition linkage/visibility (not full ELF dynamic symbol table/preemption semantics). Trace theorem combines trace reflexivity with halted configuration write-outside refinement; full trace-generating program pass refinement remains open.

## Files / manifests
- `out/lean_export_trace_pass_0063.json`, `out/lean_export_trace_pass_0063_report.txt`, `out/lean_export_trace_pass_0063_manifest.json`, `out/lean_export_trace_pass_0063_audit.json`, `lean/MaruSemanticsTracePass0063.lean`, `lean/export_trace_pass_0063/*.ll`, patch file.
- Root copies: `/research/maru_lean_export_trace_pass_0063_report.txt`, `/research/maru_lean_export_trace_pass_0063.json`.

## Verification
- `verify.sh` runs `tools/run_lean_export_trace_pass_0063.py`; that gate transitively invokes v0062, which re-runs v0061…v0036 retained gates. Runtime ~7m36s.
