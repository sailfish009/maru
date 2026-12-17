;;; 0529: 기준선은 누락 생성자를 조용히 () 로 통과시킨다
(define-function tclass-b (t)
  (let ((tag (car t)))
    (if (equal tag 'const) "C" (if (equal tag 'var) "V" ()))))
(emit "BGAP-RUN" (list (tclass-b (list 'app "add" ())) (tclass-b (list 'const 5))))
