;; maru v0.0031 declarative rewrite rules + certified rewrite/branch fold tests
(veir-reset)
(define-veir-rule "add-zero" "arith.addi" "zero_side")
(define-veir-rule "mul-one" "arith.muli" "one_side")
(define-veir-rule "mul-zero" "arith.muli" "zero_result")
(define-veir-rule "sub-self" "arith.subi" "self_zero")
(print "RULE|list|" (vm-rule-list) "\n")

;; function with add-zero, mul-one, mul-zero, sub-self
(let* ((f (vm-build-fn "rwtest" (list (list "%x" "i32")) "i32"
            (list (vm-mk-block "^bb0" ()
              (list (vm-op-const "%z" "i32" 0)
                    (vm-op-const "%o" "i32" 1)
                    (vm-op-bin "arith.addi" "%a" "i32" "%x" "%z")
                    (vm-op-bin "arith.muli" "%b" "i32" "%a" "%o")
                    (vm-op-bin "arith.muli" "%c" "i32" "%b" "%z")
                    (vm-op-bin "arith.subi" "%d" "i32" "%c" "%c")
                    (vc-mk-op "func.return" "" "" (list "%d") (list "i32"))))))))
  (vm-install-functions (list f))
  (print "RULE|rw_verify_pre|" (veir-verify) "\n")
  (print "RULE|rw_run_pre|" (veir-run "rwtest" (list "7") 1000) "\n")
  (print "RULE|rw_certfold|" (vm-cert-rewrite-fold) "\n")
  (print "RULE|rw_verify_post|" (veir-verify) "\n")
  (print "RULE|rw_run_post|" (veir-run "rwtest" (list "7") 1000) "\n")
  (print "RULE|rw_cert_verify|" (vm-cert-verify-all) "\n")
  (print "RULE|rw_cert_tamper|" (vm-verify-cert pv-veir-functions
          (list (list "rewrite" "%a" "add-zero" "%x" "arith.addi" "%x" "%z" "%z" 1))) "\n"))

;; branch function: constant 0 : i1 cond -> false branch returns 222
(veir-reset)
(define-veir-rule "add-zero" "arith.addi" "zero_side")
(define-veir-rule "mul-one" "arith.muli" "one_side")
(define-veir-rule "mul-zero" "arith.muli" "zero_result")
(define-veir-rule "sub-self" "arith.subi" "self_zero" )
(let* ((f (vm-build-fn "cbr" () "i32"
            (list
              (vm-mk-block "^bb0" ()
                (list (vc-mk-op "arith.constant" "%c" "i1" () (list 0))
                      (vc-mk-op "cf.cond_br" "" "" (list "%c") (list "^bt" "^bf" 0 0))))
              (vm-mk-block "^bt" ()
                (list (vm-op-const "%t" "i32" 111)
                      (vc-mk-op "func.return" "" "" (list "%t") (list "i32"))))
              (vm-mk-block "^bf" ()
                (list (vm-op-const "%f" "i32" 222)
                      (vc-mk-op "func.return" "" "" (list "%f") (list "i32"))))))))
  (vm-install-functions (list f))
  (print "RULE|br_verify_pre|" (veir-verify) "\n")
  (print "RULE|br_run_pre|" (veir-run "cbr" () 1000) "\n")
  (print "RULE|br_certfold|" (vm-cert-rewrite-fold) "\n")
  (print "RULE|br_verify_post|" (veir-verify) "\n")
  (print "RULE|br_run_post|" (veir-run "cbr" () 1000) "\n")
  (print "RULE|br_cert_verify|" (vm-cert-verify-all) "\n")
  (print "RULE|br_cert_tamper|" (vm-verify-cert pv-veir-functions
          (list (list "branch" "^bb0" "%c" 0 "^bt" "^bt" "^bf"))) "\n"))
