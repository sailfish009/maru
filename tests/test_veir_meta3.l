;; maru v0.0033 fuel/typed certificate/core verify tests
(veir-reset)
(define-veir-rule "add-zero" "arith.addi" "zero_side")
(let* ((f (vm-build-fn "f3" (list (list "%x" "i32")) "i32"
            (list (vm-mk-block "^bb0" ()
              (list (vm-op-const "%z" "i32" 0)
                    (vm-op-bin "arith.addi" "%s" "i32" "%x" "%z")
                    (vm-op-return (list "%s") "i32")))))))
  (vm-install-functions (list f))
  (let ((r0 (vm-rewrite-functions-fuel pv-veir-functions 0)))
    (print "V3|fuel0|" (vl-nth r0 2) "|" (vl-nth r0 3) "|" (equal (vl-nth r0 0) pv-veir-functions) "\n"))
  (let ((r1 (vm-rewrite-functions-fuel pv-veir-functions 16)))
    (print "V3|conv|" (vl-nth r1 2) "|" (vl-nth r1 3) "\n"))
  (vm-install-functions (list f))
  (print "V3|certfold|" (vm-cert-rewrite-fold) "\n")
  (print "V3|coreok|" (vm-core-verify-ok) "\n")
  (print "V3|typedtamper|" (vm-verify-cert pv-veir-functions
     (list (list "rewrite" "%s" "add-zero" "%x" "arith.addi" "%x" "%z" "%z" 0 "i64"))) "\n")
  (print "V3|run|" (veir-run "f3" (list "5") 1000) "\n"))
