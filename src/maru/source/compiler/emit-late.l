;;; -*- mode: lisp; coding: us-ascii -*-
;;; 0532 Stage 1 파일럿: <selector> compile-definition 을 ADT(smeth) + match-case + Arc 로 재구현.

(defdata SMETH (smeth impl sid host))

(define-function smeth-impl (r)
  (match-data SMETH r ((smeth Impl Sid Host) Impl)))

(define-function smeth-sid (r)
  (match-data SMETH r ((smeth Impl Sid Host) Sid)))

(define-function smeth-host (r)
  (match-data SMETH r ((smeth Impl Sid Host) Host)))

(define-function sel-rev (xs acc)
  (if (not (pair? xs)) acc (sel-rev (cdr xs) (cons (car xs) acc))))

(define-method compile-definition (slave-value <selector>) (name -c-)
  (let ((target-env		(slave-value *globals*))
        (methods		(eval-in-slave `(<selector>-methods ,self)))
        (target-methods		(array))
        (dispatch-table-name	(concat-symbols name '.method-table))
        (parameters		())
        (index-min		())
        (index-max		0)
        (rows			()))
    ;; 1) 메서드 수집 (ADT 값 (smeth impl sid))
    (for (i 0 (array-length methods))
      (let ((impl-fn (array-at methods i)))
        (awhen impl-fn
          (let ((sid (eval-in-slave `(<type>-slave-id ,(type-object-for-id i)))))
            (set rows (cons (list 'smeth impl-fn sid i) rows))))))
    ;; 2) 행 처리: ADT 접근자(match-data) + Shen match-case 로 목적지 분해
    (let ((cur (sel-rev rows ())))
      (while (pair? cur)
        (let ((row (car cur)))
          (match-case row
            ((smeth _ _ _) ->
              (let ((Impl (smeth-impl row)) (Sid (smeth-sid row)) (Host (smeth-host row)))
                (emit-comment 2 "<selector> method for "name", type id "Sid" (in host: "Host"), parameters: "(<expr>-parameters Impl))
                (if index-min () (set index-min Sid))
                (set index-max Sid)
                (let ((pp (<expr>-parameters Impl)))
                  (if parameters
                      (assert (= (list-length parameters) (list-length pp))
                              "unsupported: <selector> "name" has specializations with varying number of parameters")
                    (let ()
                      (set parameters (map (lambda (v) (<variable>-name v)) pp))
                      (assert (= (first parameters) 'self)))))
                (set (array-at target-methods (- Sid index-min)) Impl)))
            (_ -> ())))
        (set cur (cdr cur))))
    ;; 3) 디스패치 테이블 정의/방출
    (emit-comment 1 "<selector> dispatch table for '"name"', from "index-min", to "index-max)
    (environment-define target-env dispatch-table-name target-methods)
    (compile-definition target-methods dispatch-table-name -c-)
    ;; 4) selector 스텁
    (emit-comment 1 "<selector> stub for "name)
    (let ((stub	(eval-in-target
                 `(,lambda ,parameters
                    (let ((type (type-of self)))
                      (safety 1
                        (unless (and (<= ,index-min type)
                                     (<= type ,index-max))
                          ;; TODO ideally this should use the default handler provided at DEFINE-SELECTOR
                          (error "selector '",(symbol->string name)"' has no method for type " (box <long> type))))
                      ((oop-at (address-of ,dispatch-table-name) (- type ,index-min)) ,@parameters))))))
      (compile-definition stub name -c-))))
