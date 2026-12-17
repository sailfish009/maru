;;; 0545: match-data 중복 생성자 절은 전개 시점에 거부되어야 한다
(defdata COLOR (red 0) (green 1))
(define-function bad-dup (c)
  (match-data COLOR c
    ((red x) "R")
    ((green x) "G")
    ((red y) "R2")))
(emit "ADT-DUP-SHOULD-NOT-RUN" (bad-dup (list 'red 1)))
