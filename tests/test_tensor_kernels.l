;;; maru v0.0003 tensor kernel tests over opaque memory-block i64 Q16 elements.
(define-function mb-make (vals)
  (let ((n 0) (cur vals)) (while (pair? cur) (set n (+ n 1)) (set cur (cdr cur)))
    (let ((b (memory-block (* n 8))) (i 0))
      (set cur vals)
      (while (pair? cur)
        (mb-typed-store b (* i 8) 8 (car cur))
        (set cur (cdr cur)) (set i (+ i 1)))
      b)))
(define-function mb-list (b off n)
  (let ((i 0) (out ()))
    (while (< i n)
      (set out (l-append out (list (mb-typed-load b (* (+ off i) 8) 8))))
      (set i (+ i 1)))
    out))
(define-function pad-list (xs n v)
  (let ((out xs) (cur xs) (k 0))
    (while (set cur (cdr cur)) (set k (+ k 1)))
    (let ((m (+ k 1)))
      (while (< m n) (set out (l-append out (list v))) (set m (+ m 1))))
    out))

;; matvec W=[[1,.5],[0,2]] x=[1,.5]
(define W1 (mb-make (list 65536 32768 0 131072)))
(define X1 (mb-make (list 65536 32768)))
(define O1 (memory-block 16))
(define DUM (memory-block 8))
(emit "K-MV" (list (mb-q16-matvec O1 0 W1 0 X1 0 2 2 DUM -1) (mb-list O1 0 2)))
;; bias test
(define B1 (mb-make (list 65536 0)))
(mb-q16-matvec O1 0 W1 0 X1 0 2 2 B1 0)
(emit "K-MV-BIAS" (mb-list O1 0 2))

;; linear backward W=[1,2], x=[3,4], dout=[.5]
(define WB (mb-make (list 65536 131072)))
(define XB (mb-make (list 196608 262144)))
(define DB (mb-make (list 32768)))
(define DWB (memory-block 16))
(define DXB (memory-block 16))
(mb-typed-store DWB 0 8 0) (mb-typed-store DWB 8 8 0)
(mb-typed-store DXB 0 8 0) (mb-typed-store DXB 8 8 0)
(mb-q16-linear-bwd WB 0 XB 0 DB 0 1 2 DWB 0 DXB 0)
(emit "K-BWD" (list (mb-list DWB 0 2) (mb-list DXB 0 2)))

;; softmax
(define S2 (mb-make (list 65536 65536)))
(define SO (memory-block 16))
(emit "K-SOFT" (list (mb-q16-softmax SO 0 S2 0 2) (mb-list SO 0 2)))

;; layernorm x=[1,0,1,0] gamma=1 beta=0
(define LX (mb-make (list 65536 0 65536 0)))
(define LG (mb-make (list 65536 65536 65536 65536)))
(define LB (mb-make (list 0 0 0 0)))
(define LO (memory-block 32))
(mb-q16-layernorm LO 0 LX 0 LG 0 LB 0 4)
(emit "K-LN" (mb-list LO 0 4))

;; topk scores [10,30,20,30,5] Q16 k=3
(define TK (mb-make (list 655360 1966080 1310720 1966080 327680)))
(define TO (memory-block 64))
(emit "K-TOPK" (list (mb-q16-topk TK 0 5 3 TO 0) (mb-list TO 0 6)))

;; Adam one step w=0,m=0,v=0,g=1.0,lr=0.01,bc1=6554,bc2=66
(define AW (memory-block 8)) (mb-typed-store AW 0 8 0)
(define AM (memory-block 8)) (mb-typed-store AM 0 8 0)
(define AV (memory-block 8)) (mb-typed-store AV 0 8 0)
(define AG (mb-make (list 65536)))
(mb-q16-adam-step! AW 0 AM 0 AV 0 AG 0 1 655 6554 66)
(emit "K-ADAM" (list (mb-typed-load AW 0 8) (mb-typed-load AM 0 8) (mb-typed-load AV 0 8)))

;; sign step w=[0,0,0] g=[1000,-200,0] lr=655 threshold=100
(define SW (memory-block 24))
(mb-typed-store SW 0 8 0) (mb-typed-store SW 8 8 0) (mb-typed-store SW 16 8 0)
(define SG (mb-make (list 1000 -200 0)))
(emit "K-SIGN" (list (mb-q16-sign-step! SW 0 SG 0 3 655 100) (mb-list SW 0 3)))
