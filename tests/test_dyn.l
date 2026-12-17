;;; 0525: dyn 예외 복원 — error 시에도 이전 값으로 되돌리고 재발생
(define dv 1)
(emit "DYN-ERR" (list (safe (dyn dv 9 (error "d"))) dv))
(emit "DYN-NORM" (list (dyn dv 5 dv) dv))
(emit "DYN-NEST" (list (safe (dyn dv 7 (safe (dyn dv 8 (error "in"))))) dv))
(emit "DYN-OUT" (list (onerr 55 (dyn dv 3 (error "o"))) dv))
