# maru_v0.0044 — local Lean parser alias patch + callgraph/global-aware actual Maru functions

## Scope
- Base: `maru_v0.0043` frozen. Runtime/compiler/VeIR/PeQC files, v0.0011/v0.0014 certificates, v0.0037–v0.0043 tools/stable outputs, unpatched `vendor/lean-nano-llvm`, and reference `/research/lean-nano-llvm` untouched.
- New tool: `tools/run_lean_alias_callgraph_0044.py`.
- Local vendor patch: `vendor/lean-nano-llvm-alias-0044/LeanNanoLlvm/AST/Parser/Module.lean` + `patches/lean_nano_llvm_alias_0044.patch`.
- Gate `G-MARU-LEAN-ALIAS-CALLGRAPH-0044`: **51/51 PASS**; suite `V0044-MARU-LEAN-ALIAS-CALLGRAPH-ALL-PASS`; v0036–v0043 gates retained.

## Alias parser patch
- Patch adds `ParsedModule.aliasRecords : List (RawId × RawId)` and accepts top-level alias records `@name = [linkage] alias <ty>, <aliasee>` by scanning to the aliasee GlobalId; `TopLevelEntity` semantics unchanged.
- Reference tree untouched; unpatched `vendor/lean-nano-llvm` equals reference tree; patched copy differs only in `LeanNanoLlvm/AST/Parser/Module.lean`; lake build RC 0.
- Full `out/maru_socket_normalized_0039.ll` parse via patched Lean parser:
  `FULL_PARSE_OK entities=3516 definitions=509 declarations=191 globals=2816 aliases=2 tokens=344639 alias_pairs=main:m_main.code,_start:m__start.code`.
  This closes the v0.0042 alias parser gap (tokens include 21 alias-line tokens beyond alias-stripped 344618).

## Callgraph and global-aware actual Maru functions executed under Lean
- Extracted 8 new actual functions verbatim from normalized IR:
  `@m_second.code`, `@m_third.code`, `@m_caar.code`, `@m_cadr.code`, `@m_cdar.code`, `@m_cddr.code`, `@"m_posix/envp.code"`, `@"m_error-throw/evaluator-stub.code"`.
- Callgraph cases include dependency definitions verbatim: `m_car.code`/`m_cdr.code` per dependency map; total unique actual functions extracted (with deps) = 10.
- Global cases replace the specific external global stub with a concrete global initializer:
  `@"m_%envp" = global i64 42`, `@"m_*throw*" = global i64 0`.
- 8/8 per-case drivers RC 0 and exact `OK: i64 <expected>`:
  `second=99`, `third=77`, `caar=55`, `cadr=66`, `cdar=88`, `cddr=77`, `posix_envp=42`, `error_throw=1` (function stores 1 to `*throw*` and returns 0; wrapper loads global → 1).
- Full-module callgraph driver (`out/maru_socket_normalized_full_callgraph_driver_0044.ll`, alias-stripped normalized IR + `@main` calling all 6 callgraph functions with weighted checksum):
  **`OK: i64 107324877`** (RC 0); definitions 510 = 509 original + wrapper; 2 alias lines removed.
- Total Lean CLI interpreter executions: 9 = 8 per-case + 1 full-module; parser Lean execution 1.

## Prereg deviations (disclosed)
1. Parser patch is in `vendor/lean-nano-llvm-alias-0044/` (prereg phrased `vendor/lean-nano-llvm/`) so retained v0042/v0043 gates keep validating the unpatched vendored copy against reference; patched copy differs from reference only in `LeanNanoLlvm/AST/Parser/Module.lean`.
2. Full normalized IR token count is 344639 = alias-stripped baseline 344618 + 21 alias tokens; prereg expected 344618 while entity/function/declaration/global/alias counts are exact (3516/509/191/2816/2).
3. Prereg weighted checksum expression `99*1,000,000 + 77*100,000 + 55*10,000 + 66*1,000 + 88*100 + 77` equals **107,324,877** (prereg text typo 107,766,877); runner checks the exact sum of the stated expression.

## Files / manifests
- `out/lean_alias_callgraph_0044.json`, `out/lean_alias_callgraph_0044_report.txt`, `out/lean_alias_callgraph_0044_manifest.json`, `out/lean_alias_callgraph_0044_audit.json`, logs `out/lean_alias_parse_0044.log`, driver `out/maru_socket_normalized_full_callgraph_driver_0044.ll`, case drivers `lean/alias_funcs_0044/*.ll`, patch `patches/lean_nano_llvm_alias_0044.patch`.
- Root copies: `/research/maru_lean_alias_callgraph_0044_report.txt`, `/research/maru_lean_alias_callgraph_0044.json`.

## Limits / next step
- The parser patch records alias pairs and accepts syntax; it does not implement alias resolution as an executable function symbol in the interpreter. Global cases use concrete initializers for the two tested globals; arbitrary external global/call behavior remains an explicit assumption.
- Next: extend executable coverage to functions using external call frames/more globals with an explicit environment model in Lean, and lift more runtime op certificates into Lean-checked refinement theorems.
