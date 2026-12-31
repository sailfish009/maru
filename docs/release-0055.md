# maru_v0.0055 — CLI `--link` multi-module linking + vararg fixed-arg declaration-alias forwarder

## Scope
- Base: `maru_v0.0054` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0054 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0054 vendors untouched.
- New tool: `tools/run_lean_link_vararg_0055.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0055/` = v0054 vendor + Run.lean `--link` option and vararg `mkForwardDef`; patch `patches/lean_nano_llvm_link_vararg_0055.patch`.
- Gate `G-MARU-LEAN-LINK-VARARG-0055`: **93/93 PASS** (after parser script count fix; see accounting note); suite `V0055-MARU-LEAN-LINK-VARARG-ALL-PASS`; v0036–v0054 retained.

## Vendor delta: `--link` and vararg forwarder
- `Options.link? : Option String`; parseArgs accepts `--link <file>`; main reads/parses linked module and merges:
  - `topLevel.entities := A.entities ++ B.entities`;
  - `aliasRecords := A.aliasRecords ++ B.aliasRecords`;
  - `aliasTypes := A.aliasTypes ++ B.aliasTypes`;
  before `augmentAliases`.
- `mkForwardDef` now accepts vararg declaration aliases using fixed argument types; wrapper prototype retains vararg type; extra varargs are not forwarded (documented limitation).
- v55 vendor diff vs reference remains `Module.lean` + `Run.lean`; Run differs v54, Module same; build RC0.

## `--link` execution cases
- Stub linked modules (A declares `ptr @ext(ptr)`, alias chain, main; B defines stub returning k): k∈{0,7,42} → **3/3 exact `OK: i64 k`** (`--link B.ll --entry main A.ll`).
- Actual implementation linked module (B = normalized `m_lower-cell->long.code` body renamed `@ext_lower`; A declaration+alias chain+main): values {0,5,7} → {1,11,15}: **3/3 exact**.
- Alias-in-linked-module (B contains `@alias_b -> @ext_b` record plus `define @ext_b`; A declares `@ext_b` and calls `@alias_b`): merged aliasRecords generates forwarder; k∈{1,9} → **2/2 exact**.
- Negative linked without implementation (B empty): **RC2 `STATIC_ERROR: Call to undefined external function @ext`**.
- Vararg linked cases: A `declare i64 @ext_var(i64, ...)`, `@alias_var = alias i64 (i64, ...), ptr @ext_var`, call site explicit type `call i64 (i64, ...) @alias_var(i64 x)`; B defines variadic `define i64 @ext_var(i64 %x, ...)` returning `x+100`; x∈{5,7} → {105,107}: **2/2 exact**.
- Total Lean CLI executions: **11** = 3 stub + 3 actual + 2 alias-in-B + 2 vararg + 1 negative.

## Vararg forwarder declaration-only check
- Lean parser/augment script `lean/ParseVarargForward0055.lean` on module with declaration+vararg alias only:
  `VARARG_FORWARD alias_var=true defs=1 vararg_type=true` (forwarding definition generated with vararg prototype type).

## Accounting note
- Initial parser script had a Lean type annotation error (`.prototype` on inferred `d`); fixed with `List Definition` annotation. No experiment behavior change; prereg count 11 executions matches final.

## Limits
- Vararg forwarding covers fixed args only; extra varargs passed by callers are not forwarded (no `va_arg` thunk). `--link` supports one linked module per invocation and simple entity/alias concatenation; symbol collisions resolved by init map order.

## Files / manifests
- `out/lean_link_vararg_0055.json`, `out/lean_link_vararg_0055_report.txt`, `out/lean_link_vararg_0055_manifest.json`, `out/lean_link_vararg_0055_audit.json`, `lean/ParseVarargForward0055.lean`, `lean/link_vararg_0055/*.ll`, patch file.
- Root copies: `/research/maru_lean_link_vararg_0055_report.txt`, `/research/maru_lean_link_vararg_0055.json`.

## Verification
- `verify.sh` runs `tools/run_lean_link_vararg_0055.py`; that gate transitively invokes v0054, which re-runs v0053…v0036 retained gates. Runtime ~7m.
