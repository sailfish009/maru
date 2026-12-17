;;; 0555: recursive define-pe with runtime fallback
(define-pe pfact (n) (if (= n 0) 1 (* n (pfact (- n 1)))))
(define-pe pfibo (n) (if (< n 2) n (+ (pfibo (- n 1)) (pfibo (- n 2)))))
(define-function pe-rec-dyn (y) (pfact y))
(define-function pe-fib-dyn (y) (pfibo y))
(emit "PREC" (list (pfact 0) (pfact 5) (pfact 10) (pfibo 10) (pe-rec-dyn 6) (pe-fib-dyn 15)))
(emit "PREC-X" (expand '(pfact 4)))
