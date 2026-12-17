# maru v0.0002 — large-cell / nondeterministic deductive-learning kernel features

## Scope (from 0.0001)
This release implements the five language/runtime axes requested for DLM's 3D artificial brain
cell space (hundreds of thousands of cells, kernel-verdict-driven nondeterministic search,
LLM-like weight persistence), while keeping the Maru self-host fixed point:

1. **Opaque typed arena / SoA (`define-packed-struct`, `define-packed-grid`)**
   - `src/maru/source/c/maru_packed.c`: raw little-endian typed loads/stores (`i8/i16/i32/i64`,
     `q16` as signed 32-bit raw), `q16-mul/div`, `grid-dot/add/sum/fill` kernels, all freestanding
     and linked into the Maru image.
   - `src/maru/source/arena.l`: declarative packed struct/grid forms producing a single opaque
     `<memory-block>` arena per grid; typed fields are read/written directly with no per-cell heap
     object or `<cell-64>` boxing. Field types `i8/i16/i32/i64/q16/bit`; grid index is
     `x + w*(y + h*z)`.
   - 300,000-cell grid (`100x100x30`, stride 12 bytes = 3.6 MB single arena) exercised by
     `tests/test_packed.l` with Q16 dot/sum/add/fill.
2. **First-class nondeterministic control + Undo Trail (`nondet.l`)**
   - Undo Trail records byte-level `(memory-block offset width old)` entries; `trail-set!`,
     `trail-grid-set!`, `trail-rollback` restore in O(delta), `trail-commit/clear!`, and
     `with-branch` rolls back on an error and re-raises.
   - Lazy choice streams: `choice-of-list/range`, `choice-take/map/filter/append/append-lazy/bind`
     with thunk tails; `choice-take 4` forces only 4 generated nodes.
   - Best-first executor `best-first` with bounded frontier/expansions (10 expansions to find
     depth-20 goal on a branching tree) and bounded top-K beam `choice-top-k`.
3. **Non-boxing numeric kernel compilation + staging**
   - Native kernels `mb-grid-dot-q16/add-q16/sum-q16/fill32` and Q16 multiply/divide are compiled
     C primitives (evaluator vm-function wrappers in `evaluator/arrays.l`), avoiding boxed long
     objects in inner loops; `define-pe` staging from 0.0001 remains available for cell-template
     specialization.
4. **O(1) sparse structures + tail calls**
   - `src/maru/source/sparse.l`: 300k-bit bitset (`bitset-new/set!/clear!/test/count/first`) and
     open-addressing 64-bit integer hash (`hash-new/put!/get/has?/del!/count`), backed by opaque
     memory-block arenas and native C probing (50k insert/get/delete test).
   - Compiler tail-call support from 0.0001 (`tail`/`musttail` for direct/self-recursive calls)
     is retained; O(1) hash replaces linear `l-assoc` lookups for cell/predicate indices.
5. **Atomic binary checkpoint + decision-tree dispatch**
   - `src/maru/source/checkpoint.l`: 80-byte header (magic, version, width/height/depth,
     schema hash, kernel count, payload bytes, FNV-1a checksum, reserved) + raw payload; save to
     `<path>.tmp`, fsync, rename; load validates magic/version/dims/size/schema/checksum.
     `packed-grid-save/load` round-trips the entire 1,500-cell grid test (12,080-byte file).
   - `src/maru/source/dectree.l`: `match-dt` sorts literal symbol tags and emits a balanced
     `string-compare` decision tree (15-tag test: 15 comparisons in a balanced tree) instead of a
     linear chain.
- `channel.lst` now loads `arena.l`, `sparse.l`, `nondet.l`, `checkpoint.l`, `dectree.l`.
- Build embeds all new source files and compiles `maru_packed.c` in
  `build-compiler-image.sh` (normal and self-host builds).

## Verification (measured)
- `bash verify.sh` -> `V0002-MARU-ALL-PASS` (39 gates; new gates G-PACKED, G-SPARSE,
  G-NONDET, G-CHECKPOINT, G-DECTREE).
  - `G-PACKED`: 300,000 cells; struct/grid values, Q16 dot/sum/add/update.
  - `G-SPARSE`: 300k-bit bitset count/first/clear; 50k hash put/get/absent/delete/tombstone
    reuse.
  - `G-NONDET`: trail rollback after error (tag restored, delta 0), lazy take count 4,
    filter/map/bind, top-3 beam, best-first 10 expansions, limit 3 expansions.
  - `G-CHECKPOINT`: 12,080-byte checkpoint, `.tmp` absent after atomic save, schema mismatch,
    checksum corruption and 40-byte truncation rejected.
  - `G-DECTREE`: 15-tag dispatch correct, expansion has 15 `string-compare` calls and bounded
    nesting.
- `bash tools/selfhost_fixedpoint.sh` -> `PASS: self-host fixed point at generation 2`.
- `bash verify_all.sh` -> `V0002-ALL-SUITES-PASS`.
- Build from `runtime/seed/maru-seed` compiles `maru_packed.c` into the image and produces
  deterministic `.ll`/payload manifest.
- Measured build/output deltas (0.0001 -> 0.0002):
  `.ll` 41,805 -> 47,891 lines; `.ll` bytes 2,210,170 -> 2,489,625;
  `.text` 567,208 -> 585,784 B (+18,576 B); binary 1,221,168 -> 1,281,040 B (+59,872 B).
  The growth is the new compiled `mb-typed-*/hash-raw-*/bitset-raw-*/cp-file-*` wrappers and
  embedded source modules.
- Microbench (standalone runtime, channel load included; one run each, observed only):
  test_packed 107 ms (300k-cell 3.6 MB arena fill/sum/dot/update), test_sparse 526 ms
  (300k bitset loop + 50k hash entries), test_nondet 98 ms, test_checkpoint 108 ms,
  test_dectree 112 ms. These are observed wall times, not statistically controlled benchmarks.
- `G-ARITH-PEEP` threshold updated 5400 -> 6300 because the new C-wrapper vm-functions add
  `ptrtoint %oop` sites (measured 6,190); the arithmetic word-alias optimization remains active.

## Notes / limits
- Kernels are C-native freestanding primitives wrapped as Maru vm-functions; full user-level
  LLVM auto-vectorization of arbitrary `while` loops is not added (only raw `%word` arithmetic
  existing in 0.0001 plus these packed kernels).
- Choice streams are thunk-based lazy streams and best-first/beam executors; a general
  `reset/shift` delimited-continuation primitive is not implemented (Undo Trail handles
  transactional branch rollback).
- `match-dt` covers symbol-tag dispatch; `match-data`'s constructor/nested pattern path remains
  as in 0.0001 (quoted-symbol tags, nested fallback chain), with `match-dt` available as the
  balanced decision-tree compiler for tag families.
