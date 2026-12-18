;;; arena.l — maru v0.0002: opaque packed arenas (SoA typed grids/structs).
;;; Typed loads/stores operate directly on <memory-block> opaque bytes via native
;;; primitives; no per-cell heap object is allocated.

(define *packed-schemas* ())

(define-function packed-find (name xs)
  (let ((cur xs) (hit ()))
    (while (and (pair? cur) (not hit))
      (if (equal name (car (car cur))) (set hit (car cur)))
      (set cur (cdr cur)))
    hit))

(define-function packed-type-width (t)
  (if (equal t 'i8) 1
    (if (equal t 'i16) 2
      (if (equal t 'i32) 4
        (if (equal t 'i64) 8
          (if (equal t 'q16) 4
            (if (equal t 'bit) 1
              (error "packed: unknown field type " t))))))))

(define-function packed-rev (xs out)
  (if (not (pair? xs)) out (packed-rev (cdr xs) (cons (car xs) out))))

(define-function packed-layout (fields offset out)
  (if (not (pair? fields)) (list out offset)
    (let* ((f (car fields))
           (fname (car f))
           (ftype (car (cdr f)))
           (width (packed-type-width ftype)))
      (packed-layout (cdr fields) (+ offset width)
                     (cons (list fname offset width ftype) out)))))

(define-function packed-register (name fields)
  (let* ((r (packed-layout fields 0 ()))
         (rev-out (car r))
         (stride (car (cdr r)))
         (layout (packed-rev rev-out ())))
    (set *packed-schemas*
         (cons (list name stride layout) *packed-schemas*))
    (list name stride layout)))

(define-function packed-schema (name)
  (let ((hit (packed-find name *packed-schemas*)))
    (if (pair? hit) hit (error "packed: unknown schema " name))))

(define-function packed-field-info (schema field)
  (let* ((s (packed-schema schema))
         (layout (car (cdr (cdr s))))
         (cur layout)
         (hit ()))
    (while (and (pair? cur) (not hit))
      (if (equal field (car (car cur))) (set hit (car cur)))
      (set cur (cdr cur)))
    (if (pair? hit) hit (error "packed: unknown field " field " in " schema))))

(define-function packed-schema-stride (name)
  (car (cdr (packed-schema name))))

(define-function packed-schema-hash (name)
  (let* ((s (packed-schema name))
         (layout (car (cdr (cdr s))))
         (cur layout)
         (h 2166136261))
    (while (pair? cur)
      (let* ((f (car cur))
             (nm (car f))
             (ss (symbol->string nm))
             (i 0)
             (n (string-length ss)))
        (while (< i n)
          (set h (bitwise-xor h (string-at ss i)))
          (set h (bitwise-and (* h 16777619) 4294967295))
          (set i (+ i 1))))
      (set cur (cdr cur)))
    h))

(define-function packed-read (mb off width)
  (mb-typed-load mb off width))

(define-function packed-write (mb off width val)
  (mb-typed-store mb off width val))

(define-function packed-q16-mul (a b) (mb-q16-mul a b))
(define-function packed-q16-div (a b) (mb-q16-div a b))
(define-function q16-from-int (n) (* n 65536))
(define-function q16-to-int (x) (/ x 65536))

(define-function packed-struct-make (schema)
  (let ((stride (packed-schema-stride schema)))
    (list 'packed-struct schema (memory-block stride))))

(define-function packed-struct-mb (o) (car (cdr (cdr o))))

(define-function packed-struct-ref (o field)
  (let* ((schema (car (cdr o)))
         (mb (packed-struct-mb o))
         (fi (packed-field-info schema field)))
    (packed-read mb (car (cdr fi)) (car (cdr (cdr fi))))))

(define-function packed-struct-set! (o field val)
  (let* ((schema (car (cdr o)))
         (mb (packed-struct-mb o))
         (fi (packed-field-info schema field)))
    (packed-write mb (car (cdr fi)) (car (cdr (cdr fi))) val))
  val)

(define-function packed-grid-new (schema w h d)
  (let* ((stride (packed-schema-stride schema))
         (total (* stride (* w (* h d))))
         (mb (memory-block total)))
    (mb-zero mb 0 total)
    (list 'packed-grid schema w h d stride total 0 mb)))

(define-function packed-grid? (g)
  (if (pair? g) (equal (car g) 'packed-grid) false))

(define-function packed-nth (xs n)
  (if (= n 0) (car xs) (packed-nth (cdr xs) (- n 1))))

(define-function packed-grid-schema (g) (packed-nth g 1))
(define-function packed-grid-w (g) (packed-nth g 2))
(define-function packed-grid-h (g) (packed-nth g 3))
(define-function packed-grid-d (g) (packed-nth g 4))
(define-function packed-grid-stride (g) (packed-nth g 5))
(define-function packed-grid-total (g) (packed-nth g 6))
(define-function packed-grid-base (g) (packed-nth g 7))
(define-function packed-grid-mb (g) (packed-nth g 8))
(define-function packed-grid-n (g) (* (packed-grid-w g) (* (packed-grid-h g) (packed-grid-d g))))

(define-function packed-grid-index (g x y z)
  (+ x (* (packed-grid-w g) (+ y (* (packed-grid-h g) z)))))

(define-function packed-grid-byte-offset (g x y z field)
  (let* ((fi (packed-field-info (packed-grid-schema g) field))
         (idx (packed-grid-index g x y z)))
    (list (+ (packed-grid-base g) (* idx (packed-grid-stride g)) (car (cdr fi)))
          (car (cdr (cdr fi)))
          fi)))

(define-function packed-grid-ref (g x y z field)
  (let* ((bo (packed-grid-byte-offset g x y z field)))
    (packed-read (packed-grid-mb g) (car bo) (car (cdr bo)))))

(define-function packed-grid-set! (g x y z field val)
  (let* ((bo (packed-grid-byte-offset g x y z field)))
    (packed-write (packed-grid-mb g) (car bo) (car (cdr bo)) val))
  val)

(define-function packed-grid-field-offset (g field)
  (car (cdr (packed-field-info (packed-grid-schema g) field))))

(define-function packed-grid-dot (g field-a field-b)
  (mb-grid-dot-q16 (packed-grid-mb g) (packed-grid-n g) (packed-grid-stride g)
                   (packed-grid-field-offset g field-a)
                   (packed-grid-field-offset g field-b)
                   (packed-grid-base g)))

(define-function packed-grid-add! (g field delta)
  (mb-grid-add-q16 (packed-grid-mb g) (packed-grid-n g) (packed-grid-stride g)
                   (packed-grid-field-offset g field) delta (packed-grid-base g)))

(define-function packed-grid-sum (g field)
  (mb-grid-sum-q16 (packed-grid-mb g) (packed-grid-n g) (packed-grid-stride g)
                   (packed-grid-field-offset g field) (packed-grid-base g)))

(define-function packed-grid-fill! (g field val)
  (mb-grid-fill32 (packed-grid-mb g) (packed-grid-n g) (packed-grid-stride g)
                  (packed-grid-field-offset g field) val (packed-grid-base g)))

(define-function packed-grid-collect-active! (g field bs-mb)
  (mb-grid-collect-active (packed-grid-mb g) (packed-grid-n g) (packed-grid-stride g)
                          (packed-grid-field-offset g field) (packed-grid-base g) bs-mb))

(define-form define-packed-struct (name fields)
  (packed-register name fields)
  (let ((new (concat-symbols name '-new))
        (ref (concat-symbols name '-ref))
        (setf (concat-symbols name '-set!)))
    `(let ()
       (define-function ,new () (packed-struct-make ',name))
       (define-function ,ref (o field) (packed-struct-ref o field))
       (define-function ,setf (o field val) (packed-struct-set! o field val)))))

(define-form define-packed-grid (name fields)
  (packed-register name fields)
  (let ((new (concat-symbols name '-new))
        (ref (concat-symbols name '-ref))
        (setf (concat-symbols name '-set!))
        (dot (concat-symbols name '-dot))
        (add (concat-symbols name '-add!))
        (sum (concat-symbols name '-sum))
        (fill (concat-symbols name '-fill!))
        (idx (concat-symbols name '-index))
        (nn (concat-symbols name '-n)))
    `(let ()
       (define-function ,new (w h d) (packed-grid-new ',name w h d))
       (define-function ,ref (g x y z field) (packed-grid-ref g x y z field))
       (define-function ,setf (g x y z field val) (packed-grid-set! g x y z field val))
       (define-function ,dot (g fa fb) (packed-grid-dot g fa fb))
       (define-function ,add (g field delta) (packed-grid-add! g field delta))
       (define-function ,sum (g field) (packed-grid-sum g field))
       (define-function ,fill (g field val) (packed-grid-fill! g field val))
       (define-function ,idx (g x y z) (packed-grid-index g x y z))
       (define-function ,nn (g) (packed-grid-n g)))))
