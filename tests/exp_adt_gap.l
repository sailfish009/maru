;;; 0529: ADT 완전성 격차 — app 생성자 누락은 로드 시점에 거부되어야 한다
(defdata TERM (const c) (var x) (app f args))
(define-function tclass (t)
  (match-data TERM t
    ((const c) "C")
    ((var x) "V")))
(emit "AGAP-SHOULD-NOT-RUN" (tclass (list 'const 1)))
