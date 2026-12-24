# maru v0.0027 — B8: `(not X)` if/while condition direct branch

Base: `maru_v0.0026`. Prereg: `00-prereg-0027.sh` (`00-prereg-0027.sha256`).

## Single variable

`src/maru/source/compiler/emit-llvm.l`:
- added `%not-form-arg` detecting unary `not` special-operator conditions;
- `compile/if`: `(if (not X) A B)` compiles `X` and branches with swapped
  targets, avoiding the LOGIC-NOT oop roundtrip and BRIF null check;
- `compile/while`: `(while (not X) ...)` likewise branches directly on `X`
  with `body/done` swapped.

## Observed (v0.0026 -> v0.0027)

- lines 48640 -> **48537** (-103)
- LOGIC-NOT chains (`icmp eq %oop null + zext + inttoptr`) 57 -> **32** (-25)
- `inttoptr i1` 332 -> **323** (-9)
- `icmp ne %oop` 1586 -> **1570** (-16)
- `ptrtoint %oop` 1704 -> **1704** (unchanged); `icmp eq %word 0,` 34 -> 34
- residual dead_lit 0 / dead_all 0 / pairs 0
- `opt -passes=verify` rc0
- selfhost fixed point PASS at generation 2 (`out/selfhost27.log`)
- full `verify.sh` PASS: `G-NOT-COND-B8 PASS`, `G-B8-SEMANTIC PASS`
  (diffs 0 on 6 tests including new `tests/test_not_cond.l`),
  `G-LOGIC-NOT-LOWERING` thresholds updated, `V0027-MARU-ALL-PASS`

## Cumulative B1–B8 (v0.0019 -> v0.0027)

- lines 54377 -> **48537** (-5840)
- residual pairs 0, dead_lit 0, dead_all 0
