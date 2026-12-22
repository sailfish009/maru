# maru v0.0024 — B5: suppress unused inttoptr emitter output lines

Base: `maru_v0.0023`. Prereg: `00-prereg-0024.sh`
(`00-prereg-0024.sha256`).

## Single variable

`src/maru/source/compiler/emit-llvm.l`:
- `emit-gen-buffer` pre-computes `*dead-oop-list*` from entries producing
  `inttoptr %oop` (arith/cmp/NEG/LOGIC-NOT/LOAD-I8/STORE-I8/INTTOPTR) whose
  output LOCAL has no live later reference; alias-consumed operand positions
  resolve via `*word-alias*`/`*small-alias*`.
- Each emitter skips only its final `inttoptr ... to %oop` println when
  `dead-oop?` is true, while continuing to record its alias.
- STORE-I8 output alias `r5 -> r4` recorded so deferred word uses resolve.

## Observed (maru_v0.0024 vs v0.0023)

- dead_all 345 -> **0** (dead_lit 0, pairs 0)
- inttoptr total 3486 -> 3141 (-345)
- lines 51835 -> **51490** (-345)
- ptrtoint rows 2172 unchanged
- `opt -passes=verify` rc0
- self-host fixed point gen2 PASS (`out/selfhost24.log`)
- `verify.sh` PASS: `G-DEAD-OOP-B5 PASS`, `G-B5-SEMANTIC PASS`
  (differential outputs vs v0.0023 on test_arith_chain/arc/fold/formeval/letrec),
  `V0024-MARU-ALL-PASS`
