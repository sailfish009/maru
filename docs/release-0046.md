# maru_v0.0046 — generalized alias chain resolution + bounded external-return frame model + memory-effect counterexample

## Scope
- Base: `maru_v0.0045` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0045 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044/v0045 patched vendors untouched.
- New tool: `tools/run_lean_alias_frame_0046.py`.
- New patched vendor copy: `vendor/lean-nano-llvm-alias-0046/` = v0045 alias vendor + `Run.lean` alias-chain materialization; patch saved at `patches/lean_nano_llvm_alias_calls_0046.patch`.
- Gate `G-MARU-LEAN-ALIAS-FRAME-0046`: **60/60 PASS**; suite `V0046-MARU-LEAN-ALIAS-FRAME-ALL-PASS`; v0036–v0045 retained (v0045 gate transitively runs prior gates).

## Vendor delta
- v0046 vendor differs from reference `/research/lean-nano-llvm` only in `Module.lean` (v0044 alias parse) and `Run.lean` (v0045 entry alias + v0046 alias-chain materialization).
- `Run.lean` adds `resolveAliasChain` (fuel-bounded) and `augmentAliases`: for each alias record, recursively resolve the chain to a target definition and clone that definition under the alias name into module `TopLevel` before `initModuleExec`; entry lookup and call sites then execute the actual target function. Assumption: alias target signature matches alias declaration.
- Reference/unpatched/v0044/v0045 vendor trees verified untouched; lake build RC 0.

## Alias chain tests
- Entry chain module `lean/alias_chain_entry_0046.ll`: actual `@"m_platform/flush-streams.code"()` + `@alias_base -> target`, `@alias_mid -> @alias_base`, `@main -> @alias_mid`; `--entry main` → RC0 `OK: ptr(as=0) 0x0`.
- Call-site chain module `lean/alias_chain_call_0046.ll`: same actual + aliases + synthetic `@call_alias()` calling `@alias_mid()`; `--entry call_alias` → RC0 `OK: ptr(as=0) 0x0` (call-site alias chain executed actual function).

## Bounded external-return frame model
- Assumption: `external_return_in_bounded_domain`, domain D = {0..7}, stubs do not write memory.
- 3 actual functions × 8 return values = **24/24 RC0 exact outputs**:
  - `@"m_platform/halt.code"` + `@maru_inlineasm_1(k)` → output `k` (8/8);
  - `@m_sock-send-p.code` + `@maru_inlineasm_77(k)` → output `(k<<1)|1` (8/8: 1,3,5,7,9,11,13,15);
  - `@"m_platform/diag-print-char.code"` + `@maru_inlineasm_0(k)` → output 77 independent of `k` (8/8).
- Combined return-domain driver `out/maru_env_return_domain_driver_0046.ll`: halt(5), sock-send-p(3), diag-print-char(999) checksum `5*1000 + 7*100 + 77*10 = 6470` → **`OK: i64 6470`** RC0.

## External memory-effect probe (frame sensitivity)
- `lean/env_memory_effect_0046.ll`: `diag-print-char` with stub writing `555` through pointer arg3 (local alloca) → **`OK: i64 555`** (instead of 77).
- This records the required assumption `external_call_does_not_write_passed_local_alloca` for the 77 result and demonstrates external frame write sensitivity explicitly.

## Accounting
- Total Lean CLI interpreter executions: **28** = 2 alias chain + 24 return-domain + 1 combined + 1 memory-effect probe.

## Limits
- Alias materialization clones target definitions; alias signature compatibility is an assumption. External return behavior is modeled only over D={0..7}; memory-write counterexample covers one probe; arbitrary external frames/host syscalls remain open.

## Files / manifests
- `out/lean_alias_frame_0046.json`, `out/lean_alias_frame_0046_report.txt`, `out/lean_alias_frame_0046_manifest.json`, `out/lean_alias_frame_0046_audit.json`, `out/maru_env_return_domain_driver_0046.ll`, `lean/alias_chain_{entry,call}_0046.ll`, `lean/env_return_domain_0046/*.ll`, `lean/env_memory_effect_0046.ll`, `patches/lean_nano_llvm_alias_calls_0046.patch`.
- Root copies: `/research/maru_lean_alias_frame_0046_report.txt`, `/research/maru_lean_alias_frame_0046.json`.

## Verification
- `verify.sh` runs `tools/run_lean_alias_frame_0046.py`; that gate transitively invokes v0045, which re-runs v0044…v0036 retained gates. Runtime ~5m48s.
