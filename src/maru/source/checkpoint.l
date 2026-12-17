;;; checkpoint.l — maru v0.0002: atomic binary checkpoint for packed grids/arenas.
;;; Header: 10 little-endian i64 words (80 bytes):
;;;   [magic, version, width, height, depth, schema-hash, kernel-count,
;;;    payload-bytes, checksum(FNV-1a of payload), reserved]
;;; Layout: 80-byte header + payload bytes. Save writes <path>.tmp, fsync, rename.

(define-constant checkpoint-magic 1296198741) ; 0x4D415255
(define-constant checkpoint-version 1)
(define-constant checkpoint-header-bytes 80)

(define-function checkpoint-word? (b w) (>= w 0))
(define-function checkpoint-read-word (mb i) (mb-typed-load mb (* i 8) 8))
(define-function checkpoint-write-word (mb i v) (mb-typed-store mb (* i 8) 8 v))

(define-function checkpoint-save (path width height depth schema-hash kernel-count
                                      mb base payload-bytes)
  (let* ((total (+ checkpoint-header-bytes payload-bytes))
         (dst (memory-block total)))
    (mb-copy-range dst checkpoint-header-bytes mb base payload-bytes)
    (checkpoint-write-word dst 0 checkpoint-magic)
    (checkpoint-write-word dst 1 checkpoint-version)
    (checkpoint-write-word dst 2 width)
    (checkpoint-write-word dst 3 height)
    (checkpoint-write-word dst 4 depth)
    (checkpoint-write-word dst 5 schema-hash)
    (checkpoint-write-word dst 6 kernel-count)
    (checkpoint-write-word dst 7 payload-bytes)
    (checkpoint-write-word dst 8 (mb-fnv1a dst checkpoint-header-bytes payload-bytes))
    (checkpoint-write-word dst 9 0)
    (let* ((tmp (concat-strings path ".tmp"))
           (rc (cp-file-write path tmp dst 0 total)))
      (if (= rc 1) 1 (error "checkpoint-save failed rc=" rc " path=" path)))))

(define-function checkpoint-load (path)
  (let ((size (cp-file-size path)))
    (if (< size checkpoint-header-bytes)
        (list 'error 'too-small size)
      (let* ((mb (memory-block size))
             (got (cp-file-read path mb 0 size)))
        (if (!= got size)
            (list 'error 'short-read got)
          (let* ((magic (checkpoint-read-word mb 0))
                 (ver (checkpoint-read-word mb 1))
                 (w (checkpoint-read-word mb 2))
                 (h (checkpoint-read-word mb 3))
                 (d (checkpoint-read-word mb 4))
                 (sh (checkpoint-read-word mb 5))
                 (kc (checkpoint-read-word mb 6))
                 (pb (checkpoint-read-word mb 7))
                 (cs (checkpoint-read-word mb 8))
                 (actual-cs (mb-fnv1a mb checkpoint-header-bytes pb)))
            (cond
              ((!= magic checkpoint-magic) (list 'error 'bad-magic magic))
              ((!= ver checkpoint-version) (list 'error 'bad-version ver))
              ((< w 1) (list 'error 'bad-width w))
              ((< h 1) (list 'error 'bad-height h))
              ((< d 1) (list 'error 'bad-depth d))
              ((< pb 0) (list 'error 'bad-size pb))
              ((!= (+ checkpoint-header-bytes pb) size) (list 'error 'size-mismatch pb size))
              ((!= cs actual-cs) (list 'error 'bad-checksum cs actual-cs))
              (else (list 'ok w h d sh kc pb mb checkpoint-header-bytes)))))))))

(define-function packed-grid-save (path g)
  (checkpoint-save path
                   (packed-grid-w g) (packed-grid-h g) (packed-grid-d g)
                   (packed-schema-hash (packed-grid-schema g))
                   0
                   (packed-grid-mb g) (packed-grid-base g)
                   (packed-grid-total g)))

(define-function packed-grid-load (schema path)
  (let ((r (checkpoint-load path)))
    (if (not (equal (car r) 'ok))
        r
      (let* ((w (car (cdr r)))
             (h (car (cdr (cdr r))))
             (d (car (cdr (cdr (cdr r)))))
             (sh (car (cdr (cdr (cdr (cdr r))))))
             (pb (car (cdr (cdr (cdr (cdr (cdr (cdr r))))))))
             (mb (car (cdr (cdr (cdr (cdr (cdr (cdr (cdr r)))))))))
             (base (car (cdr (cdr (cdr (cdr (cdr (cdr (cdr (cdr r))))))))))
             (stride (packed-schema-stride schema)))
        (if (!= sh (packed-schema-hash schema))
            (list 'error 'schema-mismatch sh (packed-schema-hash schema))
          (let ((need (* stride (* w (* h d)))))
            (if (!= pb need)
                (list 'error 'payload-size pb need)
              (list 'packed-grid schema w h d stride need base mb))))))))
