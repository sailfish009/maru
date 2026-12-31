# maru_v0.0041 — semantic refinement certificates v2 for 15 runtime opcodes + framed memory

## Scope
- Base: `maru_v0.0040` frozen. Runtime/compiler/VeIR/PeQC files, v0.0011/v0.0014 certificate data/checker, v0.0037–v0.0040 tools and stable outputs are byte-identical.
- New data: `data/semantic_refinement_certificates_0041.json` schema `maru-semantic-refinement-cert-v2`.
- New checker/gate: `tools/check_semantic_certificates_0041.py`.
- Gate `G-MARU-SEMANTIC-CERTS-0041`: **43/43 PASS**; suite `V0041-MARU-SEMANTIC-CERTS-ALL-PASS`; v0036–v0040 gates retained in checker and `verify.sh`.

## Certificate coverage
- Added **16** v2 certificates: one for each of the **15** runtime opcodes lacking v0.0011/v0.0014 coverage (`add`, `alloca`, `and`, `ashr`, `call`, `getelementptr`, `mul`, `or`, `phi`, `ret`, `sdiv`, `shl`, `sub`, `trunc`, `xor`) plus `memory-frame-agree-outside` for load/store outside-frame invariance.
- Retained v1: 7 certificates covering 8 runtime ops (`bitcast`, `br`, `icmp`, `inttoptr`, `load`, `ptrtoint`, `store`, `zext`).
- Combined runtime opcode coverage: **23/23**, missing 0; weighted instruction coverage **38,600/38,600 = 1.0** (new v2 certificate weight 18,156 instructions; v1 weight 20,444).

## Certificate fields and checks
- Each certificate records `id/opcode/source_ref/effect/frame/relation/domain/assumptions/model/runtime_count`.
- Effects: `pure` (13), `mem-local` (1 alloca), `call` (1 call), `mem-write` (1 framed-memory cert); frames: `none` 13, `fresh_stack_slot` 1, `arbitrary_external_frame` 1, `AgreesOutsideMem(element)` 1.
- Allowed assumptions: 30; forbidden tokens: `sorry`, `unchecked-axiom`, `oracle`; unregistered assumption/shape rejected; corrupted certificate selftest (bad model/assumption and wrong runtime_count) rejected.
- Runtime counts verified against v0.0039 per-instruction records (opcode counts: add 90, alloca 995, and 20, ashr 360, call 7784, getelementptr 6027, mul 50, or 166, phi 1867, ret 546, sdiv 9, shl 167, sub 71, trunc 1, xor 3; load+store 8,989).

## Bounded semantic models (2,815 checks, 0 failures)
- arithmetic binops (`add/sub/mul/and/or/xor/shl/ashr`): 8 × 256 = 2,048 (values 0..15 pairs);
- `sdiv`: 240 checks (nonzero divisors; 16 div0 cases excluded/open with assumption `model/divisor-nonzero`, `model/no-signed-div-overflow`);
- `trunc`: 16; `getelementptr`: 192 (base 0..15, idx 0..3, strides {1,8,16}); `alloca`: 8 fresh-aligned sequences; `phi`: 96 (2 types × 3 preds × 16 values); `call`: 62 (arity 0..4 mixed ptr/i64 signatures × 2 return types); `ret`: 33; `memory-frame-agree-outside`: 120 (load unchanged + store changes only inside element for 32-byte memory, element 1/8, values 0..3).

## Limits
- Certificates are bounded finite-model semantic obligations with explicit assumptions and effect/frame contracts. They do not prove arbitrary-size/unbounded semantics, external call frame behavior (assumed arbitrary), `sdiv` div0/overflow freedom beyond assumptions, or functional correctness of all 509 functions.
- Runtime counts and frames are audited per certificate; `call` external frame remains an explicit assumption.

## Files / manifests
- `out/semantic_refinement_certificates_0041_check.json`, `out/semantic_refinement_certificates_0041_report.txt`, `out/semantic_refinement_certificates_0041_manifest.json`, `out/semantic_refinement_certificates_0041_audit.json`.
- Root copies: `/research/maru_semantic_refinement_certificates_0041_report.txt`, `/research/maru_semantic_refinement_certificates_0041.json`.

## Next step
- Replace bounded certificate models with SSA-dataflow/path-sensitive `Refines target source` obligations for top emitter/runtime ops (memory frames + dominance/phi dataflow), or execute certificates through a pinned Lean backend when toolchain is available.
