# maru_v0.0048 — Lean-kernel universal external-return tag theorems + full normalized IR with aliases execution

## Scope
- Base: `maru_v0.0047` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0047 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0047 vendors untouched.
- New tool: `tools/run_lean_external_tag_0048.py`.
- Uses `vendor/lean-nano-llvm-alias-0047` unchanged (no new vendor patch).
- Gate `G-MARU-LEAN-TAG-THEOREM-0048`: **68/68 PASS**; suite `V0048-MARU-LEAN-TAG-THEOREM-ALL-PASS`; v0036–v0047 retained (v0047 gate transitively runs prior).

## Source tie
- Extracted actual `@m_sock-send-p.code` from normalized IR; verified tag expression pattern `shl i64 ..., 1` + `or i64 ..., 1` (both true).

## Lean-kernel universal theorems (`lean/MaruExternalTag0048.lean`)
- 4/4 compile RC0 via `llvm_refine` over arbitrary `x : BitVec 64` (all 2^64 external return bit patterns), axioms only `{propext, Classical.choice, Quot.sound}`; no `sorryAx`, `Lean.ofReduceBool`, or `Lean.trustCompiler`:
  - `tag_lowbit`: `(((x <<< 1) ||| 1#64) &&& 1#64) = 1#64`
  - `tag_nonzero`: `((x <<< 1) ||| 1#64) ≠ 0#64`
  - `tag_toNat_odd`: `(((x <<< 1) ||| 1#64).toNat % 2) = 1`
  - `tag_or_xor`: `((x <<< 1) ||| 1#64) = ((x <<< 1) ^^^ 1#64)`
- Axiom audit: tag_nonzero/tag_toNat_odd use `{propext, Quot.sound}`; tag_lowbit/tag_or_xor use `{propext, Classical.choice, Quot.sound}`.

## Full normalized IR with aliases executed
- Driver input `out/maru_full_with_aliases_driver_0048.ll` = original `out/maru_socket_normalized_0039.ll` (2 alias lines retained) + appended `define i64 @maru_driver_0048()` calling actual functions:
  `@"m_lower-cell->long.code"(5)=11`, `@"m_digit->char.code"(10)=97`, `@"m_platform/flush-streams.code"()=0`.
- Checksum `11*10000 + 97*100 + 0 = 119700`:
  `lean-nano-llvm run --deterministic --entry maru_driver_0048` → **RC0 `OK: i64 119700`**.
- Input aliases 2, input definitions 509, driver file definitions 510 (509 + driver); alias lines retained through parse/materialization/execution.
- Alias chain entry/call-site tests re-run: 2/2 RC0 `OK: ptr(as=0) 0x0`.
- Total Lean CLI executions: **3** = full-with-aliases driver + alias chain entry + alias chain call-site.

## Limits
- The universal theorems are for the actual tag expression (`shl 1` + `or 1`), not a whole-function `llvm_refine` proof of `@m_sock-send-p.code` (attempted whole-function external-env refine in exploration remained blocked by external-call refinement goals for pointer args). Full-with-aliases driver executes selected actual functions; source alias definitions themselves still materialized as cloned target definitions in the vendor patch.

## Files / manifests
- `out/lean_external_tag_0048.json`, `out/lean_external_tag_0048_report.txt`, `out/lean_external_tag_0048_manifest.json`, `out/lean_external_tag_0048_audit.json`, `out/maru_full_with_aliases_driver_0048.ll`, `lean/MaruExternalTag0048.lean`, `lean/alias_chain_{entry,call}_0048.ll`.
- Root copies: `/research/maru_lean_external_tag_0048_report.txt`, `/research/maru_lean_external_tag_0048.json`.

## Verification
- `verify.sh` runs `tools/run_lean_external_tag_0048.py`; that gate transitively invokes v0047, which re-runs v0046…v0036 retained gates. Runtime ~6m.
