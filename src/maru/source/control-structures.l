;;; -*- mode: lisp; coding: us-ascii -*-

;; this is very similar in effect to read-time evaluation in CL, aka #.(foo)
(define-form eval-at-expand (form)
  (eval form *env*))

(define-form if-at-expand (cond true-form . false-forms)
  (if (eval cond *env*)
      true-form
    (if (and false-forms
             (cdr false-forms))
        `(let () ,@false-forms)
      (car false-forms))))

(define-form when-at-expand (cond . true-forms)
  (if (eval cond *env*)
      (if (and true-forms
               (cdr true-forms))
          `(let ()
             ,@true-forms)
        (car true-forms))))

(define-form when (test . body)
  `(if ,test (let () ,@body)))

(define-form unless (test . body)
  `(if ,test () ,@body))

(define-form awhen (test . body)
  `(let (it)
     ;; this allows SETting IT from inside TEST
     (when (set it ,test)
       ,@body)))

(define-form aif (test true-form . false-forms)
  `(let (it)
     (set it ,test)
     (if it
         ,true-form
       ,@false-forms)))

;;; cond

(define-function %maybe-progn (prog)
  (if (cdr prog)
      (cons 'let (cons '() prog))
    (car prog)))

(define-function %cond (clauses)
  (if (pair? clauses)
      (let* ((clause (car clauses))
             (test   (car clause))
             (body   (cdr clause)))
        (if (= 'else test)
            (%maybe-progn body)
          (if (= '=> (car body)) ; scheme syntax to funcall the body
              `(let ((_ ,test))
                 (if _
                     (,(%maybe-progn (cdr body)) _)
                   ,(%cond (cdr clauses))))
            `(if ,test
                 ,(%maybe-progn body)
               ,(%cond (cdr clauses))))))))

(define-form cond clauses (%cond clauses))

;;; case

(define-function self-evaluating-value? (x) ()) ; forward

(define-function %case-test (values)
  (if (pair? values)
      (let ((value (car values)))
        ;; we need to do this so that the expansion is simple enough for the compiler
        ;; FIXME? this turns symbols into quoted, which is quite surprising on the reader's side
        (unless (self-evaluating-value? value)
          (set value `(quote ,value)))
        (cons `(= __value__ ,value)
              (%case-test (cdr values))))))

(define-function %case (clauses)
  (if (pair? clauses)
      (let* ((clause (car clauses))
             (value  (car clause))
             (body   (cdr clause)))
        (if (= 'else value)
            (%maybe-progn body)
          `(if (or ,@(%case-test (if (pair? value) value (list value))))
               ,(%maybe-progn body)
             ,(%case (cdr clauses)))))))

(define-form case (value . clauses)
  `(let ((__value__ ,value))
     ,(%case clauses)))

(define-function %typecase (clauses env)
  (when (pair? clauses)
    (let* ((clause	(expand (car clauses) env))
           (type	(car clause))
           (body	(cdr clause)))
      (if (= 'else type)
          (%maybe-progn body)
        `(if (is ,type __value__)
             (let ()
               ,@body)
           ,(%typecase (cdr clauses) env))))))

(define-form typecase (value . clauses)
  `(let ((__value__ ,value))
     ,(%typecase clauses *env*)))

(define-function %letrec-rev (xs out)
  (if (not (pair? xs)) out (%letrec-rev (cdr xs) (cons (car xs) out))))

(define-form letrec (bindings . body)
  (if (pair? bindings)
      (let ((bs bindings) (vars ()) (sets ()))
        (while (pair? bs)
          (if (pair? (car bs))
              (if (pair? (cdr (car bs)))
                  (let ()
                    (set vars (cons (list (car (car bs)) ()) vars))
                    (set sets (cons (list 'set (car (car bs)) (cadr (car bs))) sets))
                    (set bs (cdr bs)))
                  (error "letrec: malformed binding " (car bs)))
              (error "letrec: malformed binding " (car bs))))
        (if bs (error "letrec: malformed bindings " bindings)
            `(let ,(%letrec-rev vars ())
               ,@(%letrec-rev sets ())
               (let () ,@body))))
      (if bindings
          (error "letrec: malformed bindings " bindings)
          `(let () ,@body))))
