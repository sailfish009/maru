(define-function pdup (x) (match-case x ((1) -> 1) ((1) -> 2) (_ -> 3)))
(emit "PAT-DUP-SHOULD-NOT-RUN" (pdup 1))
