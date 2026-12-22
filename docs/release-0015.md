# maru v0.0015 — ADDR/CALL opaque-pointer bitcast cleanup

Base: maru_v0.0014. Single-variable emitter cleanup in
`src/maru/source/compiler/emit-llvm.l`:

1. **ADDR**: remove the `gep ...; bitcast %oop* -> %oop` pair and emit the
   result register directly as opaque `getelementptr %oop, %oop ..., %word 0`
   for both the generic and constant-array branches. Constant strings keep
   their existing `[N x i8]` GEP path.
2. **CALL (LOCAL indirect)**: remove the function-pointer `bitcast %oop X to
   %oop (...) *` and call the existing `%oop` local directly as the callee in
   opaque-pointer form (`call %oop %callee(...)`). All arities are covered by
   this branch.

Prereg: `00-prereg-0015.sh` + `00-prereg-0015.sha256`.

## A/B result (row-filtered TAB instruction rows)
| metric | v0.0014 | v0.0015 |
|---|---:|---:|
| lines | 58243 | 57972 |
| instruction rows | 48410 | 48139 |
| bitcast rows | 288 | 17 |
| `bitcast %oop*` rows | 254 | 0 |
| indirect-call bitcast rows (all arities) | 17 | 0 |
| indirect-call single-param rows (prereg regex) | 6 | 0 |
| typed GEP `%oop, %oop*` rows | 254 | 0 |
| ptrtoint rows (TAB) | 6148 | 6148 |
| ptrtoint `%oop` full-text occurrences | 6158 | 6158 |

`clang -x ir -c runtime/maru-socket.ll` succeeds (1 target-triple warning).

## Gate and prereg discipline
- `G-ADDR-CALL-LOWERING STRUCTURAL PASS` with explicit `PREREG-MISS` echo.
- **Prereg miss recorded**: prereg copied `ptrtoint_rows=6158` from the
  previous branch-audit full-text occurrence counter; the new row-filtered TAB
  metric is 6148 (unchanged 6148 -> 6148), while full-text remains 6158 -> 6158.
  The lowering did not touch ptrtoint; the miss is a metric-definition mismatch
  and is kept as a FAIL in `out/addr_call_lowering.json` (`prereg_miss`).
- Prereg also enumerated only the 6 single-param indirect-call casts; the
  broader all-arity count was 17 -> 0. Both are reported.
- Remaining 17 bitcast rows are object method target-function pointer casts
  (`bitcast %oop %r to %"<target-function>"*`), outside this single-variable
  ADDR/CALL cleanup.
- `bash verify.sh` -> `V0015-MARU-ALL-PASS`; self-host gen 2;
  `verify_all.sh` -> `V0015-ALL-SUITES-PASS`.

## Honest limits
- Structural equality is checked by row-filtered pattern counts, callee/ADDR
  form checks, clang LLVM IR parsing, full gate suite, and self-host fixed
  point; no formal equivalence proof for the CALL argument evaluation order or
  arbitrary callee type (opaque pointer types are not modeled in the v0.0014
  certificate registry for calls).
- `bitcast` to named struct pointer `%"<target-function>"*` remains.
