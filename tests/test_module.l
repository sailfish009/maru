;;; 0548: module prefix namespace + export aliases/import + shadowing
(module mathm (add twice)
  (define-function add (x y) (+ x y))
  (define-function twice (x) (add x x))
  (define-function secret (x) (+ x 100)))
(module cfg (base)
  (define-constant base 10)
  (define-function get (x) (+ x base))
  (define-function shadow (base) (+ base 1)))
(import mathm add twice)
(emit "MODULE"
      (list (add 2 3)
            (twice 7)
            (mathm__secret 9)
            (cfg__get 5)
            cfg__base
            (cfg__shadow 4)))
