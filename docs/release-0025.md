# maru v0.0025 — B6: BRIF direct branch on cmp bool alias

Base: `maru_v0.0024`. Prereg: `00-prereg-0025.sh`
(`00-prereg-0025.sha256`).

## Single variable

`src/maru/source/compiler/emit-llvm.l`:
- Added `*bool-alias*` (reset per `emit-gen-buffer`), `record-bool-alias`
  and `bool-alias-find`.
- cmp emitters record `inttoptr i1 $reg3 -> %oop` result as a bool alias to
  the i1 compare result.
- `BRIF` emits `br i1 %i1, label A, label B` directly when its operand has a
  bool alias; the old `%tmp = icmp ne %oop cond, null` line is skipped.
- B5 dead-oop pre-scan marks BRIF position 0 as bool-consumed and cmp alias
  kind as `bool`, so the now-unused `inttoptr i1` line is also suppressed.

## Observed (v0.0024 -> v0.0025)

- lines 51490 -> **49574** (-1916 = 2 * 958 direct cmp->inttoptr->icmpne->br sites)
- `icmp ne %oop` rows 2056 -> **1096** (-960)
- `inttoptr i1` rows 1288 -> **332** (-956)
- ptrtoint rows 2172 unchanged
- residual pairs 0, dead_lit 0, dead_all 0 unchanged
- `opt -passes=verify` rc0
- self-host fixed point gen2 PASS (`out/selfhost25.log`)
- `verify.sh` PASS: `G-BOOL-ALIAS-B6 PASS`, `G-B6-SEMANTIC PASS`
  (differential outputs vs v0.0024 on test_arith_chain/arc/fold/formeval/letrec),
  `V0025-MARU-ALL-PASS`

## Cumulative B1–B6 (v0.0019 -> v0.0025)

- lines 54377 -> **49574** (-4803)
- residual roundtrip pairs 359 -> 0, dead_lit 2428 -> 0, dead_all 345 -> 0
- BRIF null-compare chain removed at 958 direct condition sites.

## Gates

- `G-BOOL-ALIAS-B6` (`tools/audit_bool_alias_b6.py`)
- `G-B6-SEMANTIC` (`tools/check_b6_semantic.py`)
- updated `G-BRIF-LOWERING` structural audit now checks
  `direct_ge_900=true` and `null_pairs_ge_1000=true` (old `null_pairs_ge_2000`
  snapshot was superseded by the direct bool branch lowering).
