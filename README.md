# maru v0.0034

Standalone Maru Lisp language, compiler, and runtime implementation with a
self-hosted LLVM-IR compiler image, freestanding runtime/C shims, Q16
packed kernels, and a native VeIR-compatible IR/metaprogramming/language
stack. The DLM logical kernel and agent live in a separate tree.

## Latest state (v0.0034)

### VeIR Language Dialect v0 (`veir-lang.l`)

- `src/maru/source/veir-lang.l` is loaded after `veir-meta.l` in
  `channel.lst` and linked into the compiler-image build.
- `define-lang-op` registry: `ln.frame`, `ln.parse`, `ln.bind`, `ln.check`,
  `ln.slot-write`, `ln.slot-read`, `ln.emit`, `ln.retract`.
- Deterministic token to typed semantic frame parsing (`ln-words`,
  `ln-parse-tokens`): intent, actor, verb, object, time, negation, bindings.
- Total frame verifier (`ln-check-frame`) with explicit rejection reasons:
  `bad_arity`, `bad_id`, `bad_intent`, `bad_actor`, `bad_verb`,
  `bad_object`, `bad_time`, `bad_neg`, `bad_binding`.
- Certified lowering (`ln-cert`, `ln-verify-cert`, `ln-emit`) to action
  strings or abstain; tampered certificates return `cert-error|field_mismatch`.
- Flat slot memory with latest-wins overwrite and retraction:
  `ln-slot-put`, `ln-slot-read`, `ln-slot-retract`.
- Gate `G-MARU-VEIR-LANG-0034`: **38/38 PASS**, suite
  `V0034-MARU-LANG-ALL-PASS`, manifest
  `5e66c155435e468fca89903087a91766a57d01cc3a54cf3059aaaf6d93d3ce5a`.
  Runtime rebuild and self-host fixed point generation 2 PASS
  (`out/selfhost_0034.log`). Details: `docs/release-0034.md`.

### VeIR metaprogramming hardening (v0.0030-v0.0033, retained)

- **v0.0033**: rewrite fuel/cycle guard (`vm-rewrite-functions-fuel`),
  typed rewrite certificates (`vm-id-type`, `vm-fn-has-const-typed`,
  `bad_type_cert`), and core-verifier enforcement in
  `vm-cert-rewrite-fold`/`vm-cert-verify-all`. Gate
  `G-MARU-VEIR-META-0033` **40/40 PASS**, self-host gen2 PASS.
- **v0.0032**: compiler-image linkage for `veir-meta.l`; trusted immutable
  rule table (`vm-trusted-rule-kind`, including `sub-zero -> rhs_zero`);
  trusted-only rewrite matching; meta text parser
  (`vm-parse-text/file` for registered unary ops); fresh SSA allocator
  (`vm-fresh`); rule validation/duplicate rejection; builder branch
  helpers; FNV IR fingerprint and transactional pass pipeline
  (`vm-run-pass-tx`, `vm-run-pipeline-tx`). Gate
  `G-MARU-VEIR-META-0032` **49/49 PASS**; DLM `dlm_v0.0829` linked to
  `maru_v0.0032` and passed its 26/26 gate.
- **v0.0031**: declarative rewrite-rule registry (`define-veir-rule`,
  `add-zero`, `mul-one`, `mul-zero`, `sub-self`), SSA rewrite pass,
  certified rewrite/branch fold (`vm-cert-rewrite-fold`,
  `vm-verify-cert`), and tamper rejection. Gate
  `G-MARU-VEIR-META-0031` **31/31 PASS**.
- **v0.0030**: optional runtime library `src/maru/source/veir-meta.l`:
  `define-veir-op` registry and builder lowering (`meta.inc`,
  `meta.double`, ...), pass registry/pipeline, basic certified fold.
  Gate `G-MARU-VEIR-META-0030` **28/28 PASS**.

### Native VeIR core (`veir-ir.l`, v0.0028-v0.0029)

- Self-contained scalar SSA IR core with module/function/block/operation
  records, MLIR-like parser/printer, verifier (terminators,
  use-before-def/dominance, types, branch arity), fuel-indexed interpreter
  with `ub|div0`/`fuel`, and fold pass.
- Public API: `veir-parse-file`, `veir-parse-text`, `veir-verify`,
  `veir-run`, `veir-fold`, `veir-print-text`, `veir-print-file`,
  `veir-status`, `veir-reset`.
- v0.0029 audit fixes: i1 zero false, strict parse token/constant syntax
  and retained parse errors, missing-brace/nested-func errors,
  block-count dominator convergence (`dominator_no_converge`), duplicate
  function rejection. Gate `G-MARU-VEIR-IR-CORE-0029` **20/20 PASS**;
  self-host gen2 PASS.
- Core `src/maru/source/veir-ir.l` remains byte-identical to v0.0029
  through v0.0034 (checked by gates).

### Retained core capabilities

- Self-hosted LLVM-IR compiler (`source/compiler/emit-llvm.l`) and
  seed-based bootstrap; freestanding runtime, C shims, BearSSL/TLS subset.
- Packed arenas, bitset/open-address hash, Undo Trail, nondeterministic
  choice/search (`nondet.l`), checkpoints, decision-tree dispatch.
- Q16 tensor kernels (`matvec`, `linear-bwd`, `topk`, `softmax`,
  `layernorm`, `adam-step!`, `sign-step!`), attention/batch kernels.
- Arc surface, ADT/pattern/patc, brevity forms, signature forms.
- B1-B8 compiler lowering optimizations retained from v0.0020-v0.0027.

## Building and verifying

Requirements: Linux x86-64, `bash`, `clang`, `python3`, `realpath`, `cmp`,
`find`. BearSSL checkout is required for TLS objects (default
`/research/BearSSL`, override `BEARSSL_DIR`). Use the ordinary seed
`runtime/seed/maru-seed` for seed builds.

```bash
cd /research/maru_v0.0034
bash tools/build_maru_socket.sh      # rebuild runtime/maru-socket (.ll + ELF)
bash tools/selfhost_fixedpoint.sh    # expects fixed point at generation 2
bash verify.sh                       # targeted v0.0034 VeIR language gate
```

Standalone tests:

```bash
runtime/maru-socket $(tr '\n' ' ' < channel.lst) tests/test_veir_lang.l
runtime/maru-socket $(tr '\n' ' ' < channel.lst) tests/test_veir_meta3.l
runtime/maru-socket $(tr '\n' ' ' < channel.lst) tests/test_veir_core.l
```

Build artifacts: `runtime/maru-socket`, `runtime/maru-socket.ll`.
Self-host log: `out/selfhost_0034.log`.

## Layout

- `src/maru/boot.l` - core reader/evaluator bootstrap and module loading;
- `src/maru/source/veir-ir.l` - native VeIR-compatible IR core library;
- `src/maru/source/veir-meta.l` - op registry/builder lowering, rewrite
  rules, certified fold/branch verification, meta parser, transaction
  pipeline, fuel/type/core-verify hardening;
- `src/maru/source/veir-lang.l` - Language Dialect v0 typed semantic
  frames, verifier, certificate/emit, slot memory;
- `src/maru/source/evaluator/` - evaluator/GC/reader/printer/file support;
- `src/maru/source/compiler/emit-llvm.l` - LLVM IR compiler;
- `src/maru/source/platforms/`, `src/maru/source/c/` - platform, crypto,
  TLS and C FFI glue;
- `src/maru/source/*.l` - language modules (`bel.l`, `adt.l`, `pattern.l`,
  `patc.l`, `arc.l`, `brevity.l`, `signature.l`, `arena.l`, `sparse.l`,
  `nondet.l`, `checkpoint.l`, `dectree.l`, ...);
- `channel.lst` - runtime sources (boot, arc, conversion, arena, sparse,
  nondet, checkpoint, dectree, veir-ir, veir-meta, veir-lang);
- `fixtures/` - VeIR IR fixtures; `tests/` - runtime/compiler/VeIR tests;
- `tools/` - build/self-host scripts, gates, independent Python oracle,
  compiler/lowering audits;
- `docs/release-0001.md` ... `docs/release-0034.md` - release records.

## Version history (selected)

- `0.0034`: VeIR Language Dialect v0; `G-MARU-VEIR-LANG-0034` 38/38 PASS,
  self-host gen2 PASS.
- `0.0033`: rewrite fuel/cycle, typed certificates, core-verify
  enforcement; `G-MARU-VEIR-META-0033` 40/40 PASS.
- `0.0032`: meta compiler-image linkage, trusted rule checks, meta text
  parser, fresh SSA, transaction pipeline; `G-MARU-VEIR-META-0032` 49/49
  PASS.
- `0.0031`: rewrite/branch certificates; `G-MARU-VEIR-META-0031` 31/31
  PASS.
- `0.0030`: VeIR metaprogramming layer; `G-MARU-VEIR-META-0030` 28/28
  PASS.
- `0.0028`-`0.0029`: native VeIR core + audit fixes; gate 29/29 then 20/20
  PASS, self-host gen2 PASS.
- `0.0020`-`0.0027`: B1-B8 compiler lowering optimizations retained.

## Limits

- `veir-ir.l` remains a bounded scalar subset (`i1/i32/i64` arithmetic,
  compare, branch, return); no memory/aggregates/poison/range checks.
- Meta text parser handles registered unary `meta.*` lines; general dialect
  text syntax is not implemented. Rewrite rules are trusted named local
  arithmetic rules; arbitrary pattern DSL/E-graph/equality saturation is
  future work.
- Language Dialect v0 uses deterministic keyword token parsing and Maru
  Lisp frame records; it is not yet a full natural-language parser or
  integrated with the DLM grammar profile.
- Certified fold/branch checks cover the implemented rule set and
  postconditions; full proof-term/dominance reconstruction remains future
  work.

## Origin and license

Maru is vendored under `LICENSE.maru`; see `maru.lock`. The base
extraction comes from the Maru portion of `dlm_v0.0556` (features up to
0556). The DLM logical kernel and agent are not part of this tree.
