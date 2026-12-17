;;; 0546: letrec 지역 상호 재귀
(define-function letrec-main ()
  (letrec ((ev (lambda (n) (if (= n 0) true (od (- n 1)))))
           (od (lambda (n) (if (= n 0) false (ev (- n 1))))))
    (list (ev 10) (od 7) (ev 7) (od 8))))
(define-function letrec-fact ()
  (letrec ((fact (lambda (n) (if (= n 0) 1 (* n (fact (- n 1)))))))
    (fact 5)))
(emit "LETREC" (list (letrec-main) (letrec-fact)))
