;; maru v0.0030 VeIR metaprogramming layer tests
(veir-reset)
(define-veir-op "meta.inc" 1 "inc")
(define-veir-op "meta.double" 1 "double")
(print "META|ops|" (vm-op-count) "|" (vm-op-list) "\n")

;; builder + lowering: meta.inc 4 -> 5
(let* ((f (vm-build-fn "meta_inc" (list (list "%x" "i32")) "i32"
            (list (vm-mk-block "^bb0" ()
                    (list (vm-op-meta "meta.inc" "%y" "i32" (list "%x"))
                          (vc-mk-op "func.return" "" "" (list "%y") (list "i32"))))))))
  (print "META|lower_inc|" (vm-lower-install (list f)) "\n")
  (print "META|verify_inc|" (veir-verify) "\n")
  (print "META|run_inc4|" (veir-run "meta_inc" (list "4") 1000) "\n"))

;; builder + lowering: meta.double 6 -> 12
(let* ((f (vm-build-fn "meta_double" (list (list "%x" "i32")) "i32"
            (list (vm-mk-block "^bb0" ()
                    (list (vm-op-meta "meta.double" "%y" "i32" (list "%x"))
                          (vc-mk-op "func.return" "" "" (list "%y") (list "i32"))))))))
  (print "META|lower_double|" (vm-lower-install (list f)) "\n")
  (print "META|verify_double|" (veir-verify) "\n")
  (print "META|run_double6|" (veir-run "meta_double" (list "6") 1000) "\n"))

;; builder + lowering + certified fold:
;; a=3,b=4,s=a+b=7,t=5,u=s*t=35,v=meta.inc(u)=36,w=v*x
(let* ((f (vm-build-fn "meta_cfold" (list (list "%x" "i32")) "i32"
            (list (vm-mk-block "^bb0" ()
              (list (vm-op-const "%a" "i32" 3)
                    (vm-op-const "%b" "i32" 4)
                    (vm-op-bin "arith.addi" "%s" "i32" "%a" "%b")
                    (vm-op-const "%t" "i32" 5)
                    (vm-op-bin "arith.muli" "%u" "i32" "%s" "%t")
                    (vm-op-meta "meta.inc" "%v" "i32" (list "%u"))
                    (vm-op-bin "arith.muli" "%w" "i32" "%v" "%x")
                    (vc-mk-op "func.return" "" "" (list "%w") (list "i32"))))))))
  (print "META|lower_cfold|" (vm-lower-install (list f)) "\n")
  (print "META|verify_cfold|" (veir-verify) "\n")
  (print "META|run_cfold_pre|" (veir-run "meta_cfold" (list "2") 1000) "\n")
  (print "META|certfold|" (vm-cert-fold) "\n")
  (print "META|run_cfold_post|" (veir-run "meta_cfold" (list "2") 1000) "\n")
  (print "META|cert_verify|" (vm-verify-last-cert) "\n")
  (print "META|cert_tamper|" (vm-verify-fold-cert pv-veir-functions
          (list (list "%s" "arith.addi" 3 4 99))) "\n")
  (define-veir-pass "fold" "fold")
  (define-veir-pass "certfold" "certfold")
  (print "META|passes|" (vm-pass-list) "\n")
  (print "META|pipeline_fold|" (vm-run-pipeline (list "fold")) "\n"))

;; unknown meta op must be rejected at lowering
(let* ((f (vm-build-fn "meta_bad" (list (list "%x" "i32")) "i32"
            (list (vm-mk-block "^bb0" ()
                    (list (vm-op-meta "meta.unknown" "%y" "i32" (list "%x"))
                          (vc-mk-op "func.return" "" "" (list "%y") (list "i32"))))))))
  (print "META|unknown_reject|" (vm-lower-install (list f)) "\n"))
