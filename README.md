# Maru v0.0071 / v0.0072 - native Lisp compiler, runtime, and verification stack

Maru is a standalone Lisp language, compiler, and runtime implementation with a
self-hosted LLVM-IR compiler image, freestanding runtime/C shims, Q16 packed
kernels, a native VeIR-compatible IR/metaprogramming/language stack, and a
Lean-checked semantic refinement track. The DLM logical kernel and agent live
in a separate tree.

- Current working tree: `/research/maru_v0.0072`
- Base release tree: `/research/BACKUP/maru_v0.0071`
- Native runtime used by the current DLM bridge tests:
  `/research/BACKUP/maru_v0.0034/runtime/maru-socket`
- Vendored Lean runner tree: `vendor -> /research/BACKUP/maru_v0.0071/vendor`
  (symlink shared by v0.0071/v0.0072; no 9GB vendor duplication)
- License and upstream lock: `LICENSE`, `LICENSE.maru`, `maru.lock`

This README is shared by the v0.0071/v0.0072 base line. Both trees contain the
same documentation text so the historical v0.0071-to-v0.0072 base-file
comparison remains exact while the current v0.0072 state is described here.

## Current state (v0.0072)

### Native Lisp reflection of per-type 512-d S1 decomposition

`v0.0072` copies all non-vendor/non-out files from `v0.0071` and adds:

- `src/maru/source/s1_decomp_0007.l` - native Lisp verification/query module.
- `tools/s1_decomp_0007.sh` - shell-only Python-free runner; loads the frozen
  runtime and DLM v0.0902 channel plus the new Lisp module.
- `docs/release-0072.md` - release note.

The module verifies the 216-row `decomp_v0.0006` Q16 structural decomposition
table (`204` vector rows and `12` matrix rows) and exposes:

- `:s1dcverify <table> <expected_table_sha> <model_sha> <config_sha>` -
  checks table SHA, model/config/source bindings, uniqueness, positive scalar
  range, reconstruction/identity integer invariants.
- `:s1dcload <table>` - loads the verified metadata table.
- `:s1dcquery <item_id>` - returns the structured row and scalar metadata.

Observed results from `/research/decomp_v0.0007`:

- Gate `G-DECOMP-V0007-MARU`: **21/21 PASS**; suite
  `DECOMP-V0007-ALL-PASS`.
- Verify output: `s1dcverify ok|n=216|unique=216|bad=0|identities_ok=216|`
  `scalar_min=62|scalar_max=7633|vector_rows=204|matrix_rows=12|`
  `table_match=1`.
- All 216 native `:s1dcquery` results match the independent host oracle.
- Wrong table SHA, tampered identity row, and wrong model hash are rejected.
- Deterministic native replay is identical; the old v0.0006 regression passes.
- Table SHA: `e6dc590409a8df33d4334d413e8a1ea8af9664e13ab6e005856c61820580c625`.

Honest limits: the table stores decomposition metadata, Q16 l2sq/identity
invariants, scalar weights, and SHA bindings. It does not contain raw float
vectors. Native Maru verifies integer identities and bindings, not float32
SVD reconstruction quality or semantic weight meaning. Host Python is
orchestration only; the native path is the shell wrapper.

## Retained DLM bridge and Lean verification work (v0.0068-v0.0071)

- **v0.0071**: event-sourced atomstore hash-chain replay to native DLM query
  bridge with tamper detection. Four canonical events `(promote alpha, promote
  beta, promote gamma, retract beta)` replay to active `{alpha, gamma}` and
  retracted `{beta}`; tampering event 2 is rejected as `event_hash_at_2`.
  Two native DLM sessions (original ops and active projection) match the
  independent oracle. Gate `G-MARU-DLM-EVENT-REPLAY-0071`, suite
  `V0071-MARU-DLM-EVENT-REPLAY-ALL-PASS`; details `docs/release-0071.md`.
- **v0.0070**: native DLM deliberation frame retraction and `atomssync` trace
  with independent oracle; gate `G-MARU-DLM-RETRACT-TRACE-0070`; details
  `docs/release-0070.md`.
- **v0.0069**: native DLM atom assertion/query/`avalues` trace over the frozen
  runtime; gate `G-MARU-DLM-ATOM-TRACE-0069`; details `docs/release-0069.md`.
- **v0.0068**: native Maru runtime vs Lean verified-interpreter parity for
  actual list-mutation primitives `set-car`/`set-cdr` on printed observables;
  gate `G-MARU-DLM-PRIMITIVE-PARITY-0068`; details `docs/release-0068.md`.
- **v0.0067**: initializer-aware constant global dedup/conflict policy and
  `CallerStoreView` memory-frame theorem for DLM proof-store caller visibility;
  gate `G-MARU-LEAN-INIT-CONST-DEDUP-0067`; details `docs/release-0067.md`.
- **v0.0060-v0.0066**: shared/static link visibility policy, declaration and
  alias export checks, protected preemption/export tables, global
  linkage/visibility policy, constant-global frame tags, and Lean Semantics
  `MemoryState.IsRefinedBy`/`Config.IsRefinedBy`/trace-level memory-frame
  theorems over outside-caller writes.
- **v0.0044-v0.0059**: vendored `lean-nano-llvm` parser/runner patches for
  aliases, callgraph-aware actual Maru functions, bounded external-call
  environments, alias chains, alias type/signature checks, declaration-alias
  forwarders, repeatable `--link` multi-module linking, collision policy,
  vararg/void forwarding, and link signature/visibility policies. Each release
  has a dedicated gate and `docs/release-00xx.md` record.
- **v0.0042-v0.0048**: Lean backend execution, actual Maru runtime functions
  under the Lean verified interpreter, universal external-return tag theorems,
  and full normalized IR execution with aliases retained.
- **v0.0037-v0.0041**: LLVM IR coverage analysis, alias-preserving
  syntax normalization, local refinement-obligation checking, bounded semantic
  refinement checker, and semantic refinement certificates for the runtime
  opcode set. Normalized coverage reaches 1.0000 for both documented Lean
  profiles with zero syntax blockers; open interprocedural refinement
  obligations remain explicitly recorded in release audits.
- **v0.0035-v0.0036**: PEQC-inspired hybrid equivalence prototype, restricted
  imperative AST, concrete/symbolic integer expressions, liveout equivalence
  certificates, and deterministic async/semaphore subset extension.

## Core runtime and language stack

- `src/maru/boot.l` - reader/evaluator bootstrap and module loading.
- `src/maru/source/veir-ir.l` - native scalar SSA IR core with parser,
  verifier, fuel-indexed interpreter, and fold pass.
- `src/maru/source/veir-meta.l` - VeIR op registry, builder lowering, trusted
  rewrite rules, certified fold/branch verification, meta text parser, fresh
  SSA allocation, and transactional pass pipeline.
- `src/maru/source/veir-lang.l` - Language Dialect v0 typed semantic frames,
  total frame verifier, certified lowering, and flat slot memory.
- `src/maru/source/peqc.l` - PEQC-inspired equivalence and async/semaphore
  prototype.
- `src/maru/source/evaluator/` - evaluator, GC, reader, printer, runtime tasks.
- `src/maru/source/compiler/` - self-hosted LLVM IR compiler and emitter.
- `src/maru/source/*.l` - language and library modules (`arc.l`, `adt.l`,
  `pattern.l`, `patc.l`, `brevity.l`, `signature.l`, `arena.l`, `sparse.l`,
  `nondet.l`, `checkpoint.l`, `dectree.l`, `symbolic.l`, ...).
- `src/maru/source/platforms/`, `src/maru/source/c/` - platform, crypto,
  BearSSL/TLS subset, and C FFI glue.
- `channel.lst` - runtime channel source list; includes VeIR core/meta/lang
  and PEQC modules.
- `runtime/maru-socket`, `runtime/maru-socket.ll` - prebuilt runtime and LLVM
  IR image with bootstrap seed under `runtime/seed/`.
- `tests/` - runtime, compiler, VeIR, PEQC, and language tests.
- `tools/` - build/self-host scripts, release gates, independent Python
  oracles, LLVM audit/normalization tools, Lean runners, and the v0.0072
  `s1_decomp_0007.sh` wrapper.
- `docs/release-0001.md` through `docs/release-0072.md` - release records.
- `lean/`, `patches/`, `vendor/` - Lean semantic theorem sources, vendor
  patches, and the shared v0.0071 vendor symlink.

## Building and verifying

The prebuilt runtime is included at `runtime/maru-socket`. The retained
build/self-host scripts are:

```bash
cd /research/maru_v0.0072
bash tools/build_maru_socket.sh
bash tools/selfhost_fixedpoint.sh
```

The current release gate for the v0.0072 reflection lives in the paired
decomp experiment tree, because it verifies the table/model/config bindings
against that frozen experiment:

```bash
cd /research/decomp_v0.0007 && bash verify.sh
# G-DECOMP-V0007-MARU PASS
# DECOMP-V0007-ALL-PASS

cd /research && bash /research/decomp_reflection_final_verify.sh
# G-DECOMP-REFLECTION-FINAL-0010 PASS
# DECOMP-REFLECTION-FINAL-ALL-PASS
```

The legacy verifier in the Maru tree is retained:

```bash
cd /research/maru_v0.0072 && bash verify.sh
# reruns tools/run_dlm_event_replay_0071.py and reports retained suite names
```

Direct native command usage:

```bash
bash tools/s1_decomp_0007.sh /path/to/commands.txt /path/to/trace.txt
```

The wrapper is shell-only and Python-free; it invokes the frozen Maru runtime
with the DLM v0.0902 channel files plus
`src/maru/source/s1_decomp_0007.l`. Python tools are orchestration and
independent verification only.

## Version history (selected)

- `v0.0072`: native Lisp reflection of 216-row per-type 512-d S1
  decomposition table; `G-DECOMP-V0007-MARU` 21/21 PASS.
- `v0.0071`: event-sourced atomstore replay to native DLM query bridge and
  tamper detection; `G-MARU-DLM-EVENT-REPLAY-0071` PASS.
- `v0.0070`: DLM deliberation frame retraction/atomssync trace;
  `G-MARU-DLM-RETRACT-TRACE-0070` PASS.
- `v0.0069`: DLM atom assertion/query/avalues trace;
  `G-MARU-DLM-ATOM-TRACE-0069` PASS.
- `v0.0068`: native/Lean runtime primitive parity for list mutation;
  `G-MARU-DLM-PRIMITIVE-PARITY-0068` PASS.
- `v0.0067`: init-aware constant global dedup and CallerStoreView write-frame
  theorem; `G-MARU-LEAN-INIT-CONST-DEDUP-0067` PASS.
- `v0.0060-v0.0066`: link visibility/export/global policy and Lean memory
  refinement theorems.
- `v0.0044-v0.0059`: Lean alias/link/forwarder/visibility
  verification track.
- `v0.0037-v0.0043`: LLVM normalization, refinement obligations, semantic
  certificates, Lean backend and actual-function execution.
- `v0.0034-v0.0036`: VeIR core/meta/language and PEQC async prototype.
- `v0.0028-v0.0033`: native VeIR core and metaprogramming hardening.

## Limits

- `s1_decomp_0007.l` verifies metadata/integer invariants and hash bindings.
  It does not prove float32 SVD accuracy, raw vector equality, or semantic
  meaning of model weights.
- The decomposition table and `s1_weight_experience` records are tentative
  empirical evidence, never axioms or kernel proofs; no raw model weights are
  stored in the Maru tree.
- The v0.0072 vendor directory is a symlink to the untouched v0.0071 vendor;
  no new vendor patch or Lean rebuild was introduced in v0.0072.
- The Lean semantic theorems cover specific memory writes, link policies, and
  halted/trace configurations described in their release notes; full
  arbitrary-program trace refinement and execution-to-LLVM end-to-end
  refinement remain open.
- LLVM normalization and coverage analysis are scoped to the documented
  runtime IR profile; open interprocedural obligations are tracked explicitly.
- The v0.0072 reflection gate lives in `/research/decomp_v0.0007`; the Maru
  tree's retained `verify.sh` is the earlier v0.0071 runner.

## Origin and license

Maru is vendored under `LICENSE.maru`; see `maru.lock` for the upstream
repository, commit, backend, platform, and seed metadata. The base extraction
comes from the Maru portion of the historical `dlm_v0.0556` line. The DLM
logical kernel and agent are maintained in their own trees.
