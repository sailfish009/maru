;;; 0541: 컴파일된 evaluator 의 quote 리터럴(태그/GC 루팅) 점검 게이트
(emit "Q-DEF" (if (defined? 'quote-literal-test) 'yes 'no))
(emit "Q-RES" (quote-literal-test))
