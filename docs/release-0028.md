# maru v0.0028 — native VeIR-compatible IR core in Maru source

Base: `maru_v0.0027` self-host LLVM-IR-based Lisp compiler/runtime.
Prereg: `00-prereg-0028.sh` (`00-prereg-0028.sha256`).
Gate: `G-MARU-VEIR-IR-CORE`; suite `V0028-MARU-ALL-PASS`.

## What changed

- Promoted the VeIR-compatible SSA IR core from the DLM prototype into
  Maru core source: `src/maru/source/veir-ir.l`.
- Self-contained core Lisp implementation:
  - `vl-*` list/string/file helpers with no DLM dependency;
  - function/block/operation/SSA records, block arguments and branch
    operands, MLIR-like parser/printer;
  - verifier (terminators, definitions/dominance, types, branch arity
    and block-argument types);
  - fuel-indexed interpreter with `ub|div0` and `fuel` outcomes;
  - uncertified fold pass (constant arithmetic/compare/branch pruning).
- Public library API: `veir-parse-file`, `veir-parse-text`,
  `veir-verify`, `veir-run`, `veir-fold`, `veir-print-text`,
  `veir-print-file`, `veir-status`, `veir-reset`.
- Integration:
  - added to `channel.lst` for the Maru runtime/repl;
  - added `source/veir-ir.l` explicitly to the compiler-image build
    command in `src/maru/tools-for-build/build-compiler-image.sh`;
  - `boot.l` remains without the DLM require/hook; DLM-specific
    proof/web certificate layer stays out of the Maru core library.

## Observed

Native Maru runtime (`runtime/maru-socket` + `channel.lst` +
`tests/test_veir_core.l`), cross-checked with an independent Python
oracle:
- `loop_sum`: load `1|4|10`, verify ok; sum(5)=15, sum(0)=0,
  sum(10)=55; fold `0|4`; run remains 15.
- `branch_args`: verify ok; ba(0)=0, ba(3)=8; fold `0|3`.
- malformed: `bad_branch_arity -> branch_arity`,
  `bad_branch_type -> branch_type`.
- `fold`: verify ok, run 190, fold `3|1`, run 190.
- `branch`: verify ok, run 10, fold `2|2`, run 10.
- `divub`: run(8,2)=4, run(8,0)=`ub div0`.
- printed canonical files validate and evaluate equivalently.
- library clean of DLM references; channel/build integration present.
- self-host fixed point PASS at generation 2 with the new source loaded
  into the compiler image (`out/selfhost28.log`).
- gate **29/29 checks PASS** (including self-host build runtime ~190 s).
