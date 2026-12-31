# maru_v0.0068 — DLM-relevant list-mutation primitive parity: native Maru runtime vs Lean verified interpreter

## Scope
- Base: `maru_v0.0067` frozen. No vendor patch and no new vendor copy: `vendor/lean-nano-llvm-alias-0067/` reused unchanged. Reference `/research/lean-nano-llvm` and v0044–v0067 vendors untouched.
- Frozen external runtime: `/research/maru_v0.0034/runtime/maru-socket` (the Maru runtime DLM v0.0883 invokes) with frozen `maru_v0.0034/channel.lst` and `tests/support.l`; Maru tree not modified.
- New tool: `tools/run_dlm_primitive_parity_0068.py`.
- Gate `G-MARU-DLM-PRIMITIVE-PARITY-0068`; suite `V0068-MARU-DLM-PRIMITIVE-PARITY-ALL-PASS`; v0036–v0067 retained.

## Parity protocol
- Native Maru side: generated probe source loads core Maru runtime, constructs a pair `(cons 1 2)`, applies `set-car`/`set-cdr` with case values, emits `@@SET (<car> <cdr>)@@`; parser decodes printed observable integers.
- Lean side: actual `@m_set-car.code` and `@m_set-cdr.code` extracted verbatim from frozen normalized alias-stripped IR (`out/maru_socket_normalized_0039_noalias_0042.ll`), combined with a driver allocating `[2 x ptr]`, storing pointer values, calling the actual functions, loading both slots, returning `a*1000+b`; executed by Lean 4.28.0 verified interpreter CLI `--deterministic`.
- Cases (2): `(11,22)` → `11022`; `(7,123)` → `7123`.
- 2 native executions, 2 Lean CLI executions; parity compares native observable pair with Lean result.

## Results
- Native 2/2 `@@SET (...)@@` matched expected pairs.
- Lean 2/2 `OK: i64 11022` / `OK: i64 7123`.
- Parity 2/2 PASS.
- No prereg deviations.

## Limits
- Parity is at **printed observable integer** level for list-mutation primitives; it does not assert raw Maru tagged-pointer representation equality. The probe is a standalone list-store primitive test, not an end-to-end DLM proof-store execution trace comparison. This is the first gate directly comparing the native runtime used by DLM with the Lean verified interpreter on actual runtime functions.

## Verification
- `verify.sh` runs v0068 gate, transitively rerunning v0067→v0036 retained gates (~8m).
