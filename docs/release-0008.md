# maru v0.0008 — compiler lowering graph audit + dead emitter cleanup

Base: maru_v0.0007. Focus remains on the Maru compiler source, not the socket
runtime image.

## Changes
- `src/maru/source/compiler/emit-llvm.l`: removed two dead private helpers
  `%const-cond?` and `%const-cond-true?` (no references in the compiler tree).
- `tools/compiler_lowering_graph.py`: builds an instruction-emitter -> LLVM
  opcode graph from `emit-llvm.l`:
  - extracts static `define-instruction` forms and macro-generated
    `define-cmp-instruction` / `define-arithmetic-instruction` emitters;
  - records emitter line, register spec, detected LLVM opcodes, and risk flags
    (`ptrtoint`/`inttoptr`/`bitcast`/typed-pointer/hand-written print IR);
  - reports duplicate emitter names, unknown opcodes, risky emitters, and
    dead-definition candidates;
  - `--selftest` verifies opcode/risk extraction on a synthetic emitter.
- `verify.sh`: `G-COMPILER-LOWERING-GRAPH`; marker `V0008-MARU-ALL-PASS`.

## Recorded graph audit
- Static `define-instruction` emitters: 25 unique; macro-generated cmp/arith
  emitters added by scanner; no duplicate emitter names; no unknown opcodes.
- Risky emitters recorded for candidate work: `BRIF`, `NEG`, `LOGIC-NOT`,
  `LOAD-I8`, `STORE-I8`, `LOAD-OOP`, `STORE-OOP`, `ADDR`, `BITCAST`, `CALL`,
  `LOAD`, `RET` (ptrtoint/inttoptr/bitcast/typed-pointer patterns).
- Dead-definition scan reports candidates (many are intentionally exported /
  boot-env definitions); `%const-cond?` and `%const-cond-true?` were confirmed
  unreferenced and removed.
- Graph JSON: `out/compiler_lowering_graph.json`.

## Verification
- `bash verify.sh` -> `V0008-MARU-ALL-PASS` (with `G-COMPILER-AUDIT` and
  `G-COMPILER-LOWERING-GRAPH`).
- `bash tools/selfhost_fixedpoint.sh` -> generation 2 fixed point.
- `bash verify_all.sh` -> `V0008-ALL-SUITES-PASS`.

## Honest limits
- This is a source-level lowering-emitter graph with static structural checks;
  it is not a semantic proof of the emitted LLVM IR and does not yet compile
  compiler source modules to target IR (the compiler Lisp is embedded/evaluated
  in the compiler-source image).
- Risk flags are candidates for A/B proof experiments, not proven defects;
  dead candidates need manual ownership review before removal.
