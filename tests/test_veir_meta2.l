;; maru v0.0032 meta parser/trusted checker/fresh/transaction tests
(veir-reset)
(define-veir-rule "add-zero" "arith.addi" "zero_side")
(define-veir-rule "mul-one" "arith.muli" "one_side")
(define-veir-rule "mul-zero" "arith.muli" "zero_result")
(define-veir-rule "sub-self" "arith.subi" "self_zero")
(print "V2|dup|" (vm-rule-put "add-zero" "arith.addi" "one_side") "\n")
(print "V2|invalid|" (vm-rule-put "bad-rule" "arith.addi" "bogus") "\n")
(define-veir-op "meta.inc" 1 "inc")
(define-veir-op "meta.double" 1 "double")
(print "V2|ops|" (vm-op-count) "\n")

;; meta text parse -> verify -> run -> print -> core reparse
(let ((text (concat-strings
  "func @m(%x: i32) -> i32 {\n"
  "^bb0:\n"
  "  %y = meta.inc %x : i32\n"
  "  func.return %y : i32\n"
  "}\n")))
  (print "V2|parse|" (vm-parse-text text) "\n")
  (print "V2|pverify|" (veir-verify) "\n")
  (print "V2|prun4|" (veir-run "m" (list "4") 1000) "\n")
  (print "V2|print|" (veir-print-file "/tmp/maru_v0032_m.mlir") "\n")
  (veir-reset)
  (print "V2|reparse|" (veir-parse-file "/tmp/maru_v0032_m.mlir") "\n")
  (print "V2|rverify|" (veir-verify) "\n")
  (print "V2|rrun4|" (veir-run "m" (list "4") 1000) "\n"))
(print "V2|badmeta|" (vm-parse-text "func @b(%x: i32) -> i32 {\n^bb0:\n  %y = meta.nope %x : i32\n  func.return %y : i32\n}\n") "\n")

;; trusted checker ignores mutable rule registry
(veir-reset)
(let* ((f (vm-build-fn "tchk" (list (list "%x" "i32")) "i32"
            (list (vm-mk-block "^bb0" ()
              (list (vm-op-const "%z" "i32" 0)
                    (vm-op-bin "arith.addi" "%s" "i32" "%x" "%z")
                    (vm-op-return (list "%s") "i32")))))))
  (vm-install-functions (list f))
  (set *vm-rules* (cons (list "fake-zero" "arith.subi" "zero_side") *vm-rules*))
  (print "V2|trusted_bogus|" (vm-verify-cert pv-veir-functions
    (list (list "rewrite" "%s" "fake-zero" "%x" "arith.subi" "%x" "%z" "%z" 0))) "\n"))

;; fresh SSA lowering temp names
(veir-reset)
(define-veir-op "meta.inc" 1 "inc")
(define-veir-op "meta.double" 1 "double")
(vm-fresh-reset)
(let* ((f (vm-build-fn "fresh" (list (list "%x" "i32")) "i32"
            (list (vm-mk-block "^bb0" ()
              (list (vm-op-meta "meta.inc" "%a" "i32" (list "%x"))
                    (vm-op-meta "meta.double" "%b" "i32" (list "%a"))
                    (vm-op-return (list "%b") "i32")))))))
  (vm-install-functions (list f))
  (print "V2|fresh_lower|" (vm-lower-install pv-veir-functions) "\n")
  (print "V2|fresh_verify|" (veir-verify) "\n")
  (print "V2|fresh_run|" (veir-run "fresh" (list "4") 1000) "\n")
  (print "V2|fresh_ops|" pv-veir-functions "\n"))


;; builder branch/cond_br/return helpers
(veir-reset)
(let* ((f (vm-build-fn "bh" () "i32"
            (list
              (vm-mk-block "^bb0" ()
                (list (vm-op-const "%c" "i1" 1)
                      (vm-op-cond-br "%c" () "^tb" () "^fb")))
              (vm-mk-block "^tb" ()
                (list (vm-op-const "%a" "i32" 7)
                      (vm-op-return (list "%a") "i32")))
              (vm-mk-block "^fb" ()
                (list (vm-op-const "%b" "i32" 9)
                      (vm-op-return (list "%b") "i32")))))))
  (vm-install-functions (list f))
  (print "V2|builder_verify|" (veir-verify) "\n")
  (print "V2|builder_run|" (veir-run "bh" () 1000) "\n"))

;; transaction pipeline + fingerprint + rollback on error
(veir-reset)
(define-veir-pass "fold" "fold")
(define-veir-pass "certfold" "certfold")
(let* ((f (vm-build-fn "txf" (list (list "%x" "i32")) "i32"
            (list (vm-mk-block "^bb0" ()
              (list (vm-op-const "%a" "i32" 3)
                    (vm-op-const "%b" "i32" 4)
                    (vm-op-bin "arith.addi" "%s" "i32" "%a" "%b")
                    (vm-op-bin "arith.muli" "%w" "i32" "%s" "%x")
                    (vm-op-return (list "%w") "i32")))))))
  (vm-install-functions (list f))
  (print "V2|tx_run_pre|" (veir-run "txf" (list "2") 1000) "\n")
  (print "V2|tx_pipeline|" (vm-run-pipeline-tx (list "fold")) "\n")
  (print "V2|tx_run_post|" (veir-run "txf" (list "2") 1000) "\n")
  (vm-install-functions (list f))
  (let ((h0 (vm-ir-fingerprint)))
    (print "V2|tx_fail|" (vm-run-pipeline-tx (list "fold" "no_such_pass")) "\n")
    (print "V2|tx_rollback|" (= h0 (vm-ir-fingerprint)) "\n")
    (print "V2|tx_runafter|" (veir-run "txf" (list "2") 1000) "\n")))
;; sub-zero must rewrite only x-0, never 0-x
(veir-reset)
(define-veir-rule "sub-zero" "arith.subi" "rhs_zero")
(let* ((f (vm-build-fn "sz" (list (list "%x" "i32")) "i32"
            (list (vm-mk-block "^bb0" ()
              (list (vm-op-const "%z" "i32" 0)
                    (vm-op-bin "arith.subi" "%d" "i32" "%z" "%x")
                    (vm-op-return (list "%d") "i32")))))))
  (vm-install-functions (list f))
  (print "V2|sz_pre|" (veir-verify) " " (veir-run "sz" (list "3") 1000) "\n")
  (print "V2|sz_cert|" (vm-cert-rewrite-fold) "\n")
  (print "V2|sz_post|" (veir-verify) " " (veir-run "sz" (list "3") 1000) "\n"))
