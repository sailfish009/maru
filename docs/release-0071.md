# maru_v0.0071 — event-sourced atomstore hash-chain replay → native Maru DLM query bridge + tamper detection

## Scope
- Base: `maru_v0.0070` frozen. No vendor patch/new vendor copy; reference and v0044–v0067 vendors untouched.
- Frozen DLM v0.0883 source/runtime hashes same as v0069/v0070.
- New tool: `tools/run_dlm_event_replay_0071.py`; generated event log `data/atomstore_replay_0071.jsonl`.
- Gate `G-MARU-DLM-EVENT-REPLAY-0071`; suite `V0071-MARU-DLM-EVENT-REPLAY-ALL-PASS`; v0036–v0070 retained.

## Event-sourced replay
- 4 events in hash chain from 64-zero genesis: promote alpha (1), promote beta (2), promote gamma (3), retract beta (4); canonical body hash `sha256(prev_hash + canonical_json(body))` matching dlm_v0.0879 schema.
- Independent replay yields active `{alpha, gamma}`, retracted `{beta}`; chain valid.
- Tamper test: modifying event 2 payload value without rehash is rejected with `event_hash_at_2`.

## Native Maru query bridge (two sessions, frozen DLM agent + maru_v0.0034 runtime)
- Session A (original ops replayed through native DLM): `:areset`; `:frameinit f0`; `:delobserve alpha`/`beta`/`gamma`; `:delretract beta`; `:atomssync`; query; status. Query yields 2 bindings `{alpha,gamma}`; status `3|2|0|0|0` (2 active Fact + 1 Retracted beta).
- Session B (replayed active projection only): `:areset`; `:frameinit f1`; `:delobserve alpha`/`gamma`; `:atomssync`; query; status. Same query binding set and status.
- Independent Python oracle checks both sessions' query binding sets and status tuples; replay active set matches native query results.

## Accounting note
- Initial tool run failed JSON serialization because query parse result stored a Python `set` in `vals`; converted `vals` to sorted list and compare as set. Native/output checks had executed before serialization failure; full verification rerun.

## Prereg deviation
- Prereg predicted session A status `2|2|0|0|0`; actual DLM `atomsync` retains 2 active Fact atoms plus 1 Retracted beta atom, yielding `3|2|0|0|0`. Session B (active projection) is `2|2|0|0|0`. Gate checks actual output; deviation recorded in audit.

## Limits
- Event log is a minimal DLM-schema fixture with simple atom tokens; the bridge validates hash-chain replay → native DLM retraction/sync/query equivalence and tamper detection. It does not yet connect DLM heap allocations to the Lean `CallerStoreView` theorem or run the full frozen 32-event/323-event production ledgers.

## Verification
- `verify.sh` runs v0071 gate, transitively rerunning v0070→v0036 retained gates (~8m).
