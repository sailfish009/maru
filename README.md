# maru v0.0002

Standalone **Maru** implementation (`maru_v0.0002`), separated from `dlm_v0.0557`.
Version 0.0002 adds the large-cell / nondeterministic deductive-learning kernel
features: opaque packed SoA arenas, non-boxing typed/Q16 primitives, Undo Trail,
lazy choice/best-first search, bitset/open-address hash, atomic binary checkpoints,
and balanced decision-tree dispatch.
This tree contains only the Maru runtime/compiler sources, build and self-host tools,
Maru language/compiler/runtime tests, and Maru documentation. DLM (`src/dlm`, `data/`,
agent/dialogue/network-provider code) is not included.

## Layout

- `src/maru/` — Maru source: evaluator/GC/reader/printer (`source/evaluator/`),
  LLVM compiler (`source/compiler/`), platforms/C shims (`source/platforms/`, `source/c/`),
  language modules (`bel.l`, `adt.l`, `pattern.l`, `patc.l`, `arc.l`, `signature.l`, ...),
  `boot.l`, and `tools-for-build/`.
- `channel.lst` — core channel: `src/maru/boot.l`, `arc.l`, `conversion.l`,
  `arena.l`, `sparse.l`, `nondet.l`, `checkpoint.l`, `dectree.l`.
- `source/c/maru_packed.c` — native freestanding primitives for typed memory, Q16 kernels,
  integer hash, bitset, FNV-1a checksum and atomic checkpoint syscalls (linked by the build).
- `runtime/seed/maru-seed` — ordinary seed used to rebuild the compiler-source image.
- `runtime/maru-socket` (+ `.ll`, `.payloads.json`) — built compiler-source runtime.
- `tools/build_maru_socket.sh` — rebuild `runtime/maru-socket` from the seed.
- `tools/selfhost_fixedpoint.sh` — self-host fixed point check (seed -> image0 -> image1...).
- `verify.sh` / `verify_all.sh` — standalone Maru gates (39 gates) and fixed-point verification.
- New v0.0002 language modules:
  - `arena.l`: `define-packed-struct` / `define-packed-grid` opaque SoA arenas with
    typed field access (`i8/i16/i32/i64/q16/bit`) and Q16 dot/add/sum/fill kernels.
  - `sparse.l`: memory-block bitset (`bitset-*`) and open-addressing integer hash (`hash-*`).
  - `nondet.l`: byte-granular Undo Trail (`trail-*`, `with-branch`) and lazy choice streams /
    best-first / bounded top-K beam (`choice-*`, `best-first`, `choice-top-k`).
  - `checkpoint.l`: atomic binary header+payload checkpoint (`checkpoint-save/load`,
    `packed-grid-save/load`, schema hash + FNV-1a checksum + rename).
  - `dectree.l`: balanced symbol-tag decision-tree form `match-dt`.
- `tests/` — Maru-only fixtures + support helpers (`emit`, `l-len`, `l-nth`, `l-map`).
- `maru_dialect.md` — the Lisp dialect this tree uses.
- `docs/release-0001.md`, `docs/release-0002.md` — release notes and verified feature summary.

## Building from source

### Requirements

- Linux x86-64 environment with `bash`, `clang`, `python3` (used by the embedded-source
  generator), `realpath`, `cmp`, and `find`.
- BearSSL source checkout for the freestanding TLS/crypto/trust-anchor objects. Default path is
  `/research/BearSSL`; override with `BEARSSL_DIR=/path/to/BearSSL`. The build expects
  `$BEARSSL_DIR/src` and `$BEARSSL_DIR/inc` and compiles BearSSL's C sources itself (all files
  except `src/rand/sysrng.c`, which needs libc).
- An ordinary Maru seed binary: `runtime/seed/maru-seed` (already included). Do not use the built
  `runtime/maru-socket` as the normal seed: it carries an embedded source snapshot and can hide
  source edits (the build script documents this in its header). A custom seed path can be passed
  with `SEED=/path/to/seed`.

Prebuilt `runtime/maru-socket`, `runtime/maru-socket.ll`, and
`runtime/maru-socket.payloads.json` are included, so `verify.sh` works without rebuilding.

### 1. Rebuild the compiler-source image (`tools/build_maru_socket.sh`)

```bash
cd /research/maru_v0.0001
bash tools/build_maru_socket.sh                 # writes runtime/maru-socket (+ .ll, .payloads.json)
bash tools/build_maru_socket.sh /tmp/maru-out   # optional explicit output path
SEED=/path/to/maru-seed BEARSSL_DIR=/opt/BearSSL bash tools/build_maru_socket.sh
```

The script is a thin driver around `src/maru/tools-for-build/build-compiler-image.sh`:

1. Creates a temporary work directory and copies `src/maru/` there (no in-tree build directory is
   polluted).
2. Normal path (without `--self`): copies `source/` and `boot.l`, runs
   `src/maru/tools-for-build/embed-compiler-sources.py` to embed the source/template payloads,
   then runs the seed binary with `-O` over the bootstrapping chain
   (`prepare` → `boot.l` → `host-ready` → `early` → `boot.l` → `late` → `load-platform` →
   `image/eval.l` → `run-compiler`) to emit `compiler.ll`.
3. Compiles the C shims (`array_view_join.c`, `maru_crypto_shim.c`, `maru_packed.c`; with
   BearSSL also `maru_bearssl.c`, `maru_tls.c`, `maru_ta.c`, `maru_dns.c`, and all BearSSL
   objects) with freestanding flags (`-ffreestanding -fno-stack-protector -fno-builtin`).
4. Links the emitted LLVM IR and C objects as a static freestanding ELF
   (`clang -O3 -fPIE -nostdlib -nostartfiles -ffreestanding ... -Wl,-Bstatic,-no-pie`) and writes:
   - `runtime/maru-socket` (executable, ~1.28 MB in the reference build),
   - `runtime/maru-socket.ll` (LLVM IR, ~47.9k lines / ~2.5 MB),
   - `runtime/maru-socket.payloads.json` (embedded-source manifest).

A normal build takes roughly 30–35 seconds on the reference machine and ends with
`BUILT /research/maru_v0.0001/runtime/maru-socket`. The emitted `.ll` is deterministic and the
current source tree reproduces the prebuilt `.ll` byte-for-byte (and the payload manifest
identically) from `runtime/seed/maru-seed`.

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
- `image1..` are built with `build-compiler-image.sh --self <previous-image> <next-image>`:
  the previous compiled image runs `boot.l image/generate.l` and then compiles the next image.
- Each generation is compared by byte-identical `.ll` (`cmp` on `image{n-1}.ll` vs image{n}.ll);
  default `GENS=3` (override with `GENS=...`, `SEED=...`). A mismatch reports the first diff and
  exits non-zero.
- The expected result for this tree is generation 2 (`image0` and `image1` differ once because
  the seed uses the old loader; `image1` and `image2` match). No files in the tree are modified
  by this check (all generations live in a temporary directory).

### 3. Verify

```bash
bash verify.sh        # offline Maru language/compiler/runtime gates (39 gates)
bash verify_all.sh    # verify.sh + self-host fixed point
```

`verify.sh` uses the prebuilt `runtime/maru-socket` if present (pass `--rebuild` to call
`tools/build_maru_socket.sh` first). `verify_all.sh` runs `verify.sh` and
`tools/selfhost_fixedpoint.sh`.

### Build notes / pitfalls

- `clang` may print a harmless `overriding the module target triple` warning during the C/IR
  compile; success is indicated by `BUILT ...` and exit code 0.
- BearSSL must be available: without `$BEARSSL_DIR/src` the script prints a warning, leaves
  `maru_bearssl.o` absent, and the final link cannot produce a complete TLS-capable runtime.
- The seed constraint matters: `runtime/seed/maru-seed` predates the `safe`/`onerr` evaluator
  changes, so bootstrap code executed by the seed must not call `safe`/`onerr`/`error-hook`.
  Runtime tests and user programs run on the newly built `maru-socket`, which supports them.
- Do not edit `runtime/maru-socket.ll` manually; rebuild from `src/maru/`. If you change
  compiler/evaluator source, re-run both `tools/selfhost_fixedpoint.sh` and `verify_all.sh`.

## Quick start

```bash
cd /research/maru_v0.0001
./maru-repl.sh                 # interactive core Maru REPL
bash verify.sh                 # offline Maru language/compiler/runtime gates
bash tools/selfhost_fixedpoint.sh
bash verify_all.sh             # gates + self-host fixed point
```

## Origin and license

Maru is vendored under `LICENSE.maru`; see `maru.lock`. The base extraction is taken from the
Maru portion of `dlm_v0.0556` (features 0521-0556); `maru_v0.0002` adds the packed-arena,
nondeterministic, sparse-index, checkpoint and decision-tree modules above. The DLM logical
kernel and agent are intentionally not part of this tree.
