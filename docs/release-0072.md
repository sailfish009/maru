# maru_v0.0072 — native Maru Lisp reflection of per-type 512-d S1 decomposition

- Base `/research/maru_v0.0069–0071` source/runtime/vendor preserved; v0072 copies all non-vendor/non-out v0071 files byte-identically (vendor symlink to v0071/vendor untouched).
- New native Lisp module `src/maru/source/s1_decomp_0007.l` + shell wrapper `tools/s1_decomp_0007.sh`:
  `:s1dcverify <table> <expected_table_sha> <model_sha> <config_sha>`, `:s1dcload`, `:s1dcquery`.
- Verifies 216 rows from decomp_v0.0006 Q16 structural decomposition table (204 vector rows + 12 matrix rows): reconstruction/identity integer invariants, scalar weights (62..7633), model/config/source hashes, table SHA; all 216 query outputs match host oracle; wrong SHA/tamper/model rejected.
- Honest limits: table carries decomposition metadata/Q16 l2sq invariants/hashes, not raw vectors; native Maru verifies integer identities and bindings, not float32 SVD accuracy or semantic weight meaning. python host tool is orchestration only; native path shell wrapper.
