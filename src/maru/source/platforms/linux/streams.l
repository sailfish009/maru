;;; -*- mode: lisp; coding: us-ascii -*-

(require "source/streams-min.l")

;; TODO not sure whether this technique of (address-of char) is
;; digestable for LLVM. it's a KLUDGE anyway...

;; An internally used posix/foo API.
(define-function posix/open (path flags mode)
  (syscall linux/SYS_openat linux/AT_FDCWD path
           flags mode))

(define-function posix/close (fd)
  (syscall* linux/SYS_close fd))

(define-function posix/read-byte (fd)
  (let ((byte 0)
        rc)
    ;; man 2 read
    (while (= (- linux/EINTR)
              (set rc (syscall linux/SYS_read fd (address-of byte) 1)))
      ;; then try again
      )
    (case rc
      (0	-1)
      (1	byte)
      (else	(- rc)))))

(define-function posix/write (fd buf length)
  (let (rc)
    (while (= (- linux/EINTR)
              (set rc (syscall linux/SYS_write fd buf length)))
      ;; then try again
      )
    rc))

;;;
;;; files
;;;

;; TODO reaname these to file/open?
(define-vm-function file-open ((path <string>) (mode <string>))
  (let ((fd (posix/open (string->C-string path)
                        (cond
                          ((or (not mode)
                               (string= mode "r"))
                           linux/O_RDONLY)
                          ((string= mode "rw")
                           (bitwise-or linux/O_RDWR
                                       (bitwise-or linux/O_CREAT
                                                   linux/O_TRUNC)))
                          ((string= mode "w")
                           (bitwise-or linux/O_WRONLY
                                       (bitwise-or linux/O_CREAT
                                                   linux/O_TRUNC)))
                          (else
                           (error "file-open: unexpected mode "mode" while opening "path)))
                        posix/default-file-mode)))
    (when (<= 0 fd)
      (debug (platform/diag-print "file-open will box fd "(long fd)"\n"))
      (box <lower-cell> fd))))

(define-vm-function file-close ((fd <lower-cell>))
  (to-upper-boolean
   (= 0 (syscall linux/SYS_close fd))))

(define-vm-function file-read-byte ((fd <lower-cell>))
  (let ((char 0)
        result)
    ;; man 2 read
    (while (begin
             (set result (syscall linux/SYS_read fd (address-of char) 1))
             (= result (- linux/EINTR)))
      ;; then try again
      )
    (if (= 1 result)
        (box <long> char)
      ;; TODO EAGAIN=EWOULDBLOCK, EINTR and stuff
      ;;(error "file-read-byte: syscall returned with error")
      ())))

(define-vm-function file-write-byte ((char <long>) (fd <lower-cell>))
  ;; TODO endianness? think this through...
  (to-upper-boolean
   (= 1 (posix/write fd (address-of char) 1))))

;; (define-vm-function file-flush ((fd <lower-cell>))
;;   (unless (= 0 (syscall linux/SYS_fsync fd))
;;     (error "file-flush: linux/SYS_fsync returned an error")))

;; FIXME groveler limitation
(define-constant linux/sizeof-statx 256)

(define-vm-function file-modification-time ((path <string>))
  ;; TODO use stack allocation
  (let ((st (allocate-data linux/sizeof-statx)))
    (syscall* linux/SYS_statx linux/AT_FDCWD (string->C-string path) 0
              linux/STATX_BASIC_STATS st)
    ;; KLUDGE FIXME this should be groveled
    ;; 0x70 is st.stx_mtime.tv_sec, the value is i64
    (box <long> (cell-at st 0x70))))

;;;
;;; <fd-stream> used in the lower (i.e. only the vm-function's need to
;;; box return values, the rest is called within the lower)
;;;

(define-record <fd-stream> <stream>
  (fd
   peeked-value))

(define-vm-function file-stream ((fd <lower-cell>))
  ;; when the entire object is an opaque, then we can freely store
  ;; unboxed values in it. not sure if this is ideologically the right
  ;; way, because the upper can get hold of unboxed values using the
  ;; accessors.
  (make/opaque <fd-stream>
    (fd			fd)
    (peeked-value	-1)))

(define-function %ensure-peeked (stream)
  (or (<= 0 (<fd-stream>-peeked-value stream))
      (let* ((fd	(<fd-stream>-fd stream))
             (char	0)
             (rc	(syscall linux/SYS_read fd (address-of char) 1)))
        (set (<fd-stream>-peeked-value stream)
             (if (= 1 rc)
                 char
               -1)))))

;; Linux x86-64 pollfd is { int fd; short events; short revents; }.
;; Keep readiness separate from the reader so partial forms use the same parser.
(define-constant linux/repl-SYS-poll 7)
(define-constant linux/repl-POLLIN 1)
(define-function platform/input-ready? (stream milliseconds)
  (if (is <fd-stream> stream)
      (if (<= 0 (<fd-stream>-peeked-value stream)) true
        (let ((descriptor (bitwise-or (<fd-stream>-fd stream)
                           (bitwise-shift linux/repl-POLLIN 32))) (rc 0))
          (while (= (- linux/EINTR)
                    (set rc (syscall linux/repl-SYS-poll (address-of descriptor) 1 milliseconds))))
          (when (< rc 0) (error "poll: input readiness failed"))
          (> rc 0)))
    true))

(define-method $at-end? <fd-stream> ()
  (%ensure-peeked self)
  (< self.peeked-value 0))

(define-method $peek <fd-stream> ()
  (%ensure-peeked self)
  (if (<= 0 self.peeked-value)
      self.peeked-value
    +end+))

(define-method $next <fd-stream> ()
  (%ensure-peeked self)
  (if (<= 0 self.peeked-value)
      (let ((res self.peeked-value))
        (set self.peeked-value -1)
        res)
    +end+))

(define-method $put <fd-stream> (u/char)
  ;; TODO endianness? think this through...
  (unless (= 1 (posix/write self.fd (address-of u/char) 1))
    (error "<fd-stream> $put: write failed"))
  u/char)

(define-function %put-all (fd buf size)
  (let ((rc (posix/write fd buf size)))
    (unless (= rc size)
      (debug (platform/diag-print "<fd-stream> $put-all: write returned with "(long rc)"\n"))
      ;; TODO deal with EAGAIN and stuff...
      (error "<fd-stream> $put-all: write failed"))))

;; TODO implemenet inheritance on compiled selectors
(define-method $put-all <fd-stream> (obj)
  (typecase obj
    (<string>
     (%put-all self.fd (string->C-string obj) (string-length obj)))
    (when-at-expand (feature memory-block)
      (<memory-block>
       (%put-all self.fd (slot-value <memory-block> elements obj) (memory-block/length obj))))
    (else
     (error "<fd-stream> $put-all: unexpected elements: " obj)))
  obj)

;; (define-method $close <fd-stream> ()
;;   (syscall* linux/SYS_close self.fd))

;;; ---- dlm 0.0444: 소켓 (vm-function, LLVM IR syscall) ----
;;; sockaddr_in 바이트 레이아웃(16): family u16 LE[0:2], port u16 BE[2:4], addr u32 BE[4:8].
;;; 주의: <data> 인자는 vm-function에 복사 전달되므로 read()는 스택 셀(sock-recv1)로 받는다.
(define-constant linux/SYS_socket 41)
(define-constant linux/SYS_connect 42)
(define-vm-function sock-open ((domain <long>) (type <long>) (proto <long>))
  (box <lower-cell> (syscall linux/SYS_socket domain type proto)))
(define-vm-function sock-connect ((fd <lower-cell>) (addr <memory-block>) (len <long>))
  (box <long> (syscall linux/SYS_connect fd (slot-value <memory-block> elements addr) len)))
(define-vm-function sock-send ((fd <lower-cell>) (buf <memory-block>) (len <long>))
  (box <long> (syscall linux/SYS_write fd (slot-value <memory-block> elements buf) len)))
(define-vm-function sock-connect-p ((fd <lower-cell>) (p <data>) (len <long>))
  (box <long> (syscall linux/SYS_connect fd p len)))
(define-vm-function sock-send-p ((fd <lower-cell>) (p <data>) (len <long>))
  (box <long> (syscall linux/SYS_write fd p len)))
(define-vm-function sock-recv1 ((fd <lower-cell>))
  ;; Return the byte, or () at EOF/error. Callers rely on () being false; boxing the
  ;; initial 0 would look truthy and spin forever on a peer that closes without a marker.
  (let ((b 0) (rc 0))
    (set rc (syscall linux/SYS_read fd (address-of b) 1))
    (if (= rc 1) (box <long> b) ())))
(define-vm-function sock-close ((fd <lower-cell>))
  (to-upper-boolean (= 0 (syscall linux/SYS_close fd))))

(require "source/streams-min-late.l")

;;; ---- dlm 0.0455: C 암호 라이브러리 링크 (mbedtls SHA-256) + 엔트로피 ----
;;; 셔틀은 source/c/maru_crypto_shim.c, 해시 본체는 시스템 mbedtls3(libmbedcrypto.a).
(define-constant linux/SYS_getrandom 318)
(define-C-function c-maru-sha256-byte long maru_sha256_byte (long long long))
(define-C-function c-maru-probe long maru_probe ())
(define-C-function c-maru-peek long maru_peek (long long))
(define-C-function c-maru-probe3 long maru_probe3 (long long))
(define-C-function c-maru-probe4 long maru_probe4 (long long long))
(define-vm-function (mb-probe4 ()) ((a <long>) (b <long>) (c <long>)) (box <long> (c-maru-probe4 a b c)))
(define-vm-function (mb-probe3 ()) ((a <long>) (b <long>)) (box <long> (c-maru-probe3 a b)))
(define-vm-function (mb-peek ()) ((blk <memory-block>) (i <long>))
  (box <long> (c-maru-peek (<memory-block>-elements blk) i)))
(define-vm-function (mb-probe ()) () (box <long> (c-maru-probe)))

(define-vm-function (mb-sha256-byte ()) ((in <memory-block>) (n <long>) (i <long>))
  (box <long> (c-maru-sha256-byte (<memory-block>-elements in) n i)))
;; 주의: <data> 인자는 vm-function 에 복사 전달되므로 버퍼 채우기형 호출은 Maru 에 반영되지 않는다.
;; 엔트로피는 파일 경로(/dev/urandom)로 얻는다 — agent.l 의 rand-bytes 참조.

;;; ---- dlm 0.0456: BearSSL freestanding (HMAC-SHA256, AES-256-CTR) ----
;;; 래퍼는 인자 2개 이상, 출력은 값 반환(0455 의 <data> 복사 제약 회피).
(define-C-function c-hmac-init long maru_hmac_init (long long))
(define-C-function c-hmac-update long maru_hmac_update (long long))
(define-C-function c-hmac-finish long maru_hmac_finish (long long))
(define-C-function c-hmac-byte long maru_hmac_byte (long long))
(define-vm-function (mb-hmac-init ()) ((k <memory-block>) (n <long>))
  (box <long> (c-hmac-init (<memory-block>-elements k) n)))
(define-vm-function (mb-hmac-update ()) ((p <memory-block>) (n <long>))
  (box <long> (c-hmac-update (<memory-block>-elements p) n)))
(define-vm-function (mb-hmac-finish ()) ((a <long>) (b <long>)) (box <long> (c-hmac-finish a b)))
(define-vm-function (mb-hmac-byte ()) ((i <long>) (a <long>)) (box <long> (c-hmac-byte i a)))
(define-C-function c-aes-init long maru_aes_init (long long))
(define-C-function c-aes-setup long maru_aes_setup (long long))
(define-C-function c-aes-run long maru_aes_run (long long))
(define-C-function c-aes-byte long maru_aes_byte (long long))
(define-C-function c-aes-probe long maru_aes_probe (long long))
(define-C-function c-bsha-byte long maru_bsha_byte (long long long))
(define-C-function c-rng-seed long maru_rng_seed (long long))
(define-C-function c-rng-gen long maru_rng_generate (long long))
(define-C-function c-rng-byte long maru_rng_byte (long long))
;;; dlm 0.0458: TLS 클라이언트 (검증 팔 / 앵커 없음 팔)
(define-C-function c-tls-fetch long maru_tls_fetch (long long))
(define-C-function c-tls-error long maru_tls_error (long long))
(define-C-function c-tls-state long maru_tls_state (long long))
(define-C-function c-tls-byte long maru_tls_byte (long long))
(define-C-function c-epoch long maru_epoch (long long))
(define-C-function c-tls-time long maru_tls_time (long long))
(define-C-function c-tls-step long maru_tls_step (long long))
(define-C-function c-tls-seed long maru_tls_seed (long long))
(define-C-function c-tls-stat long maru_tls_stat (long long))
(define-C-function c-tls-path long maru_tls_path (long long))
(define-vm-function (mb-epoch ()) ((clk <long>) (a <long>)) (box <long> (c-epoch clk a)))
(define-vm-function (mb-tls-time ()) ((secs <long>) (a <long>)) (box <long> (c-tls-time secs a)))
(define-vm-function (mb-tls-step ()) ((a <long>) (b <long>)) (box <long> (c-tls-step a b)))
(define-vm-function (mb-tls-seed ()) ((s <memory-block>) (n <long>)) (box <long> (c-tls-seed (<memory-block>-elements s) n)))
(define-vm-function (mb-tls-stat ()) ((w <long>) (a <long>)) (box <long> (c-tls-stat w a)))
(define-vm-function (mb-tls-path ()) ((b <memory-block>) (n <long>)) (box <long> (c-tls-path (<memory-block>-elements b) n)))
(define-vm-function (mb-tls-fetch ()) ((ip <long>) (portmode <long>)) (box <long> (c-tls-fetch ip portmode)))
(define-vm-function (mb-tls-error ()) ((a <long>) (b <long>)) (box <long> (c-tls-error a b)))
(define-C-function c-tls-host long maru_tls_host (long long))
(define-C-function c-tls-x509 long maru_tls_x509 (long long))
(define-C-function c-dns-resolve long maru_dns_resolve (long long))
(define-C-function c-dns-server long maru_dns_server (long long))
(define-C-function c-dns-port long maru_dns_port (long long))
(define-vm-function (mb-tls-host ()) ((s <memory-block>) (n <long>)) (box <long> (c-tls-host (<memory-block>-elements s) n)))
(define-vm-function (mb-tls-x509 ()) ((a <long>) (b <long>)) (box <long> (c-tls-x509 a b)))
(define-vm-function (mb-dns-resolve ()) ((s <memory-block>) (n <long>)) (box <long> (c-dns-resolve (<memory-block>-elements s) n)))
(define-vm-function (mb-dns-server ()) ((ip <long>) (port <long>)) (box <long> (c-dns-server ip port)))
(define-vm-function (mb-dns-port ()) ((a <long>) (b <long>)) (box <long> (c-dns-port a b)))
(define-vm-function (mb-tls-state ()) ((a <long>) (b <long>)) (box <long> (c-tls-state a b)))
(define-vm-function (mb-tls-byte ()) ((i <long>) (a <long>)) (box <long> (c-tls-byte i a)))
(define-vm-function (mb-rng-seed ()) ((s <memory-block>) (n <long>))
  (box <long> (c-rng-seed (<memory-block>-elements s) n)))
(define-vm-function (mb-rng-gen ()) ((n <long>) (a <long>)) (box <long> (c-rng-gen n a)))
(define-vm-function (mb-rng-byte ()) ((i <long>) (a <long>)) (box <long> (c-rng-byte i a)))
(define-vm-function (mb-bsha-byte ()) ((in <memory-block>) (n <long>) (i <long>))
  (box <long> (c-bsha-byte (<memory-block>-elements in) n i)))
(define-vm-function (mb-aes-probe ()) ((m <long>) (x <long>)) (box <long> (c-aes-probe m x)))
(define-vm-function (mb-aes-init ()) ((k <memory-block>) (n <long>))
  (box <long> (c-aes-init (<memory-block>-elements k) n)))
(define-vm-function (mb-aes-setup ()) ((iv <memory-block>) (cc <long>))
  (box <long> (c-aes-setup (<memory-block>-elements iv) cc)))
(define-vm-function (mb-aes-run ()) ((p <memory-block>) (n <long>))
  (box <long> (c-aes-run (<memory-block>-elements p) n)))
(define-vm-function (mb-aes-byte ()) ((i <long>) (a <long>)) (box <long> (c-aes-byte i a)))
