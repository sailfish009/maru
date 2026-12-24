# maru v0.0026 — B7: `%compile/and-or` direct truthiness branch (target A)

Base: `maru_v0.0025`. Prereg: `00-prereg-0026.sh`
(`00-prereg-0026.sha256`).

## Single variable

`src/maru/source/compiler/emit-llvm.l` (`%compile/and-or`):
- removed `(gen-literal false)`, `(gen EQ v)` and the double-negation BRIF;
- branches directly on the oop value's truthiness (Maru false is the null
  oop): `and` uses `(gen BRIF lcont lend)`, `or` uses `(gen BRIF lend lcont)`.

## Observed (v0.0025 -> v0.0026)

- lines 49574 -> **48640** (-934)
- `icmp eq %word 0,` 757 -> **34** (-723)
- ptrtoint `%oop` rows 2172 -> **1704** (-468)
- `icmp ne %oop` 1096 -> 1586 (+490 direct truthiness checks)
- `inttoptr i1` 332 unchanged; residual pairs 0 / dead_lit 0 / dead_all 0
- `opt -passes=verify` rc0
- selfhost fixed point gen2 PASS (`out/selfhost26.log`)
- `verify.sh` PASS: `G-ANDOR-DIRECT-B7 PASS`, `G-B7-SEMANTIC PASS`
  (outputs equal vs v0.0025), `G-BRIF-LOWERING` structural gate updated
  (`direct_ge_400`, `null_pairs_ge_1000`), `V0026-MARU-ALL-PASS`

## Cumulative B1–B7 (v0.0019 -> v0.0026)

- lines 54377 -> **48640** (-5737)
- residual pairs 0, dead_lit 0, dead_all 0
- and-or double-negation chain removed at direct short-circuit branch sites.
