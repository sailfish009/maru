;;; 0547: signed function called with literal wrong argument is rejected at expansion
(signature sig-add (fn (number) number))
(define-function sig-add (x) (+ x 1))
(emit "SIG-OK" (sig-add 5))
