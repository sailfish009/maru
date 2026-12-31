# maru_v0.0038 — LLVM IR syntax-normalization adapter for Lean profiles

## Scope
- Base: `maru_v0.0037` untouched for runtime/compiler/VeIR/PeQC (`runtime/maru-socket.ll`, `emit-llvm.l`, `veir-*.l`, `peqc.l`, `channel.lst`, compiler-image build script, v0.0037 coverage analyzer all byte-identical).
- New tool: `tools/normalize_llvm_ir_0038.py`; verifier: `tools/verify_llvm_normalize_0038.py`.
- Gate `G-MARU-LLVM-NORMALIZE-0038`: **44/44 PASS**; suite `V0038-MARU-NORMALIZE-ALL-PASS`; previous v0036/v0037 gates retained in verifier and `verify.sh`.

## Normalization transforms (runtime/maru-socket.ll)
- Input: 48,597 raw lines, 48,417 logical lines, 509 functions, 5,907 blocks, 38,572 body instructions; `llvm-as` RC 0.
- Type defs removed: 8; aliases expanded: `%word`→i64, `%oop`→ptr, `%m_libc-FILE` opaque→ptr.
- Struct layouts computed (64-bit pointers): `%"<header>"` 16, `%"<string>"` 16, `%"<string-h>"` 32, `%"<target-function>"` 16, `%"<target-function-h>"` 32.
- Typed pointers normal form → opaque `ptr` (including array/quoted-named forms).
- GEPs: 6,027 total = 32 already `i8` + 5,967 byteized constant offsets + 28 byteized variable indices (inserted `mul i64` scale) + 0 unresolved. Body instructions increase 38,572 → 38,600 (28 inserted `mul`).
- Globals: 2,818 internal definitions stripped → 2,818 `external global i8` stubs (explicit external-memory assumption).
- Inline asm: 90 syscall calls externalized to `@maru_inlineasm_N`; indirect calls: 17 externalized to `@maru_indirect_N`; 107 generated declarations (`declarations` 84 → 191).
- Output: `out/maru_socket_normalized_0038.ll`, `llvm-as` RC 0; selftest True.

## Coverage before → after (using frozen v0.0037 analyzer profiles)
- **lean-llvm**: 0.8436 → **1.0000** (38,600/38,600 instructions), distinct opcode 1.0000; blockers `{}`; unsupported types `[]`; syntax blockers all zero.
- **lean-nano-llvm**: 0.9977 → **1.0000**, distinct opcode 1.0000; blockers `{}`; unsupported types `[]`; syntax blockers all zero.

## Semantics classification
- Semantics-preserving under 64-bit pointer/layout assumption: scalar alias expansion, typed→opaque pointer normalization, byte-index GEP lowering with computed struct sizes.
- Explicit abstraction boundaries: globals→external stubs, inline asm→synthetic external calls, indirect calls→synthetic external call targets. These expose assumptions and preserve profile shape; they are not semantic equivalence proofs of external behavior.

## Accounting corrections and prereg deviation
- v0.0037 analyzer's `indirect_calls=107` heuristic double-counted the 90 inline-asm calls; true indirect calls are 17, separated here (17 + 90).
- Prereg phrased normalized `globals` blocker as 0. The normalized file necessarily retains 2,818 `external global` declarations for `llvm-as`. Gate checks `internal_global_definitions=0`, `constant_globals=0`, and records `globals_total_lines=2818` all as external stubs. Disclosed as prereg deviation in report and audit JSON.

## Files / manifests
- `out/llvm_normalize_0038.json` (full metrics), `out/llvm_normalize_0038_report.txt`, `out/maru_socket_normalized_0038.ll`, `out/llvm_normalize_0038_selftest.txt`, `out/llvm_normalize_0038_manifest.json`, `out/llvm_normalize_0038_audit.json`.
- Root copies: `/research/maru_llvm_normalize_0038_report.txt`, `/research/maru_llvm_normalize_0038.json`.

## Limits
- Lean toolchain is not installed in this environment; coverage is profile-based on local lean-llvm/lean-nano-llvm source profiles, not executed Lean parsing/proofs.
- Normalization is a syntax/shape adapter; external globals/calls are assumptions, not verified refinements.
- Next: attach `Refines target source`/framed-memory obligations to top operations and external boundaries; run normalized IR through pinned Lean backend when available.
