# maru_v0.0039 — alias-preserving LLVM normalization + local refinement-obligation checker + backend/symbol audit

## Scope
- Base: `maru_v0.0038` frozen. Runtime/compiler/VeIR/PeQC files, v0.0037 analyzer, and v0.0038 normalizer/verifier are byte-identical.
- New tools: `tools/normalize_llvm_ir_0039.py`, `tools/build_refinement_obligations_0039.py`, `tools/audit_llvm_backend_0039.py`, `tools/verify_refinement_obligations_0039.py`.
- Gate `G-MARU-REFINEMENT-OBLIGATIONS-0039`: **63/63 PASS**; suite `V0039-MARU-REFINEMENT-ALL-PASS`; v0036/v0037/v0038 gates retained in verifier and `verify.sh`.

## Normalization v2: alias preservation fix
- v0.0038 stripped the two top-level external function aliases (`@main`, `@_start`) into external global stubs. v0.0039 preserves them as LLVM opaque-pointer alias records:
  - `@main = alias ptr (ptr, ptr), ptr @m_main.code`
  - `@_start = alias ptr (), ptr @m__start.code`
- Normalized IR: 509 functions, 5,907 blocks, 38,600 body instructions (38,572 original + 28 inserted `mul i64` for variable GEP); 8 type defs removed; 2,816 globals stripped to 2,816 external stubs; 2 aliases preserved; 6,027 GEPs (32 already byte, 5,967 const byteized, 28 var byteized, 0 unresolved); 90 inline-asm calls and 17 indirect calls externalized; 107 generated declarations; `llvm-as` RC 0 on original and normalized; selftest True.
- Profile coverage unchanged: lean-llvm 0.8436 → **1.0000**, lean-nano-llvm 0.9977 → **1.0000**, all syntax blockers zero.

## Local refinement obligations (38,600 instruction records)
- Checker scope: CFG labels/terminators/phi predecessors, SSA type/width compatibility, load/store pointer-value shape, i8 GEP with i64 index, call callee/arity/parameter/return signature, alloca/ret compatibility, integer operand widths, pointer provenance.
- Status totals:
  - `discharged_local`: **28,682**
  - `assumed_external`: **2,317** (= 2,125 external/unknown memory ops + 192 external call sites)
  - `open_remaining`: **7,601** (= 7,592 internal call sites with interprocedural functional refinement open + 9 `sdiv` UB totality)
- Local check status: `discharged_local` 38,599; `failed_local` **1** (see deviation).
- Memory provenance (8,989 loads/stores): `local_alloca` 6,864; `external_global` 457; `loaded_pointer` 1,445; `arg_pointer` 141; `call_result_pointer` 65; `inttoptr_pointer` 11; `phi_mixed` 6.
- External boundaries recorded: 2,816 external global stubs (`arbitrary_external_memory`), 2 aliases (`alias_signature_checked`), 192 external call sites / 192 distinct callees = 90 synthetic inline-asm + 17 synthetic indirect + 84 declared externals + 1 implicit LLVM intrinsic `@llvm.frameaddress` (`llvm_intrinsic_semantics_assumed` / `arbitrary_external_call`); 7,592 internal call sites.
- 23 runtime opcodes all covered and reconciled with normalized opcode counts.

## LLVM backend acceptance and symbols
- `opt -passes=verify` and `llc -filetype=obj`: RC 0 for original and normalized IR.
- Defined code/function symbol sets equal: **511 = 511** (T/t/W/w, including `main`, `_start`, weak `memset`/`strlen`).
- Original object had 65 defined data symbols; normalized object has 0 defined data symbols (all external stubs) — explicit external-memory boundary.

## Prereg deviations (disclosed, not suppressed)
1. Prereg expected zero local signature failures; checker found **1 legacy call arity mismatch**: `@m_do-print.code` block L7 line 29495 calls `@m_$put-all.code` with 3 arguments while the function definition has 2 parameters. All type/CFG failures are 0; this remains a `failed_local` / `open_remaining` record (`call_signature_mismatches_open=1`). LLVM 23 `llvm-as`/`opt verify`/`llc` accept the module under opaque-pointer call-site typing.
2. Prereg said normalized object symbol set equals original; equality is checked for defined code/function symbols (511/511). The 65 original defined data symbols are intentionally externalized to stubs by normalization and recorded separately.

## Files / manifests
- `out/maru_socket_normalized_0039.ll` (sha256 `463b25b5dc325a8ed9b935fa7181aa01fac84dc5f72cc0f5bde63ad1a0ab451a`), `out/llvm_normalize_0039.json`, `out/refinement_obligations_0039.json`, `out/refinement_obligations_0039_records.jsonl`, `out/refinement_boundaries_0039.json`, `out/llvm_backend_audit_0039.json`, `out/refinement_obligations_0039_report.txt`, `out/refinement_obligations_0039_manifest.json`, `out/refinement_obligations_0039_audit.json`.
- Root copies: `/research/maru_refinement_obligations_0039_report.txt`, `/research/maru_refinement_obligations_0039.json`.

## Limits / next step
- These are local type/CFG/signature/provenance obligations; they do not prove functional refinement of any function, memory contents, external behavior, or LLVM intrinsic semantics.
- Next: attach semantic `Refines target source`-style bounded obligations to top runtime/emitter lowering operations (GEP byte-lowering, load/store, call, phi, arithmetic) and discharge or explicitly leave open each; use pinned Lean backend when toolchain is available.
