;;; maru v0.0002: atomic binary checkpoint for packed grid weights
(define-packed-grid CPG ((tag i32) (w q16)))
(define-packed-grid CPOTHER ((tag i32)))
(define cg (CPG-new 20 15 5)) ; 1500 cells, stride 8 -> 12000 payload + 80 header
(CPG-fill! cg 'w 65536)
(CPG-set! cg 0 0 0 'tag 11)
(CPG-set! cg 19 14 4 'tag 22)
(define path "/tmp/maru_v0002_cp.ckpt")
(emit "CP-SAVE" (packed-grid-save path cg))
(emit "CP-SIZE" (list (cp-file-size path) (cp-file-size "/tmp/maru_v0002_cp.ckpt.tmp")
                      (packed-grid-n cg) (CPG-sum cg 'w)))
(define lg (packed-grid-load 'CPG path))
(emit "CP-BAD-SCHEMA" (car (packed-grid-load 'CPOTHER path)))
(emit "CP-LOAD"
      (list (car lg) (packed-grid-w lg) (packed-grid-h lg) (packed-grid-d lg)
            (CPG-ref lg 0 0 0 'tag) (CPG-ref lg 19 14 4 'tag)
            (CPG-ref lg 10 7 2 'w) (CPG-sum lg 'w)))
