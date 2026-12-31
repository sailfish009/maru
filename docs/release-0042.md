# maru_v0.0042 — actual Lean backend execution (pinned Lean 4.28.0 + vendored lean-nano-llvm)

## Scope
- Base: `maru_v0.0041` frozen. Runtime/compiler/VeIR/PeQC files, v0.0011/v0.0014 certificates, v0.0037–v0.0041 tools and stable outputs are byte-identical.
- New tool: `tools/run_lean_backend_0042.py`.
- New Lean artifacts: `lean/MaruProbes0042.lean`, `lean/ParseNormalized0042.lean`, `lean/probes/*.ll` (16 modules).
- Vendored Lean source: `vendor/lean-nano-llvm/` copied from `/research/lean-nano-llvm` commit `ae86a936970000f40a1eb6c1b2be2b0f99462296`; reference tree untouched; vendored source tree hash equals reference tree hash (excluding `.git`/`.lake`).
- Gate `G-MARU-LEAN-BACKEND-0042`: **44/44 PASS**; suite `V0042-MARU-LEAN-BACKEND-ALL-PASS`; v0036–v0041 gates retained.

## Toolchain provenance
- Default PATH in this session had no `lean`/`lake` executable (`which lean lake` empty); pinned Lean 4.28.0 toolchain was prepared at `/research/toolchain/lean-4.28.0-linux/bin`.
- `lean --version`: `Lean (version 4.28.0, x86_64-unknown-linux-gnu, commit 7e01a1bf5c70fc6167d49c345d3bf80596e9a79b, Release)`; `lake` 5.0.0-src+7e01a1b.
- Lean/lake binary SHA-256 and vendored source tree hash recorded in `out/lean_backend_0042.json` and manifest.
- `lake build LeanNanoLlvm lean-nano-llvm` in vendor copy: RC 0 (173 jobs).

## Kernel-checked Lean theorems (`lean/MaruProbes0042.lean`)
- 13/13 theorems compile (RC 0) and `#print axioms` reports only standard Lean axioms `{propext, Classical.choice, Quot.sound}`; no `sorryAx`, no `Lean.ofReduceBool`.
- Refinement theorems (`⊒`): `add_zero_i64`, `sub_zero_i64`, `mul_one_i64`, `xor_zero_i64`, `or_zero_i64`, `shl_zero_i64`, `ashr_zero_i64`, `icmp_self_eq_true`, `gep_zero_identity`, `trunc_identity`, `phi_same_value`.
- Module-aware external call theorem (`⊒⟨extVoidEnv⟩`): `call_env_refine` (external call env with `declare void @ext(i32)`).
- Counterexample/disproof theorem (`llvm_disprove`): `unsound_nsw_counterexample` (adding `nsw` to `add i8` does not refine source).

## Lean parser on Maru normalized IR (`lean/ParseNormalized0042.lean`)
- Full `out/maru_socket_normalized_0039.ll`: parser rejects at alias records:
  `FULL_PARSE_ERR parse error: expected 'global' or 'constant', got LeanNanoLlvm.AST.Parser.Tok.ident "alias"`
  → explicit parser gap for the 2 `@main`/`@_start` alias lines.
- Alias-stripped copy `out/maru_socket_normalized_0039_noalias_0042.ll`:
  `NOALIAS_PARSE_OK entities=3516 definitions=509 declarations=191 globals=2816 tokens=344618`
  matching v0.0039 counts exactly (509 definitions, 191 declarations, 2,816 external global stubs).

## Lean CLI interpreter probes (`lean/probes/*.ll`)
- 16/16 probes return RC 0 and exact output `OK: i64 <expected>`:
  add, sub, mul, and, or, xor, shl, ashr, sdiv (42 each); trunc+zext (44); icmp+br (42); phi (42); alloca+load+store (42); getelementptr+load+store (42); internal call (42); ret literal (42).

## Limits
- Theorems prove small probe definitions, not the full 38,600-instruction Maru runtime. CLI probes exercise the verified Lean interpreter on 16 op/shape probes. Parser accepts normalized IR only after removing the 2 alias lines; alias syntax support remains an open Lean-backend gap.

## Files / manifests
- `out/lean_backend_0042.json`, `out/lean_backend_0042_report.txt`, `out/lean_backend_0042_manifest.json`, `out/lean_backend_0042_audit.json`, logs `out/lean_build_0042.log`, `out/lean_theorems_0042.log`, `out/lean_parse_0042.log`.
- Root copies: `/research/maru_lean_backend_0042_report.txt`, `/research/maru_lean_backend_0042.json`.

## Next step
- Extend lean-nano-llvm parser support (or local preprocessor) for alias records, then parse/run actual Maru functions under the Lean interpreter; lift bounded certificates into Lean-checked refinement theorems for the runtime op set.
