# maru_v0.0040 — bounded semantic refinement checker for v0.0039 LLVM normalization

## Scope
- Base: `maru_v0.0039` frozen. Runtime/compiler/VeIR/PeQC files, v0.0037 analyzer, v0.0038/v0.0039 normalizers, verifiers and stable v0.0039 outputs are byte-identical.
- New tool: `tools/verify_semantic_refinement_0040.py`.
- Gate `G-MARU-SEMANTIC-REFINEMENT-0040`: **36/36 PASS**; suite `V0040-MARU-SEMANTIC-REFINEMENT-ALL-PASS`; v0036/v0037/v0038/v0039 gates retained in verifier and `verify.sh`.

## Structure correspondence
- Functions **509 = 509**, blocks **5,907 = 5,907**, function/block order and labels equal.
- Body instructions: **38,572 → 38,600**; all 38,572 original instructions pair 1:1 with normalized instructions, plus **28 inserted `mul i64`** for variable-index GEPs. Normalized records: **38,600**.
- Canonical type/operand correspondence (aliases `%word`→i64, `%oop`→ptr, typed pointers→ptr, named struct types→ptr in non-GEP positions): **24,761** non-GEP/non-call exact matches + **7,677** direct-call exact matches = **32,438** exact, **0 mismatches**.
- Externalized calls: 90 inline-asm and 17 indirect calls verified to preserve lhs/tail/return type/arguments modulo alias/pointer canonicalization while replacing only the call target with synthetic externals.

## GEP byte-lowering semantic check (all 6,027 sites)
- Layout assumption: 64-bit pointers; original struct sizes: `%"<header>"` 16, `%"<string>"` 16, `%"<string-h>"` 32, `%"<target-function>"` 16, `%"<target-function-h>"` 32.
- **6,027 / 6,027 discharged, 0 mismatches.**
  - constant offsets: 5,970 (struct-header GEPs 4,042; `%oop` const 1,873; array `[N x i8]` const 52; i8 const 3);
  - variable index: 57 (28 `%oop` var → exact `mul i64 idx, 8` + byte GEP; 29 i8 var → direct byte GEP stride 1);
  - already-byte canonical matches: 32 (29 i8 var + 3 i8 const).

## Obligation status (normalized-instruction reconciliation)
- `discharged_semantic`: **38,492** = 38,464 original instructions + 28 inserted `mul`.
- `assumed_external`: **107** = 90 inline-asm externalized + 17 indirect externalized.
- `open_remaining`: **1** = legacy call arity mismatch (`@m_do-print.code` L7 calls `@m_$put-all.code` with 3 args vs 2 parameters; preserved from v0.0039, kept open).
- Total records: **38,600**, reconciling exactly with normalized instruction count.

## Bounded finite-domain class models
- Total **3,546 checks, 0 failures**:
  - `alias_type_identity` 32 (word/ptr values 0..15);
  - `load_store_memory` 72 (32-byte memory, element 1/8, bases 0/8/16, indices 0/1, values 0..3);
  - `gep_scale_address` 400 (base 0..15, idx 0..4, strides {1,4,8,16,32});
  - `ptr_int_roundtrip` 32 (values 0..15);
  - `icmp_compare` 640 (10 predicates, values 0..7);
  - `integer_arith` 2,288 (9 ops, values 0..15; 16 `sdiv` div0 cases left open);
  - `phi_br_ret_control` 82 (phi 16x4, br 2, ret 16).

## External boundaries and open residuals
- External boundaries recorded: global stubs 2,816 (`arbitrary_external_memory`), aliases 2 (`alias_signature_checked`), external call sites 192 / distinct 192 = 90 synthetic inline-asm + 17 synthetic indirect + 84 declared externals + 1 implicit `@llvm.frameaddress`; internal call sites 7,592; assumptions include `arbitrary_external_call` and `llvm_intrinsic_semantics_assumed`.
- Open residuals recorded: legacy call arity mismatch 1; `sdiv` UB sites 9 and 16 bounded div0 model cases; functional refinement of 509 functions open; external behavior assumed.

## Files / manifests
- `out/semantic_refinement_0040.json`, `out/semantic_refinement_0040_records.jsonl`, `out/semantic_refinement_0040_report.txt`, `out/semantic_refinement_0040_manifest.json`, `out/semantic_refinement_0040_audit.json`.
- Root copies: `/research/maru_semantic_refinement_0040_report.txt`, `/research/maru_semantic_refinement_0040.json`.

## Limits / next step
- These checks establish normalization refinement under the 64-bit pointer/type-layout assumption plus small bounded finite-domain models for operation classes. They do not prove arbitrary-sized semantics, memory safety, external behavior, LLVM intrinsic semantics, or functional correctness of the 509 functions.
- Next: lift the bounded class models into `Refines target source`-style semantic certificates for top emitter/runtime lowering ops (GEP, load/store, call, phi, arithmetic) with memory frames and SSA dataflow, and run the normalized IR through a pinned Lean backend when Lean toolchain is available.
