# maru_v0.0045 — alias-resolved Lean CLI entry + explicit external-call stub environment

## Scope
- Base: `maru_v0.0044` frozen. Runtime/compiler/VeIR/PeQC files, v0.0011/v0.0014 certificates, v0.0037–v0.0044 tools/stable outputs, reference `/research/lean-nano-llvm`, unpatched `vendor/lean-nano-llvm`, and v0044 patched `vendor/lean-nano-llvm-alias-0044` untouched.
- New tool: `tools/run_lean_alias_entry_env_0045.py`.
- New patched vendor copy: `vendor/lean-nano-llvm-alias-0045/` = v0044 alias vendor + `LeanNanoLlvm/Run.lean` entry alias resolution; patch saved at `patches/lean_nano_llvm_alias_entry_0045.patch`.
- Gate `G-MARU-LEAN-ALIAS-ENV-0045`: **54/54 PASS**; suite `V0045-MARU-LEAN-ALIAS-ENV-ALL-PASS`; v0036–v0044 gates retained.

## Vendor delta
- v0045 vendor differs from reference `/research/lean-nano-llvm` only in:
  - `LeanNanoLlvm/AST/Parser/Module.lean` (v0044 alias record parsing), byte-identical to v0044 patched vendor's Module.lean;
  - `LeanNanoLlvm/Run.lean` (v0045 entry alias resolution: `--entry name` not found as definition → look up `ParsedModule.aliasRecords` and execute target definition).
- Reference/unpatched/v0044 alias vendor trees verified untouched (tree hashes equal base v0044); lake build RC 0.

## Alias-resolved CLI entry test
- Module `lean/alias_entry_0045.ll`: actual Maru function `@"m_platform/flush-streams.code"()` verbatim + `@main = alias ptr (), ptr @"m_platform/flush-streams.code"`.
- `lean-nano-llvm run --deterministic --entry main`:
  **RC 0, output `OK: ptr(as=0) 0x0`** — entry alias resolved to actual function and executed under verified interpreter.

## Explicit external-call stub environment
- Assumption: `external_call_stub_environment` — deterministic stub definitions replace external declarations; this models the external frame explicitly and is recorded, not hidden.
- 4 actual functions extracted verbatim, 4/4 per-case drivers RC 0 exact `OK: i64 <expected>`:
  - `@"m_platform/halt.code"` + stub `@maru_inlineasm_1` returns ptr 42 → **42**;
  - `@m_sock-send-p.code` + stub `@maru_inlineasm_77` returns ptr 20 → tagged `(20<<1)|1` = **41**;
  - `@"m_platform/diag-print-char.code"` + stub `@maru_inlineasm_0` returns ptr 999 (result ignored; reloads local alloca) → **77**;
  - `@"m_mb-index-free/evaluator-stub.code"` + void stub `@maru_index_free` no-op → **0**.
- Combined environment driver `out/maru_normalized_env_stub_driver_0045.ll` (4 actual functions + 4 stubs + main checksum `42*1000 + 41*100 + 77*10 + 0`):
  **RC 0, output `OK: i64 46870`**.
- Total Lean CLI interpreter executions: 6 = 1 alias-entry + 4 per-case + 1 combined.

## Verification
- `verify.sh` runs `tools/run_lean_alias_entry_env_0045.py`; that gate transitively invokes v0044, which re-runs v0043…v0036 retained gates. Full verification runtime ~5m40s.

## Limits
- Entry alias resolution is one-level lookup; aliases are not resolved as callable symbols in module execution generally. External stubs are deterministic environment assumptions; host syscall/I/O semantics are not modeled.

## Files / manifests
- `out/lean_alias_entry_env_0045.json`, `out/lean_alias_entry_env_0045_report.txt`, `out/lean_alias_entry_env_0045_manifest.json`, `out/lean_alias_entry_env_0045_audit.json`, `out/maru_normalized_env_stub_driver_0045.ll`, `lean/alias_entry_0045.ll`, `lean/env_funcs_0045/*.ll`, `patches/lean_nano_llvm_alias_entry_0045.patch`.
- Root copies: `/research/maru_lean_alias_entry_env_0045_report.txt`, `/research/maru_lean_alias_entry_env_0045.json`.

## Next step
- Generalize alias resolution for call sites/alias chains and add nondeterministic external-call frame models (return/memory assumptions) so functions depending on external calls can be verified under explicit preconditions rather than fixed stubs.
