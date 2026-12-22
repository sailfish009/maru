;;; -*- mode: lisp; coding: us-ascii -*-
;;;
;;; This is the minimum "standard library" that is needed/used while bootstrapping
;;;

;; NOTE define is implemented so that it unconditionally defines the variable
;; at expand time, therefore we need to "hide" it inside a quote+eval.
(if (not (defined? 'bootstrapping?))
    (eval '(define bootstrapping? ())))

(if (not (defined? 'evolving?))
    (eval '(define evolving? ())))

(if bootstrapping?
    (and (<= 1 *verbosity*)
         (let ()
           (warn "boot.l speaking with *verbosity* " *verbosity* "; we're bootstrapping")
           (if evolving?
               (warn "; we're evolving"))
           (warn "\n"))))

;; This variable is controls the amount of safety features. It's mostly queried at expand time,
;; and its value at bootstrapping also controls the amount of checks compiled into the eval executable.
;; See also the (define-form safety ...).
;; 0: asserts disabled
;; 1: add some checks that are cheap
;; 2: non-trivial runtime costs
;; 3: catch my bug no matter what! (enables typecheck for slot accessors)
;; 4: run a gc before every allocation
;; NOTE re `make SAFETY=2 target`: defining *safety* from the Makefile
;; is not obvious... are we interested in the host or the slave value?
;; or both?
(define *safety* 1)

(define error)

;; 0523: set by the evaluator while a (safe ...) / (onerr ...) frame is active
(define error-hook ())

(define primitive/print		print)
(define primitive/print-all	print-all)
(define primitive/dump		dump)
(define primitive/dump-all	dump-all)

(define error/nested/2
  (lambda args
    (set error abort) ; let's give up in case of more recursive errors
    (apply primitive/dump-all (cons *error-output* (cons "\nNESTED ERROR LEVEL 2: " args)))
    (primitive/print-all *error-output* "\n")
    (abort)))

(define error/nested/1
  (lambda args
    (set error error/nested/2)
    (apply primitive/print-all (cons *error-output* (cons "\nNESTED ERROR LEVEL 1: " args)))
    (primitive/print-all *error-output* "\n")
    (abort)))

(define error-abort
  (lambda args
    (set error error/nested/1) ; in case a nested error happens while reporting
    (apply primitive/print-all (cons *error-output* (cons "\nerror: " args)))
    (primitive/print-all *error-output* "\n")
    (abort)))

(set error
  (lambda args
    (if error-hook
        (error-hook args)
      (error-abort args))))

(define list (lambda args args))

;;;
;;; require
;;;

(define *load-history* ())

(define primitive/load load)

;; NOTE using SET instead of DEFINE wouldn't introduce a new binding
;; in *maru-user*, but overwrite the one holding the primitive in *maru*.
(define load
  (lambda (path)
    (and (<= 1 *verbosity*) (warn "loading file: "path"\n"))
    (set *load-history* (cons path *load-history*))
    (primitive/load path)))

(define require
  (lambda (path)
    (let ((hist *load-history*))
      (while (and hist
                  (not (= path (car hist))))
        (set hist (cdr hist)))
      (if (not hist)
          (load path)))))

(require "source/list-min.l")

(define assq
  (lambda (object list)
    (let ((result ()))
      (while (pair? list)
        (if (= object (caar list))
            (let ()
              (set result (car list))
              (set list ())))
        (set list (cdr list)))
      result)))

;; TODO merge with the one in eval.l into list-min.l
(define concat-list
  (lambda (x y)
    (if (pair? x)
        (cons (car x) (concat-list (cdr x) y))
      y)))

(define qq-concat-list	'concat-list)
(define qq-cons		'cons)

;; NOTE quasituote is broken with multi-level quasiquotes. see https://github.com/fare/fare-quasiquote
(define quasiquote
  (form
    (let (qq-list qq-element qq-object)
      (set qq-list (lambda (l)
                     (if (pair? l)
                         (let ((obj (car l)))
                           (if (and (pair? obj)
                                    (= (car obj) 'unquote-splicing))
                               (if (cdr l)
                                   (list qq-concat-list (cadr obj) (qq-list (cdr l)))
                                 (cadr obj))
                             (if (and (= 'unquote obj)
                                      (pair? (cdr l))
                                      (not (cddr l)))
                                 (cadr l)
                               ;; in the bootstrap process we want to be able to directly reference the
                               ;; cons primitive-function (as opposed to the 'CONS symbol) so that our
                               ;; expansion will not depend on the environment of the module that is using us.
                               ;; this is relevant in the bootstrap process when the *target-module* gets
                               ;; filled with definitions and it redefines e.g. the CONS evaluator
                               ;; primitive with the lowlevel implementation that is going to be
                               ;; level-shifted and become the CONS primitive when bootstrapped.
                               ;; same applies to CAR below.
                               (list qq-cons (qq-object obj) (qq-list (cdr l))))))
                       (list 'quote l))))
      (set qq-element (lambda (l)
                        (let ((head (car l)))
                          (if (= head 'unquote)
                              (cadr l)
                            (qq-list l)))))
      (set qq-object (lambda (object)
                       (if (pair? object)
                           (qq-element object)
                         (list 'quote object))))
      (lambda (env expr)
        (qq-object expr)))))

(define define-form (form (lambda (env name args . body)
                            `(define ,name (form (lambda (*env* ,@args) ,@body))))))

(define-form define-symbol-form (name replacement)
  ;; NOTE if we didn't instantiate the FORM with an eval in the body
  ;; of this macro, then in the bootstrap environment it would resolve
  ;; to the target implementation of FORM, which is not what we want.
  (let ((replacement (eval replacement *env*)))
    `(define ,name ,(form () (lambda _ replacement)))))

(define-form define-constant (name value-form)
  `(define ,name (form () (lambda _ ',(eval value-form *env*)))))

(define-form define-function (name args . body)
  `(define ,name (lambda ,args ,@body)))

;; a trivial let* without destructuring. it will be redefined later in destructuring.l
;; with one that can also do destructuring.
(define-form let* (bindings . body)
  (if bindings
      `(let (,(car bindings)) (let* ,(cdr bindings) ,@body))
    `(let () ,@body)))

(define-form begin body
  `(let ()
     ,@body))

(define-form != (a b)
  `(not (= ,a ,b)))

(require "source/control-structures.l")

(define-symbol-form *globals* '(current-globals))

(define-form assert (test . args)
  (when (< 0 *safety*)
    (unless args
      (set args (list "assertion failed: " `(quote ,test))))
    `(or ,test (error ,@args))))

(define-form verbosity (level . body)
  `(when (<= ,level *verbosity*)
     ,@body))

(define-form safety (level . prog)
  (when (<= level *safety*)
    `(let () ,@prog)))

(define-constant false ()) ; just a convenience to facilitate code readability

(define-function compose (a b)
  (lambda args
    (b (apply a args))))

;;; structural equality

(define equal ()) ;; forward

(define-function equal-lists (a b)
  (and (equal (car a) (car b))
       (equal (cdr a) (cdr b))))

(define-function equal (a b)
  (or (= a b)
      (and (pair? a)
           (pair? b)
           (equal-lists a b))))

(define-form incr (lval . options)	`(set ,lval (+ ,lval ,(or (car options) 1))))
(define-form decr (lval . options)	`(set ,lval (- ,lval ,(or (car options) 1))))

(require "source/list-basic.l")
(require "source/sequences-basic.l")
(require "source/bel.l")
(require "source/adt.l")
(require "source/destructuring.l")
(require "source/iteration-min.l")
(require "source/brevity.l")

;;; math


(define-function max (a . rest)	(list-do b rest (set a (if (> b a) b a))) a)
(define-function min (a . rest)	(list-do b rest (set a (if (< b a) b a))) a)
(define-function sum (a . rest)	(list-do b rest (incr a b)) a)
(define-function zero? (val) (= 0 val))


;;; configuration

(define-form feature (name)
  ;; TODO make this nicer/simpler
  (let ((feature-name (concat-symbol 'feature/ name)))
    `(when (defined? ',feature-name) (eval ',feature-name))))

(define-form set-feature (name value-form)
  (let ((var-name (concat-symbol 'feature/ name))
        (value (eval value-form *env*)))
    (assert (symbol? var-name))
    ;; this is effectively a DEFINE-SYMBOL-FORM
    `(environment-define *globals* ',var-name ,(form () (lambda _ value)))))

(define-form when-feature (feature . true-forms)
  `(when-at-expand (feature ,feature)
     ,@true-forms))

(define-form if-feature (feature true-form . false-forms)
  `(if-at-expand (feature ,feature)
       ,true-form
     ,@false-forms))

(set (feature profiler)			(when (defined? 'feature/profiler/build)
                                          (eval 'feature/profiler/build)))
(set (feature profiler/cumulative)	true) ; walk the stack and increment everyone found
(set (feature debug-info)		true)
(set (feature track-expr-names)		(or (feature debug-info) (feature profiler)))
(set (feature typecheck-slot-access)	(or (<= 3 *safety*)
                                            (and (<= 2 *safety*) (<= *optimised* 0))))
(set (feature debug-output)		(or () (<= 3 *safety*)))

(require "source/types.l")

;; KLUDGE fake defunct slot accessors for source position to remain compatible
(define-function <pair>-source (x) ())
(define-function set-<pair>-source (x pos) pos)

(define-function global-variable? (var)
  (= 0 (<env>-level (<variable>-env var))))

(define-function self-evaluating-value? (x)
  (or (is <string> x)
      (is <long> x)))

(define-form define-expand (type args . body)   `(set (array-at *expanders*	,(<type>-id (eval type *env*))) (lambda ,args ,@body)))
(define-form define-encode (type args . body)   `(set (array-at *encoders*	,(<type>-id (eval type *env*))) (lambda ,args ,@body)))
(define-form define-eval   (type args . body)   `(set (array-at *evaluators*	,(<type>-id (eval type *env*))) (lambda ,args ,@body)))
(define-form define-apply  (type args . body)   `(set (array-at *applicators*	,(<type>-id (eval type *env*))) (lambda ,args ,@body)))

;;; local syntax

(define-function make-with-form (args-and-body)
  (when args-and-body
    `(lambda (*env* ,@(car args-and-body))
       ,@(cdr args-and-body))))

;; (with-forms
;;     ((fun1 ((arg1 arg2) . body))
;;      (var1 (() ((var-name) . body))))
;;   body)
(define-form with-forms (bindings . body)
  (let ((env (environment *env*)))
    (list-do binding bindings
      (let* ((name    (first  binding))
             (fun     (second binding))
             (var     (third  binding))
             ;; if we read/encode the value of FORM now, then our expansion will not depend on the
             ;; value of FORM in the current module. this is useful when bootstrapping.
             (exp     (list form (make-with-form fun) (make-with-form var))))
        (environment-define env name (eval exp *env*))))
    `(let ()
       ,@(map-with expand body env))))

(require "source/selector.l")
(require "source/printing.l")
(require "source/generic.l")
(require "source/symbolic.l")
(require "source/patc.l")
(require "source/pattern.l")
(require "source/arc-base.l")
(require "source/signature.l")

;;; 0548: module/namespace forms (prefix mangling + export aliases/import)
(define-function mod-member? (s xs)
  (if (not (pair? xs)) false
      (if (equal s (car xs)) true (mod-member? s (cdr xs)))))

(define-function mod-rev (xs out)
  (if (not (pair? xs)) out (mod-rev (cdr xs) (cons (car xs) out))))

(define-function mod-prefix (m)
  (concat-symbol m (string->symbol "__")))

(define-function mod-pref (m s)
  (concat-symbol (mod-prefix m) s))

(define-function mod-append (a b)
  (if (not (pair? a)) b (mod-append (cdr a) (cons (car a) b))))

(define-function mod-defined-names (body)
  (let ((cur body) (out ()))
    (while (pair? cur)
      (let ((f (car cur)))
        (if (and (pair? f) (symbol? (car f))
                 (or (equal (car f) 'define-function)
                     (equal (car f) 'define-constant)
                     (equal (car f) 'define)))
            (if (and (pair? (cdr f)) (symbol? (cadr f)))
                (set out (cons (cadr f) out)))))
      (set cur (cdr cur)))
    out))

(define mod-rename)

(define-function mod-rename-list (xs m names bound)
  (let ((cur xs) (out ()))
    (while (pair? cur)
      (set out (cons (mod-rename (car cur) m names bound) out))
      (set cur (cdr cur)))
    (mod-rev out ())))

(define-function mod-rename (form m names bound)
  (if (not (pair? form))
      (if (and (symbol? form) (mod-member? form names) (not (mod-member? form bound)))
          (mod-pref m form) form)
      (let ((h (car form)) (t (cdr form)))
        (cond
          ((equal h 'quote) form)
          ((equal h 'lambda)
            (let ((ps (car t)) (nb bound))
              (if (symbol? ps) (set nb (cons ps nb))
                  (if (pair? ps) (set nb (mod-append ps nb))))
              (cons h (cons ps (mod-rename-list (cdr t) m names nb)))))
          ((equal h 'let)
            (let ((bs (car t)) (nb bound) (cur (car t)) (nbs ()))
              (while (pair? cur)
                (let ((b (car cur)))
                  (if (and (pair? b) (pair? (cdr b)))
                      (let ()
                        (set nbs (cons (cons (car b)
                                             (cons (mod-rename (cadr b) m names bound) ())) nbs))
                        (if (symbol? (car b)) (set nb (cons (car b) nb))))
                      (set nbs (cons b nbs))))
                (set cur (cdr cur)))
              (cons h (cons (mod-rev nbs ()) (mod-rename-list (cdr t) m names nb)))))
          ((equal h 'let*)
            (let ((cur (car t)) (nb bound) (nbs ()))
              (while (pair? cur)
                (let ((b (car cur)))
                  (if (and (pair? b) (pair? (cdr b)))
                      (let ()
                        (set nbs (cons (cons (car b)
                                             (cons (mod-rename (cadr b) m names nb) ())) nbs))
                        (if (symbol? (car b)) (set nb (cons (car b) nb))))
                      (set nbs (cons b nbs))))
                (set cur (cdr cur)))
              (cons h (cons (mod-rev nbs ()) (mod-rename-list (cdr t) m names nb)))))
          ((equal h 'define-function)
            (let ((ps (caddr form)) (nb bound))
              (if (symbol? ps) (set nb (cons ps nb))
                  (if (pair? ps) (set nb (mod-append ps nb))))
              (cons h (cons (cadr form)
                            (cons ps (mod-rename-list (cdddr form) m names nb))))))
          ((or (equal h 'define) (equal h 'define-constant))
            (cons h (cons (cadr form)
                          (mod-rename-list (cddr form) m names bound))))
          ((equal h 'define-form) form)
          (else (mod-rename-list form m names bound))))))

(define-function mod-transform-body (form m names)
  (if (not (pair? form))
      (mod-rename form m names ())
      (let ((h (car form)))
        (cond
          ((equal h 'define-function)
            (let ((ps (caddr form)) (nb ()))
              (if (symbol? ps) (set nb (cons ps ()))
                  (if (pair? ps) (set nb ps)))
              `(define-function ,(mod-pref m (cadr form)) ,ps
                 ,@(mod-rename-list (cdddr form) m names nb))))
          ((equal h 'define-constant)
            `(define ,(mod-pref m (cadr form))
               ,(mod-rename (caddr form) m names ())))
          ((equal h 'define)
            `(define ,(mod-pref m (cadr form))
               ,(mod-rename (caddr form) m names ())))
          (else (mod-rename form m names ()))))))

(define-function mod-transform-all (body m names)
  (let ((cur body) (out ()))
    (while (pair? cur)
      (set out (cons (mod-transform-body (car cur) m names) out))
      (set cur (cdr cur)))
    (mod-rev out ())))

(define-function mod-join (a b)
  (let ((cur (mod-rev a ())) (out b))
    (while (pair? cur)
      (set out (cons (car cur) out))
      (set cur (cdr cur)))
    out))

(define-form module (name exports . body)
  (if (not (symbol? name)) (error "module: name must be a symbol " name))
  (let ((names (mod-defined-names body)) (cur exports) (aliases ()))
    (if (not (pair? exports))
        (if exports (error "module: exports must be a list " exports)))
    (while (pair? cur)
      (if (not (symbol? (car cur)))
          (error "module: export must be a symbol " (car cur)))
      (if (not (mod-member? (car cur) names))
          (error "module: export is not defined in module " name ": " (car cur)))
      (set aliases (cons (list 'define (car cur) (mod-pref name (car cur))) aliases))
      (set cur (cdr cur)))
    (if cur (error "module: exports must be a proper list " exports))
    (let ((all (mod-transform-all body name names))
          (als (mod-rev aliases ())))
      (if (pair? als)
          (cons 'let (cons () (mod-join all als)))
          (cons 'let (cons () all))))))

(define-form import (name . names)
  (if (not (symbol? name)) (error "import: module name must be a symbol " name))
  (let ((cur names) (out ()))
    (while (pair? cur)
      (if (not (symbol? (car cur)))
          (error "import: name must be a symbol " (car cur)))
      (set out (cons (list 'define (car cur) (mod-pref name (car cur))) out))
      (set cur (cdr cur)))
    (cons 'let (cons () (mod-rev out ())))))

;;; 0549: hygienic macro support via alpha-renaming introduced binders
(define *hyg-counter* 0)

(define-function hyg-fresh (s)
  (set *hyg-counter* (+ *hyg-counter* 1))
  (string->symbol (concat-strings (symbol->string s) "_h" (number->string *hyg-counter*))))

(define-function hyg-lookup (s map)
  (let ((cur map) (res ()))
    (while (and (pair? cur) (not res))
      (if (equal (car (car cur)) s) (set res (cdr (car cur))))
      (set cur (cdr cur)))
    res))

(define hyg-rename)

(define-function hyg-rename-list (xs map)
  (let ((cur xs) (out ()))
    (while (pair? cur)
      (set out (cons (hyg-rename (car cur) map) out))
      (set cur (cdr cur)))
    (mod-rev out ())))

(define-function hyg-bind (s map)
  (cons (cons s (hyg-fresh s)) map))

(define-function hyg-rename (x map)
  (if (not (pair? x))
      (if (symbol? x)
          (let ((r (hyg-lookup x map)))
            (if r r x))
          x)
      (let ((h (car x)))
        (cond
          ((equal h 'quote) x)
          ((equal h 'lambda)
            (let ((ps (cadr x)) (nb map))
              (if (symbol? ps)
                  (set nb (hyg-bind ps nb))
                  (if (pair? ps)
                      (let ((cur ps))
                        (while (pair? cur)
                          (set nb (hyg-bind (car cur) nb))
                          (set cur (cdr cur))))))
              (cons h (cons (if (pair? ps)
                                (let ((cur ps) (po ()))
                                  (while (pair? cur)
                                    (set po (cons (hyg-lookup (car cur) nb) po))
                                    (set cur (cdr cur)))
                                  (mod-rev po ()))
                                (hyg-lookup ps nb))
                              (hyg-rename-list (cddr x) nb)))))
          ((equal h 'let)
            (let ((bs (cadr x)) (nb map))
              (let ((cur bs) (init ()))
                (while (pair? cur)
                  (set init (cons (hyg-rename (cadr (car cur)) map) init))
                  (set cur (cdr cur)))
                (set init (mod-rev init ()))
                (let ((cur bs) (nbs ()))
                  (while (pair? cur)
                    (let ((b (car cur)))
                      (set nb (hyg-bind (car b) nb))
                      (set nbs (cons (list (hyg-lookup (car b) nb) (car init)) nbs)))
                    (set init (cdr init))
                    (set cur (cdr cur)))
                  (cons h (cons (mod-rev nbs ()) (hyg-rename-list (cddr x) nb)))))))
          ((equal h 'let*)
            (let ((cur (cadr x)) (nb map) (nbs ()))
              (while (pair? cur)
                (let ((b (car cur)))
                  (let ((ni (hyg-rename (cadr b) nb)))
                    (set nb (hyg-bind (car b) nb))
                    (set nbs (cons (list (hyg-lookup (car b) nb) ni) nbs))))
                (set cur (cdr cur)))
              (cons h (cons (mod-rev nbs ()) (hyg-rename-list (cddr x) nb)))))
          ((equal h 'define-function)
            (let ((ps (caddr x)) (nb map) (po ()))
              (if (pair? ps)
                  (let ((cur ps))
                    (while (pair? cur)
                      (set nb (hyg-bind (car cur) nb))
                      (set po (cons (hyg-lookup (car cur) nb) po))
                      (set cur (cdr cur)))
                    (set po (mod-rev po ()))))
              (cons h (cons (cadr x)
                            (cons (if (pair? ps) po ps)
                                  (hyg-rename-list (cdddr x) nb))))))
          ((or (equal h 'define) (equal h 'define-constant))
            (cons h (cons (cadr x) (hyg-rename-list (cddr x) map))))
          ((equal h 'define-form) x)
          (else (hyg-rename-list x map))))))

(define hyg-tmpl-walk)

(define-function hyg-tmpl-list (xs map)
  (let ((cur xs) (out ()))
    (while (pair? cur)
      (set out (cons (hyg-tmpl-walk (car cur) map) out))
      (set cur (cdr cur)))
    (mod-rev out ())))

(define-function hyg-tmpl-walk (x map)
  (if (not (pair? x))
      (if (symbol? x)
          (let ((r (hyg-lookup x map)))
            (if r r x))
          x)
      (let ((h (car x)))
        (cond
          ((equal h 'quote) x)
          ((or (equal h 'unquote) (equal h 'unquote-splicing)) x)
          ((equal h 'lambda)
            (let ((ps (cadr x)) (nb map) (po ()))
              (if (pair? ps)
                  (let ((cur ps))
                    (while (pair? cur)
                      (set nb (hyg-bind (car cur) nb))
                      (set po (cons (hyg-lookup (car cur) nb) po))
                      (set cur (cdr cur)))
                    (set po (mod-rev po ()))))
              (cons h (cons (if (pair? ps) po ps)
                            (hyg-tmpl-list (cddr x) nb)))))
          ((equal h 'let)
            (let ((bs (cadr x)) (nb map) (nbs ()))
              (let ((cur bs))
                (while (pair? cur)
                  (let ((b (car cur)))
                    (let ((ni (hyg-tmpl-walk (cadr b) map)))
                      (set nb (hyg-bind (car b) nb))
                      (set nbs (cons (list (hyg-lookup (car b) nb) ni) nbs))))
                  (set cur (cdr cur))))
              (cons h (cons (mod-rev nbs ()) (hyg-tmpl-list (cddr x) nb)))))
          ((equal h 'let*)
            (let ((cur (cadr x)) (nb map) (nbs ()))
              (while (pair? cur)
                (let ((b (car cur)))
                  (let ((ni (hyg-tmpl-walk (cadr b) nb)))
                    (set nb (hyg-bind (car b) nb))
                    (set nbs (cons (list (hyg-lookup (car b) nb) ni) nbs))))
                (set cur (cdr cur)))
              (cons h (cons (mod-rev nbs ()) (hyg-tmpl-list (cddr x) nb)))))
          ((equal h 'define-function)
            (let ((ps (caddr x)) (nb map) (po ()))
              (if (pair? ps)
                  (let ((cur ps))
                    (while (pair? cur)
                      (set nb (hyg-bind (car cur) nb))
                      (set po (cons (hyg-lookup (car cur) nb) po))
                      (set cur (cdr cur)))
                    (set po (mod-rev po ()))))
              (cons h (cons (cadr x)
                            (cons (if (pair? ps) po ps)
                                  (hyg-tmpl-list (cdddr x) nb))))))
          ((or (equal h 'define) (equal h 'define-constant))
            (cons h (cons (cadr x) (hyg-tmpl-list (cddr x) map))))
          ((equal h 'define-form) x)
          (else (hyg-tmpl-list x map))))))

(define-function hyg-template-code (form)
  (if (and (pair? form) (equal (car form) 'quasiquote) (pair? (cdr form)))
      (cons 'quasiquote (cons (hyg-tmpl-walk (cadr form) ()) ()))
      form))

(define-function hyg-code-transform-list (body)
  (let ((cur body) (out ()))
    (while (pair? cur)
      (set out (cons (hyg-template-code (car cur)) out))
      (set cur (cdr cur)))
    (mod-rev out ())))

(define-form define-hygienic (name args . body)
  (let ((tforms (hyg-code-transform-list body)))
    (cons 'define-form (cons name (cons args tforms)))))

;;; 0551: define-pe — partial evaluation/staging for pure functions with constant args
(define pe-simplify)
(define *pe-rt* ())
(define pe-rt-lookup)
(define pe-all-const?)

(define-function pe-lookup (s env)
  (let ((cur env) (res ()))
    (while (and (pair? cur) (not res))
      (if (equal (car (car cur)) s)
          (set res (car cur)))
      (set cur (cdr cur)))
    res))

(define-function pe-const? (x)
  (if (long? x)
      true
    (if (string? x)
        true
      (if (equal x 'true)
          true
        (equal x ())))))

(define-function pe-false? (x) (equal x ()))

(define-function pe-has-set? (x)
  (if (not (pair? x))
      false
    (if (equal (car x) 'set)
        true
      (if (pe-has-set? (car x))
          true
        (pe-has-set? (cdr x))))))

(define-function pe-shadow (env syms)
  (let ((out ()) (cur env))
    (while (pair? cur)
      (if (not (mod-member? (car (car cur)) syms))
          (set out (cons (car cur) out)))
      (set cur (cdr cur)))
    (mod-rev out ())))

(define-function pe-simplify-body (body env)
  (let ((cur body) (out ()))
    (while (pair? cur)
      (set out (cons (pe-simplify (car cur) env) out))
      (set cur (cdr cur)))
    (mod-rev out ())))

(define-function pe-simplify-list (xs env)
  (let ((cur xs) (out ()))
    (while (pair? cur)
      (set out (cons (pe-simplify (car cur) env) out))
      (set cur (cdr cur)))
    (mod-rev out ())))

(define-function pe-lit-op? (h)
  (if (equal h '+) true
    (if (equal h '-) true
      (if (equal h '*) true
        (if (equal h '/) true
          (if (equal h '<) true
            (if (equal h '<=) true
              (if (equal h '=) true
                (if (equal h '>=) true
                  (equal h '>)))))))))) 

(define-function pe-lit-apply (h a b)
  (cond
    ((equal h '+) (+ a b))
    ((equal h '-) (- a b))
    ((equal h '*) (* a b))
    ((equal h '/) (if (= b 0) 0 (/ a b)))
    ((equal h '<) (< a b))
    ((equal h '<=) (<= a b))
    ((equal h '=) (= a b))
    ((equal h '>=) (>= a b))
    ((equal h '>) (> a b))
    (true ())))

(define-function pe-simplify (x env)
  (if (not (pair? x))
      (if (symbol? x)
          (let ((hit (pe-lookup x env)))
            (if (pair? hit)
                (if (equal (cdr hit) 'pe-unknown) x (cdr hit))
                x))
          x)
    (let ((h (car x)))
      (cond
        ((equal h 'quote) x)
        ((equal h 'if)
         (let ((t (pe-simplify (cadr x) env)))
           (if (equal t 'true)
               (pe-simplify (caddr x) env)
             (if (pe-false? t)
                 (pe-simplify (car (cdr (cdr (cdr x)))) env)
               (cons 'if
                     (cons t
                           (cons (pe-simplify (caddr x) env)
                                 (cons (pe-simplify (car (cdr (cdr (cdr x)))) env)
                                       ()))))))))
        ((and (pe-lit-op? h) (pair? (cdr x)) (pair? (cddr x)) (not (cdddr x)))
         (let ((a (pe-simplify (cadr x) env))
               (b (pe-simplify (caddr x) env)))
           (if (and (long? a) (long? b) (not (and (equal h '/) (= b 0))))
               (pe-lit-apply h a b)
             (cons h (cons a (cons b ()))))))
        ((equal h 'let)
         (let ((bs (cadr x)) (env2 env) (nbs ()) (has-set (pe-has-set? (cddr x))) (cur (cadr x)))
           (while (pair? cur)
             (let* ((b (car cur))
                    (v (car b))
                    (ini (pe-simplify (cadr b) env)))
               (if (and (pe-const? ini) (not has-set))
                   (set env2 (cons (cons v ini) env2))
                 (let ()
                   (set env2 (cons (cons v 'pe-unknown) env2))
                   (set nbs (cons (list v ini) nbs)))))
             (set cur (cdr cur)))
           (let ((sbody (pe-simplify-body (cddr x) env2))
                 (nbs2 (mod-rev nbs ())))
             (if (pair? nbs2)
                 (cons 'let (cons nbs2 sbody))
               (cons 'let (cons () sbody))))))
        ((equal h 'lambda)
         (let ((ps (cadr x)))
           (if (pair? ps)
               (cons h (cons ps (pe-simplify-body (cddr x) (pe-shadow env ps))))
             (cons h (cons ps (pe-simplify-body (cddr x) (pe-shadow env (list ps))))))))
        (true
         (if (and (symbol? h) (not (pair? (pe-lookup h env))) (pe-rt-lookup h))
             (let ((sargs (pe-simplify-list (cdr x) env)))
               (if (pe-all-const? sargs)
                   (cons h sargs)
                   (cons (cdr (pe-rt-lookup h)) sargs)))
             (pe-simplify-list x env)))))))

(define-function pe-rt-find (h tab)
  (let ((cur tab) (res ()))
    (while (and (pair? cur) (not res))
      (if (equal (car (car cur)) h)
          (set res (car cur)))
      (set cur (cdr cur)))
    res))

(define-function pe-rt-lookup (h)
  (pe-rt-find h *pe-rt*))

(define-function pe-all-const? (xs)
  (let ((cur xs) (ok true))
    (while (and (pair? cur) ok)
      (if (not (pe-const? (car cur)))
          (set ok false))
      (set cur (cdr cur)))
    ok))

(define-function pe-rewrite-rt (x tab)
  (if (not (pair? x))
      (if (symbol? x)
          (let ((hit (pe-rt-find x tab)))
            (if hit (cdr hit) x))
        x)
    (if (equal (car x) 'quote)
        x
      (let ((cur x) (out ()))
        (while (pair? cur)
          (set out (cons (pe-rewrite-rt (car cur) tab) out))
          (set cur (cdr cur)))
        (mod-rev out ())))))

(define-function pe-call (pairs body)
  (let ((env ()) (bindings ()) (cur pairs) (has-set (pe-has-set? body)))
    (while (pair? cur)
      (let* ((pr (car cur))
             (sym (car pr))
             (raw (cdr pr))
             (simp (pe-simplify raw ())))
        (if (and (pe-const? simp) (not has-set))
            (set env (cons (cons sym simp) env))
          (let ()
            (set env (cons (cons sym 'pe-unknown) env))
            (set bindings (cons (list sym simp) bindings)))))
      (set cur (cdr cur)))
    (let ((sbody (pe-simplify-body body env)))
      (if (pair? bindings)
          (cons 'let (cons (mod-rev bindings ()) sbody))
        (if (pair? (cdr sbody))
            (cons 'let (cons () sbody))
          (if (pair? sbody) (car sbody) ()))))))

(define-form define-pe (name args . body)
  (if (not (pair? args))
      (error "define-pe: parameters must be a proper non-empty list " args))
  (let ((cur args) (pairs ()))
    (while (pair? cur)
      (if (not (symbol? (car cur)))
          (error "define-pe: parameter must be a symbol " (car cur)))
      (set pairs (cons (list 'cons (list 'quote (car cur)) (car cur)) pairs))
      (set cur (cdr cur)))
    (if cur (error "define-pe: parameters must be a proper list " args))
    (let* ((rt (concat-symbol name (string->symbol "__pe")))
           (tab (cons (cons name rt) *pe-rt*))
           (rtbody (pe-rewrite-rt body tab))
           (pairs-form (cons 'list (mod-rev pairs ())))
           (body-form (list 'quote body))
           (form-def (cons 'define-form
                           (cons name
                                 (cons args
                                       (cons (list 'pe-call pairs-form body-form) ())))))
           (fn-def (cons 'define-function (cons rt (cons args rtbody)))))
      (set *pe-rt* tab)
      (cons 'let
            (cons ()
                  (cons fn-def (cons form-def ())))))))
