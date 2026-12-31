# maru_v0.0050 — declaration-alias materialization + combined external return/memory-write frame matrix

## Scope
- Base: `maru_v0.0049` frozen. Runtime/compiler/VeIR/PeQC, v0.0011/v0.0014 certificates, v0.0037–v0.0049 tools/stable outputs, reference `/research/lean-nano-llvm`, and v0044–v0049 vendors untouched.
- New tool: `tools/run_lean_decl_alias_frames_0050.py`.
- New vendor copy: `vendor/lean-nano-llvm-alias-0050/` = v0049 vendor + public `augmentAliases` + declaration-alias materialization; patch `patches/lean_nano_llvm_decl_alias_0050.patch`.
- Gate `G-MARU-LEAN-DECL-ALIAS-FRAMES-0050`: **78/78 PASS**; suite `V0050-MARU-LEAN-DECL-ALIAS-FRAMES-ALL-PASS`; v0036–v0049 retained (v0049 gate transitively runs prior).

## Declaration alias materialization
- `augmentAliases` exposed and extended: when alias resolves to a declaration, clones declaration under alias name only if declared alias type equals declaration type; definition aliases work as before (type equality required).
- Parser/augment Lean script:
  - full normalized IR: `FULL_AUG_OK aliases=2 alias_types=2 definitions=511 declarations=191 globals=2816` (2 cloned definition aliases added to 509 defs);
  - synthetic declaration alias module: `DECL_ALIAS alias_ext=true alias_ext2=true bad_decl_alias=false decl_count=3` — direct alias-chain to declaration materialized (ext, alias_ext, alias_ext2); type-mismatched alias skipped.
- v50 vendor diff vs reference remains only `Module.lean` + `Run.lean`; run differs from v49, module same; build RC 0.

## Alias chain tests
- Valid entry/call-site chain: 2/2 RC0 `OK: ptr(as=0) 0x0`.

## Combined external return + memory-write frame matrix
- Actual `@"m_platform/diag-print-char.code"`:
  - returns r ∈ {0,5,999} × memory actions {none, write 0,1,7,255,555,999} = **21 cases**;
  - expected none → 77, write w → w; **21/21 exact** (output independent of r, equals memory write value).
- Additional actual external-frame functions:
  - `@m_sock-connect-p.code` return domain {0,1,5,20} → tag `(r<<1)|1` = **1,3,11,41**: **4/4 exact**;
  - `@"m_posix/write.code"` return domain {0,1,7} → **0,1,7**: **3/3 exact** (avoiding -4 retry path);
  - `@m_sock-connect.code` return domain {0,5} with addr memory pair loading ptr at addr+8 → tag **1,11**: **2/2 exact**.
- Combined driver `out/maru_frame_matrix_driver_0050.ll`: diag(write555)=555, sock-connect-p(20)=41, posix-write(7)=7, sock-connect(5)=11; checksum `555*10000 + 41*1000 + 7*100 + 11` → **`OK: i64 5591711`** RC0.
- Total Lean CLI executions: **33** = 2 alias + 21 matrix + 4 + 3 + 2 + 1 combined.

## Limits
- Declaration alias materialization creates cloned declarations; external implementations remain stubs in execution (undefined external calls still error without stubs). Frame matrix is bounded (3 returns × 7 actions); global concrete/memory inputs bounded as stated.

## Files / manifests
- `out/lean_decl_alias_frames_0050.json`, `out/lean_decl_alias_frames_0050_report.txt`, `out/lean_decl_alias_frames_0050_manifest.json`, `out/lean_decl_alias_frames_0050_audit.json`, `out/maru_frame_matrix_driver_0050.ll`, `lean/ParseDeclAlias0050.lean`, `lean/alias_chain_{entry,call}_0050.ll`, `lean/env_frame_matrix_0050/*.ll`, `lean/env_sock_connect_p_0050/*.ll`, `lean/env_posix_write_0050/*.ll`, `lean/env_sock_connect_0050/*.ll`, patch file.
- Root copies: `/research/maru_lean_decl_alias_frames_0050_report.txt`, `/research/maru_lean_decl_alias_frames_0050.json`.

## Verification
- `verify.sh` runs `tools/run_lean_decl_alias_frames_0050.py`; that gate transitively invokes v0049, which re-runs v0048…v0036 retained gates. Runtime ~6m40s.
