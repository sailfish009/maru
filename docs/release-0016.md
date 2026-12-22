# maru v0.0016 — emit-llvm literal word-alias propagation (DLM track 1) + native PC profile (track 2)

Base: `maru_v0.0015`. Prereg: `00-prereg-0016.sh` (sha256
`e1c219afe90f55a52f854177b28e844f97bb1f7a1d27434f14f1d28f3a91a935`).

## Track 1 — why literal roundtrips vanished in generated IR

Audit root cause: `emit-llvm.l`'s `*word-alias*` recorded arithmetic results
only; `LOAD (LITERAL long)` emitted `inttoptr %word <const> to %oop` but did
not record the literal word, so later `word-operand` / pointer ops emitted a
`ptrtoint` back to a word. Patch (`src/maru/source/compiler/emit-llvm.l`):
- moved `word-alias-find/word-operand/record-word-alias` before instructions
  (needed at macro expansion time);
- `LOAD ((LITERAL long))` records `outreg -> LITERAL` into `*word-alias*`;
- all direct word-ptrtoint instruction sites (`LOAD-I8`, `LOAD-CELL`,
  `LOAD-OOP`, `STORE-I8`, `STORE-CELL`, `STORE-OOP`, `NEG`) emit their index
  via `word-operand` helpers (`emit/*-local`), so literal aliases produce the
  constant directly and no `ptrtoint` instruction.

Measured on `runtime/maru-socket.ll` (built from seed with modified source):
```
lines 57972 -> 54351
ptrtoint_oop rows 6148 -> 2527 (row-filtered; fulltext 6158 -> 2530)
word_const roundtrips 3614 -> 0
roundtrip_total 3977 -> 356 (word_reg 118->111, i1 233, i8 12)
bitcast rows 17, bitcast_oop_ptr 0, indirect_call_bitcast 0
opt -passes=verify rc=0
sha256 runtime/maru-socket.ll cb42a532477d28f672eb3eb2de73ff99dd69d370734a91afcade3e39c9186bea
```
Selfhost: `tools/selfhost_fixedpoint.sh` reaches **generation 2**;
`out/selfhost16_image0.ll` (first seed-generated image, NOT post-rewritten by
DLM) is byte-identical to `runtime/maru-socket.ll` and has the same reduced
counts (word_const 0, ptrtoint rows 2527, lines 54351). P7 satisfied.

Gates: `G-ADDR-CALL-LOWERING` updated to the v0.0016 structural + reduction
checks and new `G-LITERAL-ALIAS`; `bash verify.sh` rc=0
`V0016-MARU-ALL-PASS` (`out/verify16.log`); `bash verify_all.sh` rc=0
`V0016-ALL-SUITES-PASS` (`out/verify_all16.log`). Prereg P1-P7 all pass; no
new PREREG-MISS. Note: `G-ADDR-CALL-LOWERING` legacy exact-ptrtoint snapshot
gate (v0015) is intentionally replaced by `ptrtoint_rows_le_2550` +
`ptrtoint_reduction_ge_3600` + `word_const_roundtrips_zero` +
`roundtrip_total_le_380`.

## Track 2 — native PC profile of DLM module-M rewrite

Built profiling runtime `out/maru-socket-nprof` (`tools/build_native_profiler.sh`,
`tools/native_profiler.c`; `feature profiler/build true`). Sampler uses
`ITIMER_PROF`/SIGPROF at 1000us, captures interrupted RIP from ucontext into a
static buffer, dumps `/tmp/native_samples.bin` at `set_profiler_interval(0)`.
Ran DLM 0602 `ir_improve_roundtrip_module_m` workload (509 functions, mode M)
under this runtime: 250 s wall, 245,656 samples (1ms CPU ticks), output
`out/profile_module_m_analysis.txt`:
```
PROFILE-CAT GC 189433 77.11pct
  m_gc/mark-and-trace.code 136025 55.37pct
  m_gc/allocate.code       53401  21.74pct
PROFILE-CAT eval_core_and_frames 40908 16.65pct
  m_eval-all.code 10024 4.08pct; m_%new-call-frame.code 7650 3.11pct;
  m_eval/with-call-frame.code 6889 2.80pct; m_eval.code 6722 2.74pct;
  m_type-of 4487 1.83pct; m_apply 4220 1.72pct
PROFILE-CAT primitive_eval_stubs 12261 4.99pct
PROFILE-CAT io_and_memset 2227 0.91pct
```
Interpretation (observation, not a superiority claim): CPU time is dominated
by GC mark/allocate (77.11%), next interpreter eval/frame/type/apply
(16.65%); individual string/list primitives are <0.25% each. This makes
allocation/frame/GC reduction (or AOT elimination of interpreted call
frames/contexts) the first lever for track 2; primitive micro-optimization is
lower priority on this workload. Caveats: SIGPROF attributes native time to
current RIP; `m_fn*` unlabelled <0.1%; workload is DLM module-M under the
Maru interpreter, not all Maru workloads; no claim applies to compiled C
kernel benchmark.
