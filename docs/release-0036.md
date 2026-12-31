# Maru v0.0036 — PEQC prototype: deterministic async/semaphore subset

Base `maru_v0.0035` untouched; `veir-ir.l`, `veir-meta.l`, `veir-lang.l` byte-identical to v0.0034/v0.0035; new work only in `src/maru/source/peqc.l`. Runtime rebuild PASS (`out/build_peqc_0036.log`) and self-host fixed point generation 2 PASS (`out/selfhost_0036.log`).

## What was added

- **Async/semaphore AST statements** in the restricted PEQC-inspired verifier:
  - `(async body)` — queue a task;
  - `(sem-init name count)` — concrete counter semaphore;
  - `(sem-post name)` — increment counter;
  - `(sem-wait name)` — block task until counter > 0, then decrement.
- **Deterministic FIFO scheduler** with `*pq-fuel* = 1000`: tasks execute one top-level statement per step; task-local scalar env copied from main; shared array memory.
- **Explicit error checks**:
  - shared array writes across two tasks, or main/task overlap → `shared_write_race` / `main_task_race`;
  - scalar writes in async tasks → `async_scalar_write`;
  - nested async → `nested_async`;
  - blocked wait with no progress → `deadlock`;
  - step fuel exhaustion → `fuel_exhausted`;
  - symbolic semaphore init → `symbolic_semaphore`; unknown semaphore → `unknown_sem:<name>`.
- Existing hybrid concrete-symbolic evaluator, normalization, liveout equivalence, fingerprints and certificate/tamper checks retained.

## Tests / gate `G-MARU-PEQC-ASYNC-0036`: 52/52 PASS

`tests/test_peqc.l` adds:
- async pipeline with disjoint writes `C1`/`C2` and semaphore sync vs sequential program → **equivalent**;
- deadlocked wait → `error|deadlock`;
- shared array race → `error|shared_write_race`;
- scalar write in async task → `error|async_scalar_write`;
- symbolic semaphore init → `error|symbolic_semaphore`;
- all v0035 normalization/equivalence/symbolic-rejection/certificate tests retained;
- regression v0034 language, v0033 meta3, v0029 core pass.

Manifest: `out/peqc_0036_manifest.json`; audit: `out/peqc_0036_audit.json`; suite `V0036-MARU-PEQC-ASYNC-ALL-PASS`.

## Honest limits

- This is a **restricted deterministic cooperative scheduler**: tasks are one-statement granular, semaphores are concrete counters, shared-array writes are conservatively rejected when arrays overlap across tasks, and task scalar writes are rejected; it does not implement PEQC-MLIR's full hierarchical async semantics, conditional CDAG, MLIR-AIR/AIE lowering, or a mechanized proof of semantic preservation.
- `sem-wait` is intended at task top-level; nested waits inside `if`/`repeat` follow sequential main semantics and are not modeled as blocking scheduler events.
- The certificate remains fingerprint/result certificate, not an ITP proof.

## Reproduce

```bash
cd /research/maru_v0.0036
./verify.sh
# G-MARU-PEQC-ASYNC-0036 PASS
# V0036-MARU-PEQC-ASYNC-ALL-PASS
```
