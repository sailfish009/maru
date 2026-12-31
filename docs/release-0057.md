# maru_v0.0057 — linked actual diag external memory-frame matrix + alias-type conflict policy + identical alias dedup

## Scope
- Base: `maru_v0.0056` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0056 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0056 vendors untouched.
- New tool: `tools/run_lean_link_alias_frame_0057.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0057/` = v0056 vendor + Run.lean link alias-type conflict + identical alias dedup; patch `patches/lean_nano_llvm_link_alias_type_0057.patch`.
- Gate `G-MARU-LEAN-LINK-ALIAS-TYPE-0057`: **100/100 PASS** (after fixing negative test input path bug; see accounting note); suite `V0057-MARU-LEAN-LINK-ALIAS-TYPE-ALL-PASS`; v0036–v0056 retained.

## Vendor delta
- `mergeLinkedModules` now:
  - rejects same alias name with same target but different aliasTypes declared type → `LINK_ERROR: conflicting alias type @name` RC4;
  - deduplicates identical alias records/types across linked modules (only first alias name/target/type kept);
  - retains duplicate-definition and conflicting-alias-target checks from v0056.
- v57 vendor diff vs reference remains `Module.lean` + `Run.lean`; Run differs v56, Module same; build RC0.

## Linked actual diag memory-frame matrix
- Module A declares `ptr @ext_diag(ptr)` + `@alias_diag -> @ext_diag` + main calling alias with ptr(77).
- Module B contains actual `m_platform/diag-print-char.code` body verbatim renamed `@ext_diag` plus linked stub definition `@maru_inlineasm_0(ptr,ptr,ptr,ptr)`:
  - no-write stub returns r;
  - write stub stores ptr w through arg3 (`%c`) and returns r.
- Matrix r ∈ {0,7} × action {none, write 0,1,7,255,555} = **12 cases**:
  - none → **77**; write w → **w**; **12/12 exact** via `--link B --link A`.
- Actual diag body source verbatim behind declaration alias; linked internal external stub memory write propagates through function reload.

## Alias collision/dedup cases
- Identical duplicate alias allowed: B defines `@ext=9` + `@a -> @ext`; C declares `@ext` + repeats identical `@a -> @ext` (same type); A main calls `@a`; `--link B --link C` → **`OK: i64 9`** (1/1 exact; duplicate alias not appended twice).
- Conflicting alias type negative: B `@a = alias ptr (ptr), ptr @ext_a`; C `@a = alias ptr (), ptr @ext_a`; A calls `@a`; `--link B --link C` → **RC4 `LINK_ERROR: conflicting alias type @a`**.

## Accounting
- Total Lean CLI executions: **14** = 12 matrix + 1 duplicate alias + 1 conflicting alias type.
- Initial run failed negative case because test driver passed a file path as module content (`PARSE_ERROR` at path token); fixed to use main module content; conflict check then returned RC4 as expected. No measurement semantics changed.

## Limits
- Alias type conflict compares parsed aliasTypes equality; identical duplicates deduped by alias name. Linked memory matrix uses deterministic stub writes; arbitrary external memory action remains an assumption.

## Files / manifests
- `out/lean_link_alias_frame_0057.json`, `out/lean_link_alias_frame_0057_report.txt`, `out/lean_link_alias_frame_0057_manifest.json`, `out/lean_link_alias_frame_0057_audit.json`, `lean/link_alias_frame_0057/*.ll`, patch file.
- Root copies: `/research/maru_lean_link_alias_frame_0057_report.txt`, `/research/maru_lean_link_alias_frame_0057.json`.

## Verification
- `verify.sh` runs `tools/run_lean_link_alias_frame_0057.py`; that gate transitively invokes v0056, which re-runs v0055…v0036 retained gates. Runtime ~7m.
