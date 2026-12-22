;;; brevity.l — v0.0006: additive Arc/Bel/Shen/ADT-style syntax abbreviations.
;;; All forms are define-form expansions at load time; core special forms keep
;;; their existing semantics. `=` remains equality, so `:=` is the set shortcut.

;;; do: multiple body forms, returning the last (Arc progn style).
(define-form do body
  `(let () ,@body))

;;; let1: single binding without the outer binding-list parens.
(define-form let1 (var val . body)
  `(let ((,var ,val)) ,@body))

;;; each: list iteration (delegates to list-do, including destructuring vars).
(define-form each (var xs . body)
  `(list-do ,var ,xs ,@body))

;;; := sequential assignment: (:= a 1 b (+ a 1)) -> (begin (set a 1) (set b (+ a 1)))
(define-function brev-set-forms (args)
  (if (not (pair? args))
      ()
      (if (not (pair? (cdr args)))
          (error ":=: odd number of arguments")
          (cons `(set ,(car args) ,(cadr args))
                (brev-set-forms (cddr args))))))
(define-form := args
  `(let () ,@(brev-set-forms args)))

;;; -> / ->>: threading pipelines.
(define-function brev-append (xs ys)
  (if (not (pair? xs)) ys (cons (car xs) (brev-append (cdr xs) ys))))
(define-function brev-thread-first (acc step)
  (if (pair? step)
      (cons (car step) (cons acc (cdr step)))
      (list step acc)))
(define-function brev-thread-last (acc step)
  (if (pair? step)
      (cons (car step) (brev-append (cdr step) (list acc)))
      (list step acc)))
(define-function brev-thread (acc steps last?)
  (while (pair? steps)
    (set acc (if last?
                 (brev-thread-last acc (car steps))
                 (brev-thread-first acc (car steps))))
    (set steps (cdr steps)))
  acc)
(define-form -> (x . steps)
  (brev-thread x steps false))
(define-form ->> (x . steps)
  (brev-thread x steps true))

;;; if*: Arc-style alternating condition/result chain without cond parens.
(define-function brev-if* (args)
  (if (not (pair? args))
      ()
      (if (not (pair? (cdr args)))
          (car args)
          `(if ,(car args) ,(cadr args) ,(brev-if* (cddr args))))))
(define-form if* args
  (brev-if* args))
