# maru v0.0024

Standalone Maru language/compiler/runtime implementation. This tree contains
the Maru evaluator, LLVM IR compiler (`emit-llvm.l`), freestanding runtime and
C FFI shims, bootstrap/self-host tools, Maru-only tests, and release records.
The DLM logical kernel and agent are not part of this tree.

`maru_v0.0024` keeps the same Maru language syntax/reader as `maru_v0.0015`;
changes in `0016`–`0024` are in LLVM IR emission/optimization and GC policy.

## Latest state (v0.0024)

- **B5 unused-inttoptr suppression** (`0.0024`): `emit-gen-buffer` pre-computes
  dead `inttoptr %oop` emitter outputs (arith, cmp, NEG, LOGIC-NOT, LOAD-I8,
  STORE-I8, INTTOPTR) whose result has no live later references; emitters skip
  only the final `inttoptr` line while recording aliases. `dead_all 345 -> 0`,
  `inttoptr` total 3486 -> 3141, `.ll` lines 51835 -> 51490.
- **B4 STORE-I8 small alias** (`0.0023`): STORE-I8 reuses an i8 small alias
  for `store i8`/`zext` and omits `ptrtoint %oop val to i8`; residual pairs
  3 -> 0, ptrtoint rows 2175 -> 2172, lines 51838 -> 51835.
- **O3 small-width aliases** (`0.0022`): `*small-alias*` for cmp i1 results
  and LOAD-I8 i8 results; `word-operand` emits `zext i1/i8 ... to %word`
  instead of `ptrtoint %oop ... to %word`; residual pairs 248 -> 3 (i1 233 +
  i8 12 removed), ptrtoint 2420 -> 2175.
- **B2 dead-literal deferral** (`0.0021`): `emit-gen-buffer` suppresses
  unreferenced literal `LOAD` `inttoptr` lines while preserving word aliases;
  `dead_lit 2428 -> 0`, lines 54266 -> 51838 (`PREREG-MISS`: dead_all predicted
  239, observed 332, baseline non-literal dead retained).
- **B1 non-literal word aliases** (`0.0020`): `*word-alias*` extended to
  INTTOPTR/`NEG`/LOGIC-NOT `%word` producers; residual word_reg roundtrip
  111 -> 0, lines 54377 -> 54266, ptrtoint 2531 -> 2420.
- **G1 adaptive GC threshold** (`0.0017`, retained): `gc/adaptive-gc-factor=2`,
  floor `gc/min-allocations-until-gc=131072`, guarded `threshold > 1` update.
- **G2/G3 probes** (`0.0018`/`0.0019`): recorded PREREG-MISS and retracted;
  final tree keeps the G1 baseline and structural gates.
- **Cumulative B1–B5** (`maru_v0.0019` -> `v0.0024`): `.ll` lines
  54377 -> **51490** (-2887), residual roundtrip pairs 359 -> **0**,
  dead_lit 2428 -> **0**, dead_all 345 -> **0**, ptrtoint rows 2172,
  language syntax unchanged.
- Verification records: `opt -passes=verify` rc0, self-host fixed point at
  generation 2 (`out/selfhost24.log`), full `verify.sh` PASS with
  `V0024-MARU-ALL-PASS`, differential semantic outputs equal across the five
  B2–B5 test comparisons (`G-B2-SEMANTIC` … `G-B5-SEMANTIC`).

## Version history

- `0.0024`: B5 suppress unused inttoptr emitter outputs; `G-DEAD-OOP-B5`,
  `G-B5-SEMANTIC`; `V0024-MARU-ALL-PASS`.
- `0.0023`: B4 STORE-I8 reuses i8 small alias; all residual pairs zero;
  `G-STORE-I8-ALIAS-B4`, `G-B4-SEMANTIC`.
- `0.0022`: O3 small aliases lower to zext at `word-operand`;
  `G-SMALL-ALIAS-B3`, `G-B3-SEMANTIC`.
- `0.0021`: B2 defer dead literal LOAD inttoptr; `G-LITERAL-DEFER-B2`,
  `G-B2-SEMANTIC`.
- `0.0020`: B1 extend word-alias to non-literal `%word` producers;
  `G-WORD-ALIAS-B1`.
- `0.0019`: C0 structural gates kept; G3 prefilter probe retracted.
- `0.0018`: G2 free-list candidate probe retracted.
- `0.0017`: G1 adaptive GC threshold + STORE-OOP guard cleanup.
- `0.0016`: literal word-alias propagation + native PC profiler.
- `0.0015`: ADDR/CALL opaque-pointer bitcast cleanup; `G-ADDR-CALL-LOWERING`.
- `0.0010`–`0.0014`: BRIF/LOGIC-NOT/opaque-load/store lowering and bounded
  lowering certificates.
- `0.0001`–`0.0008`: base extraction, packed arenas/Q16/search/checkpoint,
  C Q16 attention/batch/Adam kernels, brevity forms, compiler audit/lowering
  graph.

## Layout

- `src/maru/` — evaluator/GC/reader/printer (`source/evaluator/`), LLVM
  compiler (`source/compiler/emit-llvm.l`), platform/C shims
  (`source/platforms/`, `source/c/`), language modules (`bel.l`, `adt.l`,
  `pattern.l`, `patc.l`, `arc.l`, `brevity.l`, `signature.l`, ...),
  `boot.l`, and `tools-for-build/`.
- `channel.lst` — core channel sources loaded into the runtime.
- `src/maru/source/c/maru_packed.c` — freestanding typed memory, Q16 scalar/grid/
  tensor kernels, hash/bitset, FNV-1a, atomic checkpoint syscalls; BearSSL/TLS
  shims built when BearSSL is available.
- `src/maru/source/evaluator/arrays.l` — C FFI declarations and `mb-q16-*`
  kernel bindings (`matvec`, `linear-bwd`, `topk`, `softmax`, `layernorm`,
  `adam-step!`, `sign-step!`) plus memory-block/packed operations.
- `src/maru/source/arena.l`, `sparse.l`, `nondet.l`, `checkpoint.l`,
  `dectree.l` — packed SoA arenas, bitset/open-address hash, Undo Trail and
  choice/best-first/beam search, atomic binary checkpoints, balanced
  decision-tree dispatch.
- `runtime/seed/maru-seed` — ordinary seed used to rebuild the compiler image.
- `runtime/maru-socket` (+ `.ll`, `.payloads.json`) — built compiler-source
  runtime; latest `.ll` has 51,490 lines.
- `tools/build_maru_socket.sh` — rebuild runtime from seed.
- `tools/selfhost_fixedpoint.sh` — seed -> image0 -> image1.. fixed-point check
  (expected generation 2).
- `verify.sh` / `verify_all.sh` — 56 standalone Maru gates and fixed-point/full
  suite markers (`V0024-MARU-ALL-PASS`, `V0024-ALL-SUITES-PASS`).
- `tools/audit_*` — lowering/alias/GC/B1–B5 audit scripts; `tools/check_b*_semantic.py`
  — pre/post runtime differential semantic checks.
- `tests/` — Maru-only language/runtime/compiler fixtures.
- `docs/release-0001.md` … `docs/release-0024.md` — release records.

## Building and verifying

### Requirements

- Linux x86-64 with `bash`, `clang`, `python3`, `realpath`, `cmp`, `find`.
- BearSSL checkout for TLS/crypto/trust-anchor objects; default
  `/research/BearSSL`, override `BEARSSL_DIR`.
- Ordinary seed binary `runtime/seed/maru-seed` (included). Do not use the
  built `runtime/maru-socket` as the normal seed because it embeds a source
  snapshot and can hide source edits. Override with `SEED=/path/to/maru-seed`.

### Rebuild and fixed point

```bash
cd /research/maru_v0.0024
bash tools/build_maru_socket.sh          # ~45-70 s; writes runtime/maru-socket(.ll/.payloads.json)
bash tools/selfhost_fixedpoint.sh        # ~2-3 min; expects image2 == image1
```

The build copies `src/maru/` to a temporary work directory, runs the seed over
the bootstrap chain to emit `compiler.ll`, compiles C shims with freestanding
flags, links the static freestanding ELF with clang, and writes
`runtime/maru-socket`, `runtime/maru-socket.ll`, and
`runtime/maru-socket.payloads.json`.

### Verify

```bash
bash verify.sh        # 56 offline Maru gates; prints V0024-MARU-ALL-PASS
bash verify_all.sh    # verify.sh + self-host fixed point; V0024-ALL-SUITES-PASS
```

`verify.sh` uses the prebuilt runtime unless `--rebuild` is passed. Latest
verified state: `verify.sh` rc0 (`out/verify24.log`), selfhost generation 2
(`out/selfhost24.log`), `opt -passes=verify` rc0 on `runtime/maru-socket.ll`,
and B1–B5 semantic differential tests `diffs=0`.

### Build notes

- `clang` may print a harmless `overriding the module target triple` warning;
  success ends with `BUILT ...` and exit code 0.
- BearSSL is required for a complete TLS-capable runtime.
- The seed predates `safe`/`onerr`/`error-hook`; bootstrap code executed by the
  seed must avoid those forms.
- Do not edit `runtime/maru-socket.ll` manually; rebuild from `src/maru/` and
  run `tools/selfhost_fixedpoint.sh` after compiler/evaluator changes.
- `memory-block/length` reports bytes; Q16 tensor kernels use i64 element
  offsets (`element * 8` bytes).
- `runtime/maru-socket.ll` and the selfhost fixed point are deterministic from
  the checked-in seed.

## Origin and license

Maru is vendored under `LICENSE.maru`; see `maru.lock`. The base extraction
comes from the Maru portion of `dlm_v0.0556` (features up to 0556). The DLM
logical kernel and agent are not part of this tree.
