# maru_v0.0051 — declaration-alias linking to linked implementation + tag-site theorem source tie

## Scope
- Base: `maru_v0.0050` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0050 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0050 vendors untouched.
- New tool: `tools/run_lean_decl_alias_link_0051.py`.
- Uses `vendor/lean-nano-llvm-alias-0050` unchanged (no new vendor patch in v0051).
- Gate `G-MARU-LEAN-DECL-ALIAS-LINK-0051`: **77/77 PASS**; suite `V0051-MARU-LEAN-DECL-ALIAS-LINK-ALL-PASS`; v0036–v0050 retained (v0050 gate transitively runs prior).

## Tag-site universal theorem source tie
- Scanned normalized IR for functions containing both `shl i64 ..., 1` and `or i64 ..., 1` tag pattern: **146 tag sites** (`tag_sites=146`).
- Compiled `lean/MaruTagSites0051.lean` with 4 universal theorems over arbitrary `BitVec 64` via `llvm_refine`, RC0:
  - `tag_lowbit`, `tag_nonzero`, `tag_toNat_odd`, `tag_or_xor`;
  - axioms only `{propext, Classical.choice, Quot.sound}` subset, no `sorryAx`/`Lean.ofReduceBool`/`trustCompiler`.
- Theorems apply to tag expression shared across all 146 tag-site functions.

## Declaration-alias linking to implementation
- Lowering strategy: declaration aliases lowered to forwarding definitions:
  - `@alias_ext(ptr %a0) -> call @ext(ptr %a0)`;
  - `@alias_ext2(ptr %a0) -> call @alias_ext(ptr %a0)`;
  - linked implementation `define ptr @ext(ptr %x) { inttoptr k }` supplies external stub.
- 4/4 RC0 exact `OK: i64 k` for k ∈ {0,1,7,42} through call chain `main -> @alias_ext2 -> @alias_ext -> @ext`.
- Negative unimplemented case (same module without `define @ext`):
  **RC2 `STATIC_ERROR: Call to undefined external function @ext`**.

## Accounting
- Lean CLI executions: **5** = 4 linked declaration-alias cases + 1 unimplemented negative.

## Limits
- Declaration-alias linking uses explicit forwarding-definition lowering plus linked stub implementation; LLVM linker-level alias resolution is not implemented. Universal tag theorems cover tag expression pattern; whole-function `llvm_refine` remains blocked for external-env pointer-arg functions.

## Files / manifests
- `out/lean_decl_alias_link_0051.json`, `out/lean_decl_alias_link_0051_report.txt`, `out/lean_decl_alias_link_0051_manifest.json`, `out/lean_decl_alias_link_0051_audit.json`, `lean/MaruTagSites0051.lean`, `lean/decl_alias_link_0051/*.ll`, `lean/decl_alias_link_unimplemented_0051.ll`.
- Root copies: `/research/maru_lean_decl_alias_link_0051_report.txt`, `/research/maru_lean_decl_alias_link_0051.json`.

## Verification
- `verify.sh` runs `tools/run_lean_decl_alias_link_0051.py`; that gate transitively invokes v0050, which re-runs v0049…v0036 retained gates. Runtime ~6m48s.
