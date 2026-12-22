# maru v0.0023 — B4: STORE-I8 reuses i8 small alias (all residual pairs -> 0)

Base: `maru_v0.0022`. Prereg: `00-prereg-0023.sh`
(`00-prereg-0023.sha256`).

## Single variable

`src/maru/source/compiler/emit-llvm.l` (`emit/store-i8-local`):
- If the stored `%oop` operand has an i8 `*small-alias*`, use the aliased i8
  source directly for `store i8` and `zext i8 ... to %word`, skipping the
  `ptrtoint %oop val to i8` line.

## Observed (maru_v0.0023 vs v0.0022)

- residual pairs 3 -> **0** (all 359 original residual roundtrip pairs now 0)
- ptrtoint rows 2175 -> **2172** (-3)
- lines 51838 -> **51835** (-3)
- dead_lit 0, dead_all 345 (was 342; +3 dead inttoptr i8 retained)
- `opt -passes=verify` rc0
- self-host fixed point gen2 PASS (`out/selfhost23.log`)
- `verify.sh` PASS: `G-STORE-I8-ALIAS-B4 PASS`, `G-B4-SEMANTIC PASS`
  (differential outputs vs v0.0022 on test_arith_chain/arc/fold/formeval/letrec),
  `V0023-MARU-ALL-PASS`

## Cumulative B1-B4 effect (v0.0019 -> v0.0023)

- lines 54377 -> 51835 (-2542)
- residual roundtrip pairs 359 -> 0
- dead_lit 2428 -> 0
- remaining dead_all 345 (non-literal unused inttoptr)
