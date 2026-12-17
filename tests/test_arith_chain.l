;;; 0552: 연속 산술 체인 (ptrtoint/inttoptr 별칭 최적화 행동 확인)
(define-function arith-chain (x) (+ (* (+ x 1) 2) (- x 3)))
(emit "ARITH" (list (arith-chain 0) (arith-chain 5) (arith-chain 100)))
