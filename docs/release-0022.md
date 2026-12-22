# maru v0.0022 — O3: small-width aliases lower to zext at word-operand

Base: `maru_v0.0021`. Prereg: `00-prereg-0022.sh`
(`00-prereg-0022.sha256`).

## Single variable

`src/maru/source/compiler/emit-llvm.l`:
- Added `*small-alias*` (reset per emit-gen-buffer) and
  `record-small-alias` / `small-alias-find`.
- cmp macro records `i1` alias for `inttoptr i1 $reg3 to %oop`.
- `emit/load-i8-local` records `i8` alias for `inttoptr i8 r3 to %oop`.
- `word-operand` resolves a small alias by emitting
  `tmp = zext i1/i8 src to %word` in place of `ptrtoint %oop %oop to %word`.

## Observed (maru_v0.0022 vs v0.0021)

- residual pairs 248 -> **3** (i1 233 + i8 12 eliminated; same_i8 3 remain)
- ptrtoint rows 2420 -> **2175** (-245)
- lines 51838 -> 51838 (ptrtoint lines replaced by zext lines)
- dead_lit 0, word_reg pairs 0
- `opt -passes=verify` rc0
- self-host fixed point gen2 PASS (`out/selfhost22.log`)
- `verify.sh` PASS: `G-SMALL-ALIAS-B3 PASS`, `G-B3-SEMANTIC PASS`
  (differential outputs vs v0.0021 on test_arith_chain/arc/fold/formeval/letrec),
  `V0022-MARU-ALL-PASS`

## Remaining

- same_i8 3 pairs (STORE-I8 direct ptrtoint i8 path)
- non-literal dead inttoptr dead_all 342
