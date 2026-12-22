# maru v0.0020 — B1: extend *word-alias* to non-literal %word producers

Base: `maru_v0.0019`. Prereg: `00-prereg-0020.sh`
(`00-prereg-0020.sha256`).

## Single variable

- `src/maru/source/compiler/emit-llvm.l`:
  - INTTOPTR: record `*word-alias*` from output `%oop` to word source when
    source type is `%word` (guarded `(equal $2 '%word)`).
  - NEG (`emit/neg-local`): record alias from inttoptr output `r3` to sub
    result `r2`.
  - LOGIC-NOT: record alias from inttoptr output `$reg3` to zext result `$reg2`.
- `*word-alias*` reset per function emit buffer already at emit-gen-buffer.

## Observed (maru_v0.0020 runtime vs v0.0019)

- lines 54377 -> 54266 (-111)
- ptrtoint rows 2531 -> 2420 (-111)
- residual word_reg inttoptr->ptrtoint pairs 111 -> **0**
  (was INTTOPTR->ASL 83, LOGIC-NOT->EQ 18, NEG->* 10)
- remaining residual pairs: i1 233, i8 12, same_i8 3 (248 total; unchanged)
- `opt -passes=verify` runtime/maru-socket.ll rc=0
- self-host fixed point: image2 == image1 (.ll identical), PASS
- `verify.sh`: `G-WORD-ALIAS-B1 PASS`, `V0020-MARU-ALL-PASS`

## Gates

- `G-WORD-ALIAS-B1` (`tools/audit_word_alias_b1.py`)
- existing Maru gates retained; `verify_all.sh` suite marker updated.
