# maru_v0.0049 — alias type-checked materialization + mismatch rejection + zero-arg composed global/external frames

## Scope
- Base: `maru_v0.0048` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0048 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0048 vendors untouched.
- New tool: `tools/run_lean_alias_typecheck_0049.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0049/` = v0047 alias vendor + `Run.lean` alias type-checked materialization; patch `patches/lean_nano_llvm_alias_typecheck_0049.patch`.
- Gate `G-MARU-LEAN-ALIAS-TYPECHECK-0049`: **72/72 PASS**; suite `V0049-MARU-LEAN-ALIAS-TYPECHECK-ALL-PASS`; v0036–v0048 retained (v0048 gate transitively runs prior).

## Vendor delta
- `augmentAliases` now looks up `ParsedModule.aliasTypes` for each alias and clones the resolved target definition under the alias name only when declared alias type equals target definition `prototype.type`; entry lookup relies on materialized definitions only.
- v49 vendor differs from reference only in `Module.lean` (same as v47) + `Run.lean` (v49 differs from v47); build RC 0.
- Parser alias type check on full normalized IR: `ALIAS_TYPES types=2 sig_ok=true details=main:m_main.code:true,_start:m__start.code:true`.

## Alias valid + mismatch tests
- Valid alias chain entry/call-site: 2/2 RC0 `OK: ptr(as=0) 0x0`.
- Negative mismatch module `lean/alias_type_mismatch_0049.ll`: `@bad_alias = alias ptr (ptr), ptr @"m_platform/flush-streams.code"` (alias type ptr(ptr), target type ptr()) → run `--entry bad_alias` returns **RC2** `STATIC_ERROR: Function @bad_alias not found in module` (not materialized).

## Zero-arg composed actual function + external frame
- `@m_fatal-prologue.code()` extracted verbatim with dependency `@"m_platform/flush-streams.code"`, concrete global `@m_cstr130 = global i64 0`, stub `@maru_inlineasm_21` returning k ∈ {0,1,5,42}: **4/4 exact output k**.
- `@"m_posix/open.code"` extracted verbatim with stub `@maru_inlineasm_64` returning k ∈ {0,1,5,42}: **4/4 exact output k** (external args zero ptrs).
- Combined driver `out/maru_fatal_open_driver_0049.ll`: fatal(5) + open(42) checksum `5*1000 + 42 = 5042` → **`OK: i64 5042`** RC0.
- Total Lean CLI executions: **12** = 2 valid alias + 1 mismatch + 4 fatal + 4 open + 1 combined.

## Limits
- Alias type check is equality against target definition prototype type (no LLVM alias type coercion); external frames are bounded deterministic stubs; globals concrete.

## Files / manifests
- `out/lean_alias_typecheck_0049.json`, `out/lean_alias_typecheck_0049_report.txt`, `out/lean_alias_typecheck_0049_manifest.json`, `out/lean_alias_typecheck_0049_audit.json`, `out/maru_fatal_open_driver_0049.ll`, `lean/ParseAliasTypes0049.lean`, `lean/alias_chain_{entry,call}_0049.ll`, `lean/alias_type_mismatch_0049.ll`, `lean/env_fatal_0049/*.ll`, `lean/env_posix_open_0049/*.ll`, patch file.
- Root copies: `/research/maru_lean_alias_typecheck_0049_report.txt`, `/research/maru_lean_alias_typecheck_0049.json`.

## Verification
- `verify.sh` runs `tools/run_lean_alias_typecheck_0049.py`; that gate transitively invokes v0048, which re-runs v0047…v0036 retained gates. Runtime ~6m30s.
