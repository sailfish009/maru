# maru v0.0021 — B2: defer dead literal LOAD inttoptr in emit-gen-buffer

Base: `maru_v0.0020`. Prereg: `00-prereg-0021.sh`
(`00-prereg-0021.sha256`).

## Single variable

`src/maru/source/compiler/emit-llvm.l` (`emit-gen-buffer`):
- Before emitting an entry, detect `LOAD` word-instructions whose first arg is
  a `LITERAL`; inspect later generated entry args for live references to its
  output `LOCAL`.
- Alias-consumed operand positions (cmp/arith/NEG/memory index) are resolved
  through `*word-alias*` and do not emit the `%oop` register.
- When no later entry needs the `%oop` register live, skip emitting the
  `inttoptr %word N to %oop` line and still record its word alias so later
  word operands inline the literal value.

## Observed (maru_v0.0021 runtime vs v0.0020)

- lines 54266 -> **51838** (-2428)
- dead_lit 2428 -> **0** (literal inttoptr total 3555 -> 1127 used)
- dead_all 2760 -> **332** (`PREREG-MISS`: prereg predicted 239, observed 332;
  baseline v0.0020 non-literal dead was already 332, retained unchanged)
- ptrtoint rows 2420 -> 2420
- residual pairs unchanged: i1 233, i8 12, same_i8 3 (248), word_reg 0
- `opt -passes=verify` rc0
- self-host fixed point gen2 PASS (`out/selfhost21.log`)
- `verify.sh` PASS: `G-LITERAL-DEFER-B2 PASS`, `G-B2-SEMANTIC PASS`
  (differential runtime outputs vs v0.0020 on test_arith_chain/arc/fold/formeval/letrec),
  `V0021-MARU-ALL-PASS`

## Gates

- `G-LITERAL-DEFER-B2` (`tools/audit_literal_deferral_b2.py`)
- `G-B2-SEMANTIC` (`tools/check_b2_semantic.py`)
- prior Maru gates retained; `verify_all.sh` marker updated.
