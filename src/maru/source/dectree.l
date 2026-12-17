;;; dectree.l — maru v0.0002: balanced decision-tree dispatch for symbol-tag patterns.
;;; (match-dt EXPR (tag body...) ... (tag body...) ... )
;;; Tags are literal symbols (optionally one `_` fallback). The expansion sorts tags and
;;; emits a balanced binary tree using string-compare on the tag name, depth O(log n).

(define-function dt-str< (a b) (< (string-compare (symbol->string a) (symbol->string b)) 0))

(define-function dt-insert (x xs)
  (if (not (pair? xs)) (list x)
    (if (dt-str< x (car xs))
        (cons x xs)
      (cons (car xs) (dt-insert x (cdr xs))))))

(define-function dt-sort (xs)
  (let ((cur xs) (out ()))
    (while (pair? cur)
      (set out (dt-insert (car cur) out))
      (set cur (cdr cur)))
    out))

(define-function dt-nth (xs n)
  (if (= n 0) (car xs) (dt-nth (cdr xs) (- n 1))))

(define-function dt-take (xs n)
  (if (or (<= n 0) (not (pair? xs))) ()
      (cons (car xs) (dt-take (cdr xs) (- n 1)))))

(define-function dt-drop (xs n)
  (if (or (<= n 0) (not (pair? xs))) xs
      (dt-drop (cdr xs) (- n 1))))

(define-function dt-len (xs)
  (let ((n 0)) (while (pair? xs) (set n (+ n 1)) (set xs (cdr xs))) n))

(define-function dt-find-tag (tag clauses)
  (let ((cur clauses) (hit ()))
    (while (and (pair? cur) (not hit))
      (if (equal tag (car (car cur))) (set hit (car cur)))
      (set cur (cdr cur)))
    hit))

(define-function dt-build (name sorted clauses fallback)
  (let ((n (dt-len sorted)))
    (if (= n 0)
        fallback
      (let* ((mid (/ n 2))
             (pivot (dt-nth sorted mid))
             (left-tags (dt-take sorted mid))
             (right-tags (dt-drop sorted (+ mid 1)))
             (var (uvar-of "dtcmp"))
             (lit (symbol->string pivot))
             (cl (dt-find-tag pivot clauses))
             (body (if (pair? cl) (cdr cl) (list `(error "match-dt: missing clause" )))))
        `(let ((,var (string-compare ,name ,lit)))
           (if (< ,var 0)
               ,(dt-build name left-tags clauses fallback)
               (if (= ,var 0)
                   (let () ,@body)
                   ,(dt-build name right-tags clauses fallback))))))))

(define-form match-dt (expr . clauses)
  (if (not (pair? clauses)) (error "match-dt: missing clauses"))
  (let ((cur clauses) (tags ()) (fallback ()) (bad ()))
    (while (pair? cur)
      (let ((cl (car cur)))
        (if (not (and (pair? cl) (symbol? (car cl))))
            (set bad true)
          (if (equal (car cl) '_)
              (set fallback (cons 'let (cons () (cdr cl))))
            (set tags (cons (car cl) tags)))))
      (set cur (cdr cur)))
    (if bad (error "match-dt: malformed clause"))
    (let ((sorted (dt-sort tags))
          (nm (uvar-of "dtname")))
      `(let ((,nm (symbol->string ,expr)))
         ,(dt-build nm sorted clauses
                    (if (pair? fallback) fallback
                        `(error "match-dt: no matching tag")))))))
