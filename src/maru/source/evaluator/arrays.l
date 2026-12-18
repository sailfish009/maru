;;; -*- mode: lisp; coding: us-ascii -*-

;; TODO this has no proper bounds checking. decide whether it's really a good idea to just return nil when index is out of range
(define-form define-vector-accessors (type-name basename elements-are-pointers? accessor copier mover element-size-in-bytes)
  ;; TODO this assert itself is broken, probably due to some peciuliarity of define-form/target
  ;;(assert (or (not elements-are-pointers?) (= element-size-in-bytes target/cell-size/bytes)))
  (let ((setter-name (concat-symbols 'set- basename 'at))
        (getter-name (concat-symbol basename 'at))
        (length-name (concat-symbol basename 'length))
        (append-name (concat-symbol basename 'append))
        (insert-name (concat-symbol basename 'insert))
        (zeroed-name (concat-symbol basename 'ensure-zero-terminated)))
    `(let ()

       (define-function ,length-name (obj)
         (unbox <long> (slot-value ,type-name size obj)))

       (define-function ,getter-name (obj idx)
         (safety 2 (unless (and (is ,type-name obj) (<= 0 idx)) (fatal (string ,(symbol->string getter-name)) ": called with object of type" (type-of obj) ", index " idx)))
         (let ((elements (slot-value ,type-name elements obj))
               (size     (,length-name obj)))
           (and (< idx size)
                (,accessor elements idx))))

       (define-function ,setter-name (obj idx val)
         (safety 2 (or (and (is ,type-name obj) (<= 0 idx)) (fatal (string ,(symbol->string setter-name)) ": called with object of type " (type-of obj) ", index " idx)))
         (let* ((elements	(slot-value ,type-name elements obj))
                (size		(,length-name obj))
                (capacity	(if elements
                                    (/ (gc/object-size elements)
                                       ,element-size-in-bytes)
                                  0)))
           (unless (< idx capacity)
             (when (= 0 capacity)
               (set capacity 4)) ; start from a reasonably not-small number
             (while (not (< idx capacity))
               (set capacity (* capacity 2)))
             (gc/let* ((new-elements (,@(if elements-are-pointers? '(allocate <data>) '(allocate-data))
                                        (* capacity ,element-size-in-bytes)))) ; note: gc/protect is not strictly necessary here, because we store it before any new allocation
               (,copier elements new-elements size)
               (set elements (set (slot-value ,type-name elements obj) new-elements))))
           (when (<= size idx)
             ;; record the largest ever written index + 1 (aka size) in the size slot
             (set (slot-value ,type-name size obj) (box <long> (+ 1 idx))))
           (set (,accessor elements idx) val)))

       (define-function ,append-name (obj val)
         (,setter-name obj (,length-name obj) val))

       (define-function ,insert-name (obj idx value)
         (safety 2 (or (and (is ,type-name obj) (<= 0 idx)) (fatal (string ,(symbol->string insert-name)) ": called with object of type " (type-of obj) ", index " idx)))
         (let ((size (,length-name obj)))
           (when (< idx size)
             ;; TODO how about insering far out into the new territory?
             (,append-name obj 0)    ; ensure that we have enough room, and that the size slot gets updated
             (when (< idx size)
               (let* ((elements	(slot-value ,type-name elements obj))
                      (src	(+ elements (* idx ,element-size-in-bytes)))
                      (dest	(+ src ,element-size-in-bytes)))
                 (,mover src dest (- size idx))))))
         (,setter-name obj idx value))

       (define-function ,zeroed-name (obj)
         (safety 2 (or (is ,type-name obj) (fatal (string ,(symbol->string zeroed-name)) ": called with object of type " (type-of obj))))
         (if (gc/read-only-object? obj)
             (safety 3 (or (and (is ,type-name obj) (not (,getter-name obj (,length-name obj)))) (fatal (string ,(symbol->string zeroed-name)) ": an ensure-zero-terminated function was called on a read-only object that is not zero terminated")))
           (let ((size (,length-name obj)))
             (,setter-name obj size 0)
             ;; reset back the length
             (set (slot-value ,type-name size obj) (box <long> size))))
         obj))))

(define-vector-accessors <array>	array-		true	oop-at		copy-oops	platform/move-oops	target/cell-size/bytes)
(define-vector-accessors <string>	string-		()	byte-at		copy-bytes	platform/move-bytes	1)

(when-at-expand (feature memory-block)
  ;; FIXME: if these two when-at-expand's are merged, then a set form
  ;; transform (expand/encode/etc) happens differently and it fails to
  ;; load.
  (define-vector-accessors <memory-block>	memory-block/	()	byte-at		copy-bytes	platform/move-bytes	1))

(when-at-expand (feature memory-block)

;; TODO decide where the DEFINE-VM-FUNCTION should be and make it uniform
(define-vm-function memory-block ((capacity <long> 0))
  (make <memory-block>
    (size	(box <long> capacity))
    (elements	(when (> capacity 0)
                  (allocate-data capacity)))))

(define-vm-function memory-block->lower/function ((array <memory-block>))
  (make <target-function>
    (program-code	(slot-value <memory-block> elements array))))

(define-vm-function (memory-block/length ()) ((array <memory-block>))
  (box <long> (memory-block/length array)))

;; memory-block/at accessor is byte sized, and byte indexed
(define-vm-function (memory-block/at ()) ((array <memory-block>) (byteindex <long>))
  (box <long> (memory-block/at array byteindex)))

(define-vm-function (set-memory-block/at ()) ((array <memory-block>) (byteindex <long>) value)
  (typecase value
    (<long>
     ;; TODO add error reporting? this only writes out the lowest
     ;; byte of the value.
     (set (memory-block/at array byteindex) (unbox <long> value)))
    (<lower-cell>
     ;; ensure the array has enough capacity
     (set (memory-block/at array (+ byteindex target/cell-size/bytes)) 0)
     (set (cell-at (<memory-block>-elements array) byteindex)
          (unbox <lower-cell> value)))
    (else
     (error "set-memory-block/at doesn't know how to handle value: "value)))
  value)

;; cell-at accessor is target cell sized, and byte indexed
(with-forms
    ((with-bounds-checking
         (body
          `(begin
             (safety 2 (let ((header (gc/header-of base)))
                         (assert (and (gc/valid-header-canary? header)
                                      (<= 0 byteindex)
                                      (<= (+ byteindex target/cell-size/bytes) (<header>-size header)))
                                 "[set-]cell-at: trying to access beyond the gc chunk boundaries")))
             ,@body))))

  (define-vm-function (cell-at ()) (base (byteindex <long>))
    (with-bounds-checking
        (box <lower-cell> (cell-at base byteindex))))

  (define-vm-function (set-cell-at ()) (base (byteindex <long>) value)
    (with-bounds-checking
        (set (cell-at base byteindex)
             (typecase value
               (<lower-cell>	(unbox <lower-cell> value))
               ;; FIXME should it allow <long> at all?
               (<long>		(unbox <long> value))
               (else (error "set-cell-at called with an unexpected type: "(type-of value))))))))

(when-at-expand (feature memory-block)

;; Read/write a raw arena cell as a boxed <cell-64>. Byte indexed like
;; [SET-]CELL-AT, and operating on the memory-block's element buffer.
(define-vm-function (cell-64-at ()) ((array <memory-block>) (byteindex <long>))
  (box <cell-64> (cell-at (<memory-block>-elements array) byteindex)))

(define-vm-function (set-cell-64-at ()) ((array <memory-block>) (byteindex <long>) (value <cell-64>))
  (set (cell-at (<memory-block>-elements array) byteindex) (unbox <cell-64> value))
  value))

(define-function memory-block/ensure-capacity/cell (array cell-index)
  (set (memory-block/at array (- (* (+ cell-index 1) target/cell-size/bytes)
                                1))
       0))

(define-function to-C-strings (obj offset)
  (let ((lower-array (memory-block 4))
        (i offset))
    (typecase obj
      (<undefined>) ; empty list
      (<array>
       (let ((limit (+ 1 (array-length obj))))
         (while (< i limit)
           (memory-block/ensure-capacity/cell lower-array i)
           ;; NOTE: we can't cache the elements slot, because it's
           ;; changing when the array grows.
           (set (oop-at (<memory-block>-elements lower-array) i)
                (string->C-string (array-at obj i)))
           (incr i))))
      (<pair>
       (while (pair? obj)
         (memory-block/ensure-capacity/cell lower-array i)
         (set (oop-at (<memory-block>-elements lower-array) i)
              (string->C-string (pop obj)))
         (incr i)))
      (else (error "to-C-strings: cannot handle passed obj of type "(type-of obj))))
    lower-array))

) ; (feature memory-block)

(define-vm-function string-insert-all ((str <string>) (idx <long>) (insertion <string>))
  (string-do char insertion
    (string-insert str idx char)
    (incr idx))
  str)

(define-function string-append-all (str val)
  (string-insert-all str (string-length str) val))

;; KLUDGE a quick hack to proceed with build.l
(define-vm-function set-string-length ((obj <string>) (len <long>))
  (set (slot-value <string> size obj)
       (box <long> len)))

;; WARNING libc's strcmp, and maybe even memcmp, are not necessarily reliable for
;; sorting strings. see: https://stackoverflow.com/questions/36518931/what-does-strcmp-return-if-two-similar-strings-are-of-different-lengths

(define-function string-compare (str-a str-b)
  (safety 2 (or (and (is <string> str-a) (is <string> str-b)) (fatal "string-compare: called with non-string")))
  (let* ((len-a	(string-length str-a))
         (len-b	(string-length str-b))
         (buf-a	(<string>-elements str-a))
         (buf-b	(<string>-elements str-b))
         (limit	(min len-a len-b))
         (diff	0)
         (i	0))
    (while (and (< i limit)
                (= 0 (set diff (- (byte-at buf-a i)
                                  (byte-at buf-b i)))))
      (incr i))
    (cond
      ((or (not (= 0 diff))
           (= len-a len-b))
       diff)
      ((< len-a len-b)
       (- 0 (byte-at buf-b len-a)))
      (else ;; (> len-a len-b)
       (- (byte-at buf-a len-b) 0)))))

;; we need this because in the target `=` is compiled to a dumb
;; non-dispatching integer comparison. if we want to share the
;; codebase between the kernel and the vm, then we probably need to
;; retain a separate string=. alternatively, we could smarten up the
;; way `=` is compiled, but that would slow down every comparison.
(define-function string= (a b)
  (= 0 (string-compare a b)))

;; NOTE there's a variant of this in sequences.l, but it's not trivial to merge them.
(define-function array-binary-search (array item comparator inserter)
  (let ((lo 0)
        (hi (- (array-length array) 1)))
    (while (<= lo hi)
      (let* ((mid	(/ (+ lo hi) 2))
             (candidate	(array-at array mid))
             (res	(comparator item candidate)))
        (cond
          ((< res 0)	(set hi (- mid 1)))
          ((> res 0)	(set lo (+ mid 1)))
          (else		(return candidate)))))
    (if inserter
        (inserter array lo item)
      ())))


;;; v0.0216 array-view indexed join
(define-C-function c-index-build long maru_index_build (long long long long long))
(define-C-function c-index-free void maru_index_free ())
(define-C-function c-join-many long maru_join_many (long long long long long long))
(define-C-function c-join-checksum long maru_join_checksum (long long long long long long))
(define-C-function c-index-size long maru_index_size (long))
(define-vm-function (mb-index-build ()) ((b <memory-block>) (n <long>) (stride <long>) (elem <long>) (maxkey <long>))
  (box <long> (c-index-build (<memory-block>-elements b) n stride elem maxkey)))
(define-vm-function (mb-join-many ()) ((h <long>) (left <memory-block>) (n <long>)
                                      (stride <long>) (elem <long>) (reps <long>))
  (box <long> (c-join-many h (<memory-block>-elements left) n stride elem reps)))
(define-vm-function (mb-join-checksum ()) ((h <long>) (left <memory-block>) (n <long>)
                                         (stride <long>) (elem <long>) (reps <long>))
  (box <long> (c-join-checksum h (<memory-block>-elements left) n stride elem reps)))
(define-vm-function (mb-index-size ()) ((h <long>))
  (box <long> (c-index-size h)))
(define-vm-function (mb-index-free ()) _ (c-index-free))

;;; maru v0.0002: opaque packed-arena C primitives (typed memory, hash, bitset, checkpoint)
(define-C-function c-maru-mb-load long maru_mb_load (long long long))
(define-C-function c-maru-mb-store long maru_mb_store (long long long long))
(define-C-function c-maru-mb-copy long maru_mb_copy (long long long long long))
(define-C-function c-maru-mb-zero long maru_mb_zero (long long long))
(define-C-function c-maru-q16-mul long maru_q16_mul (long long))
(define-C-function c-maru-q16-div long maru_q16_div (long long))
(define-C-function c-maru-grid-dot-q16 long maru_grid_dot_q16 (long long long long long long))
(define-C-function c-maru-grid-add-q16 long maru_grid_add_q16 (long long long long long long))
(define-C-function c-maru-grid-sum-q16 long maru_grid_sum_q16 (long long long long long))
(define-C-function c-maru-grid-fill32 long maru_grid_fill32 (long long long long long long))
(define-C-function c-maru-hash-init long maru_hash_init (long long))
(define-C-function c-maru-hash-find long maru_hash_find (long long long))
(define-C-function c-maru-hash-put long maru_hash_put (long long long long))
(define-C-function c-maru-hash-del long maru_hash_del (long long long))
(define-C-function c-maru-hash-count long maru_hash_count (long long))
(define-C-function c-maru-bitset-set long maru_bitset_set (long long))
(define-C-function c-maru-bitset-clear long maru_bitset_clear (long long))
(define-C-function c-maru-bitset-test long maru_bitset_test (long long))
(define-C-function c-maru-bitset-count long maru_bitset_count (long long))
(define-C-function c-maru-bitset-first long maru_bitset_first (long long))
(define-C-function c-maru-bitset-next long maru_bitset_next (long long long))
(define-C-function c-maru-grid-collect-active long maru_grid_collect_active (long long long long long long))
(define-C-function c-maru-fnv1a long maru_fnv1a (long long long))
(define-C-function c-maru-file-size long maru_file_size (long))
(define-C-function c-maru-file-write long maru_file_write_all (long long long long long))
(define-C-function c-maru-file-read long maru_file_read_all (long long long long))
(define-C-function c-maru-file-unlink long maru_file_unlink (long))

(define-vm-function (mb-typed-load ()) ((blk <memory-block>) (off <long>) (width <long>))
  (box <long> (c-maru-mb-load (<memory-block>-elements blk) off width)))
(define-vm-function (mb-typed-store ()) ((blk <memory-block>) (off <long>) (width <long>) (val <long>))
  (box <long> (c-maru-mb-store (<memory-block>-elements blk) off width val)))
(define-vm-function (mb-copy-range ()) ((dst <memory-block>) (dst-off <long>)
                                         (src <memory-block>) (src-off <long>) (n <long>))
  (box <long> (c-maru-mb-copy (<memory-block>-elements dst) dst-off
                              (<memory-block>-elements src) src-off n)))
(define-vm-function (mb-zero ()) ((blk <memory-block>) (off <long>) (n <long>))
  (box <long> (c-maru-mb-zero (<memory-block>-elements blk) off n)))
(define-vm-function (mb-q16-mul ()) ((a <long>) (b <long>))
  (box <long> (c-maru-q16-mul a b)))
(define-vm-function (mb-q16-div ()) ((a <long>) (b <long>))
  (box <long> (c-maru-q16-div a b)))
(define-vm-function (mb-grid-dot-q16 ()) ((blk <memory-block>) (n <long>) (stride <long>)
                                           (off-a <long>) (off-b <long>) (base <long>))
  (box <long> (c-maru-grid-dot-q16 (<memory-block>-elements blk) n stride off-a off-b base)))
(define-vm-function (mb-grid-add-q16 ()) ((blk <memory-block>) (n <long>) (stride <long>)
                                           (off <long>) (delta <long>) (base <long>))
  (box <long> (c-maru-grid-add-q16 (<memory-block>-elements blk) n stride off delta base)))
(define-vm-function (mb-grid-sum-q16 ()) ((blk <memory-block>) (n <long>) (stride <long>)
                                           (off <long>) (base <long>))
  (box <long> (c-maru-grid-sum-q16 (<memory-block>-elements blk) n stride off base)))
(define-vm-function (mb-grid-fill32 ()) ((blk <memory-block>) (n <long>) (stride <long>)
                                          (off <long>) (val <long>) (base <long>))
  (box <long> (c-maru-grid-fill32 (<memory-block>-elements blk) n stride off val base)))
(define-vm-function (hash-raw-init ()) ((blk <memory-block>) (cap <long>))
  (box <long> (c-maru-hash-init (<memory-block>-elements blk) cap)))
(define-vm-function (hash-raw-find ()) ((blk <memory-block>) (cap <long>) (key <long>))
  (box <long> (c-maru-hash-find (<memory-block>-elements blk) cap key)))
(define-vm-function (hash-raw-put ()) ((blk <memory-block>) (cap <long>) (key <long>) (val <long>))
  (box <long> (c-maru-hash-put (<memory-block>-elements blk) cap key val)))
(define-vm-function (hash-raw-del ()) ((blk <memory-block>) (cap <long>) (key <long>))
  (box <long> (c-maru-hash-del (<memory-block>-elements blk) cap key)))
(define-vm-function (hash-raw-count ()) ((blk <memory-block>) (cap <long>))
  (box <long> (c-maru-hash-count (<memory-block>-elements blk) cap)))
(define-vm-function (bitset-raw-set ()) ((blk <memory-block>) (i <long>))
  (box <long> (c-maru-bitset-set (<memory-block>-elements blk) i)))
(define-vm-function (bitset-raw-clear ()) ((blk <memory-block>) (i <long>))
  (box <long> (c-maru-bitset-clear (<memory-block>-elements blk) i)))
(define-vm-function (bitset-raw-test ()) ((blk <memory-block>) (i <long>))
  (box <long> (c-maru-bitset-test (<memory-block>-elements blk) i)))
(define-vm-function (bitset-raw-count ()) ((blk <memory-block>) (nbits <long>))
  (box <long> (c-maru-bitset-count (<memory-block>-elements blk) nbits)))
(define-vm-function (bitset-raw-first ()) ((blk <memory-block>) (nbits <long>))
  (box <long> (c-maru-bitset-first (<memory-block>-elements blk) nbits)))
(define-vm-function (bitset-raw-next ()) ((blk <memory-block>) (nbits <long>) (start <long>))
  (box <long> (c-maru-bitset-next (<memory-block>-elements blk) nbits start)))
(define-vm-function (mb-grid-collect-active ()) ((blk <memory-block>) (n <long>) (stride <long>)
                                                 (off <long>) (base <long>) (bs <memory-block>))
  (box <long> (c-maru-grid-collect-active (<memory-block>-elements blk) n stride off base
                                           (<memory-block>-elements bs))))
(define-vm-function (mb-fnv1a ()) ((blk <memory-block>) (off <long>) (n <long>))
  (box <long> (c-maru-fnv1a (<memory-block>-elements blk) off n)))
(define-vm-function (cp-file-size ()) ((path <string>))
  (box <long> (c-maru-file-size (string->C-string path))))
(define-vm-function (cp-file-write ()) ((path <string>) (tmp <string>) (blk <memory-block>)
                                         (off <long>) (n <long>))
  (box <long> (c-maru-file-write (string->C-string path) (string->C-string tmp)
                                  (<memory-block>-elements blk) off n)))
(define-vm-function (cp-file-read ()) ((path <string>) (blk <memory-block>) (off <long>) (cap <long>))
  (box <long> (c-maru-file-read (string->C-string path) (<memory-block>-elements blk) off cap)))
(define-vm-function (cp-file-unlink ()) ((path <string>))
  (box <long> (c-maru-file-unlink (string->C-string path))))
;;; maru v0.0003: opaque Q16 tensor kernels over contiguous i64 memory-block elements.
;;; Element offsets are passed in units of i64 elements (8 bytes each).
(define-C-function c-maru-q16-matvec long maru_q16_matvec (long long long long long long long long long long))
(define-C-function c-maru-q16-linear-bwd long maru_q16_linear_bwd (long long long long long long long long long long long long))
(define-C-function c-maru-q16-topk long maru_q16_topk (long long long long long long))
(define-C-function c-maru-q16-softmax long maru_q16_softmax (long long long long long))
(define-C-function c-maru-q16-layernorm long maru_q16_layernorm (long long long long long long long long long))
(define-C-function c-maru-q16-adam-step long maru_q16_adam_step (long long long long long long long long long long long long))
(define-C-function c-maru-q16-adam-step-hi long maru_q16_adam_step_hi (long long long long long long long long long long long long long long long long))
(define-C-function c-maru-q16-sign-step long maru_q16_sign_step (long long long long long long long))
(define-C-function c-maru-q16-ln-bwd long maru_q16_ln_bwd (long long long long long long long long long long long long long))
(define-C-function c-maru-q16-attn-fwd long maru_q16_attn_fwd (long long long long long long long long long long long long long long long long))
(define-C-function c-maru-q16-attn-bwd long maru_q16_attn_bwd (long long long long long long long long long long long long long long long long long long long long long long))
(define-C-function c-maru-q16-matvec-rows long maru_q16_matvec_rows (long long long long long long long long long long long))
(define-C-function c-maru-q16-linear-bwd-rows long maru_q16_linear_bwd_rows (long long long long long long long long long long long long long))
(define-C-function c-maru-q16-layernorm-rows long maru_q16_layernorm_rows (long long long long long long long long long long))
(define-C-function c-maru-q16-ln-bwd-rows long maru_q16_ln_bwd_rows (long long long long long long long long long long long long long long))
(define-C-function c-maru-q16-relu-rows long maru_q16_relu_rows (long long long long long))
(define-C-function c-maru-q16-relu-bwd-rows long maru_q16_relu_bwd_rows (long long long long long long long))
(define-C-function c-maru-q16-add-rows long maru_q16_add_rows (long long long long long long long))
(define-C-function c-maru-q16-sum-rows long maru_q16_sum_rows (long long long long long long))

(define-vm-function (mb-q16-matvec ()) ((out <memory-block>) (ooff <long>)
                                       (w <memory-block>) (woff <long>)
                                       (x <memory-block>) (xoff <long>)
                                       (rows <long>) (cols <long>)
                                       (bias <memory-block>) (boff <long>))
  (box <long> (c-maru-q16-matvec (<memory-block>-elements out) ooff
                                (<memory-block>-elements w) woff
                                (<memory-block>-elements x) xoff
                                rows cols
                                (<memory-block>-elements bias) boff)))
(define-vm-function (mb-q16-linear-bwd ()) ((w <memory-block>) (woff <long>)
                                           (x <memory-block>) (xoff <long>)
                                           (dout <memory-block>) (doff <long>)
                                           (rows <long>) (cols <long>)
                                           (dw <memory-block>) (dwoff <long>)
                                           (dx <memory-block>) (dxoff <long>))
  (box <long> (c-maru-q16-linear-bwd (<memory-block>-elements w) woff
                                    (<memory-block>-elements x) xoff
                                    (<memory-block>-elements dout) doff
                                    rows cols
                                    (<memory-block>-elements dw) dwoff
                                    (<memory-block>-elements dx) dxoff)))
(define-vm-function (mb-q16-topk ()) ((scores <memory-block>) (soff <long>)
                                     (n <long>) (k <long>)
                                     (out <memory-block>) (ooff <long>))
  (box <long> (c-maru-q16-topk (<memory-block>-elements scores) soff n k
                              (<memory-block>-elements out) ooff)))
(define-vm-function (mb-q16-softmax ()) ((out <memory-block>) (ooff <long>)
                                        (scores <memory-block>) (soff <long>) (n <long>))
  (box <long> (c-maru-q16-softmax (<memory-block>-elements out) ooff
                                 (<memory-block>-elements scores) soff n)))
(define-vm-function (mb-q16-layernorm ()) ((out <memory-block>) (ooff <long>)
                                          (x <memory-block>) (xoff <long>)
                                          (gamma <memory-block>) (goff <long>)
                                          (beta <memory-block>) (boff <long>) (n <long>))
  (box <long> (c-maru-q16-layernorm (<memory-block>-elements out) ooff
                                   (<memory-block>-elements x) xoff
                                   (<memory-block>-elements gamma) goff
                                   (<memory-block>-elements beta) boff n)))
(define-vm-function (mb-q16-adam-step! ()) ((w <memory-block>) (woff <long>)
                                           (m <memory-block>) (moff <long>)
                                           (v <memory-block>) (voff <long>)
                                           (g <memory-block>) (goff <long>)
                                           (n <long>) (lr <long>)
                                           (bc1 <long>) (bc2 <long>))
  (box <long> (c-maru-q16-adam-step (<memory-block>-elements w) woff
                                    (<memory-block>-elements m) moff
                                    (<memory-block>-elements v) voff
                                    (<memory-block>-elements g) goff
                                    n lr bc1 bc2)))
(define-vm-function (mb-q16-sign-step! ()) ((w <memory-block>) (woff <long>)
                                           (g <memory-block>) (goff <long>)
                                           (n <long>) (lr <long>) (threshold <long>))
  (box <long> (c-maru-q16-sign-step (<memory-block>-elements w) woff
                                    (<memory-block>-elements g) goff n lr threshold)))
;;; maru v0.0004: attention fwd/bwd and LayerNorm backward kernels.
(define-vm-function (mb-q16-ln-bwd ()) ((x <memory-block>) (xoff <long>) (n <long>)
  (gamma <memory-block>) (goff <long>) (dout <memory-block>) (doff <long>)
  (dgamma <memory-block>) (dgoff <long>) (dbeta <memory-block>) (boff <long>)
  (dx <memory-block>) (dxoff <long>))
  (box <long> (c-maru-q16-ln-bwd (<memory-block>-elements x) xoff n
                                 (<memory-block>-elements gamma) goff
                                 (<memory-block>-elements dout) doff
                                 (<memory-block>-elements dgamma) dgoff
                                 (<memory-block>-elements dbeta) boff
                                 (<memory-block>-elements dx) dxoff)))
(define-vm-function (mb-q16-attn-fwd ()) ((q <memory-block>) (qoff <long>)
  (k <memory-block>) (koff <long>) (v <memory-block>) (voff <long>)
  (seq <long>) (D <long>) (DH <long>) (head-off <long>) (causal <long>) (inv <long>)
  (probs <memory-block>) (poff <long>) (out <memory-block>) (ooff <long>))
  (box <long> (c-maru-q16-attn-fwd (<memory-block>-elements q) qoff
                                   (<memory-block>-elements k) koff
                                   (<memory-block>-elements v) voff
                                   seq D DH head-off causal inv
                                   (<memory-block>-elements probs) poff
                                   (<memory-block>-elements out) ooff)))
(define-vm-function (mb-q16-attn-bwd ()) ((q <memory-block>) (qoff <long>)
  (k <memory-block>) (koff <long>) (v <memory-block>) (voff <long>)
  (probs <memory-block>) (poff <long>) (do <memory-block>) (doff <long>)
  (dq <memory-block>) (dqoff <long>) (dk <memory-block>) (dkoff <long>)
  (dv <memory-block>) (dvoff <long>) (seq <long>) (D <long>) (DH <long>)
  (head-off <long>) (causal <long>) (inv <long>))
  (box <long> (c-maru-q16-attn-bwd (<memory-block>-elements q) qoff
                                   (<memory-block>-elements k) koff
                                   (<memory-block>-elements v) voff
                                   (<memory-block>-elements probs) poff
                                   (<memory-block>-elements do) doff
                                   (<memory-block>-elements dq) dqoff
                                   (<memory-block>-elements dk) dkoff
                                   (<memory-block>-elements dv) dvoff
                                   seq D DH head-off causal inv)))


;;; maru v0.0004: batch row kernels.
(define-vm-function (mb-q16-matvec-rows ()) ((out <memory-block>) (ooff <long>)
  (w <memory-block>) (woff <long>) (x <memory-block>) (xoff <long>)
  (rows <long>) (cols <long>) (seq <long>) (bias <memory-block>) (boff <long>))
  (box <long> (c-maru-q16-matvec-rows (<memory-block>-elements out) ooff
                                     (<memory-block>-elements w) woff
                                     (<memory-block>-elements x) xoff
                                     rows cols seq
                                     (<memory-block>-elements bias) boff)))
(define-vm-function (mb-q16-linear-bwd-rows ()) ((w <memory-block>) (woff <long>)
  (x <memory-block>) (xoff <long>) (dout <memory-block>) (doff <long>)
  (rows <long>) (cols <long>) (seq <long>)
  (dw <memory-block>) (dwoff <long>) (dx <memory-block>) (dxoff <long>))
  (box <long> (c-maru-q16-linear-bwd-rows (<memory-block>-elements w) woff
                                         (<memory-block>-elements x) xoff
                                         (<memory-block>-elements dout) doff
                                         rows cols seq
                                         (<memory-block>-elements dw) dwoff
                                         (<memory-block>-elements dx) dxoff)))
(define-vm-function (mb-q16-layernorm-rows ()) ((out <memory-block>) (ooff <long>)
  (x <memory-block>) (xoff <long>) (gamma <memory-block>) (goff <long>)
  (beta <memory-block>) (boff <long>) (seq <long>) (n <long>))
  (box <long> (c-maru-q16-layernorm-rows (<memory-block>-elements out) ooff
                                        (<memory-block>-elements x) xoff
                                        (<memory-block>-elements gamma) goff
                                        (<memory-block>-elements beta) boff seq n)))
(define-vm-function (mb-q16-ln-bwd-rows ()) ((x <memory-block>) (xoff <long>) (n <long>)
  (gamma <memory-block>) (goff <long>) (dout <memory-block>) (doff <long>)
  (dgamma <memory-block>) (dgoff <long>) (dbeta <memory-block>) (boff <long>)
  (dx <memory-block>) (dxoff <long>) (seq <long>))
  (box <long> (c-maru-q16-ln-bwd-rows (<memory-block>-elements x) xoff n
                                     (<memory-block>-elements gamma) goff
                                     (<memory-block>-elements dout) doff
                                     (<memory-block>-elements dgamma) dgoff
                                     (<memory-block>-elements dbeta) boff
                                     (<memory-block>-elements dx) dxoff seq)))
(define-vm-function (mb-q16-relu-rows ()) ((out <memory-block>) (ooff <long>)
  (in <memory-block>) (ioff <long>) (n <long>))
  (box <long> (c-maru-q16-relu-rows (<memory-block>-elements out) ooff
                                   (<memory-block>-elements in) ioff n)))
(define-vm-function (mb-q16-relu-bwd-rows ()) ((out <memory-block>) (ooff <long>)
  (pre <memory-block>) (poff <long>) (din <memory-block>) (dioff <long>) (n <long>))
  (box <long> (c-maru-q16-relu-bwd-rows (<memory-block>-elements out) ooff
                                       (<memory-block>-elements pre) poff
                                       (<memory-block>-elements din) dioff n)))
(define-vm-function (mb-q16-add-rows ()) ((out <memory-block>) (ooff <long>)
  (a <memory-block>) (aoff <long>) (b <memory-block>) (boff <long>) (n <long>))
  (box <long> (c-maru-q16-add-rows (<memory-block>-elements out) ooff
                                  (<memory-block>-elements a) aoff
                                  (<memory-block>-elements b) boff n)))
(define-vm-function (mb-q16-sum-rows ()) ((out <memory-block>) (ooff <long>)
  (in <memory-block>) (ioff <long>) (seq <long>) (n <long>))
  (box <long> (c-maru-q16-sum-rows (<memory-block>-elements out) ooff
                                  (<memory-block>-elements in) ioff seq n)))
(define-vm-function (mb-q16-adam-step-hi! ()) ((w <memory-block>) (woff <long>)
                                             (m <memory-block>) (moff <long>)
                                             (v <memory-block>) (voff <long>)
                                             (g <memory-block>) (goff <long>)
                                             (sc <memory-block>) (scoff <long>)
                                             (n <long>) (lr <long>)
                                             (bc1 <long>) (bc2 <long>) (gmax <long>) (wd <long>))
  (box <long> (c-maru-q16-adam-step-hi (<memory-block>-elements w) woff
                                      (<memory-block>-elements m) moff
                                      (<memory-block>-elements v) voff
                                      (<memory-block>-elements g) goff
                                      (<memory-block>-elements sc) scoff
                                      n lr bc1 bc2 gmax wd)))
