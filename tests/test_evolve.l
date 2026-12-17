;;; 0522: 평가기 수준 진화 — vm-late.l 에 추가한 접근자가 사용자 env 에서 보인다
(emit "EL-DEF" (if (defined? 'error-level) 'yes 'no))
(emit "EL0" (error-level))
(emit "EL1" (begin (error-reset) (error-level)))
