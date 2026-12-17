;;; maru v0.0002: opaque packed SoA arena + non-boxed typed fields + Q16 kernels
(define-packed-struct POINT ((x i32) (y q16) (z i64)))
(define p (POINT-new))
(POINT-set! p 'x 123456)
(POINT-set! p 'y 65536)
(POINT-set! p 'z -9876543210)
(emit "PACKED-STRUCT" (list (POINT-ref p 'x) (POINT-ref p 'y) (POINT-ref p 'z)))

(define-packed-grid CELL ((tag i32) (w q16) (s q16)))
(define g (CELL-new 100 100 30)) ; 300000 cells, stride 12 -> 3.6 MB opaque arena
(CELL-fill! g 'w 65536)          ; 1.0 in Q16
(CELL-fill! g 's 131072)         ; 2.0 in Q16
(CELL-set! g 0 0 0 'tag 7)
(CELL-set! g 99 99 29 'tag 77)
(define sum-before (CELL-sum g 'w))
(emit "PACKED-GRID"
      (list (CELL-n g)
            (CELL-ref g 0 0 0 'tag)
            (CELL-ref g 99 99 29 'tag)
            (CELL-ref g 50 50 10 'w)
            sum-before
            (CELL-dot g 'w 's)
            (CELL-sum g 's)))
(CELL-add! g 'w 65536)           ; 2.0
(emit "PACKED-UPDATE" (list (CELL-sum g 'w) (CELL-dot g 'w 'w)))
(emit "PACKED-Q16" (list (mb-q16-mul 65536 98304) (mb-q16-div 6553600 65536)
                         (q16-from-int 3) (q16-to-int 196608)))
