;;; 0542: 컴파일 시점 상수 폴딩 확인 (vm 경계 반환은 box 로 태그)
(emit "FOLD-DEF" (if (defined? 'fold-literal-test) 'yes 'no))
(emit "FOLD" (fold-literal-test))
