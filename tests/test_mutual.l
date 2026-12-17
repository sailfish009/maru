;;; 0544: 파일 2-패스 로드 — 상호 재귀 / 전방 참조
(define-function my-even (n) (if (= n 0) true (my-odd (- n 1))))
(define-function my-odd (n) (if (= n 0) () (my-even (- n 1))))
(emit "MR-E" (my-even 4))
(emit "MR-O" (my-odd 3))
(emit "MR-F" (my-even 5))
(define-function get-later () later-val)
(define later-val 42)
(emit "FWD" (get-later))
