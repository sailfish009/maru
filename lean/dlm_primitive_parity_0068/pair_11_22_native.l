(define-function probe (p)
  (begin
    (set-car p 11)
    (set-cdr p 22)
    (emit "SET" (list (car p) (cdr p)))))
(let ((p (cons 1 2))) (probe p))
