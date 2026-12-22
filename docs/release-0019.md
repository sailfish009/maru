# maru v0.0019 — C0 structural gate cleanup + G3 mark prefilter probe (PREREG-MISS, retracted)

Base: `maru_v0.0018` (G1 baseline). Prereg: `00-prereg-0019.sh` (sha256 `af6642b230903bacdab4304c24934aaa989a314fe32c5f64531d7974c3eec7b3`).

## C0 — structural invariant gates (kept)

`verify.sh` snapshot gates were converted from exact counts to structural
invariants (post-prereg extension for G-LOGIC-NOT, which also tripped on
source-size change):
- `G-BRIF-LOWERING`: checks `BRIF-STRUCTURAL old_triples=0 bad_conds=0
  null_pairs_ge_2000=true` (inner audit retains ptrtoint/line-reduction and
  branch-condition proof checks).
- `G-LOGIC-NOT-LOWERING`: checks `LOGIC-NOT-STRUCTURAL old=0
  valid_new_ge_50=true new_eq_valid=true`.
- `G-LITERAL-ALIAS`: checks `word_const=0` + upper bounds
  (`ptrtoint_rows<=3000`, `lines<=56000`, `roundtrip_total<=380`) instead of
  exact `ptrtoint_rows=2530/lines=54377`. Audit scripts updated accordingly.
C0 removes false failures when gc/eval source changes branch/line counts.

## G3 probe (retracted)

Two G3 variants implemented and measured:
- A: inline slot prefiltering in `gc/mark-and-trace` loop (immediate?,
  read-only, canary/used, mark-bit, opaque inline mark; recursive call only
  for unmarked non-opaque).
- B: `gc/mark-body` helper (children validated/marked inline, recursive body
  for non-opaque children).

Probe results (`out/g3_probe_summary.json`, `out/profile_module_m_g3_analysis.txt`):
- Variant A: cfgfix 4.843/4.898 s (pass <=4.9), module-M **111.923 s**
  vs baseline 110.714 s (**MISS P2**), RSS 82,328KB, profile samples
  113,553 (pred <=112,000 **MISS**), mark 24,572 vs 25,336 (only 3.0%
  reduction; pred <=22,500 **MISS**), GC share 51.71% (pass <=52).
- Variant B: cfgfix 5.353/5.211 s (MISS), module-M 116.021 s, profile
  114,219 samples, mark-body 24,437; worse.
- Diagnosis: mark cost is dominated by slot scanning/flags, not call
  overhead; prefilter adds checks and only removes a small fraction of calls.
  G3 retracted; final tree restores G1 `gc.l` from v0.0017 (G2/G3 code absent).

## Final state

`runtime/maru-socket.ll` sha256 `938120e6…` (identical to v0017/v0018 G1),
lines 54377; selfhost image0 == runtime; `verify_all19.log`
`V0019-ALL-SUITES-PASS`, gen 2. C0 structural gates remain active.
