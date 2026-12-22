# maru v0.0013 — opaque-pointer STORE-I8/CELL/OOP and SPONENTRY lowering

Base: maru_v0.0012. Pre-registration: `00-prereg-0013.sh`
(`docs/prereg-0013-opaque-stores.sha256`). Single memory-store/SPONENTRY emitter
family change with row-filtered A/B audit.

## Change
- `src/maru/source/compiler/emit-llvm.l`:
  - `STORE-I8`: typed `bitcast`/`[0 x i8]` GEP removed; opaque
    `getelementptr i8, %oop` + `store i8 ..., %oop`; output value register
    path (`zext`/`inttoptr`) preserved.
  - `STORE-CELL` / `STORE-OOP`: opaque GEP/store; removed identity
    `bitcast %oop %v to %oop` result casts by adding a `%gen` output-alias
    override for these two instructions (the stored value operand becomes the
    current value). An emitter-time current-value assignment was tried and
    discarded after it caused IR invalidity/segfault; `%gen`-time aliasing is
    the verified path.
  - `SPONENTRY` non-aarch64 branch: removed typed `[0 x %oop]` GEP and
    `%oop* -> %oop` bitcast; uses opaque `getelementptr %oop, %oop` + 2 regs.
- `tools/audit_memory_store_lowering.py`: row-filtered counts over instruction
  lines (leading TAB), so embedded compiler source strings do not inflate
  pattern counts.
- `verify.sh`: `G-OPAQUE-MEMORY-STORES`; marker `V0013-MARU-ALL-PASS`.

## Recorded A/B metrics (instruction rows, runtime/maru-socket.ll)
| metric | v0.0012 | v0.0013 |
|---|---:|---:|
| total .ll lines | 58,534 | **58,243** |
| bitcast instruction rows | 579 | **288** |
| `bitcast %oop` rows | 324 | **34** |
| typed `[0 x i8]` GEP rows | 8 | **0** |
| typed `[0 x %oop]` GEP rows | 140 | **0** |
| identity `bitcast %oop -> %oop` rows | 142 | **0** |
| typed `store i8 ..., i8*` rows | 5 | **0** |
| opaque `store i8 ..., %oop` rows | 0 | **5** |
| opaque `store %oop ..., %oop` rows | 0 | **142** |
| opaque `gep i8, %oop` rows | 21 | **29** |
| opaque `gep %oop, %oop` rows | 1,761 | **1,901** |

- S1 (typed/identity rows = 0) PASS; S2 (opaque store/GEP patterns) PASS;
  line reduction 291 >= 140 PASS.
- **Prereg S3 disclosure:** prereg S3 asked for bitcast row reduction >= 300;
  observed reduction is **291** (the scoped emitter families remove exactly
  291 bitcast rows). S3 is recorded as **FAILED by 9**, with no retrospective
  threshold change. Structural verification and all regression/self-host gates
  pass.
- `bash verify.sh` -> `V0013-MARU-ALL-PASS` (structural gate output explicitly
  records the S3 prereg miss); self-host fixed point gen 2;
  `verify_all.sh` -> `V0013-ALL-SUITES-PASS`.

## Honest limits
- Row-filtered structural A/B, not full LLVM semantics; the S3 numeric
  prereg criterion was an arithmetic overestimate and is retained as a
  negative result.
- Remaining 288 bitcast rows are predominantly `ADDR`/`CALL`/global typed
  pointer patterns (next v0.0014/v0.0015 candidates); full store/load
  refinement certificates are still needed.
