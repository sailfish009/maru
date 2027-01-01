;;; -*- mode: lisp; coding: us-ascii -*-
;;;
;;; The Maru VM, written in a dialect of Maru.
;;;

(load "source/evaluator/constructors.l")

(when (feature backtrace)
  (require "source/ansiterm.l"))

;; cache some symbols into the symbol/foo global variables
;; TODO add compilation of symbols and drop this cache
(define-form define-symbol-cache symbols
  `(let ()
     ,@(map (lambda (name)
              `(define ,(concat-symbol 'symbol/ name)))
            symbols)
     (define-function initialize-symbol-cache ()
       (debug (platform/diag-print "initialize-symbol-cache begins\n"))
       ,@(map (lambda (name)
                `(set ,(concat-symbol 'symbol/ name)
                      (string->symbol ,(symbol->string name))))
              symbols))))

(define-symbol-cache
    true define set quote quasiquote unquote unquote-splicing expand encode apply "." ; dot has a syntactic meaning
  lambda let *globals* *expanders* *encoders* *evaluators* *applicators*
  *standard-input* *standard-output* *error-output* *debug-output* *verbosity* *optimised*)

;; TODO should we turn these into macros? or introduce compiler macros?
(define-vm-function car (list)
  (when list
    (safety 2 (assert (pair? list) "car called on non-list: " list))
    (get/head list)))

(define-vm-function cdr (list)
  (when list
    (safety 2 (assert (pair? list) "cdr called on non-list: " list))
    (get/tail list)))

(load "source/list-min.l")

;;;
;;; more utils
;;; ----------------------------------------------------------------

(define-function list2 (a b)
  (gc/let* ((tmp (cons b ())))
    (cons a tmp)))

(define-function list3 (a b c)
  (gc/let* ((tmp (list2 b c)))
    (cons a tmp)))

;; TODO merge with the one in list-min.l
(define-function concat-list (head tail)
  (if (pair? head)
      (gc/let* ((new-tail (concat-list (get/tail head) tail)))
        (cons (get/head head) new-tail))
    tail))

(require "source/evaluator/arrays.l")
(require "source/evaluator/media_kernels_0910.l")

;; TODO these should be in platforms/platform-c-based.l, but they need
;; arrays.l and other stuff.
(define-function %string->C-string (obj)
  (<string>-elements (string-ensure-zero-terminated obj)))

(define-function C-string->string* (cstr len)
  (let ((obj (string len)))
    (set (slot-value <string> size obj) (box <long> len))
    (copy-bytes cstr (<string>-elements obj) len)
    obj))

(define-function C-string->string (cstr)
  (C-string->string* cstr (C-string-length cstr)))

(require "source/conversion-lower.l")

;; NOTE this is not exactly the same as the one in the VM: it lacks the slot-name
;; parameter, because the compiler cannot emit symbol literals yet.
(define-function %accessor-typecheck (expected-type-id object)
  (let ((type (type-of object)))
    (or (= type expected-type-id)
        (fatal "kernel accessor type error: expected type id "
               expected-type-id", got "type"\n")))
  object)

(require "source/sequences-min.l")

;;;
;;; env
;;; ----------------------------------------------------------------

(define-vm-function string->symbol ((str <string>))
  ;; aka intern
  (array-binary-search *symbols*
                       str
                       (lambda (str candidate) ; TODO there's no support yet for capturing str into the closure
                         (string-compare str (<symbol>-name candidate)))
                       (lambda (array index str)
                         ;; TODO do we want to make a copy of str here? because str may be mutable...
                         ;; TODO instantiate a read-only string as the name
                         (gc/let* ((sym		(symbol str)))
                           (debug (platform/diag-print "interning " (string str) "\n"))
                           (array-insert array index sym)
                           sym))))

(define-vm-function symbol->string (symbol)
  ;; FIXME? isn't this too permissive? enable type check at the arg, and delete the if... and then fix the code that relies on this.
  (cond
    ((string? symbol)		symbol)
    ((symbol? symbol)		(<symbol>-name symbol))
    (else (error "symbol->string: illegal value: "symbol))))

(require "source/env-lower.l")

;; TODO this is ready to be moved into env-lower.l, but then it redefines the host's defined?
;; and breaks something when it's loaded while not bootstrapping.
;; think this through: the host hands over to us <env>'s in e.g. <form>s
;; or as the module's env, and we need to access them, even while we load our own stuff
;; into the slave. we can't just redefine the host's DEFINED? function. this also applies to
(define-vm-function defined? ((name <symbol>) (env <env> *globals*))
  (let ((result ()))
    (while (and env
                (not (set result (find-local-variable env name))))
      (set env (<env>-parent env)))
    result))

;; TODO use quicksearch?
(define-function new-variable (env name)
  (safety 2 (assert (is <env> env)	"new-variable: env arg is not of type <env>: "env))
  (safety 2 (assert (symbol? name)	"new-variable: name arg is not of type <symbol>: "name))
  ;; TODO delme?
  (safety 4 (assert (not (find-local-variable env name)) "new-variable was about to shadow "name))
  (let ((offset (unbox <long> (<env>-offset env))))
    (gc/let* ((var (variable name () env offset)))
      (set (<env>-offset env) (box <long> (+ offset 1)))
      (array-append (<env>-bindings env) var))))

(define-vm-function environment-define ((env <env>) (name <symbol>) value)
  (debug-print "environment-define called, name is "(<symbol>-name name))
  (let ((var (find-local-variable env name)))
    (if var
        (let ()
          ;;(print-all *debug-output* "warning: environment-define: variable "var" is already defined in env "env"\n")
          ;;(platform/diag-print "warning: environment-define: variable "(string (string->C-string (symbol->string name)))" is already defined in this env\n")
          ;;(verbosity 1 (warn "environment-define: variable "var" is already defined in env "env"; overwriting/shadowing it"))
          )
      (set var (new-variable env name)))
    (set (<variable>-value var) value)
    var))

(define-function maybe-object-in-variable (var type)
  (let ((tmp var))
    (and tmp
         (is <variable> tmp)
         (set tmp (<variable>-value tmp))
         (or (not type)
             (= type (type-of tmp)))
         tmp)))

(define-function maybe-object-in-env (env name type)
  (when (symbol? name)
    (maybe-object-in-variable (defined? name env) type)))

;;; 0547: signature.l literal-argument check (compiled evaluator helper).
;;; Reads *sig-table* / *sig-check-ready* from the current global env.
(define sigc-walk)
(define sigc-walk-list)
(define sigc-walk-args)

(define-function sigc-in? (s xs)
  (let ((cur xs) (found false))
    (while (and (pair? cur) (not found))
      (if (= s (car cur)) (set found true))
      (set cur (cdr cur)))
    found))

(define-function sigc-append (a b)
  (let ((out b))
    (while (pair? a)
      (set out (cons (car a) out))
      (set a (cdr a)))
    out))

(define-function sigc-find (name table)
  (let ((cur table) (res ()))
    (while (and (pair? cur) (not res))
      (if (and (pair? (car cur)) (= (car (car cur)) name))
          (set res (cdr (car cur))))
      (set cur (cdr cur)))
    res))

(define-function sigc-lit-mismatch (t v)
  (if (long? v)
      (if (= t (string->symbol "number")) () (string->symbol "number"))
    (if (string? v)
        (if (= t (string->symbol "string")) () (string->symbol "string"))
      ())))

(define-function sigc-walk-list (xs bound table)
  (while (pair? xs)
    (sigc-walk (car xs) bound table)
    (set xs (cdr xs)))
  ())

(define-function sigc-walk-args (args types bound table)
  (let ((cur args) (ts types) (i 0))
    (while (and (pair? cur) (pair? ts))
      (let ((v (car cur)) (ty (car ts)))
        (if (or (long? v) (string? v))
            (let ((bad (sigc-lit-mismatch ty v)))
              (if bad
                  (error "signature: literal argument type mismatch at arg " (box <long> i)
                         ": expected " ty " got " (if (long? v) (string->symbol "number") (string->symbol "string"))))))
        (sigc-walk v bound table)
        (set cur (cdr cur))
        (set ts (cdr ts))
        (set i (+ i 1))))
    (sigc-walk-list cur bound table)))

(define-function sigc-walk (x bound table)
  (if (not (pair? x)) ()
      (let ((h (car x)))
        (cond
          ((= h (string->symbol "quote")) ())
          ((= h (string->symbol "lambda"))
            (let ((ps (cadr x)))
              (sigc-walk-list (cddr x)
                              (if (pair? ps) (sigc-append ps bound) bound) table)))
          ((= h (string->symbol "let"))
            (let ((bs (cadr x)) (nb bound) (cur (cadr x)))
              (while (pair? cur)
                (if (pair? (car cur)) (sigc-walk (cadr (car cur)) bound table))
                (set cur (cdr cur)))
              (set cur bs)
              (while (pair? cur)
                (if (and (pair? (car cur)) (symbol? (car (car cur))))
                    (set nb (cons (car (car cur)) nb)))
                (set cur (cdr cur)))
              (sigc-walk-list (cddr x) nb table)))
          ((= h (string->symbol "let*"))
            (let ((cur (cadr x)) (nb bound))
              (while (pair? cur)
                (if (pair? (car cur))
                    (let ()
                      (sigc-walk (cadr (car cur)) nb table)
                      (if (symbol? (car (car cur))) (set nb (cons (car (car cur)) nb)))))
                (set cur (cdr cur)))
              (sigc-walk-list (cddr x) nb table)))
          ((= h (string->symbol "define-function"))
            (let ((ps (caddr x)))
              (if (pair? ps)
                  (sigc-walk-list (cdddr x) (sigc-append ps bound) table)
                  (sigc-walk-list (cdddr x) bound table))))
          ((= h (string->symbol "define"))
            (sigc-walk-list (cddr x) bound table))
          ((= h (string->symbol "signature")) ())
          ((and (symbol? h) (not (sigc-in? h bound))
                (let ((ty (sigc-find h table)))
                  (and (pair? ty) (= (car ty) (string->symbol "fn"))
                       (begin (sigc-walk-args (cdr x) (cadr ty) bound table) true))))
            ())
          (else
            (sigc-walk-list x bound table))))))

;;;
;;; globals
;;; ----------------------------------------------------------------

(define-vm-function (current-globals ()) ()
  *globals*)

(define-vm-function set-current-globals ((env <env>))
  (debug-print "set-current-globals "env)
  (set *globals* env)
  (capture-well-known-globals)
  env)

;; TODO move this also into env-lower.l, but for that we need smart accessors in the
;; level-shifted code that automatically do the unboxing of slot values
(define-function global-variable? (var)
  (let ((env (<variable>-env var)))
    (= 0 (unbox <long> (<env>-level env)))))

;;; ----------------------------------------------------------------

(load "source/evaluator/reader.l")
(load "source/evaluator/printer.l")

;;;
;;; backtrace
;;; ----------------------------------------------------------------

(define-record <call-frame> () (callee-designator callee arguments env))

(define-form with-new-call-frame (args . body)
  (let ((call-depth-check `(when (> (incr *call-stack-index*) +maximum-call-stack-depth+)
                             (fatal "infinite recursion guard triggered at call depth "*call-stack-index*))))
    `(let ((__result__ ,(if (feature backtrace)
                            `(let ((-call-frame- (%new-call-frame ,@args)))
                               ,call-depth-check
                               ,@body)
                          `(let ()
                             ,call-depth-check
                             ,@body))))
       (decr *call-stack-index*)
       ,(when (feature backtrace)
          '(when (<= 0 *call-stack-index*)
            ;; gc optimization: clear the now unused call-frame
            (let ((frame (array-at *call-stack* *call-stack-index*)))
              (with-instance-accessors frame <call-frame>
                (set frame.callee-designator	())
                (set frame.callee		())
                (set frame.arguments		())))))
       ;;(debug (platform/print "with-new-call-frame returning with result: ") (println __result__))
       __result__)))

(when-at-expand (feature backtrace)
  (define-function %new-call-frame (callee-designator callee args)
    (safety 3 (unless (gc/valid-maru-value? callee-designator)	(fatal "new-call-frame: encountered an untagged callee-designator")))
    (safety 3 (unless (gc/valid-maru-value? callee)		(fatal "new-call-frame: encountered an untagged callee")))
    (let ((frame (array-at *call-stack* *call-stack-index*)))
      (if frame
          (safety 3 (assert (is <call-frame> frame) "new-call-frame: found a non-<call-frame> in the *call-stack*, type: " (type-of frame)))
        (gc/let* ((new-frame (make <call-frame>)))
          (set (array-at *call-stack* *call-stack-index*) new-frame)
          (set frame new-frame)))
      (with-instance-accessors frame <call-frame>
        (set frame.callee-designator	callee-designator)
        (set frame.callee		callee)
        (set frame.arguments		args))
      frame))

  (define-function current-call-frame ()
    (when (< 0 *call-stack-index*)
      (array-at *call-stack* (- *call-stack-index* 1)))))

;; TODO an adequate API should be added and this moved to the
;; interpreter somehow. that way we would get a backtrace with much
;; better print-object behavior.  or maybe somehow just invoke the
;; interpreter for the printing of the interesting values?
(define-function print-backtrace ()
  (if-at-expand (feature backtrace)
      (let ((out *debug-output*))
        (for (i 0 *call-stack-index*)
          (platform/flush-streams) ; seems like that in case of a sigsegv it doesn't get flushed
          (let* ((call-frame	(array-at *call-stack* i))
                 (index-label	(long->string i))
                 (callee-des	(<call-frame>-callee-designator call-frame))
                 (expand-or-encode? (or (= callee-des symbol/expand)
                                        (= callee-des symbol/encode))))
            (times-do (- 3 (string-length index-label))
              (string-insert index-label 0 ?\ ))
            (print-all out term/FG-BLUE index-label term/RESET ": "
                       (<call-frame>-callee-designator call-frame)"\n")

            (unless expand-or-encode?
              (print-all out "\tcallee:\t" term/FG-GREEN
                         (<call-frame>-callee call-frame) term/RESET "\n"))

            (when (<= *error-level* 1)
              (let ((args (<call-frame>-arguments call-frame)))
                (cond
                  (expand-or-encode?
                   (print-all out "\texpr: "args"\n")
                   (print-all out "\tenv: "(<call-frame>-env call-frame)"\n"))
                  (else
                   (let ((arg-index 0))
                     (list-do arg args
                       (print-all out "\targ "(long->string arg-index)":\t"arg"\n")
                       (incr arg-index)))))))))
        ;; man exit says that it's flushed, but looks like it's not. plus there's this: https://wiki.sei.cmu.edu/confluence/display/c/FIO23-C.+Do+not+exit+with+unflushed+data+in+stdout+or+stderr
        (platform/flush-streams))
    (print-all *error-output* "print-backtrace: call-frame tracking is disabled in this build. current call depth is "*call-stack-index*"\n")))

;;;
;;; apply
;;; TODO move this into the expand-encode-eval-apply order
;;; ----------------------------------------------------------------

(define-function apply/expr (fun arguments parent-ctx)
  (verbosity 3 (debug-print "  A  "fun" "arguments" "parent-ctx))
  (let ((env	(<expr>-env fun))
        (params	(<expr>-parameters fun)))
    (gc/let* ((inner-context (context (<expr>-ctx fun) parent-ctx env)))
      (let ((locals (<context>-bindings inner-context))
            (args   arguments))
        (while (and (pair? params) (not *throw*))
          (if (pair? args)
              (let ()
                (set (array-at locals (unbox <long> (<variable>-index (get/head params))))
                     (get/head args))
                (set params	(get/tail params))
                (set args	(get/tail args)))
            (error "too few arguments for "fun": "arguments)))
        (when (and (is <variable> params) (not *throw*))
          (set (array-at locals (unbox <long> (<variable>-index params))) args)
          (set args ()))
        (when (and args (not *throw*))
          (error "too many arguments for "fun": "arguments))
        (if *throw* ()
          (gc/let* ((result ()))
            (list-do exp (<expr>-body fun)
              (set result (eval exp inner-context)))
            (when (<env>-stable env)
              (set (<context>-callee inner-context) ()))
            result))))))

(define-function apply (fun arguments ctx)
  (debug-print "apply, function "fun", arguments: "arguments)
  (with-new-call-frame (symbol/apply fun arguments)
    (let ((type (type-of fun)))
      ;; TODO use typecase
      (cond
        ((= type <expr>)
         (apply/expr fun arguments ctx))

        ((= type <target-function>)
         (let* ((code	(unbox <lower-cell> (<target-function>-program-code fun)))
                (result	(code arguments ctx)))
           (safety 3 (or (gc/valid-maru-value? result)
                         (error "<target-function> "fun" returned with something unboxed")))
           result))

        (else
         (aif (and *applicators-var*
                   (set it (maybe-object-in-variable *applicators-var* <array>))
                   (array-at it type))
             (gc/let* ((args (cons fun arguments)))
               (apply it args ctx))
           (error "cannot apply: "fun" of type: "(box <long> type)", *globals*: "*globals*", *applicators* is: "
                  (and *applicators-var* (<variable>-value *applicators-var*)))))))))

;; TODO (fn . args) and then concat-list the fixed ones to the last element
;; IOW support (apply fun arg1 arg2 rest-arg-list)
(define-vm-function (apply ()) (fn args)
  (apply fn args -ctx-))

;;;
;;; expand
;;; ----------------------------------------------------------------

(define-function maybe-form-in-env/function (env name)
  (awhen (maybe-object-in-env env name <form>)
    (<form>-function it)))

(define-function maybe-form-in-env/symbol (env name)
  (awhen (maybe-object-in-env env name <form>)
    (<form>-symbol it)))

(define-function expand-all (list env one-step?)
  (if (pair? list)
      (gc/let* ((head (expand		(get/head list) env one-step?))
                (tail (expand-all	(get/tail list) env one-step?)))
        (cons head tail))
    (expand list env one-step?)))

(define-function setter-name-for (fn-name env)
  (let ((prefix		"set-")
        (fn-name-str	(<symbol>-name fn-name)))
    (gc/let* ((setter-name-str (string (+ (string-length fn-name-str)
                                          (string-length prefix)))))
      (string-append-all setter-name-str prefix)
      (string-append-all setter-name-str fn-name-str)
      (gc/let* ((setter-name (string->symbol setter-name-str)))
        (when (maybe-object-in-env env setter-name ())
          setter-name)))))

(define-function maybe-fn-name-from-expr (expr)
  (when (pair? expr)
    (let ((fn-name (get/head expr)))
      (when (symbol? fn-name)
        fn-name))))

(define-function attempt-set-convert (place value env one-step?)
  (let ((fn-name (maybe-fn-name-from-expr place)))
    (when fn-name
      ;; it's a set form such as: (set (fn-name a b c) new-value). let's try to convert it to
      ;; (set-fn-name a b c new-value) if set-fn-name is defined.
      (awhen (setter-name-for fn-name env)
        ;; TODO? the value should be inserted as the first arg to not disrupt &rest parsing
        (gc/let* ((args (get/tail place))
                  (last (cons value ())))
          (set args (expand-all args env one-step?))
          (set args (concat-list args last))
          (cons it args))))))

(define-function expand/pair (exp env one-step? -call-frame-)
  (gc/let* ((head (expand (get/head exp) env one-step?)))
    (debug-print "expand/pair on head "head)
    (when-at-expand (feature backtrace)
      (unless (= head (get/head exp))
        (set (<call-frame>-callee		-call-frame-) head))
      (set (<call-frame>-arguments		-call-frame-) exp))
    (let (expander)
      ;; TODO use switch
      (cond
        ((= head symbol/let)
         ;; TODO use a collecting macro to simplify this
         (gc/let* ((new-bindings ()))
           (let ((bindings (cadr exp))
                 new-bindings/last)
             (list-do entry bindings
               (let (var-name)
                 (gc/let* (var-init-prog)
                   (if (pair? entry)
                       (let ()
                         (set var-name		(get/head entry))
                         (set var-init-prog	(expand-all (get/tail entry) env one-step?)))
                     (set var-name	entry)
                     (set var-init-prog	(cons () ())))
                   (when (maybe-form-in-env/symbol env var-name)
                     ;; TODO add infra for compiler warnings
                     (warn "LET binding for '"var-name"' while it also has a binding for a symbol form\n"))
                   (gc/let* ((new-entry (cons var-name var-init-prog)))
                     (set new-bindings/last (if new-bindings
                                                (put/tail new-bindings/last (cons new-entry ()))
                                              (set new-bindings (cons new-entry ())))))))))
           (gc/let* ((tmp (expand-all (cddr exp) env one-step?))) ; the body
             (set tmp (cons new-bindings tmp))
             (set tmp (cons symbol/let tmp))
             tmp)))

        ((= head symbol/quote)
         (cons symbol/quote (get/tail exp)))

        ((= head symbol/set)
         (safety 1 (assert (and (cddr exp) (not (cdddr exp))) "illegal set form: " exp))
         (debug-print "expand/set on form "exp)
         ;; try to set-transform (set (place-accessor ...) value) forms while expanding. try "more abstract" set-foo forms first,
         ;; and only recursively expand the body if they are not defined.
         ;; this setup allows defining e.g. a SET-SLOT-VALUE form to override its behavior. the old way was to first expand
         ;; the body, i.e. a (SLOT-VALUE ...) form into an (OOP-AT ...) form, and only then attempt to set-convert it to SET-OOP-AT.
         (let ((vanilla-place	(second exp)))
           (gc/let* ((value	(expand (third exp) env one-step?))
                     (converted	(attempt-set-convert vanilla-place value env one-step?)))
             (if converted
                 (if one-step?
                     converted
                   (expand converted env one-step?))
               ;; we descend here with one-step? = true, so that we can attempt the set-conversion at each step of expansion
               (gc/let* ((expanded-place (expand vanilla-place env true)))
                 (if (set converted (attempt-set-convert expanded-place value env one-step?))
                     (if one-step?
                         converted
                       (expand converted env one-step?))
                   (let ((fn-name (maybe-fn-name-from-expr expanded-place)))
                     ;; we need to "look ahead" and only attempt recursive expansion when there's any work left to do.
                     ;; otherwise the following form would lead to infinite recursion: (set (without-set-version ...) ...)
                     (set converted (list3 symbol/set expanded-place value))
                     (if (and (not one-step?)
                              fn-name
                              (or (maybe-object-in-env env fn-name <form>)
                                  (setter-name-for fn-name env)))
                         (expand converted env one-step?)
                       converted))))))))

        ((= head symbol/define)
         (safety 1 (assert (not (cdddr exp)) "illegal define form: " exp))
         (let ((name	(second exp))
               (value	(third exp)))
           (gc/let* ((expanded-value (expand value env one-step?)))
             (list3 symbol/define name expanded-value))))

        ((= head symbol/lambda)
         (let ((params	(cadr exp))
               (body	(cddr exp)))
           (gc/let* ((tmp (expand-all body env one-step?)))
             (set tmp (cons params tmp))
             (cons symbol/lambda tmp))))

        ((set expander (maybe-form-in-env/function env head))
         ;; head is a <form> found in *env* (which may hold lexically scoped forms, and i think delegates all the way up to the module's env)
         (gc/let* ((args (cons env (get/tail exp)))
                   (expansion (apply expander args ())))
           (debug-print "expand/pair, found in local env, expanded to "expansion)
           (if one-step?
               expansion
             (expand expansion env one-step?))))

        ;; TODO also handle literal <form> objects here?

        (else
         ;; head is not a <form> nor a <fixed> special form
         (gc/let* ((tail (expand-all (get/tail exp) env one-step?)))
           (cons head tail)))))))

(define-function expand/symbol (exp env one-step?)
  (debug-print "expand/symbol, exp "exp", env "env)
  (aif (maybe-form-in-env/symbol env exp)
      ;; head is a <form> found in *env* (which may hold lexically scoped forms, and i think delegates all the way up to the module's env)
      (gc/let* ((args (list2 env exp))
                (expansion (apply it args ())))
        (debug-print "expand/symbol, found in local env, expanded to "expansion)
        (if one-step?
            expansion
          (expand expansion env one-step?)))
    exp))

;; TODO that <long> for the boolean is not ok
(define-vm-function expand (exp (env <env> (<context>-env -ctx-)) (one-step? <long> false))
  (debug-print "expand, exp "exp", env "env)
  (with-new-call-frame (symbol/expand () exp)
    (set (<call-frame>-env -call-frame-) env)
    ;; TODO use typecase
    (cond
      ((pair? exp)	(expand/pair	exp env one-step? -call-frame-))
      ((symbol? exp)	(expand/symbol	exp env one-step?))
      (else
       ;; consult the *expanders* array to see if there's any custom expander for this type
       (aif (and *expanders-var*
                 (set it (maybe-object-in-variable *expanders-var* <array>))
                 (array-at it (type-of exp)))
           (gc/let* ((args (cons exp ())))
             ;; deliberate simplification: the next APPLY will record the callee and the args in the backtrace anyway
             (apply it args ()))
         exp)))))

;;;
;;; encode
;;; ----------------------------------------------------------------

(define-function encode-all (list env)
  (if (pair? list)
      (gc/let* ((head (encode		(get/head list) env))
                (tail (encode-all	(get/tail list) env)))
        (cons head tail))
    (encode list env)))

(define-function encode/pair (exp env)
  (gc/let* ((head (encode (get/head exp) env))
            (tail (get/tail exp)))
    (debug-print "encode/pair of head "head", in env "env)
    ;; TODO use switch
    (cond
      ((= head fixed-primitive-function/let)
       ;; KLUDGE? to make encode idempotent, this is how we detect that this let has already been encoded. same below.
       (unless (is <env> (first tail))
         (gc/let* ((vars	())
                   (inner-env	(environment env 0 (unbox <long> (<env>-offset env)))))
           ;; phase 1: first define the let variables into inner-env
           (let (vars/last)
             (list-do entry (first tail)
               (debug-print "encode/let visiting entry "entry)
               (let* ((var-name	(first entry))
                      (var-obj	(environment-define inner-env var-name ())))
                 (set vars/last (if vars
                                    (put/tail vars/last (cons var-obj ()))
                                  (set vars (cons var-obj ())))))))
           ;; update the offset of the parent env to "skip" the indices of our let variables
           (set (<env>-offset env) (<env>-offset inner-env))
           ;; phase 2: encode-all the init-progs and build the new bindings list
           (gc/let* (var
                     new-bindings)
             (let (new-bindings/last)
               (list-do entry (first tail)
                 (gc/let* ((init-prog	(encode-all (get/tail entry) env))
                           (new-entry	(cons (pop vars) init-prog)))
                   (set new-bindings/last (if new-bindings
                                              (put/tail new-bindings/last (cons new-entry ()))
                                            (set new-bindings (cons new-entry ())))))))
             ;; in reverse, copy the offset to the inner-env now,
             ;; because the init forms of our bindings may have
             ;; defined new bindings. this fixes eval/closures/bug/1.
             (set (<env>-offset inner-env) (<env>-offset env))
             (set tail (encode-all (cdr tail) inner-env)) ; encode the body
             (set tail (cons new-bindings tail))
             (set tail (cons inner-env tail))))))

      ((= head fixed-primitive-function/lambda)
       (let ((args (first tail)))
         (unless (is <env> args)
           ;; We're crossing a closure boundary, so increase level by
           ;; 1, and restart at offset 0.
           (gc/let* ((inner-env (environment env 1 0)))
             (while (pair? args)
               (environment-define inner-env (get/head args) ())
               (set args (get/tail args)))
             (when args
               (environment-define inner-env args ()))
             (set tail (encode-all tail inner-env))
             (set tail (cons inner-env tail))))))

      ((= head fixed-primitive-function/define)
       (unless (is <variable> (first tail))
         ;; DEFINE unconditionally defines into *globals*
         ;; TODO ponder about this... it leads to a somewhat confusing behavior.
         ;; maybe DEFINE should define locally that sometimes happens to be *globals*?
         ;; what about this: (define foo (lambda (arg) (define nested 42)))
         (let ((var (environment-define *globals* (first tail) ())))
           (set tail (encode-all (cdr tail) env))
           (set tail (cons var tail)))))

      ((= head fixed-primitive-function/set)
       (typecase (first tail)
         (<symbol>
          (let ((var (or (defined? (first tail) env)
                         (error "set: undefined variable: " (first tail)))))
            (assert (and (car tail) (not (cddr tail))) "encode: malformed SET expression: "exp)
            (set tail (encode-all (cdr tail) env))
            (set tail (cons var tail))))
         (<variable>) ; NOP, already encoded
         (else
          (error "encode/pair encountered an unexpected set form: "exp))))

      ((= head fixed-primitive-function/quote)) ; ignore quotes

      (else
       (set tail (encode-all tail env))))
    ;; return value
    (cons head tail)))

(define-function encode/symbol (sym env)
  (debug-print "encode/symbol of '"sym"', in env "env)
  (let ((var (or (defined? sym env)
                 (error "encode/symbol: failed for "sym", *globals* "*globals*", env "env))))
    (if (global-variable? var)
        (let ((val (<variable>-value var)))
          (when (or (is <form> val) ; TODO ? how can <form>s show up here, after expand?
                    (is <fixed> val))
            (return val)))
      (let* ((var-env	(<variable>-env var))
             (var-level	(unbox <long> (<env>-level var-env)))
             (env-level	(unbox <long> (<env>-level env))))
        (safety 1 (assert (<= var-level env-level)))
        (when (< var-level env-level)
          (set (<env>-stable var-env) symbol/true))))
    var))

(define-vm-function encode (exp (env <env> (<context>-env -ctx-)))
  (debug-print "encode of exp "exp", in env "env)
  (with-new-call-frame (symbol/encode () exp)
    (set (<call-frame>-env -call-frame-) env)
    (debug-print "encode is dispatching on type "(box <long> (type-of exp)))
    ;; TODO use typecase
    (cond
      ((pair? exp)	(encode/pair	exp env))
      ((symbol? exp)	(encode/symbol	exp env))
      (else
       (aif (and *encoders-var*
                 (set it (maybe-object-in-variable *encoders-var* <array>))
                 (array-at it (type-of exp)))
           (gc/let* ((args (list2 exp env)))
             ;; deliberate simplification: the next APPLY will record the callee and the args in the backtrace anyway
             (debug-print "encode/other: applying fn: "it" "args" "env)
             (apply it args ()))
         exp)))))

;;;
;;; eval
;;; ----------------------------------------------------------------

(define-vm-function (quote-literal-test ()) ()
  ;; 0541: quoted (22 3 alpha (beta gamma)) — GC 스트레스(할당마다 GC) 하 점검
  (let ((ok ()))
    (gc/let* ((a ()))
      (set gc/allocations-until-gc 1)
      (set a '(22 3 alpha (beta gamma)))
      (set gc/allocations-until-gc 131072)
      (gc/collect)
      (if (and (pair? a)
               (long? (car a))
               (pair? (cdr a))
               (long? (car (cdr a)))
               (pair? (cdr (cdr a)))
               (symbol? (car (cdr (cdr a))))
               (= (car (cdr (cdr a))) 'alpha)
               (pair? (cdr (cdr (cdr a))))
               (pair? (car (cdr (cdr (cdr a)))))
               (symbol? (car (car (cdr (cdr (cdr a))))))
               (= (car (car (cdr (cdr (cdr a))))) 'beta)
               (symbol? (car (cdr (car (cdr (cdr (cdr a)))))))
               (= (car (cdr (car (cdr (cdr (cdr a)))))) 'gamma))
          (set ok 'ok)
        ()))
    ok))

(define-vm-function (fold-literal-test ()) ()
  ;; 0542: 컴파일 시점 상수 폴딩 확인 (vm 경계 반환은 box 로 태그)
  (box <long> (+ 111 222)))

(define-vm-function (const-if-test ()) ()
  ;; 0543: 상수 비교·상수 조건 if 폴딩 확인
  (box <long> (+ (if (= 42 42) 1 0) (if (< 9 5) 10 20))))

(define-function %tail-sum (n acc)
  (if (= n 0)
      (return acc)
      (return (%tail-sum (- n 1) (+ acc n)))))

(define-vm-function (tail-sum-test ()) ()
  ;; 0550: 컴파일된 꼬리 재귀 self-call (tail 마킹)
  (box <long> (%tail-sum (+ 199999 1) 0)))

(define-function eval-all (obj ctx)
  (if *throw* ()
  (if (pair? obj)
      (gc/let* ((head (eval (get/head obj) ctx)))
        (if *throw* ()
          (gc/let* ((tail (eval-all (get/tail obj) ctx)))
            (if *throw* ()
              (cons head tail)))))
    obj)))

(define-function eval/with-call-frame (type exp ctx)
  (with-new-call-frame (() () ())
    (cond
      ((= type <pair>)
       (when-at-expand (feature backtrace)
         (set (<call-frame>-callee-designator	-call-frame-) (get/head exp))
         (set (<call-frame>-arguments		-call-frame-) (get/tail exp)))
       (gc/let* ((evaled-head (eval (get/head exp) ctx)))
         (debug-print "eval of pair, head eval'ed to "evaled-head)
         (when-at-expand (feature backtrace)
           (set (<call-frame>-callee -call-frame-) evaled-head))
	 (if (is <fixed> evaled-head)
	     (apply (<fixed>-function evaled-head) (get/tail exp) ctx)
	   (gc/let* ((args (eval-all (get/tail exp) ctx)))
             (when-at-expand (feature backtrace)
               (set (<call-frame>-arguments -call-frame-) args))
             (if *throw* () (apply evaled-head args ctx))))))
      (else
       (when-at-expand (feature backtrace)
         (set (<call-frame>-callee-designator -call-frame-) exp))
       (aif (and *evaluators-var*
                 (set it (maybe-object-in-variable *evaluators-var* <array>))
                 (array-at it type))
	   (gc/let* ((args (cons exp ())))
	     (when-at-expand (feature backtrace)
               (set (<call-frame>-callee -call-frame-) it)
               (set (<call-frame>-arguments -call-frame-) args))
	     (apply it args ctx))
         exp)))))

(define-function eval/variable (var ctx)
  (if (global-variable? var)
      (let ()
        (debug-print "eval is reading global var "var)
        (<variable>-value var))
    (let ((delta (- (unbox <long> (<env>-level (<context>-env ctx)))
		(unbox <long> (<env>-level (<variable>-env var))))))
      (debug-print "eval is reading local var "var" with delta " (box <long> delta))
      (while (< 0 delta)
	(set ctx (<context>-home ctx))
	(decr delta))
      (let* ((index (unbox <long> (<variable>-index var)))
             (value (array-at (<context>-bindings ctx) index)))
        (debug-print "eval is reading local var from context "ctx" at index "(box <long> index)", holding value "value)
	value))))

(define-function eval (exp ctx)
  (verbosity 3 (debug-print "  E  "exp" "ctx))
  (let ((type (type-of exp)))
    ;; TODO use typecase
    (cond
      ((= type <undefined>)	exp)
      ((= type <long>)		exp)
      ((= type <string>)	exp)
      ((= type <variable>)	(eval/variable exp ctx))
      ((= type <symbol>)	(error "encountered a <symbol> in eval. this shouldn't happen!"))
      (else			(eval/with-call-frame type exp ctx)))))

(define-function expand-encode-eval* (form env)
  (debug-print "expand-encode-eval for form "form)
  (gc/let* ((x form)
            (sig-ready (maybe-object-in-env *globals* (string->symbol "*sig-check-ready*") ()))
            (sigtab (maybe-object-in-env *globals* (string->symbol "*sig-table*") ())))
    (when (and sig-ready (pair? sigtab))
      (sigc-walk form () sigtab))
					(verbosity 2 (debug-print ";;; ? "x))
    (set x (expand x env false))	(verbosity 2 (debug-print ";;; expd--> "x))
    (set x (encode x env))		(verbosity 2 (debug-print ";;; encd--> "x))
    (gc/let* ((ctx (base-context () env)))
      (set x (eval   x ctx)))
					(verbosity 2 (debug-print ";;; => "x))
    (debug-print "expand-encode-eval for form "form" is returning with "x)
    x))

(define-function expand-encode-eval (form)
  (gc/let* ((env (environment *globals* 1 0)))
    (expand-encode-eval* form env)))

;;; 0544: 파일 단위 2-패스 로드 — 정의 슬롯을 먼저 등록해 전방 참조/상호 재귀 허용
(define-function %list-rev-tail (xs init)
  (gc/let* ((acc init))
    (while (pair? xs)
      (set acc (cons (car xs) acc))
      (set xs (cdr xs)))
    acc))

(define-function %read-all-forms (stream)
  (gc/let* ((acc ()) (x ()) (done ()))
    (while (not done)
      (set x (read stream))
      (if (= x +end+)
          (set done true)
        (set acc (cons x acc))))
    (%list-rev-tail acc ())))

(define-function %form-def-name (form)
  (if (and (pair? form) (pair? (cdr form)) (symbol? (car form)) (symbol? (car (cdr form))))
      (let ((h (car form)))
        (if (or (= h (string->symbol "define"))
                (= h (string->symbol "define-function"))
                (= h (string->symbol "def")))
            (car (cdr form))
          ()))
    ()))

(define-function %preregister-forms (forms)
  (while (pair? forms)
    (let ((nm (%form-def-name (car forms))))
      (if nm
          (if (not (defined? nm *globals*))
              (environment-define *globals* nm ()))))
    (set forms (cdr forms)))
  ())

(define-function expand-encode-eval-stream (stream)
  (gc/let* ((forms (%read-all-forms stream))
            (res ()))
    (%preregister-forms forms)
    (while (pair? forms)
      (set res (expand-encode-eval (car forms)))
      (set forms (cdr forms)))
    res))

(when-at-expand (feature profiler)
  ;; these are coming from profiler.c
  (define-C-function install_profiler_handler void install_profiler_handler (*))
  (define-C-function set_profiler_interval void set_profiler_interval (int))

  (define profiler/sample-counter 0)

  (define-function profiler/take-sample-at-frame (frame)
    (let* ((callee	(<call-frame>-callee frame))
           (callee-type	(type-of callee)))
      (with-forms ((incr-boxed ((place) `(set ,place (box <long> (+ 1 (unbox <long> ,place)))))))
        ;; TODO use typecase
        (cond
          ((= callee-type <expr>)
           (incr-boxed (<expr>-profiler-counter callee)))

          ((= callee-type <target-function>)
           (incr-boxed (<target-function>-profiler-counter callee)))))))

  (define-function profiler/take-sample (_)
    (debug-print "profiler is taking a sample")
    (incr profiler/sample-counter)
    (if-at-expand (feature profiler/cumulative)
        (for (i 0 *call-stack-index*)
          (profiler/take-sample-at-frame (array-at *call-stack* i)))
      (awhen (current-call-frame)
        (profiler/take-sample-at-frame it)))
    (debug-print "profiler is done taking a sample"))

  (define-function profiler/disable ()
    (set_profiler_interval 0)
    (when (< 0 profiler/sample-counter)
      (print-all *debug-output* "Profiler took "(box <long> profiler/sample-counter)" samples:\n")
      (gc/collect) ; make some room for the walk
      ;; FIXME the GC should be disabled while walking the heap
      ;; Walk the entire heap and print the profiler counters for
      ;; whichever functions we can find.
      (let ((obj (gc/first-object)))
        (while obj
          (let ((type (type-of obj))
                (name ())
                (counter ()))
            (cond
              ((= type <expr>)
               (set counter (unbox <long> (<expr>-profiler-counter obj)))
               (set name (<expr>-name obj)))
              ;; ((= type <target-function>)
              ;;  (set name (<target-function>-name obj)))
              )
            (when counter
              (if (< 0 counter)
                  (print-all *debug-output* (box <long> counter)"\t"(or name "?")"\n")
                ;;(print-all *debug-output* "!!! never called: "(or name "?")"\n")
                )))
          (set obj (gc/next-object obj)))))))
