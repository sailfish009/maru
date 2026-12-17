# maru v0.0001 — standalone extraction from dlm_v0.0556

## Scope
- Extracted the complete Maru implementation from `dlm_v0.0556`:
  - `src/maru/**` (evaluator, GC, reader/printer, LLVM compiler, platforms/C shims,
    language modules `bel.l`, `adt.l`, `pattern.l`, `patc.l`, `arc.l`, `signature.l`, `boot.l`,
    and `tools-for-build/**`);
  - build/self-host tools (`build_maru_socket.sh`, `selfhost_fixedpoint.sh`);
  - standalone channel (`src/maru/boot.l`, `src/maru/source/arc.l`,
    `src/maru/source/conversion.l`) and REPL script;
  - Maru-only tests derived from the Maru gates of `dlm_v0.0556`, moved from `src/agent/`
    to `tests/` with a small helper file (`tests/support.l`) defining `emit`, `l-len`,
    `l-nth`, `l-map`;
  - prebuilt `runtime/seed/maru-seed` and `runtime/maru-socket` artifacts.
- Excluded: `src/dlm/**`, `data/**`, DLM agent/dialogue/network-provider code, DLM docs and
  DLM-specific verify suites (`verify_lang.sh`, `verify_tls.sh`, `verify_net.sh`).

## Maru features carried over from dlm 0521-0556
- Evaluator evolution: self-host `safe`/`onerr` sentinel recovery, `dyn` unwind, `letrec`,
  runtime `define-form` synthesis, 2-pass file loading with mutual recursion/forward refs.
- Language modules: Arc surface (`arc.l`), pattern compiler (`patc.l`), Bel forms (`bel.l`),
  ADT (`adt.l`) with exhaustiveness/duplicate/unknown diagnostics, nested constructor patterns,
  quoted-symbol tag comparisons, signature static literal checks, `module`/`import` prefix
  namespaces, `define-hygienic`, `define-pe` partial evaluation with recursive runtime fallback.
- Compiler: compile/quote GC rooting, constant folding/dedup, const-if branch elimination,
  arithmetic word-register alias peephole, LLVM `tail`/`musttail` marking.
- Runtime C/platform: freestanding ELF, socket/memory-block, crypto shim, BearSSL TLS/DNS
  sources preserved in `src/maru/source/c/`.

## Dialect manual
- `maru_dialect.md` updated to the latest Maru dialect in this tree: 2-pass loading, `letrec`,
  `safe`/`onerr`, `dyn`, `defopt`, ADT static checks/nested patterns/quoted tags, `module`/`import`,
  `define-hygienic`, `define-pe` (with runtime fallback), signature static checks, and
  compiler/runtime notes (tail calls, quote GC rooting, missing closures, stack-cell tail exclusion).
- Smoke fixture covering letrec, ADT nested pattern, module/import, define-hygienic, define-pe,
  signature, safe/onerr was executed on the standalone runtime with expected output.

## Verification (measured)
- `bash verify.sh` → `V0001-MARU-ALL-PASS` (34 gates including G-BEARSSL:
  G-UNIQUE, G-SYM, G-SOCK*, G-CRYPTO, G-BEARSSL, G-RNG, G-ARC, G-PATC, G-BEL,
  G-FORMEVAL, G-EVOLVE, G-RECOVER, G-DYN-UNWIND, G-LANG-FEATURES, G-RT-FORM,
  G-QUOTE, G-FOLD, G-DEDUP, G-CONST-IF, G-MUTUAL, G-NO-DEAD-RET, G-ADT-CHECK,
  G-LETREC-PAT, G-SIG-STATIC, G-MODULE, G-HYGIENIC, G-TAILCALL, G-PE, G-ARITH-PEEP,
  G-ADT-NESTED, G-PE-REC, G-ADT-QUOTE).
- `bash tools/selfhost_fixedpoint.sh` → `PASS: self-host fixed point at generation 2`.
- `bash verify_all.sh` → `V0001-ALL-SUITES-PASS`.
- `bash tools/build_maru_socket.sh` from `runtime/seed/maru-seed` reproduces
  `runtime/maru-socket.ll` byte-identical to the prebuilt artifact (and to
  `dlm_v0.0556/runtime/maru-socket.ll`) and payload manifest identical.
