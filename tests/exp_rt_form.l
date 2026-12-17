;;; 0530: 런타임 special-form 합성 — 데이터에서 새 언어 폼을 만들어 그 자리에서 사용.
;;; (define-form 은 확장기 규칙이고, eval 이 expand 단계를 거치므로 런타임 등록이 된다)
(define ctr 0)
(define-function bump () (set ctr (+ ctr 1)) ctr)

(emit "RF-1" (eval '(define-form twice (x) (list '+ x x))))
(emit "RF-2" (eval '(twice 21)))

(define-function mkform (nm arg)
  (list 'define-form nm (list arg) (list 'list (list 'quote '+) arg arg arg arg)))
(emit "RF-3" (eval (mkform 'quad 'x)))
(emit "RF-4" (eval '(quad 5)))

;;; special form 은 인자 평가를 제어한다 (함수로는 불가능): 단락 평가
(define-function mkor (nm)
  (list 'define-form nm '(a b) '(if a true b)))
(emit "RF-5" (eval (mkor 'rf-or)))
(emit "RF-6" (eval '(rf-or true (bump))))
(emit "RF-7" ctr)
(emit "RF-8" (eval '(rf-or () (bump))))

;;; 데이터로 새 바인딩 폼 합성
(emit "RF-9" (eval '(define-form rf-bind (v val body) (list 'let (list (list v val)) body))))
(emit "RF-10" (eval '(rf-bind z 7 (+ z 1))))
(emit "RF-11" (eval '(rf-bind w (twice 4) (quad w))))

;;; 3D 셀 좌표에서 폼을 자라게 한다: 셀 = (좌표 payload)
(define cells (list (list (list 0 0 0) 'inc) (list (list 0 0 1) 'dbl)))
(define-function cell-name (ci)
  (let ((c (car ci)))
    (string->symbol (concat-strings "cell-"
      (number->string (l-nth c 0)) (number->string (l-nth c 1)) (number->string (l-nth c 2))))))
(define-function cell-def (ci)
  (let ((body (if (equal (car (cdr ci)) 'inc)
                  (list 'list (list 'quote '+) 'x 1)
                  (list 'list (list 'quote '+) 'x 'x))))
    (list 'define-form (cell-name ci) '(x) body)))
(emit "RF-12" (eval (cell-def (l-nth cells 0))))
(emit "RF-13" (eval (cell-def (l-nth cells 1))))
(emit "RF-14" (list (eval (list (cell-name (l-nth cells 0)) 21))
                    (eval (list (cell-name (l-nth cells 1)) 21))))
