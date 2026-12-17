;;; -*- mode: lisp; coding: us-ascii -*-
;;; 0533 Stage 2 슬라이스: let* 디스트럭처링 확장기를 ADT + Arc 로 재구현.
;;; (boot 체인에서 해석 실행되는 확장기 코드)

(defdata LBIND (lb-plain name value) (lb-destr pat value))

(define-function %let*class (entry)
  (let ((v (car entry)) (r (cdr entry)))
    (if (pair? v)
        (list (string->symbol "lb-destr") v r)
        (list (string->symbol "lb-plain") v r))))

(define-function %let*getters (vars getter rest)
  (if (pair? vars)
      (cons (list (car vars) (list 'car getter))
            (%let*getters (cdr vars) (list 'cdr getter) rest))
    (if (symbol? vars)
        (cons (list vars getter) rest)
      rest)))

(define-function %let*unpack (vars val rest)
    (cons (cons '_%let_values_ val)
          (%let*getters vars '_%let_values_ rest)))

(define-function %let*bindings (bindings)
  (awhen (pair? bindings)
    (let ((entry (car bindings)))
      (unless (pair? entry)
        (set entry (list entry)))
      (match-data LBIND (%let*class entry)
        ((lb-plain Name Value)
         (cons (cons Name Value) (%let*bindings (cdr bindings))))
        ((lb-destr Pat Value)
         (%let*unpack Pat Value (%let*bindings (cdr bindings))))))))

(define-function %let* (bindings body)
  (if (pair? (cdr bindings))
      `(let (,(car bindings)) ,(%let* (cdr bindings) body))
    `(let ,bindings ,@body)))

(define-form let* bindings-body
  (%let* (%let*bindings (car bindings-body)) (cdr bindings-body)))
