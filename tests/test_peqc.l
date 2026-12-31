;; maru v0.0035 PEQC-style hybrid concrete-symbolic equivalence tests
;; normalization
(print "PEQC|norm1|" (pq-val-str (pq-normalize (list 'sym "add" 0 (list 'sym "mul" (list 'sym "a") 1)))) "\n")
(print "PEQC|norm2|" (pq-val-str (pq-normalize (list 'sym "mul" (list 'sym "b") (list 'sym "a")))) "\n")
(print "PEQC|norm3|" (pq-val-str (pq-normalize (list 'sym "mul" 0 (list 'sym "a")))) "\n")
;; symbolic equivalence under loop vs unrolled reverse stores
(define pa (list
  (list 'alloc "C" 4)
  (list 'input-arr "A" 4 "A")
  (list 'input-arr "B" 4 "B")
  (list 'repeat "i" 4 (list
    (list 'store "C" (list 'var "i")
      (list 'bin "add" (list 'load "A" (list 'var "i")) (list 'load "B" (list 'var "i"))))))))
(define pb (list
  (list 'alloc "C" 4)
  (list 'input-arr "A" 4 "A")
  (list 'input-arr "B" 4 "B")
  (list 'store "C" 3 (list 'bin "add" (list 'load "A" 3) (list 'load "B" 3)))
  (list 'store "C" 1 (list 'bin "add" (list 'load "A" 1) (list 'load "B" 1)))
  (list 'store "C" 2 (list 'bin "add" (list 'load "A" 2) (list 'load "B" 2)))
  (list 'store "C" 0 (list 'bin "add" (list 'load "A" 0) (list 'load "B" 0)))))
(print "PEQC|verify1|" (pq-verify pa pb (list (list 'arr "C"))) "\n")
(define pc (list
  (list 'alloc "C" 4)
  (list 'input-arr "A" 4 "A")
  (list 'input-arr "B" 4 "B")
  (list 'repeat "i" 4 (list
    (list 'store "C" (list 'var "i")
      (list 'bin "sub" (list 'load "A" (list 'var "i")) (list 'load "B" (list 'var "i"))))))))
(print "PEQC|verify2|" (pq-verify pa pc (list (list 'arr "C"))) "\n")
;; reverse-order tiled loop (concrete loop index arithmetic, stores reversed)
(define pd (list
  (list 'alloc "C" 4)
  (list 'input-arr "A" 4 "A")
  (list 'input-arr "B" 4 "B")
  (list 'repeat "j" 4 (list
    (list 'set "i" (list 'bin "sub" 3 (list 'var "j")))
    (list 'store "C" (list 'var "i")
      (list 'bin "add" (list 'load "A" (list 'var "i")) (list 'load "B" (list 'var "i"))))))))
(print "PEQC|verify3|" (pq-verify pa pd (list (list 'arr "C"))) "\n")
;; concrete conditional branch and mismatch
(define pe (list (list 'set "x" (list 'if (list 'bin "lt" 2 3) (list) (list (list 'set "x" 0))))))
(define pf (list (list 'set "y" (list 'if (list 'bin "lt" 2 3) (list) (list (list 'set "y" 0))))))
(define pg (list (list 'if (list 'bin "lt" 2 3) (list (list 'set "x" 1)) (list (list 'set "x" 0)))))
(define ph (list (list 'if (list 'bin "lt" 3 2) (list (list 'set "x" 5)) (list (list 'set "x" 1)))))
(print "PEQC|verify4|" (pq-verify pg ph (list "x")) "\n")
;; symbolic control flow and symbolic index must be rejected
(define psymif (list (list 'if (list 'bin "lt" (list 'sym "n") 4) (list (list 'set "x" 1)) (list (list 'set "x" 0)))))
(print "PEQC|symif|" (pq-verify psymif psymif (list "x")) "\n")
(define psymidx (list (list 'alloc "C" 4) (list 'store "C" (list 'sym "idx") 1)))
(print "PEQC|symidx|" (pq-verify psymidx psymidx (list (list 'arr "C"))) "\n")
;; certificate and tamper
(define cert (pq-cert pa pb (list (list 'arr "C"))))
(print "PEQC|cert|" cert "\n")
(print "PEQC|certok|" (pq-verify-cert pa pb (list (list 'arr "C")) cert) "\n")
(print "PEQC|tamper|" (pq-verify-cert pa pb (list (list 'arr "C")) (list 'peqc-cert "mismatch" 1 2 3)) "\n")
(print "PEQC|fp|" (pq-program-fp pa) "|" (pq-program-fp pb) "\n")
;; normalization across equivalent programs: (a*b)+0 vs b*a
(define pn1 (list (list 'set "x" (list 'bin "add" (list 'bin "mul" (list 'sym "a") (list 'sym "b")) 0))))
(define pn2 (list (list 'set "x" (list 'bin "mul" (list 'sym "b") (list 'sym "a")))))
(print "PEQC|normprog|" (pq-verify pn1 pn2 (list "x")) "\n")
;; symbolic loop bound must be rejected
(define psymloop (list (list 'repeat "i" (list 'sym "n") (list (list 'set "x" 1)))))
(print "PEQC|symloop|" (pq-verify psymloop psymloop (list "x")) "\n")
;; deterministic async/semaphore subset: disjoint task writes + semaphore sync
(define par (list
  (list 'alloc "C1" 2)
  (list 'alloc "C2" 2)
  (list 'input-arr "A" 2 "A")
  (list 'input-arr "B" 2 "B")
  (list 'sem-init "s" 0)
  (list 'async (list
    (list 'store "C1" 0 (list 'bin "add" (list 'load "A" 0) (list 'load "B" 0)))
    (list 'sem-post "s")))
  (list 'async (list
    (list 'sem-wait "s")
    (list 'store "C2" 1 (list 'bin "mul" (list 'load "A" 1) (list 'load "B" 1)))))))
(define seq (list
  (list 'alloc "C1" 2)
  (list 'alloc "C2" 2)
  (list 'input-arr "A" 2 "A")
  (list 'input-arr "B" 2 "B")
  (list 'store "C1" 0 (list 'bin "add" (list 'load "A" 0) (list 'load "B" 0)))
  (list 'store "C2" 1 (list 'bin "mul" (list 'load "A" 1) (list 'load "B" 1)))))
(print "PEQC|async_equiv|" (pq-verify par seq (list (list 'arr "C1") (list 'arr "C2"))) "\n")
(define dead (list
  (list 'alloc "C" 1)
  (list 'sem-init "s" 0)
  (list 'async (list (list 'sem-wait "s") (list 'store "C" 0 1)))))
(print "PEQC|deadlock|" (pq-verify dead dead (list (list 'arr "C"))) "\n")
(define race (list
  (list 'alloc "C" 1)
  (list 'async (list (list 'store "C" 0 1)))
  (list 'async (list (list 'store "C" 0 2)))))
(print "PEQC|race|" (pq-verify race race (list (list 'arr "C"))) "\n")
(define scalartask (list
  (list 'alloc "C" 1)
  (list 'async (list (list 'set "x" 1) (list 'store "C" 0 1)))))
(print "PEQC|scalartask|" (pq-verify scalartask scalartask (list (list 'arr "C"))) "\n")
(define symsem (list (list 'alloc "C" 1) (list 'sem-init "s" (list 'sym "n"))))
(print "PEQC|symsem|" (pq-verify symsem symsem (list (list 'arr "C"))) "\n")
