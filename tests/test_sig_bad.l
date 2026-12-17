(signature sig-add (fn (number) number))
(define-function sig-add (x) (+ x 1))
(emit "SIG-BAD-SHOULD-NOT-RUN" (sig-add "x"))
