(module badm (missing)
  (define-function present (x) x))
(emit "MOD-BAD-SHOULD-NOT-RUN" 1)
