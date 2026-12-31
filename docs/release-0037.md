# maru v0.0037 — Maru LLVM IR coverage measurement against Lean LLVM/MLIR sources

Base `maru_v0.0036`; runtime/compiler/VeIR/PeQC files unchanged; reference trees untouched; no Lean runtime dependency.

## What was measured

New tools:
- `tools/analyze_llvm_ir_coverage_0037.py`: parses `runtime/maru-socket.ll`, compiler emitter opcode set from `src/maru/source/compiler/emit-llvm.l` (through `tools/compiler_lowering_graph.py`), and existing 7 lowering certificates; compares against local profiles derived from:
  - `/research/lean-llvm/README.md`, `LeanLLVM/Syntax.lean`, `LeanLLVM/Basic.lean`, `LeanLLVM/Parser.lean`
  - `/research/lean-nano-llvm/README.md`, `AST/AST.lean`, `Semantics/Step.lean`, `Refinement/Refinement.lean`
  - `/research/lean-mlir/README.md`, `Framework/Dialect.lean`, `SSA/Projects/InstCombine/Refinement.lean`
- `tools/verify_llvm_coverage_0037.py`: gate audit/manifest.
- `verify.sh`: retains `G-MARU-PEQC-ASYNC-0036` regression and adds `G-MARU-LLVM-COVERAGE-0037`.

## Source observations

- `runtime/maru-socket.ll`: raw lines **48,597**; merged logical lines 48,417; **509 functions**, **5,907 basic blocks**, **38,572 instructions**, 84 declarations, 2,818 globals (2,751 constant), 8 type definitions.
- `llvm-as` (LLVM 23.1.7) validates the runtime IR: return code **0**.
- 23 distinct instruction opcodes; top counts:
  `call` 7,784; `getelementptr` 6,027; `load` 6,013; `br` 5,361; `store` 2,976; `icmp` 2,172; `inttoptr` 2,150; `phi` 1,867; `ptrtoint` 1,705; `alloca` 995; `ret` 546; `ashr` 360; `shl` 167; `or` 166; `add` 90; `sub` 71; `zext` 50; `mul` 22; `and` 20; `bitcast` 17; `sdiv` 9; `xor` 3; `trunc` 1.
- Emitter opcode set: 22 ops (`sext` emitter-only, not seen in runtime), compiler-lowering graph PASS (40 emitters, 71 edges, 0 unknown ops).

## Coverage results

| Profile | instruction-weighted coverage | distinct-opcode coverage | unsupported opcodes | main feature/syntax gaps |
|---|---:|---:|---|---|
| lean-llvm | **0.8436** (32,539 / 38,572) | **1.0000** (23/23) | none | `gep_named_or_pointer_elem` 5,943; `inline_asm_call` 90; unsupported type tokens `named_ptr_alias`, `opaque_type`, `struct` |
| lean-nano-llvm | **0.9977** (38,482 / 38,572) | **1.0000** (23/23) | none | `inline_asm_call` 90; unsupported type tokens `named_ptr_alias`, `opaque_type` |
| lean-mlir | not applicable to raw `.ll` | — | — | MLIR/SSA dialect framework + LLVM dialect; no direct raw textual LLVM IR parser |

## Syntax/semantic blockers separated from opcode coverage

- `typed_pointer_syntax` (`%oop*` etc.): **7,312** occurrences.
- named type aliases (`%word`, `%oop`): 1 alias def pair; 5 struct type definitions; 1 opaque type; runtime globals **2,818** (constant 2,751; constant arrays 1,138; constant structs 1,613).
- inline asm calls (`asm sideeffect "syscall"`): **90**; indirect calls: **107**; GEP with named/pointer element type (`%oop`): **5,943** of 6,027 GEPs.
- These mean opcode coverage overstates raw parse compatibility: both Lean models use opaque `ptr` syntax and do not directly parse Maru's `%oop*` typed-pointer/named-alias forms; lean-llvm's admitted GEP element types/globals/asm limits exclude many runtime sites.

## Existing lowering certificates cross-reference

- `data/compiler_lowering_certificates.json`: schema `maru-lowering-cert-v1`, **7** certificates for BRIF, LOGIC-NOT, opaque load/store, SPONENTRY.
- Runtime ops with certificate intersection: `bitcast, br, icmp, inttoptr, load, ptrtoint, store, zext`.
- Runtime ops without certificate: `add, alloca, and, ashr, call, getelementptr, mul, or, phi, ret, sdiv, shl, sub, trunc, xor`.
- All certificates remain bounded finite models with explicit assumptions (bitwidth 4, 32-byte memory, no aliasing/UB/poison in domain).

## Gate and artifacts

- Gate `G-MARU-LLVM-COVERAGE-0037`: **31/31 PASS**; previous v0.0036 gate regression **52/52 PASS**; suite `V0037-MARU-COVERAGE-ALL-PASS` / `V0037-MARU-ALL-PASS`.
- Outputs: `out/llvm_coverage_0037.json`, `out/llvm_coverage_0037_report.txt`, `out/llvm_coverage_0037_manifest.json`, `out/llvm_coverage_0037_audit.json`, `out/llvm_coverage_0037_analyzer.log`.
- Root copies: `/research/maru_llvm_coverage_0037_report.txt`, `/research/maru_llvm_coverage_0037.json`.

## Honest limits / next steps

- Coverage profiles are derived from local Lean source/docs (no Lean toolchain installed in this environment); they are source-based approximations, not an executed Lean parse/certificate run.
- `lean-nano-llvm` README explicitly warns it is not yet human-reviewed and largely AI-generated; it is a promising broad-coverage reference, not an audited specification.
- The largest immediate bottleneck is a **syntax normalization adapter**: map `%word`→`i64`, `%oop`→`ptr`, `%oop*`→`ptr`, flatten/rename named structs, and handle globals/constant arrays + inline syscall calls as an explicit external environment/assumption before Lean verification.
- Next experiment: upgrade v0.0011/0014 bounded certificates to normalized `Refines target source` semantic obligations for top runtime/emitter ops (e.g., GEP, alloca/load/store, call, phi, arithmetic), with external-call/global assumptions explicit; then evaluate against lean-llvm (framed memory/call refinement) and lean-nano-llvm (broad semantics/tactics).
