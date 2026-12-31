# maru_v0.0069 — native Maru DLM atom assertion/query/avalues trace + independent oracle

## Scope
- Base: `maru_v0.0068` frozen. No vendor patch, no new vendor copy (v0067 vendor reused); reference `/research/lean-nano-llvm` and v0044–v0067 vendors untouched.
- Frozen DLM tree `/research/dlm_v0.0883` sources hashed (atoms.l, repl.l, run_grammar.l, channel_guide.lst); frozen native runtime `/research/maru_v0.0034/runtime/maru-socket` hashed.
- New tool: `tools/run_dlm_atom_trace_0069.py`.
- Gate `G-MARU-DLM-ATOM-TRACE-0069`; suite `V0069-MARU-DLM-ATOM-TRACE-ALL-PASS`; v0036–v0068 retained.

## Trace protocol
- Launch native `maru-socket` with frozen maru_v0.0034 channels + DLM v0.0883 `channel_guide.lst` + `src/agent/run_grammar.l`; wait `@@DLM-READY grammar-v0823@@`.
- Issue 8 commands in order:
  - `:areset` → `@@CMD (areset ok)@@`
  - `:aassert (Fact (alpha))` → `@@CMD (aassert Fact|1)@@`
  - `:aassert (Fact (beta))` → `@@CMD (aassert Fact|2)@@`
  - `:aquery (Fact ?x)` → 2 bindings beta,alpha exact line
  - `:aassert (Fact (gamma))` → `@@CMD (aassert Fact|3)@@`
  - `:aquery (Fact ?x)` → 3 bindings gamma,beta,alpha exact line
  - `:astatus` → `@@CMD (astatus 3|3|0|0|0)@@`
  - `:avalues status (Fact ?x)` → `@@CMD (avalues status|3|asserted;asserted;asserted)@@`
- Independent Python oracle simulates sequential fact insertion and checks query count/binding set, status tuple, and values list against parsed actual outputs.

## Results
- Native ready; 8/8 command lines exact; independent oracle PASS.
- DLM source and runtime sha256 exact; no prereg deviations.
- 8 native command executions (single agent process).

## Accounting note
- Initial gate run failed 1/81 check (`independent_oracle_checks`): the query-result parser regex rejected bindings containing parentheses like `?x=(alpha)`. Fixed parser to split `bind(...);atoms(...)` greedily; actual command lines were already exact. Full verification rerun; no code/vendor change.

## Limits
- This is an actual DLM atom assertion/query/avalues execution trace on native Maru runtime with an independent oracle; it does not retract atoms (atomstore retraction is in the Python event layer) and does not directly compare DLM heap allocations to the Lean `CallerStoreView` theorem. It is the next end-to-end step after v0068 primitive parity.

## Verification
- `verify.sh` runs v0069 gate, transitively rerunning v0068→v0036 retained gates (~8m).
