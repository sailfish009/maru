# maru v0.0010 — LOGIC-NOT opaque-pointer lowering

Base: maru_v0.0009. Pre-registration: `00-prereg-0010.sh`
(`docs/prereg-0010-logic-not-pointer.sha256`). Single-variable compiler emitter
change with structural proof/A-B gates.

## Change
- `src/maru/source/compiler/emit-llvm.l` `LOGIC-NOT` emitter:
  - before: `ptrtoint %oop -> %word`; `icmp eq %word, 0`; `zext i1 -> %word`;
    `inttoptr %word -> %oop` (4 instructions, n-regs=4).
  - after: `icmp eq %oop %cond, null`; `zext i1 -> %word`;
    `inttoptr %word -> %oop` (3 instructions, n-regs=3).
- `tools/audit_logic_not_lowering.py`: checks old 4-op patterns, new
  null/zext/inttoptr chains (valid SSA chain and types), ptrtoint count and
  .ll lines against v0.0009 baseline.
- `verify.sh`: `G-LOGIC-NOT-LOWERING`; marker `V0010-MARU-ALL-PASS`.

## Recorded A/B metrics (runtime/maru-socket.ll)
| metric | v0.0009 baseline | v0.0010 |
|---|---:|---:|
| total .ll lines | 60121 | 60062 |
| `ptrtoint %oop` | 6218 | 6158 |
| old 4-op LOGIC-NOT chains | 57 | 0 |
| new 3-op null/zext/inttoptr chains | 0 | 57 (all valid) |

- `G-LOGIC-NOT-LOWERING PASS`; full `bash verify.sh` ->
  `V0010-MARU-ALL-PASS`, self-host fixed point generation 2,
  `verify_all.sh` -> `V0010-ALL-SUITES-PASS`.
- Generated IR is compiled by clang in the build and self-host bootstrap paths.

## Honest limits
- Local LOGIC-NOT lowering proof/A-B only; no full LLVM semantic equivalence
  proof. Other emitter candidates remain: `NEG`, typed-pointer memory emitters,
  FFI casts/ABI/GC obligations, tailcall escape analysis.
