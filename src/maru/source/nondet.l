;;; nondet.l — maru v0.0002: Undo Trail, lazy choice streams, best-first / beam executor.

;;; ---- small list helpers (standalone core has no append/length) ----
(define-function nd-len (xs)
  (let ((n 0)) (while (pair? xs) (set n (+ n 1)) (set xs (cdr xs))) n))

(define-function nd-append1 (xs x)
  (if (not (pair? xs)) (list x)
      (cons (car xs) (nd-append1 (cdr xs) x))))

(define-function nd-rev (xs out)
  (if (not (pair? xs)) out (nd-rev (cdr xs) (cons (car xs) out))))

;;; ---- Undo trail: records only modified packed bytes (O(delta) rollback) ----
(define *trail* ())
(define *trail-depth* 0)

(define-function trail-mark () *trail-depth*)
(define-function trail-depth () *trail-depth*)
(define-function trail-count () *trail-depth*)

(define-function trail-set! (mb off width val)
  (let ((old (mb-typed-load mb off width)))
    (set *trail* (cons (list mb off width old) *trail*))
    (set *trail-depth* (+ *trail-depth* 1))
    (mb-typed-store mb off width val)
    val))

(define-function trail-rollback (mark)
  (while (> *trail-depth* mark)
    (let ((e (car *trail*)))
      (mb-typed-store (car e) (car (cdr e)) (car (cdr (cdr e))) (car (cdr (cdr (cdr e)))))
      (set *trail* (cdr *trail*))
      (set *trail-depth* (- *trail-depth* 1))))
  ())

(define-function trail-commit (mark)
  (while (> *trail-depth* mark)
    (set *trail* (cdr *trail*))
    (set *trail-depth* (- *trail-depth* 1)))
  ())

(define-function trail-clear! () (trail-commit 0))

(define-function trail-grid-set! (g x y z field val)
  (let ((bo (packed-grid-byte-offset g x y z field)))
    (trail-set! (packed-grid-mb g) (car bo) (car (cdr bo)) val)))

(define-form with-branch body
  (let ((m (uvar-of "trail-mark")))
    `(let ((,m (trail-mark)))
       (onerr (let () (trail-rollback ,m) (error-throw))
              (let () ,@body)))))

;;; ---- lazy choice stream: () or (value . thunk) ----
(define-function choice-empty () ())

(define-function choice-of-list (xs)
  (if (not (pair? xs)) ()
      (cons (car xs) (lambda () (choice-of-list (cdr xs))))))

(define-function choice-of-range (lo hi)
  (if (not (< lo hi)) ()
      (cons lo (lambda () (choice-of-range (+ lo 1) hi)))))

(define-function choice-take (n s)
  (if (<= n 0) ()
    (if (not (pair? s)) ()
      (if (= n 1)
          (cons (car s) ())
        (cons (car s) (choice-take (- n 1) ((cdr s))))))))

(define-function choice-map (f s)
  (if (not (pair? s)) ()
      (cons (f (car s)) (lambda () (choice-map f ((cdr s)))))))

(define-function choice-filter (p s)
  (if (not (pair? s)) ()
    (if (p (car s))
        (cons (car s) (lambda () (choice-filter p ((cdr s)))))
      (choice-filter p ((cdr s))))))

(define-function choice-append (s1 s2)
  (if (not (pair? s1)) s2
      (cons (car s1) (lambda () (choice-append ((cdr s1)) s2)))))

(define-function choice-append-lazy (s1 s2-thunk)
  (if (not (pair? s1)) (s2-thunk)
      (cons (car s1) (lambda () (choice-append-lazy ((cdr s1)) s2-thunk)))))

(define-function choice-bind (s f)
  (if (not (pair? s)) ()
      (choice-append-lazy (f (car s)) (lambda () (choice-bind ((cdr s)) f)))))

;;; ---- sorted priority frontier: entries are (score . node), descending ----
(define-function bf-insert (item frontier)
  (if (not (pair? frontier)) (list item)
    (if (> (car item) (car (car frontier)))
        (cons item frontier)
      (cons (car frontier) (bf-insert item (cdr frontier))))))

(define-function bf-merge (a b)
  (cond
    ((not (pair? a)) b)
    ((not (pair? b)) a)
    ((> (car (car a)) (car (car b)))
     (cons (car a) (bf-merge (cdr a) b)))
    (else
     (cons (car b) (bf-merge a (cdr b))))))

(define-function bf-children-sorted (children score)
  (let ((cur children) (out ()))
    (while (pair? cur)
      (set out (bf-insert (cons (score (car cur)) (car cur)) out))
      (set cur (cdr cur)))
    out))

;;; best-first: expand(node)->list, score(node)->number, accept?(node)->bool.
;;; Returns (results expansions); only expanded nodes are counted/generated.
(define-function best-first (start expand score accept? max-results max-expansions)
  (let ((frontier (list (cons (score start) start)))
        (results ())
        (expansions 0)
        (limited false))
    (while (and (pair? frontier)
                (< (nd-len results) max-results)
                (not limited))
      (let* ((entry (car frontier))
             (node (cdr entry)))
        (set frontier (cdr frontier))
        (if (accept? node)
            (set results (nd-append1 results node))
          (if (>= expansions max-expansions)
              (set limited true)
            (let ()
              (set expansions (+ expansions 1))
              (set frontier (bf-merge frontier (bf-children-sorted
                                                   (expand node) score))))))))
    (list results expansions)))

;;; bounded top-K beam over a lazy/finite stream: evaluate nodes and keep K best
(define-function beam-insert (scored k out)
  (let ((res ()) (cur out) (placed false))
    (while (and (pair? cur) (< (nd-len res) k))
      (if (and (not placed) (> (car scored) (car (car cur))))
          (let ()
            (set res (nd-append1 res scored))
            (set placed true)))
      (if (< (nd-len res) k)
          (set res (nd-append1 res (car cur))))
      (set cur (cdr cur)))
    (if (and (not placed) (< (nd-len res) k))
        (set res (nd-append1 res scored)))
    res))

(define-function nd-take (n xs)
  (if (or (<= n 0) (not (pair? xs))) ()
      (cons (car xs) (nd-take (- n 1) (cdr xs)))))

(define-function choice-top-k (k s score)
  (let ((out ()) (cur s) (evaluated 0))
    (while (pair? cur)
      (set evaluated (+ evaluated 1))
      (set out (beam-insert (cons (score (car cur)) (car cur)) k out))
      (set cur ((cdr cur))))
    (list out evaluated)))
