(define-function probe (p)
  (begin
    (set-car p 7)
    (set-cdr p 123)
    (emit "SET" (list (car p) (cdr p)))))
(let ((p (cons 1 2))) (probe p))
