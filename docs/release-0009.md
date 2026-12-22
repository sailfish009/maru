# maru v0.0009 — BRIF opaque-pointer lowering (proof/A-B compiler change)

Base: maru_v0.0008. Pre-registration: `00-prereg-0009.sh`
(`docs/prereg-0009-brif-pointer.sha256`). This is a single-variable compiler
emitter change with IR proof/structural A-B gates, not a full LLVM semantics
claim.

## Change
- `src/maru/source/compiler/emit-llvm.l` BRIF emitter:
  - before: `%reg1 = ptrtoint %oop %cond to %word`; `%reg2 = icmp ne %word
    %reg1, 0`; `br i1 %reg2, ...` (3 instructions, n-regs=2).
  - after: `%reg1 = icmp ne %oop %cond, null`; `br i1 %reg1, ...`
    (2 instructions, n-regs=1).
- `tools/audit_branch_lowering.py`: checks runtime IR for old branch triples,
  new null-pointer branch pairs, total `ptrtoint %oop`, line count, and that
  every `br i1` condition is defined by an i1-producing instruction in the
  same function (not a ptrtoint result).
- `verify.sh`: `G-BRIF-LOWERING`; marker `V0009-MARU-ALL-PASS`.

## Recorded A/B metrics (runtime/maru-socket.ll)
| metric | v0.0008 baseline | v0.0009 |
|---|---:|---:|
| total .ll lines | 62175 | 60121 |
| `ptrtoint %oop` | 8273 | 6218 |
| old `ptrtoint+icmp+br` branch triples | 2054 | 0 |
| `icmp ne %oop ..., null` branch pairs | 0 | 2054 |
| branch conditions not i1-defined | — | 0 |

All 45+ Maru gates pass (`V0009-MARU-ALL-PASS`), self-host fixed point reaches
generation 2, and `verify_all.sh` reports `V0009-ALL-SUITES-PASS`. Emitted IR
is compiled by clang in the build and self-host bootstrap steps (independent
LLVM parser/verifier check).

## Honest limits
- This measures a local branch lowering improvement (instruction count,
  cast count, local branch-condition proof); it does not prove full LLVM IR
  semantic equivalence for every program.
- `icmp ne %oop ..., null` relies on Maru's pointer/null representation; all
  gates and self-host fixed point passed, but other low-level emitter patterns
  (`NEG`, `LOGIC-NOT`, typed-pointer memory ops, FFI casts) remain candidates.
