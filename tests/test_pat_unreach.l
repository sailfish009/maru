(define-function punr (x) (match-case x (_ -> 0) ((1) -> 1)))
(emit "PAT-UNREACH-SHOULD-NOT-RUN" (punr 1))
