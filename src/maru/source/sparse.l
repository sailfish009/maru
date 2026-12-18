;;; sparse.l — maru v0.0002: opaque bitset and open-addressing integer hash table.

;;; ---- bitset (memory-block backed, 1 bit per bit index) ----
(define-function bitset-new (nbits)
  (let ((nbytes (/ (+ nbits 7) 8)))
    (if (< nbytes 1) (set nbytes 1))
    (let ((mb (memory-block nbytes)))
      (mb-zero mb 0 nbytes)
      (list 'bitset nbits mb))))

(define-function bitset-bits (b) (car (cdr b)))
(define-function bitset-mb (b) (car (cdr (cdr b))))

(define-function bitset-set! (b i)
  (bitset-raw-set (bitset-mb b) i))

(define-function bitset-clear! (b i)
  (bitset-raw-clear (bitset-mb b) i))

(define-function bitset-test (b i)
  (= 1 (bitset-raw-test (bitset-mb b) i)))

(define-function bitset-count (b)
  (bitset-raw-count (bitset-mb b) (bitset-bits b)))

(define-function bitset-first (b)
  (bitset-raw-first (bitset-mb b) (bitset-bits b)))

(define-function bitset-next (b after)
  (bitset-raw-next (bitset-mb b) (bitset-bits b) (+ after 1)))

;;; ---- open-addressing integer hash table (capacity power of two) ----
(define-function hash-next-pow2 (n)
  (let ((c 8))
    (while (< c n) (set c (* c 2)))
    c))

(define-function hash-new (expected)
  (let* ((cap (hash-next-pow2 (if (< expected 4) 4 expected)))
         (bytes (* cap 24))
         (mb (memory-block bytes)))
    (hash-raw-init mb cap)
    (list 'intex-hash cap mb)))

(define-function hash-cap (h) (car (cdr h)))
(define-function hash-mb (h) (car (cdr (cdr h))))

(define-function hash-put! (h key val)
  (let ((slot (hash-raw-put (hash-mb h) (hash-cap h) key val)))
    (if (< slot 1) (error "hash-put!: table full")
        (begin (mb-typed-store (hash-mb h) (+ (* (- slot 1) 24) 16) 8 val)
               val))))

(define-function hash-get (h key)
  (let ((slot (hash-raw-find (hash-mb h) (hash-cap h) key)))
    (if (< slot 1) ()
      (let ((val (mb-typed-load (hash-mb h) (+ (* (- slot 1) 24) 16) 8)))
        (list 'found val)))))

(define-function hash-has? (h key)
  (not (< (hash-raw-find (hash-mb h) (hash-cap h) key) 1)))

(define-function hash-del! (h key)
  (= 1 (hash-raw-del (hash-mb h) (hash-cap h) key)))

(define-function hash-count (h)
  (hash-raw-count (hash-mb h) (hash-cap h)))
