# maru_v0.0053 — vendor-side automatic forwarding definitions for declaration aliases

## Scope
- Base: `maru_v0.0052` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0052 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0052 vendors untouched.
- New tool: `tools/run_lean_auto_forwarder_0053.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0053/` = v0052 vendor + `Run.lean` automatic forwarding Definition AST generation for declaration aliases; patch `patches/lean_nano_llvm_auto_forwarder_0053.patch`.
- Gate `G-MARU-LEAN-AUTO-FORWARDER-0053`: **86/86 PASS** (after count fix; see below); suite `V0053-MARU-LEAN-AUTO-FORWARDER-ALL-PASS`; v0036–v0052 retained.

## Vendor automatic forwarding definitions
- `Run.lean` adds `mkForwardDef`: for an alias resolving to a declaration with matching alias type, `augmentAliases` now builds a forwarding `Definition` AST (`define <ret> @<alias>(<args>) { %alias_ret = call <ret> @<target>(args); ret ... }`; void return → `ret void`; vararg skipped), rather than cloning a declaration.
- Explicit alias definitions still respected (v0052 carry-over); v53 vendor diff vs reference remains `Module.lean` + `Run.lean`; Run differs v52, Module same; build RC0.
- Parser/augment script on module with `declare ptr @ext(ptr)`, `@alias_ext -> @ext`, `@alias_ext2 -> @alias_ext` and **no explicit forwarders**:
  `AUTO_FORWARD_DEFS defs=2 names=alias_ext,alias_ext2 alias_ext=true alias_ext2=true`.

## Execution with no explicit forwarding definitions
- Stub cases k ∈ {0,1,7,42}: module declares `@ext`, alias chain `@alias_ext2 -> @alias_ext -> @ext`, linked `define @ext(ptr)` returning k, main calls `@alias_ext2(ptr 0)` → **4/4 exact `OK: i64 k`**.
- Actual implementations (body verbatim, header symbol renamed) behind declaration aliases:
  - lower `@ext_lower` (`m_lower-cell->long.code`) values {0,5,7,100} → {1,11,15,201}: **4/4 exact**;
  - digit `@ext_digit` (`m_digit->char.code`) values {0,10,35} → {48,97,122}: **3/3 exact**;
  - length `@ext_length` (`m_array-length.code`) value 84 → 42: **1/1 exact**.
- Negative unimplemented: `declare @ext(ptr)`, alias `@alias_ext -> @ext`, main calls alias without definition → **RC2 `STATIC_ERROR: Call to undefined external function @ext`**.
- Combined driver `out/maru_auto_forwarder_driver_0053.ll`: lower(5)=11, digit(10)=97, length(84)=42; checksum `11*10000 + 97*100 + 42` → **`OK: i64 119742`** RC0.
- Total Lean CLI executions: **14** = 12 cases (4 stub + 4 lower + 3 digit + 1 length) + 1 negative + 1 combined.

## Accounting note
- Initial gate check expected 13/15 (miscount in the script checks); prereg stated 14 executions. Corrected script checks to 12 cases and 14 executions; no measurement change.

## Limits
- Automatic forwarding wrapper handles non-vararg declaration aliases; explicit alias definitions preserved; forwarding calls resolved target declaration/definition in same module; intra-module link semantics only.

## Files / manifests
- `out/lean_auto_forwarder_0053.json`, `out/lean_auto_forwarder_0053_report.txt`, `out/lean_auto_forwarder_0053_manifest.json`, `out/lean_auto_forwarder_0053_audit.json`, `out/maru_auto_forwarder_driver_0053.ll`, `lean/ParseAutoForwarder0053.lean`, `lean/auto_forwarder_0053/*.ll`, `lean/auto_forwarder_unimplemented_0053.ll`, patch file.
- Root copies: `/research/maru_lean_auto_forwarder_0053_report.txt`, `/research/maru_lean_auto_forwarder_0053.json`.

## Verification
- `verify.sh` runs `tools/run_lean_auto_forwarder_0053.py`; that gate transitively invokes v0052, which re-runs v0051…v0036 retained gates. Runtime ~7m.
