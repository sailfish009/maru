;;; -*- mode: lisp; coding: us-ascii -*-
;;; pattern.l — Shen-style guarded pattern matching, built into Maru (0.0404).
;;;
;;; Pattern language (Maru data, no reader changes):
;;;   _                wildcard
;;;   X, Y, Abc        pattern variable (symbol starting with an uppercase letter);
;;;                    a repeated variable requires `equal` to the first binding
;;;   other atoms      literal (number/string/lowercase symbol/()), matched by `equal`
;;;   (quote e)        literal datum e
;;;   (p1 p2 ...)      list pattern, exact length; (p1 p2 . R) dotted tail
;;;
;;; Result protocol (explicit data, never a silent default):
;;;   (ok bindings)    success; bindings is an alist ((Var . value) ...), () when none
;;;   (no-match)       every clause failed
;;;   (invalid reason) malformed pattern
;;;   (exhausted)      step budget exceeded
;;;
;;; Forms:
;;;   (pat-match pattern value)            -> result protocol
;;;   (pat-match/budget pattern value n)   -> same, with step budget n
;;;   (match-case value (pat [where guard] -> body ...) ... )
;;;   (define-rules name ((p1 p2 ...) [where guard] -> body ...) ... )
;;;     defines a function; all clauses must have the same arity.
;;;     Total failure returns (no-match name (args ...)).

(define *pat-steps* 0)
(define *pat-total* 0)
(define *pat-budget* 100000)

(define-function pat-upper? (s)
  (and (symbol? s)
       (let ((c (string-at (symbol->string s) 0)))
         (and (>= c ?A) (<= c ?Z)))))

(define-function pat-var? (s) (pat-upper? s))

(define-function pat-step ()
  (set *pat-steps* (+ *pat-steps* 1))
  (> *pat-steps* *pat-budget*))

;;; one matching step; returns (ok binds) / (no-match) / (invalid reason) / (exhausted)
(define-function pat-match1 (p v binds)
  (if (pat-step) '(exhausted)
    (cond
      ((equal p '_) (list 'ok binds))
      ((pat-var? p)
       (let ((h (assq p binds)))
         (if h
             (if (equal (cdr h) v) (list 'ok binds) '(no-match))
             (list 'ok (cons (cons p v) binds)))))
      ((and (pair? p) (equal (car p) 'quote))
       (if (and (pair? (cdr p)) (not (cddr p)))
           (if (equal (cadr p) v) (list 'ok binds) '(no-match))
           '(invalid quote-pattern)))
      ((pair? p)
       (if (pair? v)
           (let ((r (pat-match1 (car p) (car v) binds)))
             (if (equal (car r) 'ok)
                 (pat-match1 (cdr p) (cdr v) (cadr r))
                 r))
           '(no-match)))
      (else (if (equal p v) (list 'ok binds) '(no-match))))))

(define-function pat-match/budget (p v n)
  (set *pat-steps* 0)
  (set *pat-budget* n)
  (pat-match1 p v ()))

(define-function pat-match (p v)
  (set *pat-steps* 0)
  (set *pat-budget* 100000)
  (let ((r (pat-match1 p v ())))
    (set *pat-total* (+ *pat-total* *pat-steps*))
    r))

(define-function pat-get (v binds)
  (let ((h (assq v binds)))
    (if h (cdr h) ())))

(define-function pat-ok? (r) (and (pair? r) (equal (car r) 'ok)))

(define-function pat-rev (xs)
  (let ((out ()) (c xs))
    (while (pair? c)
      (set out (cons (car c) out))
      (set c (cdr c)))
    out))

(define-function pat-proper-list? (x)
  (cond ((not x) true)
        ((pair? x) (pat-proper-list? (cdr x)))
        (else false)))

;;; collect pattern variables; accumulator ends in reverse first-occurrence order
(define-function pat-vars-collect (p out)
  (cond
    ((pat-var? p) (if (assq p out) out (cons p out)))
    ((and (pair? p) (equal (car p) 'quote)) out)
    ((pair? p) (pat-vars-collect (cdr p) (pat-vars-collect (car p) out)))
    (else out)))

(define-function pat-vars (p) (pat-rev (pat-vars-collect p ())))

;;; clause = (pattern [where guard] -> body ...). Returns (pat guard body) or errors.
(define-function pat-parse-clause (clause)
  (if (not (pair? clause)) (error "match-case: malformed clause " clause))
  (let ((left ()) (r clause))
    (while (and (pair? r) (not (equal (car r) '->)))
      (set left (cons (car r) left))
      (set r (cdr r)))
    (if (not (pair? r)) (error "match-case: clause missing -> " clause))
    (if (not (pair? (cdr r))) (error "match-case: clause missing body " clause))
    (set left (pat-rev left))
    (if (not (pair? left)) (error "match-case: clause missing pattern " clause))
    (let ((pat (car left)) (guard true))
      (if (pair? (cdr left))
          (if (and (equal (cadr left) 'where) (pair? (cddr left)) (not (cdddr left)))
              (set guard (caddr left))
              (error "match-case: malformed guard " clause)))
      (list pat guard (cdr r)))))

(define-function pat-mem? (x xs)
  (if (not (pair? xs)) false
      (if (equal x (car xs)) true (pat-mem? x (cdr xs)))))

(define-function pat-clause-check (clauses)
  (let ((cur clauses) (seen ()) (wild false))
    (while (pair? cur)
      (let* ((parsed (pat-parse-clause (car cur)))
             (pat (car parsed))
             (guard (cadr parsed))
             (pure (equal guard true)))
        (if wild (error "match-case: unreachable clause after _ pattern"))
        (if (and pure (pat-mem? pat seen))
            (error "match-case: duplicate pattern clause"))
        (if (and pure (equal pat '_)) (set wild true))
        (if pure (set seen (cons pat seen))))
      (set cur (cdr cur)))))

;;; linear-size expansion: one shared done/result cell, clauses tried in order
(define-function pat-expand-clauses (value-expr clauses fallback)
  (pat-clause-check clauses)
  (let ((body true))
    (list-do clause (pat-rev clauses)
      (let* ((parsed (pat-parse-clause clause))
             (pat (car parsed))
             (guard (cadr parsed))
             (cbody (caddr parsed))
             (vars (pat-vars pat))
             (bindings ()))
        (list-do v vars
          (set bindings (cons (list v (list 'pat-get (list 'quote v) '(cadr __r__))) bindings)))
        (set body
          `(unless __done__
             (let ((__r__ (pat-match ',pat ,value-expr)))
               (cond
                 ((pat-ok? __r__)
                  (let ,bindings
                    (when ,guard
                      (set __done__ true)
                      (set __result__ (begin ,@cbody)))))
                 ((or (equal (car __r__) 'exhausted)
                      (equal (car __r__) 'invalid))
                  (set __done__ true)
                  (set __result__ __r__))))
             ,body))))
    `(let ((__done__ false) (__result__ ,fallback))
       ,body
       __result__)))

(define-form match-case (value . clauses)
  `(let ((__v__ ,value))
     ,(pat-expand-clauses '__v__ clauses ''(no-match))))

(define-form define-rules (name . clauses)
  (if (not (pair? clauses)) (error "define-rules: no clauses for " name))
  (let* ((first-clause (pat-parse-clause (car clauses)))
         (argpats (car first-clause)))
    (if (not (and (pair? argpats) (pat-proper-list? argpats)))
        (error "define-rules: argument patterns must be a proper list " argpats))
    (let ((n (list-length argpats)) (args ()) (i 0))
      (while (< i n)
        (set args (cons (concat-symbol 'a (string->symbol (number->string i))) args))
        (set i (+ i 1)))
      (set args (pat-rev args))
      (list-do c clauses
        (let ((ap (car (pat-parse-clause c))))
          (if (or (not (pair? ap)) (not (pat-proper-list? ap)) (!= (list-length ap) n))
              (error "define-rules: arity mismatch in clause " c))))
      `(define-function ,name ,args
         ,(pat-expand-clauses `(list ,@args) clauses
            `(list 'no-match ',name (list ,@args)))))))
