# maru v0.0012 — opaque-pointer memory load lowering

Base: maru_v0.0011. Pre-registration: `00-prereg-0012.sh`
(`docs/prereg-0012-opaque-memory.sha256`). Single-family compiler emitter
change targeting the `LOAD-I8` / `LOAD-CELL` / `LOAD-OOP` instruction emitters
identified by the lowering graph audit.

## Change
- `src/maru/source/compiler/emit-llvm.l`:
  - removed legacy typed-pointer `bitcast` to `[0 x i8]*` / `[0 x %oop]*` from
    load emitters;
  - replaced with opaque-pointer forms:
    - `getelementptr i8, %oop base, %word index` + `load i8, %oop ptr`
    - `getelementptr %oop, %oop base, %word index` + `load %oop, %oop ptr`
  - adjusted n-regs/output register positions so the last register remains the
    load result (including the LOCAL LITERAL LOAD-OOP path).
- `tools/audit_memory_load_lowering.py`: A/B structural audit against v0.0011
  runtime IR (lines, bitcast counts, typed/opaque load and GEP counts).
- `verify.sh`: `G-OPAQUE-MEMORY-LOADS`; marker `V0012-MARU-ALL-PASS`.

## Recorded A/B metrics (runtime/maru-socket.ll)
| metric | v0.0011 | v0.0012 |
|---|---:|---:|
| total .ll lines | 60,062 | **58,534** |
| total `bitcast` | 3,731 | **2,199** |
| `bitcast %oop` | 2,121 | **589** |
| `load %oop, %oop*` | 5,998 | **4,485** |
| `load %oop, %oop` (opaque) | 0 | **1,513** |
| `load i8, i8*` | 19 | **0** |
| `load i8, %oop` (opaque) | 0 | **19** |
| typed `getelementptr [0 x %oop]` | 1,651 | **142** |
| opaque `getelementptr %oop, %oop` | 256 | **1,765** |

- `G-OPAQUE-MEMORY-LOADS PASS`
- full `bash verify.sh` -> `V0012-MARU-ALL-PASS`; self-host fixed point
  generation 2; `verify_all.sh` -> `V0012-ALL-SUITES-PASS`.
- clang compiles the emitted `.ll` during build/self-host bootstrap.

## Honest limits
- This covers load lowering only. `STORE-I8`/`STORE-CELL`/`STORE-OOP` and
  remaining typed pointer uses (142 `[0 x %oop]` and 10 `[0 x i8]` snippets)
  remain for subsequent single-variable experiments.
- Structural A/B + full suite/self-host regression, not a full LLVM semantics
  proof; bounded refinement certificates for these new rules are future work.
