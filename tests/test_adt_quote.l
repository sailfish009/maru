;;; 0556: match-data constructor tag comparison via quoted symbol (no string->symbol)
(defdata OP (o0 0) (o1 1) (o2 1) (o3 1))
(define-function op-tag (x)
  (match-data OP x
    ((o0) 0) ((o1 a) 1) ((o2 a) 2) ((o3 a) 3)))
(emit "ADTQ" (list (op-tag (list 'o0)) (op-tag (list 'o1 9)) (op-tag (list 'o3 9))))
(emit "ADTQ-EXP" (expand '(match-data OP c ((o0) 0) ((o1 a) 1) ((o2 a) 2) ((o3 a) 3))))
