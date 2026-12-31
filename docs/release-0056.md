# maru_v0.0056 — repeated `--link` multi-module linking + collision policy + linked memory-write frame

## Scope
- Base: `maru_v0.0055` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0055 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0055 vendors untouched.
- New tool: `tools/run_lean_multilink_collision_0056.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0056/` = v0055 vendor + Run.lean repeated `--link` + collision policy; patch `patches/lean_nano_llvm_multilink_collision_0056.patch`.
- Gate `G-MARU-LEAN-MULTILINK-COLLISION-0056`: **96/96 PASS**; suite `V0056-MARU-LEAN-MULTILINK-COLLISION-ALL-PASS`; v0036–v0055 retained.

## Vendor delta
- `Options.links : List String`; `--link <file>` repeated appends in order; `mergeLinkedModules` sequentially parses/merges modules:
  - entities concatenated, aliasRecords and aliasTypes concatenated;
  - collision policy:
    - duplicate function **definition** names across merged modules → `LINK_ERROR: duplicate definition @name` RC4 before init;
    - conflicting alias name (same alias mapped to different target) → `LINK_ERROR: conflicting alias @name` RC4;
    - declaration in one module + definition in another allowed (link pattern).
- v56 vendor diff vs reference remains `Module.lean` + `Run.lean`; Run differs v55, Module same; build RC0.

## Positive execution cases (6/6 exact)
- Multi-link chain (A declares `@ext1/@ext2` + aliases + main sums both; `--link B --link C`):
  - (k1,k2)={5,7}→12, {10,20}→30: **2/2**.
- Alias record in second linked module (B defines `@ext_b`, C contains `@alias_b -> @ext_b`; A calls `@alias_b`):
  - k={1,9}→1,9: **2/2**.
- Linked external memory-write stub (B `define @ext_write(ptr p)` stores ptr k through p; A allocates slot, calls alias, returns loaded ptrtoint):
  - k={123,456}→123,456: **2/2**.

## Negative collision cases
- Duplicate definition: B defines `@ext=1`, C defines `@ext=2`, `--link B --link C` → **RC4 `LINK_ERROR: duplicate definition @ext`**.
- Conflicting alias: B has `@a -> @ext1`, C has `@a -> @ext2`, `--link B --link C` → **RC4 `LINK_ERROR: conflicting alias @a`**.

## Accounting
- Total Lean CLI executions: **8** = 6 positive cases + 2 negative collision cases.

## Limits
- Collision checks cover function definition duplicates and conflicting alias targets; declarations duplicated across modules are allowed; alias type conflicts rely on existing alias type equality; memory-frame stub deterministic in these tests.

## Files / manifests
- `out/lean_multilink_collision_0056.json`, `out/lean_multilink_collision_0056_report.txt`, `out/lean_multilink_collision_0056_manifest.json`, `out/lean_multilink_collision_0056_audit.json`, `lean/multilink_collision_0056/*.ll`, patch file.
- Root copies: `/research/maru_lean_multilink_collision_0056_report.txt`, `/research/maru_lean_multilink_collision_0056.json`.

## Verification
- `verify.sh` runs `tools/run_lean_multilink_collision_0056.py`; that gate transitively invokes v0055, which re-runs v0054…v0036 retained gates. Runtime ~7m.
