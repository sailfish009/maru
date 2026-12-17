(define *sig-check-ready* false)
;;; -*- mode: lisp; coding: us-ascii -*-
;;; signature.l — optional polymorphic signatures for boundary functions (0.0405).
;;; Shen-inspired (tc +/-, {(list A) --> ...}), Maru syntax (no reader changes).
;;;
;;; Type language:
;;;   number symbol string boolean any     base types ('any = dynamic escape)
;;;   (list T) (pair A B)                  constructors
;;;   (--> A B)                            unary function (desugars to (fn (A) B))
;;;   (fn (T1 T2 ...) R)                   n-ary function
;;;   A, B, Abc                            type variables (uppercase symbols)
;;;
;;; Forms:
;;;   (signature name type)                register a signature; (ok)/(invalid reason)
;;;   (define-typed name type (lambda (args ...) body ...))
;;;       static check at expansion time (fail-closed over the checked applicative
;;;       core: mismatch/exhausted = error; unknown globals and unsupported forms
;;;       such as while/set!/macros infer 'any). Declared type variables are
;;;       skolemized (rigid) while checking the body so (--> number A) with "s"
;;;       is rejected.
;;;       Runtime argument/result contracts apply when (tc +) is active.
;;;       Contract violation returns (invalid name reason) as data, never aborts.
;;;       List contracts check up to *sig-rt-budget* elements (default 10000);
;;;       exceeding the budget returns (invalid name (too-deep N)), never true.
;;;   (tc +) / (tc -)                      runtime contracts on/off (default off)
;;;   (sig-of name)                        registered type or ()
;;;   (sig-check expr env expected)        (ok type)/(mismatch ...)/(exhausted)
;;;
;;; Boundaries (documented, deliberate):
;;;   - checks the applicative core: literals, variables, quote, if, let/let*,
;;;     lambda, begin, application of signed/known functions.
;;;   - unknown globals and all other forms (set!, macros, while, ...) infer 'any.
;;;   - this is NOT whole-image typechecking and NOT a proof of logical soundness;
;;;     proof/semantic checks stay in the model layer (src/dlm, *_check.l).

(define *sig-table* ())
(define *sig-steps* 0)
(define *sig-budget* 100000)
(define *sig-fresh-counter* 0)
(define *sig-fresh-map* ())
(define *sig-rt-budget* 10000)
(define *tc* false)

(define-form tc (flag)
  `(set *tc* ,(equal flag '+)))

;;; forward declarations (Maru encodes variable references at definition time)
(define sig-args-valid?)
(define sig-map-desugar)
(define sig-unify-list)
(define sig-occurs-list?)
(define sig-fresh-list)
(define sig-skolem-list)
(define sig-resolve-list)
(define sig-infer-let)
(define sig-infer-lambda)
(define sig-infer-begin)
(define sig-infer-app)
(define sig-unify-args)
(define sig-unify-variadic)
(define sig-filter-name)
(define sig-rt-list-check)
(define sig-args-check1)

(define-function sig-step ()
  (set *sig-steps* (+ *sig-steps* 1))
  (> *sig-steps* *sig-budget*))

(define-function sig-new-var ()
  (set *sig-fresh-counter* (+ *sig-fresh-counter* 1))
  (concat-symbol 'T (string->symbol (number->string *sig-fresh-counter*))))

(define-function sig-base? (t)
  (or (equal t 'number) (equal t 'symbol) (equal t 'string)
      (equal t 'boolean) (equal t 'any)))

(define-function sig-skolem? (t)
  (and (pair? t) (equal (car t) 'skolem) (pair? (cdr t)) (not (cddr t))))

(define-function sig-valid? (t)
  (cond
    ((sig-base? t) true)
    ((pat-var? t) true)
    ((and (pair? t) (equal (car t) 'list))
     (and (pair? (cdr t)) (not (cddr t)) (sig-valid? (cadr t))))
    ((and (pair? t) (equal (car t) 'pair))
     (and (pair? (cdr t)) (pair? (cddr t)) (not (cdddr t))
          (sig-valid? (cadr t)) (sig-valid? (caddr t))))
    ((and (pair? t) (equal (car t) '-->))
     (and (pair? (cdr t)) (pair? (cddr t)) (not (cdddr t))
          (sig-valid? (cadr t)) (sig-valid? (caddr t))))
    ((and (pair? t) (equal (car t) 'fn))
     (and (pair? (cdr t)) (pair? (cddr t)) (not (cdddr t))
          (pat-proper-list? (cadr t))
          (sig-args-valid? (cadr t)) (sig-valid? (caddr t))))
    (else false)))

(define-function sig-args-valid? (ts)
  (cond ((not ts) true)
        ((pair? ts) (and (sig-valid? (car ts)) (sig-args-valid? (cdr ts))))
        (else false)))

(define-function sig-desugar (t)
  (cond
    ((and (pair? t) (equal (car t) '-->))
     (list 'fn (list (sig-desugar (cadr t))) (sig-desugar (caddr t))))
    ((and (pair? t) (equal (car t) 'fn))
     (list 'fn (sig-map-desugar (cadr t)) (sig-desugar (caddr t))))
    ((and (pair? t) (equal (car t) 'list)) (list 'list (sig-desugar (cadr t))))
    ((and (pair? t) (equal (car t) 'pair))
     (list 'pair (sig-desugar (cadr t)) (sig-desugar (caddr t))))
    (else t)))

(define-function sig-map-desugar (ts)
  (if (pair? ts) (cons (sig-desugar (car ts)) (sig-map-desugar (cdr ts))) ts))

;;; ---- unification (first-order, occurs-checked; 'any is top; (skolem A) is rigid) ----

(define-function sig-walk (t s)
  (if (pat-var? t)
      (let ((h (assq t s)))
        (if h (sig-walk (cdr h) s) t))
      t))

(define-function sig-occurs? (v t s)
  (let ((t (sig-walk t s)))
    (cond
      ((equal t v) true)
      ((and (pair? t) (equal (car t) 'list)) (sig-occurs? v (cadr t) s))
      ((and (pair? t) (equal (car t) 'pair))
       (or (sig-occurs? v (cadr t) s) (sig-occurs? v (caddr t) s)))
      ((and (pair? t) (equal (car t) 'fn))
       (or (sig-occurs-list? v (cadr t) s) (sig-occurs? v (caddr t) s)))
      (else false))))

(define-function sig-occurs-list? (v ts s)
  (and (pair? ts) (or (sig-occurs? v (car ts) s) (sig-occurs-list? v (cdr ts) s))))

;;; substitution is tagged (subst . pairs): the EMPTY substitution is success,
;;; and must not be confused with false/() (Maru nil = false).
(define-function sig-unify (a b s)
  (if (or (not s) (sig-step)) false
    (let ((a (sig-walk a (cdr s))) (b (sig-walk b (cdr s))))
      (cond
        ((equal a b) s)
        ((or (equal a 'any) (equal b 'any)) s)
        ((pat-var? a) (if (sig-occurs? a b (cdr s)) false (cons 'subst (cons (cons a b) (cdr s)))))
        ((pat-var? b) (if (sig-occurs? b a (cdr s)) false (cons 'subst (cons (cons b a) (cdr s)))))
        ((and (pair? a) (pair? b) (equal (car a) (car b)))
         (cond
           ((equal (car a) 'skolem) false)  ;;; distinct skolems never unify
           ((equal (car a) 'list) (sig-unify (cadr a) (cadr b) s))
           ((equal (car a) 'pair)
            (let ((s2 (sig-unify (cadr a) (cadr b) s)))
              (if s2 (sig-unify (caddr a) (caddr b) s2) false)))
           ((equal (car a) 'fn)
            (let ((s2 (sig-unify-list (cadr a) (cadr b) s)))
              (if s2 (sig-unify (caddr a) (caddr b) s2) false)))
           (else false)))
        (else false)))))

(define-function sig-unify-list (as bs s)
  (cond
    ((not s) false)
    ((not as) (if bs false s))
    ((not bs) false)
    (else (let ((s2 (sig-unify (car as) (car bs) s)))
            (if s2 (sig-unify-list (cdr as) (cdr bs) s2) false)))))

;;; ---- freshening of type variables per use site (preserving repeated-var sharing) ----

(define-function sig-fresh-var (v)
  (let ((h (assq v *sig-fresh-map*)))
    (if h (cdr h)
        (let ((nv (sig-new-var)))
          (set *sig-fresh-map* (cons (cons v nv) *sig-fresh-map*))
          nv))))

(define-function sig-fresh1 (t)
  (cond
    ((pat-var? t) (sig-fresh-var t))
    ((and (pair? t) (equal (car t) 'list)) (list 'list (sig-fresh1 (cadr t))))
    ((and (pair? t) (equal (car t) 'pair))
     (list 'pair (sig-fresh1 (cadr t)) (sig-fresh1 (caddr t))))
    ((and (pair? t) (equal (car t) 'fn))
     (list 'fn (sig-fresh-list (cadr t)) (sig-fresh1 (caddr t))))
    (else t)))

(define-function sig-fresh-list (ts)
  (if (pair? ts) (cons (sig-fresh1 (car ts)) (sig-fresh-list (cdr ts))) ts))

(define-function sig-fresh (t)
  (set *sig-fresh-map* ())
  (sig-fresh1 t))

;;; ---- skolemization: freeze declared type vars to rigid constants during body check ----

(define-function sig-skolemize (t)
  (cond
    ((pat-var? t) (list 'skolem t))
    ((and (pair? t) (equal (car t) 'list)) (list 'list (sig-skolemize (cadr t))))
    ((and (pair? t) (equal (car t) 'pair))
     (list 'pair (sig-skolemize (cadr t)) (sig-skolemize (caddr t))))
    ((and (pair? t) (equal (car t) 'fn))
     (list 'fn (sig-skolem-list (cadr t)) (sig-skolemize (caddr t))))
    (else t)))

(define-function sig-skolem-list (ts)
  (if (pair? ts) (cons (sig-skolemize (car ts)) (sig-skolem-list (cdr ts))) ts))

;;; ---- resolution of a type through a substitution ----

(define-function sig-resolve (t s)
  (let ((t (sig-walk t s)))
    (cond
      ((and (pair? t) (equal (car t) 'list)) (list 'list (sig-resolve (cadr t) s)))
      ((and (pair? t) (equal (car t) 'pair))
       (list 'pair (sig-resolve (cadr t) s) (sig-resolve (caddr t) s)))
      ((and (pair? t) (equal (car t) 'fn))
       (list 'fn (sig-resolve-list (cadr t) s) (sig-resolve (caddr t) s)))
      (else t))))

(define-function sig-resolve-list (ts s)
  (if (pair? ts) (cons (sig-resolve (car ts) s) (sig-resolve-list (cdr ts) s)) ts))

;;; ---- primitive signatures (bounded table; variadics marked fn*) ----

(define *sig-prims*
  (list (list '+ '(fn* number number))
        (list '- '(fn* number number))
        (list '* '(fn* number number))
        (list '/ '(fn* number number))
        (list '= '(fn (any any) boolean))
        (list '!= '(fn (any any) boolean))
        (list '< '(fn (number number) boolean))
        (list '> '(fn (number number) boolean))
        (list '<= '(fn (number number) boolean))
        (list '>= '(fn (number number) boolean))
        (list 'not '(fn (boolean) boolean))
        (list 'car '(fn ((list A)) A))
        (list 'cdr '(fn ((list A)) (list A)))
        (list 'cons '(fn (A (list A)) (list A)))
        (list 'list '(fn* any (list any)))
        (list 'list-length '(fn ((list any)) number))
        (list 'equal '(fn (any any) boolean))
        (list 'symbol? '(fn (any) boolean))
        (list 'string? '(fn (any) boolean))
        (list 'long? '(fn (any) boolean))
        (list 'pair? '(fn (any) boolean))
        (list 'number->string '(fn (number) string))
        (list 'symbol->string '(fn (symbol) string))
        (list 'string->symbol '(fn (string) symbol))
        (list 'print '(fn* any any))))

(define-function sig-lookup (name env)
  (let ((h (assq name env)))
    (if h (cdr h)
        (let ((g (assq name *sig-table*)))
          (if g (sig-fresh (cdr g))
              (let ((p (assq name *sig-prims*)))
                (if p (sig-fresh (cadr p)) 'any)))))))

(define-function sig-fail? (t)
  (and (pair? t)
       (or (equal (car t) 'mismatch) (equal (car t) 'exhausted) (equal (car t) 'invalid))))

(define-function sig-datum-type (d)
  (cond
    ((long? d) 'number)
    ((string? d) 'string)
    ((symbol? d) (if (or (equal d 'true) (equal d 'false)) 'boolean 'symbol))
    ((pair? d) '(list any))
    (else (list 'list (sig-new-var)))))

;;; ---- inference over the applicative core ----

(define-function sig-infer (expr env)
  (if (sig-step) '(exhausted)
    (cond
      ((long? expr) 'number)
      ((string? expr) 'string)
      ((or (equal expr 'true) (equal expr 'false)) 'boolean)
      ((not expr) (list 'list (sig-new-var)))
      ((symbol? expr) (sig-lookup expr env))
      ((not (pair? expr)) '(invalid literal))
      ((equal (car expr) 'quote)
       (if (and (pair? (cdr expr)) (not (cddr expr)))
           (sig-datum-type (cadr expr))
           '(invalid quote)))
      ((equal (car expr) 'if)
       (if (and (pair? (cdr expr)) (pair? (cddr expr)) (pair? (cdddr expr)))
           (let ((t1 (sig-infer (caddr expr) env)))
             (if (sig-fail? t1) t1
                 (let ((t2 (sig-infer (cadddr expr) env)))
                   (if (sig-fail? t2) t2
                       (let ((s (sig-unify t1 t2 '(subst))))
                         (if s (sig-resolve t1 (cdr s)) (list 'mismatch t1 t2)))))))
           '(invalid if)))
      ((or (equal (car expr) 'let) (equal (car expr) 'let*))
       (sig-infer-let (cadr expr) (cddr expr) env))
      ((equal (car expr) 'lambda)
       (sig-infer-lambda (cadr expr) (cddr expr) env))
      ((equal (car expr) 'begin)
       (sig-infer-begin (cdr expr) env))
      (else (sig-infer-app (car expr) (cdr expr) env)))))

(define-function sig-infer-begin (forms env)
  (cond
    ((not forms) (list 'list (sig-new-var)))
    ((not (cdr forms)) (sig-infer (car forms) env))
    (else (let ((t (sig-infer (car forms) env)))
            (if (sig-fail? t) t (sig-infer-begin (cdr forms) env))))))

(define-function sig-infer-let (bindings body env)
  (cond
    ((not (pair? bindings)) (sig-infer-begin body env))
    (else
      (let* ((b (car bindings))
             (v (if (pair? b) (car b) b))
             (tv (if (and (pair? b) (pair? (cdr b))) (sig-infer (cadr b) env) 'any)))
        (if (sig-fail? tv) tv
            (sig-infer-let (cdr bindings) body (cons (cons v tv) env)))))))

(define-function sig-infer-lambda (params body env)
  (if (not (pat-proper-list? params)) 'any
      (let ((ps ()) (env2 env))
        (list-do p params
          (let ((tv (sig-new-var)))
            (set ps (cons tv ps))
            (set env2 (cons (cons p tv) env2))))
        (let ((tb (sig-infer-begin body env2)))
          (if (sig-fail? tb) tb (list 'fn (pat-rev ps) tb))))))

(define-function sig-infer-app (f args env)
  (let ((tf (sig-infer f env)))
    (if (sig-fail? tf) tf
        (cond
          ((equal tf 'any) 'any)
          ((and (pair? tf) (equal (car tf) 'fn*))
           (let ((s (sig-unify-variadic (cadr tf) args env)))
             (if (sig-fail? s) s (caddr tf))))
          ((and (pair? tf) (equal (car tf) 'fn))
           (if (!= (list-length (cadr tf)) (list-length args))
               (list 'mismatch 'arity (list-length args))
               (let ((s (sig-unify-args (cadr tf) args env '(subst))))
                 (if (sig-fail? s) s (sig-resolve (caddr tf) (cdr s))))))
          (else (list 'mismatch 'not-a-function tf))))))

;;; returns the tagged substitution on success or a failure tag
(define-function sig-unify-args (params args env s)
  (cond
    ((not params) s)
    (else
      (let ((ta (sig-infer (car args) env)))
        (if (sig-fail? ta) ta
            (let ((s2 (sig-unify (sig-resolve (car params) (cdr s)) ta s)))
              (if s2 (sig-unify-args (cdr params) (cdr args) env s2)
                  (list 'mismatch (sig-resolve (car params) (cdr s)) ta))))))))

(define-function sig-unify-variadic (param args env)
  (cond
    ((not args) true)
    (else
      (let ((ta (sig-infer (car args) env)))
        (if (sig-fail? ta) ta
            (if (sig-unify param ta '(subst))
                (sig-unify-variadic param (cdr args) env)
                (list 'mismatch param ta)))))))

;;; ---- public checking interface ----

(define-function sig-check (expr env expected)
  (set *sig-steps* 0)
  (let ((t (sig-infer expr env)))
    (if (sig-fail? t) t
        (let ((s (sig-unify t (sig-desugar expected) '(subst))))
          (if s (list 'ok (sig-resolve t (cdr s))) (list 'mismatch expected t))))))

(define-function sig-register! (name type)
  (if (sig-valid? type)
      (begin
        (set *sig-table* (cons (cons name (sig-desugar type))
                               (sig-filter-name name *sig-table*)))
        '(ok))
      (list 'invalid 'signature type)))

(define-function sig-filter-name (name table)
  (cond ((not table) ())
        ((equal (caar table) name) (sig-filter-name name (cdr table)))
        (else (cons (car table) (sig-filter-name name (cdr table))))))

(define-function sig-of (name)
  (let ((h (assq name *sig-table*)))
    (if h (cdr h) ())))

(define-form signature (name type)
  `(sig-register! ',name ',type))

;;; ---- runtime contracts (active only when (tc +)) ----
;;; Returns () on pass, 'mismatch on violation, or (too-deep N) if *sig-rt-budget* exceeded.
;;; Never fails open on budget exhaustion (fixes 0.0404 F2).

(define-function sig-rt-check (t v)
  (let ((t (sig-walk t ())))
    (cond
      ((or (pat-var? t) (equal t 'any)) ())
      ((equal t 'number) (if (long? v) () 'mismatch))
      ((equal t 'string) (if (string? v) () 'mismatch))
      ((equal t 'symbol) (if (symbol? v) () 'mismatch))
      ((equal t 'boolean) (if (or (equal v 'true) (not v)) () 'mismatch))
      ((and (pair? t) (equal (car t) 'list))
       (sig-rt-list-check (cadr t) v *sig-rt-budget*))
      ((and (pair? t) (equal (car t) 'pair))
       (if (not (pair? v)) 'mismatch
           (let ((r1 (sig-rt-check (cadr t) (car v))))
             (if r1 r1 (sig-rt-check (caddr t) (cdr v))))))
      ((and (pair? t) (equal (car t) 'fn)) ())
      (else ()))))

;;; Iterative check to avoid call-stack overflow on long lists.
(define-function sig-rt-list-check (elem xs limit)
  (let ((cur xs) (rem limit) (err ()))
    (while (and (pair? cur) (not err))
      (if (<= rem 0)
          (set err (list 'too-deep limit))
          (begin
            (let ((r (sig-rt-check elem (car cur))))
              (if r (set err r)))
            (set rem (- rem 1))
            (set cur (cdr cur)))))
    (if err err (if cur 'mismatch ()))))

(define-function sig-rt-ok? (t v) (not (sig-rt-check t v)))

(define-function sig-args-check (type args)
  (if (and (pair? type) (equal (car type) 'fn))
      (if (!= (list-length (cadr type)) (list-length args))
          (list 'invalid 'arity (list-length args))
          (sig-args-check1 (cadr type) args 0))
      ()))

(define-function sig-args-check1 (params args i)
  (cond
    ((not params) ())
    (else
      (let ((r (sig-rt-check (car params) (car args))))
        (cond
          ((not r) (sig-args-check1 (cdr params) (cdr args) (+ i 1)))
          ((equal r 'mismatch) (list 'invalid 'arg i (car params)))
          (else r))))))

(define-function sig-ret-check (type v)
  (if (and (pair? type) (equal (car type) 'fn))
      (let ((r (sig-rt-check (caddr type) v)))
        (cond
          ((not r) ())
          ((equal r 'mismatch) (list 'invalid 'result (caddr type)))
          (else r)))
      ()))

;;; ---- define-typed: static check (skolemized) at expansion + optional runtime contract ----

(define-form define-typed (name type lambda-form)
  (if (not (sig-valid? type))
      (error "define-typed: invalid signature " type))
  (let ((dt (sig-desugar type)))
    (if (not (and (pair? dt) (equal (car dt) 'fn)))
        (error "define-typed: signature must be a function type " type))
    (if (not (and (pair? lambda-form) (equal (car lambda-form) 'lambda)))
        (error "define-typed: expected (lambda ...) " lambda-form))
    (let ((params (cadr lambda-form)) (body (cddr lambda-form)))
      (if (not (pat-proper-list? params))
          (error "define-typed: variadic parameters not supported " params))
      (if (!= (list-length params) (list-length (cadr dt)))
          (error "define-typed: arity mismatch " params " vs " (cadr dt)))
      (sig-register! name type)   ;;; expansion-time: recursive calls see the polymorphic signature
      ;;; 0.0405 F3: skolemize declared type variables during body check so universal
      ;;; signatures (e.g. (--> number A)) cannot unify against concrete types (e.g. string).
      (let ((sdt (sig-skolemize dt)))
        (let ((env ()) (ps (cadr sdt)))
          (list-do p params
            (set env (cons (cons p (car ps)) env))
            (set ps (cdr ps)))
          (set *sig-steps* 0)
          (let ((tb (sig-infer-begin body env)))
            (if (sig-fail? tb)
                (error "define-typed: body check failed for " name ": " tb))
            (let ((s (sig-unify tb (caddr sdt) '(subst))))
              (if (not s)
                  (error "define-typed: result type mismatch for " name ": expected "
                         (caddr sdt) " inferred " tb))))))
      `(begin
         (sig-register! ',name ',type)
         (define-function ,name ,params
           (let ((__a__ (if *tc* (sig-args-check ',dt (list ,@params)) ())))
             (if __a__
                 (list 'invalid ',name __a__)
                 (let ((__v__ (begin ,@body)))
                   (let ((__r__ (if *tc* (sig-ret-check ',dt __v__) ())))
                     (if __r__ (list 'invalid ',name __r__) __v__))))))))))

(set *sig-check-ready* true)
