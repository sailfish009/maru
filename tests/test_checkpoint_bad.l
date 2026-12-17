;;; maru v0.0002: corrupted/truncated checkpoint rejection
(define-packed-grid CPG ((tag i32) (w q16)))
(emit "CP-BAD-CSUM" (packed-grid-load 'CPG "/tmp/maru_v0002_cp_bad.ckpt"))
(emit "CP-BAD-TRUNC" (packed-grid-load 'CPG "/tmp/maru_v0002_cp_trunc.ckpt"))
