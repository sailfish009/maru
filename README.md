# maru v0.0005

> v0.0004: adds C Q16 attention/batch-row kernels (see `docs/release-0004.md`); `verify.sh` -> `V0004-MARU-ALL-PASS`.

Standalone **Maru** implementation (`maru_v0.0003`), separated from `dlm_v0.0557`.
This tree contains the Maru runtime/compiler sources, bootstrap/self-host tools,
Maru-only language/compiler/runtime tests, and documentation. DLM (`src/dlm`,
agent/dialogue/network-provider code) is not included.

## Version summary

- **v0.0001 (base extraction)**: minimal Maru core/runtime/compiler extracted from
  the Maru part of `dlm_v0.0556`, with language forms/compiler passes up to the
  extreme-language work (ADT checks, nested/match patterns, `letrec`, `safe/onerr`,
  runtime special-form synthesis, partial evaluation, tail calls, etc.).
- **v0.0002**: opaque packed SoA arenas, non-boxing typed/Q16 primitives, Undo
  Trail, lazy choice/best-first search, bitset/open-address hash, atomic binary
  checkpoints, balanced decision-tree dispatch.
- **v0.0003**:
  - 7 freestanding C Q16 tensor kernels over opaque `<memory-block>` contiguous
    **i64** elements (`mb-q16-*` bindings in `evaluator/arrays.l`):
    - `mb-q16-matvec` (optional bias via negative element offset)
    - `mb-q16-linear-bwd` (accumulates `dW` and `dx`)
    - `mb-q16-topk` (deterministic O(n·k), ties choose smaller index)
    - `mb-q16-softmax`
    - `mb-q16-layernorm`
    - `mb-q16-adam-step!` (Q16 Adam, gradient scale 256, ratio clamp ±4.0 Q16)
    - `mb-q16-sign-step!` (3-value loss-gradient descent: `w -= lr` when
      `g > threshold`, `w += lr` when `g < -threshold`)
  - `memory-block` constructor now records byte capacity in its size slot, so
    `memory-block/length` reports the allocated byte count (previously 0);
    gate `G-MEMBLOCK-LEN`.
  - `G-Q16-KERNELS`, `G-Q16-KERNEL-BENCH` gates; `G-ARITH-PEEP` ptrtoint
    threshold updated 6300 → 7200 for the new C-FFI bindings (observed 6882).
- i64 elements are used instead of int32 for the tensor kernels to avoid Q16
  Adam second-moment overflow.

## Layout

- `src/maru/` — Maru source: evaluator/GC/reader/printer (`source/evaluator/`),
  LLVM compiler (`source/compiler/`), platforms/C shims (`source/platforms/`,
  `source/c/`), language modules (`bel.l`, `adt.l`, `pattern.l`, `patc.l`,
  `arc.l`, `signature.l`, ...), `boot.l`, and `tools-for-build/`.
- `channel.lst` — core channel: `src/maru/boot.l`, `arc.l`, `conversion.l`,
  `arena.l`, `sparse.l`, `nondet.l`, `checkpoint.l`, `dectree.l`.
- `src/maru/source/c/maru_packed.c` — native freestanding primitives: typed
  memory, Q16 scalar/grid/tensor kernels, open-addressing hash, bitset, FNV-1a
  checksum, atomic checkpoint syscalls.
- `src/maru/source/evaluator/arrays.l` — C FFI declarations and vm-functions:
  `mb-typed-load/store`, `mb-copy-range`, `mb-zero`, packed-grid kernels,
  `mb-q16-mul/div`, `mb-q16-matvec`, `mb-q16-linear-bwd`, `mb-q16-topk`,
  `mb-q16-softmax`, `mb-q16-layernorm`, `mb-q16-adam-step!`,
  `mb-q16-sign-step!`, hash/bitset raw kernels, file checkpoint syscalls.
- Language modules in `src/maru/source/`:
  - `arena.l`: `define-packed-struct` / `define-packed-grid` opaque SoA arenas
    with typed fields (`i8/i16/i32/i64/q16/bit`) and Q16 dot/add/sum/fill.
  - `sparse.l`: memory-block bitset (`bitset-*`) and open-addressing integer hash
    (`hash-*`).
  - `nondet.l`: byte-granular Undo Trail (`trail-*`, `with-branch`) and lazy
    choice streams / best-first / bounded top-K beam (`choice-*`, `best-first`,
    `choice-top-k`).
  - `checkpoint.l`: atomic header+payload binary checkpoint
    (`checkpoint-save/load`, `packed-grid-save/load`, schema hash, FNV-1a
    checksum, tmp+fsync+rename).
  - `dectree.l`: balanced symbol-tag decision-tree `match-dt`.
- `runtime/seed/maru-seed` — ordinary seed used to rebuild the compiler-source image.
- `runtime/maru-socket` (+ `.ll`, `.payloads.json`) — built compiler-source runtime.
- `tools/build_maru_socket.sh` — rebuild `runtime/maru-socket` from the seed.
- `tools/selfhost_fixedpoint.sh` — self-host fixed point check (seed → image0 → image1…).
- `tools/measure_kernel_bench.py` — wall-clock comparison of C Q16 matvec vs
  interpreted `<array>` loop.
- `verify.sh` / `verify_all.sh` — standalone Maru gates (41 gates) and
  fixed-point verification.
- `tests/` — Maru-only fixtures + support helpers (`emit`, `l-len`, `l-nth`, `l-map`, ...),
  including `test_tensor_kernels.l`, `test_memblock_len.l`, `bench_kernel_c.l`,
  `bench_kernel_interp.l`.
- `docs/release-0001.md`, `docs/release-0002.md`, `docs/release-0003.md` —
  release notes and verified feature summaries.

## Building from source

### Requirements

- Linux x86-64 environment with `bash`, `clang`, `python3` (embedded-source
  generator), `realpath`, `cmp`, and `find`.
- BearSSL source checkout for freestanding TLS/crypto/trust-anchor objects.
  Default path `/research/BearSSL`; override with `BEARSSL_DIR=/path/to/BearSSL`.
  The build expects `$BEARSSL_DIR/src` and `$BEARSSL_DIR/inc` and compiles
  BearSSL C sources itself (all files except `src/rand/sysrng.c`).
- An ordinary Maru seed binary: `runtime/seed/maru-seed` (included). Do not use
  the built `runtime/maru-socket` as the normal seed: it carries an embedded
  source snapshot and can hide source edits. Override with `SEED=/path/to/seed`.

Prebuilt `runtime/maru-socket`, `runtime/maru-socket.ll`, and
`runtime/maru-socket.payloads.json` are included, so `verify.sh` works without
rebuilding.

### 1. Rebuild the compiler-source image (`tools/build_maru_socket.sh`)

```bash
cd /research/maru_v0.0003
bash tools/build_maru_socket.sh                 # writes runtime/maru-socket (+ .ll, .payloads.json)
bash tools/build_maru_socket.sh /tmp/maru-out   # optional explicit output path
SEED=/path/to/maru-seed BEARSSL_DIR=/opt/BearSSL bash tools/build_maru_socket.sh
```

The script is a thin driver around `src/maru/tools-for-build/build-compiler-image.sh`:

1. Creates a temporary work directory and copies `src/maru/` there (no in-tree
   build directory is polluted).
2. Normal path (without `--self`): copies `source/` and `boot.l`, runs
   `embed-compiler-sources.py`, then runs the seed binary with `-O` over the
   bootstrapping chain (`prepare` → `boot.l` → `host-ready` → `early` →
   `boot.l` → `late` → `load-platform` → `image/eval.l` → `run-compiler`) to
   emit `compiler.ll`.
3. Compiles the C shims (`array_view_join.c`, `maru_crypto_shim.c`,
   `maru_packed.c`; with BearSSL also `maru_bearssl.c`, `maru_tls.c`,
   `maru_ta.c`, `maru_dns.c`, and BearSSL objects) with freestanding flags
   (`-ffreestanding -fno-stack-protector -fno-builtin`).
4. Links the emitted LLVM IR and C objects as a static freestanding ELF
   (`clang -O3 -fPIE -nostdlib -nostartfiles -ffreestanding ... -Wl,-Bstatic,-no-pie`)
   and writes `runtime/maru-socket`, `runtime/maru-socket.ll`, and
   `runtime/maru-socket.payloads.json`.

A normal build takes roughly 35–40 seconds on the reference machine and ends with
`BUILT /research/maru_v0.0003/runtime/maru-socket`. Reference build metrics
(current tree, `maru-seed`):
- `runtime/maru-socket.ll`: ~52,714 lines / 2,690,936 bytes
- `runtime/maru-socket`: 1,306,568 bytes; `.text` 1,179,335 bytes
- `ptrtoint %oop`: 6,882 (gate `G-ARITH-PEEP` threshold 7,200)
- C matvec vs interpreted `<array>` benchmark (32×32 × 200 calls, startup
  subtracted, best-of-2; varies by run): latest observed
  `KERNEL-BENCH base_ms=108.8 c_ms=0.28 interp_ms=180.50 speedup=645.5x`
  (earlier runs 668–774x). Caveat: interpreted baseline calls C
  `mb-q16-mul` per element, isolating loop overhead; full transformer step
  includes attention/backward/Adam and shows lower speedup.

### 2. Self-host fixed point (`tools/selfhost_fixedpoint.sh`)

```bash
bash tools/selfhost_fixedpoint.sh
# [image0] from seed maru-seed
# [image1] self
# [image2] self
#   fixed point reached at image2 (.ll identical to image1)
# PASS: self-host fixed point at generation 2
```

- `image0` is built from `runtime/seed/maru-seed` in normal mode.
- `image1..` are built with `build-compiler-image.sh --self <prev> <next>`: the
  previous compiled image runs `boot.l image/generate.l` and compiles the next image.
- Generations are compared by byte-identical `.ll` (`cmp` on `image{n-1}.ll` vs
  `image{n}.ll`); default `GENS=3` (override with `GENS=...`, `SEED=...`).
- Expected result for this tree: generation 2 (takes about 2 minutes).

### 3. Verify

```bash
bash verify.sh        # offline Maru language/compiler/runtime gates (41 gates)
bash verify_all.sh    # verify.sh + self-host fixed point
```

`verify.sh` uses the prebuilt `runtime/maru-socket` if present (pass `--rebuild`
to call `tools/build_maru_socket.sh` first). `verify_all.sh` runs `verify.sh` and
`tools/selfhost_fixedpoint.sh` and prints `V0003-ALL-SUITES-PASS`.

Gate list (41): language/compiler/ADT/tail/PE/packed/sparse/nondet/checkpoint/
dectree plus v0.0003 `G-Q16-KERNELS`, `G-Q16-KERNEL-BENCH`, `G-MEMBLOCK-LEN`.
Latest `verify.sh` run: `V0003-MARU-ALL-PASS` (~11s); self-host fixed point:
generation 2 (~1m55s).

### Build notes / pitfalls

- `clang` may print a harmless `overriding the module target triple` warning;
  success is `BUILT ...` and exit code 0.
- BearSSL must be available for a complete TLS-capable runtime; without it the
  link cannot produce the full runtime.
- The seed predates `safe`/`onerr`/`error-hook`: bootstrap code executed by the
  seed must not call those forms. Runtime tests/user programs on the newly built
  `maru-socket` support them.
- Do not edit `runtime/maru-socket.ll` manually; rebuild from `src/maru/`. After
  compiler/evaluator changes, run `tools/selfhost_fixedpoint.sh` and
  `verify_all.sh`.
- `memory-block/length` returns **bytes** (v0.0003 constructor records capacity);
  Q16 tensor kernels use i64 element offsets (`element * 8` bytes).
- The self-host fixed point and `runtime/maru-socket.ll` are deterministic from
  the checked-in seed.

## Quick start

```bash
cd /research/maru_v0.0003
bash verify.sh                 # offline Maru gates
bash verify_all.sh             # gates + self-host fixed point
```

There is no in-tree `maru-repl.sh` in this standalone tree; use the built
`runtime/maru-socket` with `channel.lst` files for script/REPL experiments.

## Origin and license

Maru is vendored under `LICENSE.maru`; see `maru.lock`. The base extraction is
taken from the Maru portion of `dlm_v0.0556` (features 0521–0556); `maru_v0.0002`
adds packed-arena, nondeterministic, sparse-index, checkpoint and decision-tree
modules; `maru_v0.0003` adds the Q16 tensor kernels, memory-block byte-length
fix, and descent-convention `mb-q16-sign-step!`. The DLM logical kernel and agent
are not part of this tree.
