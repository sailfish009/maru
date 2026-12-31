# maru_v0.0054 — auto forwarder void/zero-arg extension + vararg rejection + Lean-side multi-module link merge

## Scope
- Base: `maru_v0.0053` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0053 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0053 vendors untouched.
- New tool: `tools/run_lean_forwarder_void_link_0054.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0054/` = v0053 vendor + Run.lean void call InstructionId fix; patch `patches/lean_nano_llvm_forwarder_void_0054.patch`.
- Gate `G-MARU-LEAN-FORWARDER-VOID-LINK-0054`: **89/89 PASS** (after script count fix); suite `V0054-MARU-LEAN-FORWARDER-VOID-LINK-ALL-PASS`; v0036–v0053 retained.

## Vendor delta: void + zero-arg forwarders
- `mkForwardDef` void branch now emits void call with `InstructionId.void 0` and terminator `InstructionId.void 1, retVoid` (previous used `.id alias_ret` with void call).
- Zero-arg non-vararg forwarding works; vararg alias remains rejected (`mkForwardDef` returns none).
- v54 vendor diff vs reference remains `Module.lean` + `Run.lean`; Run differs v53, Module same; build RC0.

## Execution results
- Void declaration alias (no explicit forwarders):
  - direct `@alias_void -> @ext_void`, linked `define void @ext_void(ptr)` writes ptr 77 to slot → **77**;
  - chain `@alias_void2 -> @alias_void -> @ext_void` → **77**; **2/2 exact**.
- Zero-arg declaration alias: `declare ptr @ext0()`, `@alias0 -> @ext0`, linked `define ptr @ext0()` returns 42 → **42** (**1/1 exact**).
- Vararg declaration alias negative: `declare i64 @ext_var(i64, ...)`, `@alias_var = alias i64 (i64, ...), ptr @ext_var`, main calls alias → **RC2 `STATIC_ERROR: Call to undefined external function @alias_var`** (no forwarder generated).
- Lean-side multi-module link:
  - `lean/ParseLeanLink0054.lean` parses module A (`declare @ext(ptr)`, `@alias_ext -> @ext`) and module B (`define @ext(ptr)`), merges TopLevel entities from A+B with A alias records/types into `ParsedModule`, calls `augmentAliases`;
  - output `LINK_LEAN alias_ext_def=true ext_def=true total_defs=2`.
- Linked multi-module execution (A+B concatenated, no explicit forwarders) with actual `m_lower-cell->long.code` renamed `@ext_lower` behind declaration alias: values {0,5,7} → {1,11,15}: **3/3 exact**.
- Total Lean CLI executions: **7** = 2 void + 1 zero-arg + 3 linked multi-module + 1 vararg negative.

## Accounting note
- Script initially checked 7 cases/8 executions; prereg stated 7 cumulative executions. Corrected checks to 6 cases + 1 negative = 7 executions (no measurement change).

## Limits
- Vararg declaration aliases are rejected rather than forwarded (LLVM vararg forwarding requires `va_arg` of all types; not modeled).
- Lean-side link merge is entity concatenation plus alias records/types from module A; it does not resolve symbol collisions beyond deterministic `augmentAliases`/init map behavior.

## Files / manifests
- `out/lean_forwarder_void_link_0054.json`, `out/lean_forwarder_void_link_0054_report.txt`, `out/lean_forwarder_void_link_0054_manifest.json`, `out/lean_forwarder_void_link_0054_audit.json`, `lean/ParseLeanLink0054.lean`, `lean/forwarder_void_link_0054/*.ll`, `lean/forwarder_vararg_alias_0054.ll`, patch file.
- Root copies: `/research/maru_lean_forwarder_void_link_0054_report.txt`, `/research/maru_lean_forwarder_void_link_0054.json`.

## Verification
- `verify.sh` runs `tools/run_lean_forwarder_void_link_0054.py`; that gate transitively invokes v0053, which re-runs v0052…v0036 retained gates. Runtime ~7m.
