;;; 0545: match-data 미지 생성자 절은 전개 시점에 거부되어야 한다
(defdata COLOR (red 0) (green 1))
(define-function bad-unk (c)
  (match-data COLOR c
    ((red x) "R")
    ((blue x) "B")
    ((green x) "G")))
(emit "ADT-UNK-SHOULD-NOT-RUN" (bad-unk (list 'red 1)))
