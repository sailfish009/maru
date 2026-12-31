# maru_v0.0070 — native Maru DLM deliberation frame retraction/atomssync trace + independent oracle

## Scope
- Base: `maru_v0.0069` frozen. No vendor patch/new vendor copy; reference and v0044–v0067 vendors untouched.
- Frozen DLM v0.0883 source hashes (atoms.l, repl.l, run_grammar.l, channel_guide.lst) and native `/research/maru_v0.0034/runtime/maru-socket` hash same as v0069.
- New tool: `tools/run_dlm_retract_trace_0070.py`.
- Gate `G-MARU-DLM-RETRACT-TRACE-0070`; suite `V0070-MARU-DLM-RETRACT-TRACE-ALL-PASS`; v0036–v0069 retained.

## Trace protocol (10 native commands, one agent process)
- `:areset` → `areset ok`
- `:frameinit f0` → `frameinit f0|0|0`
- `:delobserve alpha` / `:delobserve beta` → counts 1/2
- `:atomssync` → `atomsync f0|2|0|2`
- `:aquery (Fact ?id ?val)` → 2 bindings (fact_alpha/alpha, fact_beta/beta)
- `:delretract alpha` → `delretract alpha|1|1`
- `:atomssync` → `atomsync f0|1|1|2` (1 active Fact beta + 1 Retracted alpha)
- `:aquery (Fact ?id ?val)` → 1 binding (fact_beta/beta only)
- `:astatus` → `astatus 2|1|0|0|0`

## Independent oracle
- Simulates active facts `{alpha,beta}` then retract alpha → active `{beta}`, retracted `{alpha}`; checks query counts/binding sets, sync active/retracted/atom counts, and status tuple against parsed actual outputs. Oracle PASS; exact command lines 10/10.

## Limits
- Exercises DLM's actual native deliberation retraction and atomssync path; retraction state is in DLM's deliberation frame and synced atom objects. It does not yet compare DLM heap allocations to the Lean `CallerStoreView` theorem or run the Python event-sourced atomstore ledger; those remain next steps.

## Verification
- `verify.sh` runs v0070 gate, transitively rerunning v0069→v0036 retained gates (~8m).
