# maru v0.0028

Standalone Maru Lisp language, compiler, and runtime implementation with a
self-hosted LLVM-IR compiler image, freestanding runtime/C shims, Q16
packed kernels, and a native VeIR-compatible IR core. The DLM logical
kernel and agent are a separate tree and are not part of this repository.

## Latest state (v0.0028)

- **Native VeIR-compatible IR core** (`src/maru/source/veir-ir.l`):
  - self-contained core Lisp implementation promoted from the DLM
    prototype; no DLM dependencies or REPL hooks;
  - module/function/block/operation records, SSA result ids, block
    arguments and branch operands;
  - MLIR-like text parser/printer for `builtin`/`func`+`arith`/`cf`
    subset (`arith.constant`, `addi/subi/muli/divsi`, `cmpi`, `cf.br`,
    `cf.cond_br`, `func.return`), types `i1/i32/i64`;
  - verifier: terminator position, duplicate definitions/blocks,
    use-before-def/dominance, operand/result types, branch arity and
    block-argument types;
  - fuel-indexed interpreter with `ub|div0` and `fuel` outcomes;
  - uncertified fold pass (constant arithmetic/compare folding,
    constant `cf.cond_br` → `cf.br`, unreachable-block pruning);
  - public API: `veir-parse-file`, `veir-parse-text`, `veir-verify`,
    `veir-run`, `veir-fold`, `veir-print-text`, `veir-print-file`,
    `veir-status`, `veir-reset`.
  - integrated into `channel.lst` and the compiler-image source closure in
    `src/maru/tools-for-build/build-compiler-image.sh`.
- **Compiler/runtime lowering (B1–B8, retained)**:
  - B6 `bool-alias` direct BRIF (v0.0025),
  - B7 direct `and`/`or` truthiness branch (v0.0026),
  - B8 `(not X)` if/while direct branch (v0.0027),
  - cumulative runtime `.ll` lines `54377 → 48537`, residual roundtrip
    pairs `359 → 0`, dead literals/oop `0`, `opt -passes=verify` rc0,
    differential semantic outputs equal across test comparisons.
- **Native VeIR validation**:
  - `tests/test_veir_core.l` via `runtime/maru-socket` and
    `channel.lst`, independently cross-checked by Python oracle:
    - `loop_sum`: sum(5)=15, sum(0)=0, sum(10)=55, fold `0|4`;
    - `branch_args`: ba(0)=0, ba(3)=8, fold `0|3`;
    - malformed branch arity/type rejected with exact reasons;
    - `fold`: run 190, fold `3|1`; `branch`: run 10, fold `2|2`;
    - `divub`: run(8,2)=4, run(8,0)=`ub div0`;
    - canonical printer roundtrip and independent oracle agreement.
  - Gate `G-MARU-VEIR-IR-CORE PASS`; suite `V0028-MARU-ALL-PASS`.
  - Self-host fixed point PASS at generation 2 with the new source in the
    compiler image (`out/selfhost28.log`).
- **Retained core capabilities**:
  - self-hosted LLVM-IR compiler (`source/compiler/emit-llvm.l`) and
    seed-based bootstrap;
  - freestanding runtime, C shims, BearSSL/TLS subset;
  - packed arenas, bitset/open-address hash, Undo Trail, nondeterministic
    choice/search (`nondet.l`), atomic checkpoints, decision-tree dispatch;
  - Q16 tensor kernels (`matvec`, `linear-bwd`, `topk`, `softmax`,
    `layernorm`, `adam-step!`, `sign-step!`), attention/batch kernels);
  - Arc surface, ADT/pattern/patc, brevity forms, signature forms.

## Building and verifying

Requirements: Linux x86-64, `bash`, `clang`, `python3`, `realpath`, `cmp`,
`find`. BearSSL checkout is required for TLS objects (default
`/research/BearSSL`, override `BEARSSL_DIR`). The ordinary seed
`runtime/seed/maru-seed` is included; seed-based builds should not use
the built `runtime/maru-socket` as the normal seed.

```bash
cd /research/maru_v0.0028
bash tools/build_maru_socket.sh     # rebuild runtime (.ll + ELF)
bash tools/selfhost_fixedpoint.sh  # ~3 min; expects image2 == image1
bash verify.sh                     # targeted + retained Maru gates
# Optional full suite: bash verify_all.sh
```

Targeted VeIR core verification:

```bash
cd /research/maru_v0.0028
python3 tools/run_veir_core_0028_bench.py
# or run the standalone runtime test:
runtime/maru-socket $(tr '\n' ' ' < channel.lst) tests/test_veir_core.l
```

The runtime `.ll` is 48,537 lines; the compiler-image source closure now
includes `src/maru/source/veir-ir.l`. `opt -passes=verify` passes on
`runtime/maru-socket.ll`. The full historical `verify.sh` is long and is
not rerun for every version; latest targeted gate output is in
`out/final_verify_0028.txt` with selfhost log `out/selfhost28.log`.

## Layout

- `src/maru/boot.l` — core reader/evaluator bootstrap and module loading;
- `src/maru/source/veir-ir.l` — native VeIR-compatible IR core library;
- `src/maru/source/evaluator/` — evaluator/GC/reader/printer and file
  support;
- `src/maru/source/compiler/emit-llvm.l` — LLVM IR compiler;
- `src/maru/source/platforms/` — Linux/posix platform and C shims;
- `src/maru/source/c/` — freestanding packed memory, crypto/TLS and C
  FFI glue;
- `src/maru/source/*.l` — language modules (`bel.l`, `adt.l`, `pattern.l`,
  `patc.l`, `arc.l`, `brevity.l`, `signature.l`, `arena.l`, `sparse.l`,
  `nondet.l`, `checkpoint.l`, `dectree.l`, ...);
- `channel.lst` — runtime channel sources (includes `veir-ir.l`);
- `fixtures/` — VeIR IR fixtures (`loop_sum.mlir`, `branch_args.mlir`,
  `fold.mlir`, `branch.mlir`, `divub.mlir`, malformed types/arity);
- `tests/` — Maru runtime/compiler tests, including
  `tests/test_veir_core.l`;
- `tools/run_veir_core_0028_bench.py`, `tools/veir_oracle.py` — native
  VeIR gate and independent Python IR oracle; `tools/build_maru_socket.sh`,
  `tools/selfhost_fixedpoint.sh`, `tools/audit_*`, `tools/check_b*`;
- `runtime/maru-socket`, `runtime/maru-socket.ll` — built compiler-source
  runtime and its LLVM IR;
- `docs/release-0001.md` … `docs/release-0028.md` — release records;
- `verify.sh`, `verify_all.sh` — retained gate suites and fixed-point
  checks.

## Version history (selected)

- `0.0028`: native VeIR-compatible IR core in `source/veir-ir.l`;
  `G-MARU-VEIR-IR-CORE`, self-host gen2, `V0028-MARU-ALL-PASS`.
- `0.0027`: B8 `(not X)` if/while direct branch; `G-NOT-COND-B8`,
  `V0027-MARU-ALL-PASS`.
- `0.0026`: B7 `and`/`or` direct truthiness branch; `G-ANDOR-DIRECT-B7`,
  `G-B7-SEMANTIC`.
- `0.0025`: B6 bool-alias direct BRIF; `G-BOOL-ALIAS-B6`,
  `G-B6-SEMANTIC`.
- `0.0024`: B5 unused `inttoptr` suppression; `G-DEAD-OOP-B5`.
- `0.0023`: B4 STORE-I8 small alias; residual pairs zero.
- `0.0022`: O3 small-width aliases to `zext` lowering.
- `0.0021`: B2 dead literal `LOAD` inttoptr deferral.
- `0.0020`: B1 non-literal `%word` aliases.
- `0.0017`: G1 adaptive GC threshold.
- `0.0001`–`0.0016`: base extraction, packed arenas/Q16/search/
  checkpoint, C Q16 kernels, brevity, compiler audit/lowering graph,
  opaque-pointer lowering and literal aliases.

## Limits

- VeIR core currently covers scalar arithmetic/CFG/block-argument subset;
  memory, aggregates, poison/provenance, full MLIR dialect tooling and
  compiler-pipeline integration remain future work.
- IR fold is constant folding plus branch pruning; certified proof
  certificates are hosted in DLM's rewrite layer, not in Maru core.
- B1–B8 optimization metrics were measured on the deterministic Maru
  compiler image and test fixtures; full `verify.sh`/`verify_all.sh` are
  long-running regression suites and are not rerun for every version.

## Origin and license

Maru is vendored under `LICENSE.maru`; see `maru.lock`. The base
extraction comes from the Maru portion of `dlm_v0.0556` (features up to
0556). The DLM logical kernel and agent are not part of this tree.
