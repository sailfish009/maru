;;; maru v0.0002: bitset (300k bits) and open-addressing integer hash
(define bs (bitset-new 300000))
(define j 0)
(while (< j 300000)
  (if (= 0 (- j (* (/ j 100) 100))) (bitset-set! bs j))
  (set j (+ j 1)))
(emit "SPARSE-BITS"
      (list (bitset-count bs) (bitset-first bs) (bitset-test bs 100) (bitset-test bs 101)))
(bitset-clear! bs 0)
(emit "SPARSE-BITS2"
      (list (bitset-count bs) (bitset-first bs) (bitset-test bs 0)))

(define h (hash-new 131072))
(define i 0)
(while (< i 50000)
  (hash-put! h i (+ i 7))
  (set i (+ i 1)))
(emit "SPARSE-HASH"
      (list (hash-count h) (hash-get h 0) (hash-get h 49999) (hash-get h 50001)
            (hash-has? h 49999) (hash-has? h 50001)))
(emit "SPARSE-DEL"
      (list (hash-del! h 49999) (hash-get h 49999) (hash-count h)
            (hash-del! h 49999)))
(hash-put! h 49999 123)
(emit "SPARSE-REUSE" (list (hash-get h 49999) (hash-count h)))
