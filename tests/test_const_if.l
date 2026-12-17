;;; 0543: 상수 비교·상수 조건 if 폴딩 (분기 없는 코드 생성)
(emit "CI-DEF" (if (defined? 'const-if-test) 'yes 'no))
(emit "CI" (const-if-test))
