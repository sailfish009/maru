# maru v0.0014 — bounded memory refinement certificates for load/store lowering

Base: maru_v0.0013. Extends `tools/check_lowering_certificates.py` and
`data/compiler_lowering_certificates.json` from pure BRIF/LOGIC-NOT certificates
to bounded load/store memory models, following the v0.0013 audit recommendation.

## Added certificates
- `load-oop-opaque` / `store-oop-opaque`: effect `mem-read` / `mem-write`;
  8-byte `%oop` elements on explicit 32-byte byte-array model, aligned bases
  `{0,8}`, indices `{0,1}`, load/store byte equality and resulting memory
  equality.
- `load-i8-opaque` / `store-i8-opaque`: 1-byte elements, bases `{0,1,2,3}`,
  indices `{0,1}`, byte-array read/write equivalence.
- `sponentry-opaque`: pure affine pointer-add model (`+8` for `%oop` index 1).
- Explicit model assumptions: `model/mem-bytes=32`, element size, alignment,
  in-bounds index, no-aliasing-in-domain, affine pointer arithmetic; forbidden
  IO ops (`call`/`tailcall`/`syscall`/`malloc`/`free`/`tls`) remain rejected.
- Effect discipline: `pure` certificates cannot mention load/store; load
  requires `mem-read`; store requires `mem-write`.

## Verification
- `python3 tools/check_lowering_certificates.py --selftest` -> `CERT-SELFTEST PASS`
- certificate audit: 7 certificates, 108 bounded semantic checks, all errors `[]`,
  `CERT-AUDIT PASS`; unregistered assumptions rejected, source patterns present.
- `bash verify.sh` -> `V0014-MARU-ALL-PASS` (updated
  `G-LOWERING-CERTIFICATES` checks mem-read/mem-write certificates)
- self-host fixed point gen 2; `verify_all.sh` -> `V0014-ALL-SUITES-PASS`.

## Honest limits
- Finite bounded models (32-byte memory, small indices/bases, selected byte
  patterns), not a complete LLVM memory model: no aliasing, poison/UB, races,
  pointer provenance, or arbitrary object layout. Assumptions are explicit and
  condition every certificate.
- Load/store certificates cover the four opaque memory lowering rules and
  SPONENTRY; store identity/current-value alias and remaining ADDR/CALL bitcasts
  have separate structural gates/candidates.
