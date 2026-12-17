;;; maru v0.0002: Undo Trail + lazy choice streams + best-first / beam
(define-packed-grid NG ((tag i32)))
(define ng (NG-new 2 2 2))
(NG-set! ng 0 0 0 'tag 5)
(emit "TRAIL-INIT" (list (NG-ref ng 0 0 0 'tag) (trail-depth)))
(emit "TRAIL-SAFE"
      (safe (with-branch
        (trail-grid-set! ng 0 0 0 'tag 9)
        (NG-set! ng 1 1 1 'tag 8) ; direct (untrailed) write should remain
        (error "rollback"))))
(emit "TRAIL-AFTER" (list (NG-ref ng 0 0 0 'tag) (NG-ref ng 1 1 1 'tag) (trail-depth)))
(with-branch (trail-grid-set! ng 0 0 0 'tag 7))
(emit "TRAIL-COMMIT" (list (NG-ref ng 0 0 0 'tag) (trail-depth)))
(trail-clear!)
(emit "TRAIL-CLEAR" (trail-depth))

(define gcount 0)
(define-function counted (n)
  (set gcount (+ gcount 1))
  (cons n (lambda () (counted (+ n 1)))))
(emit "CHOICE-TAKE" (choice-take 4 (counted 10)))
(emit "CHOICE-LAZY" (list gcount))
(emit "CHOICE-MAP" (choice-take 5 (choice-map (lambda (x) (* x 2)) (choice-of-range 1 1000000))))
(emit "CHOICE-FILTER"
      (choice-take 4 (choice-filter (lambda (x) (= 0 (- x (* 2 (/ x 2)))))
                                    (choice-of-range 1 100))))
(emit "CHOICE-BIND"
      (choice-take 4
        (choice-bind (choice-of-list (list 1 2))
          (lambda (a) (choice-map (lambda (b) (+ a b))
                                  (choice-of-list (list 10 20)))))))
(emit "TOP-K"
      (choice-top-k 3 (choice-of-range 1 10)
        (lambda (v) (if (= v 7) 100 v))))
(define-function expand-under (n) (list (+ n 1) (+ n 2)))
(define-function accept-ge20 (n) (>= n 20))
(emit "BEST-FIRST"
      (best-first 0 expand-under (lambda (n) n) accept-ge20 1 100))
(emit "BEST-LIMIT"
      (best-first 0 expand-under (lambda (n) n) accept-ge20 1 3))
