# maru_v0.0047 — alias type/signature compatibility + global/external frame and bounded memory-write frame probes

## Scope
- Base: `maru_v0.0046` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0046 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044/v0045/v0046 vendors untouched.
- New tool: `tools/run_lean_alias_types_frame_0047.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0047/` = v0046 vendor + Parser alias-type parsing; delta patch `patches/lean_nano_llvm_alias_types_0047.patch`.
- Gate `G-MARU-LEAN-ALIAS-TYPES-FRAME-0047`: **65/65 PASS**; suite `V0047-MARU-LEAN-ALIAS-TYPES-FRAME-ALL-PASS`; v0036–v0046 retained (v0046 gate transitively runs prior).

## Alias type parsing and signature compatibility
- `ParsedModule.aliasTypes : List (RawId × LlvmType)` added; parser parses alias function type `ret (params)` after `alias` keyword and stores it; `Run.lean` unchanged from v0046 (`Module.lean` only delta).
- Full normalized IR parse with patched parser:
  `FULL_PARSE_OK entities=3516 definitions=509 declarations=191 globals=2816 aliases=2 alias_types=2 tokens=344639 alias_pairs=main:m_main.code,_start:m__start.code`.
- Lean-checked alias type compatibility (`ParsedModule.aliasTypes` vs target definition prototype types):
  `ALIAS_SIG sig_ok=true details=main:m_main.code:true,_start:m__start.code:true`.
- Vendor tree diff vs reference remains only `Module.lean` + `Run.lean`; build RC 0.

## Alias chain execution tests
- Entry chain `lean/alias_chain_entry_0047.ll` → RC0 `OK: ptr(as=0) 0x0`.
- Call-site chain `lean/alias_chain_call_0047.ll` → RC0 `OK: ptr(as=0) 0x0`.

## Global + external frame actual functions
- Assumption: `external_return_in_bounded_domain` + concrete global initializer `@"m_symbol/true" = global i64 777`.
- 5/5 per-case exact:
  - `@m_file-close.code`: stub `@maru_inlineasm_68(k)`; k=0 → **777** (loads global true), k=1 → **0**, k=7 → **0**.
  - `@m_sock-close.code`: stub `@maru_inlineasm_79(k)`; k=0 → **777**, k=1 → **0**.

## Bounded external memory-write frame model
- Assumption: `external_call_writes_bounded_value_to_arg_ptr`.
- `@"m_platform/diag-print-char.code"` with stub writing `w` through pointer arg3 for w ∈ {0,1,7,255,555,999}: **6/6 exact output w** (load after call returns written value).

## Combined driver
- `out/maru_global_ext_mem_driver_0047.ll`: file-close(ext0)=777, sock-close(ext1)=0, diag(write555)=555; checksum `777*1000 + 0*100 + 555` → **`OK: i64 777555`** RC0.
- Total Lean CLI executions: **14** = 2 alias chain + 5 global/external + 6 memory-write + 1 combined.

## Limits
- Alias signature check is type equality against target definition prototype types (no full LLVM alias type coercion); global initializer is concrete; external return and memory write modeled on bounded domains; host syscall semantics open.

## Files / manifests
- `out/lean_alias_types_frame_0047.json`, `out/lean_alias_types_frame_0047_report.txt`, `out/lean_alias_types_frame_0047_manifest.json`, `out/lean_alias_types_frame_0047_audit.json`, `out/maru_global_ext_mem_driver_0047.ll`, `lean/ParseAliasTypes0047.lean`, `lean/alias_chain_{entry,call}_0047.ll`, `lean/env_global_ext_0047/*.ll`, `lean/env_mem_write_domain_0047/*.ll`, `patches/lean_nano_llvm_alias_types_0047.patch`.
- Root copies: `/research/maru_lean_alias_types_frame_0047_report.txt`, `/research/maru_lean_alias_types_frame_0047.json`.

## Verification
- `verify.sh` runs `tools/run_lean_alias_types_frame_0047.py`; that gate transitively invokes v0046, which re-runs v0045…v0036 retained gates. Runtime ~6m.
