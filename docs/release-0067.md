# maru_v0.0067 — initializer-aware constant global dedup/conflict policy + DLM proof-store caller-view write-frame theorem

## Scope
- Base: `maru_v0.0066` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0066 tools/reports/patches, reference `/research/lean-nano-llvm`, and v0044–v0066 vendors untouched.
- New tool: `tools/run_lean_init_const_dedup_0067.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0067/` = v0066 vendor + Run.lean `sameConstGlobal` + dedup/conflict merge policy; patch `patches/lean_nano_llvm_init_const_dedup_0067.patch`.
- Gate `G-MARU-LEAN-INIT-CONST-DEDUP-0067`; suite `V0067-MARU-LEAN-INIT-CONST-DEDUP-ALL-PASS`; v0036–v0066 retained.

## Vendor delta (Run.lean only vs v0066)
- `sameConstGlobal a b`: both `isConstant`, equal `ty`, `align`, `addrSpace`, printed initializer text (`AST.Exp.print`).
- Linked module global with same name as accumulator:
  - identical constant global → skipped/deduplicated;
  - any other collision (different initializer, mutable duplicate, type/align/addrSpace mismatch) → RC4 `LINK_ERROR: duplicate global @name`.
- v67 vs reference diff remains `AST.lean`+`Parser/Module.lean`+`Run.lean`; AST/Module identical v0066; Run differs v0066.

## CLI results (4/4)
- Identical constant dedup: `EXPORTS defs=- aliases=- globals=gc!const` (single entry).
- Conflicting constant initializer (7 vs 8): RC4 `LINK_ERROR: duplicate global @gc`.
- Identical mutable duplicate: RC4 `LINK_ERROR: duplicate global @gm`.
- Identical constant + protected constant: `EXPORTS defs=- aliases=- globals=gc!const,gpc!np!const`.

## Lean Semantics (`lean/MaruSemanticsProofStore0067.lean`)
- Retains v0066's 12 theorems; adds:
  - `applyWrites_outside_lookup`: caller allocation lookup unchanged after arbitrary outside writes.
  - `CallerStoreView` (definition): maps caller `AllocId`s to their object lookups, modeling DLM proof/answer-store allocations visible to the caller.
  - `callerStoreView_writes_outside_eq`
  - `dlm_proof_store_writes_preserve_answers`: caller-visible proof/answer store view identical and `MemoryState.IsRefinedBy` preserved.
- 15/15 compile RC0; axioms subset `{propext, Classical.choice, Quot.sound}`; no forbidden markers.
- **Prereg deviation**: prereg gate line predicted 16/16 theorems; 12 retained + 3 added theorems = 15/15 (`CallerStoreView` is a definition). Recorded in audit/report.

## Relevance to DLM deductive learning
- This increment names the DLM connection explicitly: kernel-side proof/answer state lives in caller-visible allocations; internal writes outside `callerIds` leave caller-visible proof/answer views byte-identical and preserve `IsRefinedBy`.
- It remains a semantic theorem/model bridge; an end-to-end DLM runtime gate comparing actual proof-store execution is still open.

## Verification
- `verify.sh` runs v0067 gate, transitively rerunning v0066→v0036 gates (~8m).
