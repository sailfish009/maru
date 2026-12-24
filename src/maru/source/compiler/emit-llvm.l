;;; -*- mode: lisp; coding: us-ascii -*-
;;;
;;; This is a compiler that emits LLVM IR text.
;;;
;;; Status: should work in all combinations of 32/64 bits, and
;;; libc/linux platforms. Must note though that clang -m32 is rather
;;; problematic nowadays, so producing a working binary using the libc
;;; platform is not going to be trivial.
;;;

;;; It can compile a subset of Maru.
;;;
;;; Limitations and peculiarities:
;;;   - no closures
;;;   - no variable number of args for functions
;;;   - literals: Long, String; 0540: quoted symbols/lists also compiled (runtime string->symbol + cons)
;;;   - string literals are compiled into .asciz, which means that they
;;;     are *not* tagged Maru objects on the heap; i.e. (t/print "foo") will
;;;     go astray because "foo" will be emitted as a null terminated string of
;;;     ascii bytes (instead of a Maru object of type <string>).
;;;   - probaby more
;;;   - see *special-operators* and *special-forms* for the list of specially
;;;     handled constructs
;;;
;;; Naming:
;;;   - EMIT: emit instructions into the output stream
;;;   - GEN:  like EMIT, but collect instructions into a buffer for later emission
;;;   - -foo- is an implicit var in the lexenv
;;;   - +foo+ is a constant
;;;   - *foo* is a global

(require "source/compiler/emit-early.l")

;;;
;;; Utils
;;;
(let ((counter 0))
  (define-function unique-name (prefix)
    (concat-string prefix (number->string (incr counter)))))

(define-function %llvm-escape (prefix str char-needs-quoting? ordinary-char? . with-zero)
  (with-forms ((putnext ((c) `(string-append mangled ,c))))
    (let* ((mangled (string))
           (quote-result? ())
           (digit-for (lambda (c)
                        (if (< c 10)
                            (+ c ?0)
                          (+ c (- ?A 10)))))
           (write-char (lambda (c)
                         (when (char-needs-quoting? c)
                           (set quote-result? true))
                         (if (ordinary-char? c)
                             (putnext c)
                           (putnext ?\\)
                           (putnext (digit-for (bitwise-shift c -4)))
                           (putnext (digit-for (bitwise-and c 0xf)))))))
      (when prefix
        (string-do c prefix
          (write-char c)))
      (string-do c str
        (write-char c))
      (when with-zero
        (write-char ?\x00))
      (when quote-result?
        (putnext ?\")
        (string-insert mangled 0 ?\"))
      mangled)))

(define-function llvm/ordinary-char? (c)
  (and (<= 32 c) (<= c 127)
       (not (= ?\" c))
       (not (= ?\\ c))))

(define-function llvm/escape-string (str . with-zero)
  (%llvm-escape ()
                str
                (lambda _ true)           ; always wrap it in double quotes
                llvm/ordinary-char?
                with-zero))

(define-function llvm/escape-identifier (prefix name)
  ;; NOTE we don't need to escape ptr and word (two globally defined types that we use) because
  ;; our globals are prefixed by llvm/escape-global-identifier.
  (set name (symbol->string name))
  (%llvm-escape prefix
                name
                (lambda (c)
                  (not (or (and (<= ?a c) (<= c ?z))
                           (and (<= ?A c) (<= c ?Z))
                           (and (<= ?0 c) (<= c ?9))
                           (member? c '(?- ?$ ?. ?_)))))
                llvm/ordinary-char?))

(define-function llvm/escape-local-identifier (name)
  (llvm/escape-identifier () name))

(define-function llvm/escape-global-identifier (name)
  (llvm/escape-identifier +maru-label-prefix+ name))

;;;
;;; Operands
;;;

(define-function define-operand/make-setters (type-name fields)
  (when (pair? fields)
    (cons `(set (slot-value ,type-name ,(car fields) self) ,(car fields))
          (define-operand/make-setters type-name (cdr fields)))))

(define-form define-operand (name super . rest)
  (let* ((direct-slots	(pop rest))
         (type-name	(symbol->type-name name))
         (type		(eval `(define-record ,type-name ,(when super (symbol->type-name super))
                                 ,direct-slots)))
         (effective-slots (<record>-effective-slots type)))
    (assert (is <record> type))
    (eval `(define-function ,name ,effective-slots
             (let ((self (new ,type-name)))
               ,@(define-operand/make-setters type-name effective-slots)
               self)))
    (when rest
      `(define-print-method ,type-name (print-all -stream- ,@rest)))))

(define-operand		GLOBAL		() (name)		"@"(llvm/escape-global-identifier self.name))
(define-operand		EXTERNAL    GLOBAL ()			"@"self.name)
(define-operand		LOCAL		() (name)		"%"(llvm/escape-local-identifier self.name))
(define-operand		LITERAL		() (value)		self.value)
;; TODO delete the value slot
(define-operand		CONSTANT	() (name value)		self.name)
(define-operand		STACK-CELL	() (id)			"%"(llvm/escape-local-identifier (concat-string "t" (number->string self.id))))
(define-operand		LABEL		() (name)		(llvm/escape-local-identifier self.name))

(define-form UNIQUE-LABEL ()
  `(LABEL (new-label-name -c-)))

(define-function local? (obj)
  (= <LOCAL> (type-of obj)))

(define-function temp? (obj)
  (= <STACK-CELL> (type-of obj)))

(define-function closure-object-label (name)
  (GLOBAL (if (feature redefinable-functions-in-target)
              (concat-string (symbol->string name) ".obj")
            name)))

;;;
;;; compiler infrastructure
;;;

(define-record <compiler> ()
  (level
   temp-counter
   temp-limit
   free-stack-cells
   gen-buffer
   current-value              ; the output of the previous-instruction
   ))

(define-function new-temp-index (c)
  (with-instance-accessors c <compiler>
    (let ((i c.temp-counter))
      (incr c.temp-counter)
      (when (< c.temp-limit c.temp-counter)
        (set c.temp-limit c.temp-counter))
      i)))

(define-function new-stack-cell (-c-)
  (STACK-CELL (new-temp-index -c-)))

(define-function alloc-stack-temp (-c-)
  (or (pop (<compiler>-free-stack-cells -c-))
      (new-stack-cell -c-)))

(define-function %free-temp (-c- obj)
  (when (is <STACK-CELL> obj)
    (push (<compiler>-free-stack-cells -c-) obj)))

(define-function %free-temps (-c- temps)	(list-do temp temps (%free-temp -c- temp)))
(define-form free-temp (temp)			`(%free-temp -c- ,temp))
(define-form free-temps (temp)			`(%free-temps -c- ,temp))

(define *word-alias* ())
(define *small-alias* ())
(define *bool-alias* ())
(define *dead-oop-list* ())

(define-function bool-alias-find (nm table)
  (let ((cur table) (res ()))
    (while (and (pair? cur) (not res))
      (if (equal nm (car (car cur))) (set res (car cur)))
      (set cur (cdr cur)))
    res))

(define-function record-bool-alias (outreg boolreg)
  (set *bool-alias*
       (cons (cons (<LOCAL>-name outreg) boolreg) *bool-alias*)))

(define-function dead-oop? (reg)
  (let ((nm (if (local? reg) (<LOCAL>-name reg) reg)))
    (member? nm *dead-oop-list*)))

(define-function small-alias-find (nm table)
  (let ((cur table) (res ()))
    (while (and (pair? cur) (not res))
      (if (equal nm (car (car cur))) (set res (car cur)))
      (set cur (cdr cur)))
    res))

(define-function record-small-alias (outreg ty wordreg)
  (set *small-alias*
       (cons (cons (<LOCAL>-name outreg) (cons ty wordreg))
             *small-alias*)))
(define *cur-fn-name* ())

(define-function word-alias-find (nm table)
  (let ((cur table) (res ()))
    (while (and (pair? cur) (not res))
      (if (equal nm (car (car cur))) (set res (car cur)))
      (set cur (cdr cur)))
    res))

(define-function word-operand (tmp inp -c-)
  (let ((hit (word-alias-find (<LOCAL>-name inp) *word-alias*)))
    (if hit
        (cdr hit)
      (let ((shit (small-alias-find (<LOCAL>-name inp) *small-alias*)))
        (if shit
            (let ((ty (car (cdr shit))) (wr (cdr (cdr shit))))
              (println "	" tmp " = zext " ty " " wr " to %word")
              tmp)
          (let ()
            (println "	" tmp " = ptrtoint %oop " inp " to %word")
            tmp))))))

(define-function record-word-alias (outreg wordreg)
  (set *word-alias*
       (cons (cons (<LOCAL>-name outreg) wordreg) *word-alias*)))


(define-function accessible-variable-or-die (var -c-)
  (or (global-variable? var)
      (let ((comp-level	(<compiler>-level -c-))
            (var-level	(<env>-level (<variable>-env var))))
        (when (< var-level comp-level)
          (error "cannot access variable "var", closures are not yet supported by the compiler.")))))

;;;
;;; Instructions
;;;

(define-record <instruction> ()
  ;; TODO some of these slots are the same for all instances; they should reside on the type
  (regs
   has-input?
   n-regs
   produces-output?
   ))

(define-function %emit-form/mm-params (index types)
  (when (pair? types)
    (let ((param-name (string->symbol (concat-string "$" (number->string index)))))
      (cons (list (awhen (and (not (= (first types) '_))
                              (first types))
                    (symbol->type-name it))
                  param-name)
            (%emit-form/mm-params (+ index 1) (cdr types))))))

(define-function %emit-form/reg-accessor (index)
  (let ((var-name (string->symbol (concat-string "$reg" (number->string (+ index 1)))))
        (body `(array-at __regs__ ,index)))
    (list var-name () `((_) ',body))))

(define-function %emit-form/reg-accessors (index)
  (when (<= 0 index)
    (cons (%emit-form/reg-accessor index)
          (%emit-form/reg-accessors (- index 1)))))

(define-function %define-instruction/emit-forms (instr-name n-regs type-name emit-forms)
  (when (pair? emit-forms)
    (let* ((emit-form (first emit-forms))
           (args (first emit-form))
           (body (rest emit-form)))
      ;; TODO what about dispatching on -c-?
      ;; (cons `(define-multimethod emit-instruction ((<llvm-compiler> -c-) (,type-name self) ,@(%emit-form/mm-params 1 args))
      (cons `(define-multimethod emit-instruction (-c- (,type-name self) ,@(%emit-form/mm-params 1 args))
               ;;(println "; emitting " self)
               (let ((__regs__ (<instruction>-regs self)))
                 (with-forms (,@(%emit-form/reg-accessors (- n-regs 1)))
                   ,@body)))
            (%define-instruction/emit-forms instr-name n-regs type-name (rest emit-forms))))))

;; FIXME n-regs should be extracted from the definition
(define-form define-instruction/emit-forms (instr-name n-regs . emit-forms)
  `(let ()
     ,@(%define-instruction/emit-forms instr-name n-regs (symbol->type-name instr-name) emit-forms)))

;; (define-instruction name (has-input? n-regs produces-output?) emit-forms)
(define-form define-instruction (instr-name reg-spec . emit-forms)
  (let ((has-input?		(first reg-spec))
        (n-regs			(or (second reg-spec) 0))
        (produces-output?	(third reg-spec))
        (type-name		(symbol->type-name instr-name))
        (singleton-name		(concat-symbol instr-name '-instance)))
    `(let ()
       (define-record ,type-name <instruction> ())
       ;;(define-print-method ,type-name (print-all -stream- ,(symbol->string name)))
       (define ,singleton-name (make ,type-name
                                 (has-input?		,has-input?)
                                 (n-regs		',n-regs)
                                 (produces-output?	,produces-output?)))
       (define-function ,instr-name (regs)
         (if regs
             (make ,type-name
               (regs			regs)
               (has-input?		,has-input?)
               (n-regs			',n-regs)
               (produces-output?	,produces-output?))
           ,singleton-name))

       ,@(%define-instruction/emit-forms instr-name n-regs type-name emit-forms))))

;;;
;;; Emission
;;;

(define-generic emit-instruction)

(define-form emit (instr-name . args)
  `(%emit -c- ,instr-name (list ,@args)))

(define-instruction COMMENT	()
  ;; just a default that can be redefined
  ((pair)			(print "; ") (apply println $1)))

(define-function %emit (-c- factory args)
  (let* ((instr (factory ())))
    (when (and (<= 3 *compiler-verbosity*)
               (not (is <COMMENT> instr)))
      ;; TODO move this into emit-instruction?
      (print-all *debug-output* "; EMIT of "instr", args: "args"\n"))
    (apply emit-instruction (cons -c- (cons instr args)))))

(define-form comp (obj)
  `(let ((__obj__ ,obj))
     (emit-comment 2 "COMPILE of "__obj__)
     (compile __obj__ -c-)
     (<compiler>-current-value -c-)))

(define-form gen (instr-name . args)
  `(%gen -c- ,instr-name (list ,@(map (lambda (arg)
                                         (if (= '$ arg)
                                             '(<compiler>-current-value -c-)
                                           arg))
                                       args))))

(define mark-tail-calls)

(define-function entry-alias-info (entry)
  ;; returns (out-local kind) for inttoptr-producing instruction entries
  (let* ((instr (car entry))
         (tname (<type>-name (type-of instr)))
         (regs (<instruction>-regs instr))
         (n (array-length regs)))
    (cond
      ((member? tname (list (symbol->type-name 'EQ) (symbol->type-name 'LE)
                            (symbol->type-name 'LT) (symbol->type-name 'GE)
                            (symbol->type-name 'GT)
                            (symbol->type-name 'ADD) (symbol->type-name 'SUB)
                            (symbol->type-name 'MUL) (symbol->type-name 'DIV)
                            (symbol->type-name 'AND) (symbol->type-name 'OR)
                            (symbol->type-name 'XOR) (symbol->type-name 'ASL)
                            (symbol->type-name 'ASR)))
       (if (>= n 4) (list (array-at regs 3)
                          (if (member? tname (list (symbol->type-name 'EQ) (symbol->type-name 'LE)
                                                   (symbol->type-name 'LT) (symbol->type-name 'GE)
                                                   (symbol->type-name 'GT)))
                              "bool" "word"))
         ()))
      ((member? tname (list (symbol->type-name 'NEG) (symbol->type-name 'LOGIC-NOT)))
       (if (>= n 3) (list (array-at regs 2) "word") ()))
      ((equal tname (symbol->type-name 'LOAD-I8))
       (if (>= n 4) (list (array-at regs 3) "small") ()))
      ((equal tname (symbol->type-name 'STORE-I8))
       (if (>= n 5) (list (array-at regs 4) "word") ()))
      ((equal tname (symbol->type-name 'INTTOPTR))
       (if (>= n 1) (list (array-at regs 0) "word") ()))
      (else ()))))

(define-function arg-refs-local? (arg name)
  (cond
    ((local? arg) (equal (<LOCAL>-name arg) name))
    ((pair? arg)
     (or (arg-refs-local? (car arg) name)
         (arg-refs-local? (cdr arg) name)))
    (else false)))

(define-function args-refs-local? (args name)
  (if (not (pair? args)) false
      (or (arg-refs-local? (car args) name)
          (args-refs-local? (cdr args) name))))

(define-function alias-consumed-position? (tname idx kind)
  (cond
    ((member? tname (list (symbol->type-name 'EQ) (symbol->type-name 'LE)
                          (symbol->type-name 'LT) (symbol->type-name 'GE)
                          (symbol->type-name 'GT)
                          (symbol->type-name 'ADD) (symbol->type-name 'SUB)
                          (symbol->type-name 'MUL) (symbol->type-name 'DIV)
                          (symbol->type-name 'AND) (symbol->type-name 'OR)
                          (symbol->type-name 'XOR) (symbol->type-name 'ASL)
                          (symbol->type-name 'ASR)))
     (or (= idx 0) (= idx 1)))
    ((equal tname (symbol->type-name 'NEG)) (= idx 0))
    ((equal tname (symbol->type-name 'BRIF))
     (and (= idx 0) (equal kind "bool")))
    ((member? tname (list (symbol->type-name 'LOAD-I8)
                          (symbol->type-name 'LOAD-CELL)
                          (symbol->type-name 'LOAD-OOP)
                          (symbol->type-name 'STORE-I8)
                          (symbol->type-name 'STORE-CELL)
                          (symbol->type-name 'STORE-OOP)))
     (or (= idx 1) (and (= idx 2) (equal kind "small")
                        (equal tname (symbol->type-name 'STORE-I8)))))
    (else false)))

(define-function entry-live-refs-local? (entry name kind)
  (let* ((instr (car entry)) (args (cdr entry))
         (tname (<type>-name (type-of instr)))
         (cur args) (i 0) (found false))
    (while (and (pair? cur) (not found))
      (if (and (arg-refs-local? (car cur) name)
               (not (alias-consumed-position? tname i kind)))
          (set found true))
      (set cur (cdr cur)) (set i (+ i 1)))
    found))

(define-function later-live-refs-local? (buffer start end name kind)
  (let ((i start) (found false))
    (while (and (< i end) (not found))
      (if (entry-live-refs-local? (array-at buffer i) name kind) (set found true))
      (set i (+ i 1)))
    found))

(define-function compute-dead-oops (buffer n)
  (set *dead-oop-list* ())
  (let ((i 0))
    (while (< i n)
      (let* ((entry (array-at buffer i))
             (info (entry-alias-info entry)))
        (if (pair? info)
            (let ((out (car info)) (kind (car (cdr info))))
              (if (and (local? out)
                       (not (later-live-refs-local? buffer (+ i 1) n
                                                    (<LOCAL>-name out) kind)))
                  (set *dead-oop-list*
                       (cons (<LOCAL>-name out) *dead-oop-list*))))))
      (set i (+ i 1)))))

(define-function emit-gen-buffer (-c-)
  (mark-tail-calls (<compiler>-gen-buffer -c-))
  (set *word-alias* ())
  (set *small-alias* ())
  (set *bool-alias* ())
  (let* ((buffer (<compiler>-gen-buffer -c-))
         (n (array-length buffer))
         (i 0))
    (compute-dead-oops buffer n)
    (while (< i n)
      (let* ((entry (array-at buffer i))
             (instr (car entry))
             (args (cdr entry))
             (lit-out (if (and (equal (symbol->type-name 'LOAD) (<type>-name (type-of instr)))
                               (pair? args) (is <LITERAL> (car args)))
                          (array-at (<instruction>-regs instr) 0) ()))
             (dead-lit
              (and (local? lit-out)
                   (not (later-live-refs-local? buffer (+ i 1) n (<LOCAL>-name lit-out) "word")))))
        (if dead-lit
            (record-word-alias lit-out (car args))
          (do
            ;; GENE = GEN Emit
            (emit-comment 3 "GENE of "(first entry)", args: "(rest entry))
            (apply emit-instruction (cons -c- entry)))))
      (set i (+ i 1)))))

(define-selector compile-definition)
(define-selector compile-call-to)
(define-selector emit-prelude _) ; default is NOP

(require "source/streams-min-late.l")
(require "source/files.l")

(define closure-code-label) ; forward

;; Shall we map function params directly to LLVM IR function params?
;; NOTE: They are read-only in LLVM IR, and as of now eval.l violates this assumption.
(define-constant +function-parameters-are-read-only+ ())

;; we can't say anything smarter than this, because the LLVM IR doesn't have a NOT primitive.
;; so, let's just define a macro instead of a full compiler primitive.
(eval-in-target
 '(define-form bitwise-not (value)
   `(bitwise-xor ,value -1)))

;; TODO these should be groveled with the cgrov... but keep in mind
;; that the linux platform should be able to eventually emit an elf
;; binary without any external dependencies.
(define *C-type->llvm-type*
    (concat-list
     '((void		void))
     (case (target-value target/cell-size/bits)
       (32
        '((int			i32)
          (long			i32)
          (unsigned-long	i32)
          (size_t		i32)
          (ssize_t		i32)
          (mode_t		i32)
          (off_t		i32)
          (pid_t		i32)))
       (64
        '((int			i32)
          (long			i64)
          (unsigned-long	i64)
          (size_t		i64)
          (ssize_t		i64)
          (mode_t		i64)
          (off_t		i64)
          (pid_t		i32)))
       (else
        (error "unexpected word size in target/cell-size/bits: "(target-value target/cell-size/bits))))))

(define-function C-type->llvm-type (type)
  (cond
    ((pair? type)
     (cond
       ((= '* (first type))
        (concat-string (symbol->string (C-type->llvm-type (second type)))
                       "*"))
       (else
        (error "C-type->llvm-type has failed for "type))))
    ((= '* type)
     '%oop)
    ((string? type)                     ; KLUDGE or is it?
     type)
    (else
     (aif (assq type *C-type->llvm-type*)
         (second it)
       (error "C-type->llvm-type has failed for "type)))))

(define-function llvm-type-bitsize (type)
  (assert (symbol? type))
  (case type
    (%oop	(target-value target/cell-size/bits))
    (void	0)
    (else
     (let ((entry (assq type '((i64 . 64) (i32 . 32) (i16 . 16) (i8 . 8)))))
       (unless entry
         (error "llvm-type-bitsize: unexpected type "type))
       (cdr entry)))))

;;;
;;; Compiler early
;;;
(define-record <llvm-compiler> <compiler>
  (reg-counter
   label-counter
   lit-cache
   last-label))

(define-function llvm-compiler (level)
  (make <llvm-compiler>
    (level			level)
    (temp-counter		0)
    (temp-limit			0)
    (gen-buffer			(array))
    (current-value		())

    (reg-counter		0)
    (label-counter		0)
    (lit-cache			())
    (last-label			(LABEL "entry"))))

;;;
;;; LLVM IR Instructions
;;;
(define-function emit-llvm-fn-type (return-type param-types vararg?)
  (let ((first? true))
    (print return-type " (")
    (list-do param-type param-types
      (if first? (set first? false) (print ", "))
      (print param-type))
    (when vararg?
      (unless first? (print ", "))
      (print "..."))
    (print ")")))

(define-function emit-llvm-fn-type-for-expr (self)
  ;; TODO optimize
  (let ((param-types (map (lambda _ '%oop) (<expr>-parameters self))))
    (emit-llvm-fn-type '%oop param-types ())))

(define-function emit-llvm-C-fn-type (ffn print-name?)
  (print (C-type->llvm-type (<C-function>-return-type ffn)) " ")
  (when print-name?
    (print "@"(<C-function>-name ffn)))
  (print "(")
  (let ((first? true)
        (param-types (<C-function>-parameter-types ffn)))
    (list-do param-type (if (<C-function>-vararg? ffn)
                            (concat-list param-types (list "..."))
                          param-types)
      (if first?
          (set first? ())
        (print ", "))
      (print (C-type->llvm-type param-type))))
  (print ")"))

(define-function emit-llvm-call (result-reg name args return-type param-types vararg? tail?)
  (let ((void? (= return-type 'void)))
    (print "	")
    (unless void?
      (print result-reg" = " ))
    (if (equal tail? 'musttail)
        (print "musttail call ")
        (if (equal tail? 'tail)
            (print "tail call ")
          (print "call ")))
    (if vararg?
        (emit-llvm-fn-type return-type param-types vararg?) ; LLVM only demands a full type when calling a vararg fn
      (print return-type))              ; short version
    (print " "name"(")
    (map (let ((first? true))
           (lambda (arg)
             (let ((param-type (or (pop param-types) '%oop)))
               ;; TODO FIXME this ... situation is messy
               (when (= param-type '...)
                 (set param-type '%oop))
               (if first?
                   (set first? ())
                 (print ", "))
               (print param-type " " arg))))
         args)
    (println ")")))

;; Re parens and sans parens versions: it reflects LLVM's dual
;; grammar: instructions vs constants. The design is a compromise
;; between expression-like constants and instruction-like runtime
;; code. It's baked into the LLVM grammar and won't ever change, so we
;; have to deal with it ourselves.
(define-function emit/header->payload (dest input)
  (println "	"dest" = getelementptr %\"<header>\", %\"<header>\"* "input", i32 1"))

(define-function emit/header->payload/in-constants (input)
  (print "getelementptr (%\"<header>\", %\"<header>\"* "input", i32 1)"))

(define-instruction INLINE	()
  ((string)			(print $1))
  ((pair)			(apply print $1)))

(define-instruction DEFINE	()
  ((CONSTANT string)		(let ((length (+ 1 (string-length $2))))
				  (println $1" = private unnamed_addr constant [" length " x i8] c" (llvm/escape-string $2 true))))
  ((GLOBAL long)		(print $1" = global %oop ")
                                (if (= 0 $2)
                                    (println "null")
                                  (println "inttoptr (%word "$2" to %oop)"))))

(define-instruction DECLARE	()
  ((C-function)			(print "declare ") (emit-llvm-C-fn-type $1 true) (println))
  ((C-variable)			(print "@"(<C-variable>-name $1)" = external ")
                                (awhen (<C-variable>-attributes $1)
                                  (print-list it " "))
                                (println " global "(C-type->llvm-type (<C-variable>-type $1)))))

(define-instruction ALLOCA	()
  ((STACK-CELL)			(println "	"$1" = alloca %oop")))

(define-instruction SEXT	(true 1 true)
  ((LOCAL _ _)			(println "	"$reg1" = sext "$2" "$1" to "$3)))

(define-instruction INTTOPTR	(true 1 true)
  ((LOCAL _)			(if (not (dead-oop? $reg1))
                                    (println "	"$reg1" = inttoptr "$2" "$1" to %oop"))
                                (when (equal $2 '%word)
                                  (record-word-alias $reg1 $1))))

(define-instruction BITCAST	(true 1 true)
  ((_ _ _)			(println "	"$reg1" = bitcast "$2" "$1" to "$3)))

(define-instruction RET		(false 1 false)
  ((LITERAL)			(println "	"$reg1" = inttoptr %word "$1" to %oop")
                                (println "	ret %oop "$reg1))
  ;; ((STACK-CELL)			(println "	"$reg1" = load %oop, %oop* "$1)
  ;;       			(println "	ret %oop "$reg1))
  ((LOCAL)			(println "	ret %oop "$1)))

(define-instruction LOAD	(false 1 true)
  ;; args: ptr type (for method dispatch)
  ((LITERAL long)		(println "	"$reg1" = inttoptr %word "$1" to %oop")
                                (record-word-alias $reg1 $1))
  ((STACK-CELL _)		(println "	"$reg1" = load %oop, %oop* "$1))
  ((GLOBAL _)			(println "	"$reg1" = load %oop, %oop* "$1))
  ((GLOBAL string)		(if (feature emit-with-object-headers)
                                    (emit/header->payload $reg1 $1)
                                  (println "	"$reg1" = load %oop, %oop* "$1)))
  ((GLOBAL expr)		(if (feature redefinable-functions-in-target)
                                    (println "	"$reg1" = load %oop, %oop* "$1) ; this could be a call-next-method
                                  (if (feature emit-with-object-headers)
                                      (emit/header->payload $reg1 $1)
                                    (println "	"$reg1" = getelementptr %oop, %oop* "$1", %word 0"))))
  ;; literals: closures, strings
  ((CONSTANT _)			(if (feature emit-with-object-headers)
                                    (emit/header->payload $reg1 $1)
                                  ;; just an alias to set the output value
                                  (println "	"$reg1" = bitcast ptr "$1" to %oop")))
  ((GLOBAL C-function)		(print "	"$reg1" = bitcast ")
				(emit-llvm-C-fn-type $2 false)
				(println "* @" (<C-function>-name $2) " to %oop"))
  ((GLOBAL C-variable)		(let ((type (C-type->llvm-type (<C-variable>-type $2))))
                                  (println "	"$reg1" = load "type", "type"* @"(<C-variable>-name $2)))))

(define-instruction STORE	(true 0 false)
  ((_ _)			(println "	store %oop "$1", %oop* "$2))
  ((LOCAL C-variable)		(let ((type (C-type->llvm-type (<C-variable>-type $2))))
				  (println "	store "type" "$1", "type"* @"(<C-variable>-name $2)))))

(define-instruction ADDR	(false 2 true)
  ((CONSTANT string)		(let* ((str (<CONSTANT>-value $1))
                                       (length (+ 1 (string-length str))))
                                  (println "	"$reg2" = getelementptr [" length " x i8], [" length " x i8]* "$1", %word 0, %word 0")))
  ((CONSTANT array)		(let* ((arr (<CONSTANT>-value $1))
                                       (length (array-length arr)))
                                  (println "	"$reg2" = getelementptr %oop, %oop "$1", %word 0")))
  ((_ _)			(println "	"$reg2" = getelementptr %oop, %oop "$1", %word 0")))

;; llvm.sponentry is only supported on arm64
;; reported as: https://github.com/llvm/llvm-project/issues/164427
;; https://llvm.org/docs/LangRef.html#id419
(if (= 'aarch64 (slave-value target/arch))
    (define-instruction SPONENTRY	(false 1 true)
      (()				(println "	"$reg1" = call ptr @llvm.sponentry()")))
  ;; therefore we need to do this complicated version (it's llvm.frameaddress() + 1 pointer)
  (define-instruction SPONENTRY	(false 2 true)
    (()				(println "	"$reg1" = call ptr @llvm.frameaddress(i32 0)")
     (println "	"$reg2" = getelementptr %oop, %oop "$reg1", %word 1"))))

(define-instruction CALL	(false 2 true)
  ;; NOTE only the third variant uses two tmp's; first two ignores/"wastes" $reg1
  ((GLOBAL _)			(emit-llvm-call $reg2
                                                $1
                                                $2
                                                '%oop
                                                (map (lambda _ '%oop) $2) ; param types
                                                ()
                                                ()))
  ((C-function _)		(emit-llvm-call $reg2
                                                (EXTERNAL (<C-function>-name $1))
                                                $2
                                                (C-type->llvm-type (<C-function>-return-type $1))
                                                (map C-type->llvm-type (<C-function>-parameter-types $1))
                                                (<C-function>-vararg? $1)
                                                ()))
  ((LOCAL _)			(let ((param-types (map (lambda _ '%oop) $2)))
                                  (emit-llvm-call $reg2 $1 $2 '%oop param-types () ()))))

(define-instruction TAILCALL	(false 2 true)
  ;; 0550: tail-position direct global call (caller function has no stack address taken)
  ((GLOBAL _)			(emit-llvm-call $reg2
                                                $1
                                                $2
                                                '%oop
                                                (map (lambda _ '%oop) $2)
                                                ()
                                                'tail)))

(define-instruction MUSTTAILGLOBAL	(false 2 true)
  ;; 0554: self-recursive tail call with matching ABI — guaranteed tail call
  ((GLOBAL _)			(emit-llvm-call $reg2
                                                $1
                                                $2
                                                '%oop
                                                (map (lambda _ '%oop) $2)
                                                ()
                                                'musttail)))

(define-function mark-tail-calls (buffer)
  ;; 0550/0554: mark direct tail calls; self-recursive calls become MUSTTAILGLOBAL.
  ;; If any ADDR takes the address of a stack cell in this buffer, skip all marking.
  (let ((n (array-length buffer)) (has-stack-addr false) (i 0))
    (while (< i n)
      (let* ((entry (array-at buffer i))
             (instr (car entry))
             (args (cdr entry)))
        (if (and (is <ADDR> instr) (pair? args) (temp? (car args)))
            (set has-stack-addr true)))
      (set i (+ i 1)))
    (unless has-stack-addr
      (set i 0)
      (while (< i n)
        (let* ((entry (array-at buffer i))
               (instr (car entry)))
          (if (and (is <CALL> instr)
                   (pair? (cdr entry))
                   (is <GLOBAL> (car (cdr entry))))
              (let ((outreg (array-at (<instruction>-regs instr) 1))
                    (j (+ i 1)))
                (while (and (< j n) (is <COMMENT> (car (array-at buffer j))))
                  (set j (+ j 1)))
                (if (and (< j n)
                         (is <RET> (car (array-at buffer j)))
                         (pair? (cdr (array-at buffer j)))
                         (= outreg (car (cdr (array-at buffer j)))))
                    (let* ((tg (car (cdr entry)))
                           (tgname (if (is <GLOBAL> tg) (<GLOBAL>-name tg) ""))
                           (selfcall (and *cur-fn-name* (equal tgname *cur-fn-name*)))
                           (newinstr (if selfcall
                                         (MUSTTAILGLOBAL (<instruction>-regs instr))
                                       (TAILCALL (<instruction>-regs instr)))))
                      (set (array-at buffer i)
                           (cons newinstr (cdr entry))))))))
          (set i (+ i 1))))))


(define-instruction DEFLABEL	()
  ((LABEL)			(println $1":")))

(define-instruction BR		()
  ((LABEL)			(println "	br label %"$1)))

(define-instruction BRIF	(true 1 false)
  ((LOCAL LABEL LABEL)
   (let ((hit (bool-alias-find (<LOCAL>-name $1) *bool-alias*)))
     (if hit
         (println "	br i1 " (cdr hit) ", label %"$2", label %"$3)
       (do
         (println "	"$reg1" = icmp ne %oop "$1", null")
         (println "	br i1 "$reg1", label %"$2", label %"$3))))))

(define-instruction PHI		(false 1 true)
  ((LOCAL LABEL LOCAL LABEL)
   (println "	"$reg1" = phi %oop [ "$1", %"$2" ], [ "$3", %"$4" ]")))

(define-function emit/neg-local (val r1 r2 r3 -c-)
  (let ((w1 (word-operand r1 val -c-)))
    (println "	"r2" = sub nsw %word 0, "w1)
    (if (not (dead-oop? r3))
        (println "	"r3" = inttoptr %word "r2" to %oop"))
    (record-word-alias r3 r2)))

(define-instruction NEG		(true 3 true)
  ((LOCAL)			(emit/neg-local $1 $reg1 $reg2 $reg3 -c-)))

(define-instruction LOGIC-NOT	(true 3 true)
  ((LOCAL)			(println "	"$reg1" = icmp eq %oop "$1", null")
				(println "	"$reg2" = zext i1 "$reg1" to %word")
				(if (not (dead-oop? $reg3))
                                    (println "	"$reg3" = inttoptr %word "$reg2" to %oop"))
                                (record-word-alias $reg3 $reg2)))

(define-form define-cmp-instruction (instr-name llvm-comparator)
  `(define-instruction ,instr-name (true 4 true)
    ((LOCAL LOCAL)
     (let ((w1 (word-operand $reg1 $1 -c-))
           (w2 (word-operand $reg2 $2 -c-)))
       (println "	"$reg3" = icmp " ,llvm-comparator " %word "w1", "w2)
       (if (not (dead-oop? $reg4))
           (println "	"$reg4" = inttoptr i1 "$reg3" to %oop"))
       (record-small-alias $reg4 "i1" $reg3)
       (record-bool-alias $reg4 $reg3)))))

(define-cmp-instruction LT "slt")
(define-cmp-instruction LE "sle")
(define-cmp-instruction EQ "eq")
(define-cmp-instruction GE "sge")
(define-cmp-instruction GT "sgt")
;;(define-cmp-instruction NE "ne")

(define-form define-arithmetic-instruction (instr-name llvm-op)
  `(define-instruction ,instr-name (true 4 true)
    ((LOCAL LOCAL)
     (let ((w1 (word-operand $reg1 $1 -c-))
           (w2 (word-operand $reg2 $2 -c-)))
       (println "	"$reg3" = " ,llvm-op " %word "w1", "w2)
       (if (not (dead-oop? $reg4))
           (println "	"$reg4" = inttoptr %word "$reg3" to %oop"))
       (record-word-alias $reg4 $reg3)))))

(define-arithmetic-instruction ADD "add")
(define-arithmetic-instruction SUB "sub")
(define-arithmetic-instruction MUL "mul")
(define-arithmetic-instruction DIV "sdiv")

(define-arithmetic-instruction AND "and")
(define-arithmetic-instruction OR  "or")
(define-arithmetic-instruction XOR "xor")

(define-arithmetic-instruction ASL "shl")
(define-arithmetic-instruction ASR "ashr")

(define-function emit/load-i8-local (base idx r1 r2 r3 r4 -c-)
  (let ((w1 (word-operand r1 idx -c-)))
    (println "	"r2" = getelementptr i8, %oop "base", %word "w1)
    (println "	"r3" = load i8, %oop "r2)
    (if (not (dead-oop? r4))
        (println "	"r4" = inttoptr i8 "r3" to %oop"))
    (record-small-alias r4 "i8" r3)))

(define-function emit/load-cell-local (base idx r1 r2 r3 -c-)
  (let ((w1 (word-operand r1 idx -c-)))
    (println "	"r2" = getelementptr i8, %oop "base", %word "w1)
    (println "	"r3" = load %oop, %oop "r2)))

(define-function emit/load-oop-local (base idx r1 r2 r3 -c-)
  (let ((w1 (word-operand r1 idx -c-)))
    (println "	"r2" = getelementptr %oop, %oop "base", %word "w1)
    (println "	"r3" = load %oop, %oop "r2)))

(define-function emit/store-i8-local (base idx val r1 r2 r3 r4 r5 -c-)
  (let* ((w1 (word-operand r1 idx -c-))
         (shit (small-alias-find (<LOCAL>-name val) *small-alias*))
         (direct (and shit (equal (car (cdr shit)) "i8")))
         (i8v (if direct (cdr (cdr shit))
                 (do
                   (println "	"r3" = ptrtoint %oop "val" to i8")
                   r3))))
    (println "	"r2" = getelementptr i8, %oop "base", %word "w1)
    (println "	store i8 "i8v", %oop "r2)
    (println "	"r4" = zext i8 "i8v" to %word")
    (if (not (dead-oop? r5))
        (println "	"r5" = inttoptr %word "r4" to %oop"))
    (record-word-alias r5 r4)))

(define-function emit/store-cell-local (base idx val r1 r2 -c-)
  (let ((w1 (word-operand r1 idx -c-)))
    (println "	"r2" = getelementptr i8, %oop "base", %word "w1)
    (println "	store %oop "val", %oop "r2)))

(define-function emit/store-oop-local (base idx val r1 r2 -c-)
  (let ((w1 (word-operand r1 idx -c-)))
    (println "	"r2" = getelementptr %oop, %oop "base", %word "w1)
    (println "	store %oop "val", %oop "r2)))

;; args: baseptr, index
(define-instruction LOAD-I8	(true 4 true)
  ((LOCAL LOCAL)		(emit/load-i8-local $1 $2 $reg1 $reg2 $reg3 $reg4 -c-)))

;; args: baseptr, byteindex
(when-at-expand (feature memory-block)
  (define-instruction LOAD-CELL	(true 3 true)
    ((LOCAL LOCAL)		(emit/load-cell-local $1 $2 $reg1 $reg2 $reg3 -c-))))

;; args: baseptr, cellindex
(define-instruction LOAD-OOP	(true 3 true)
  ((LOCAL LOCAL)		(emit/load-oop-local $1 $2 $reg1 $reg2 $reg3 -c-))
  ((LOCAL LITERAL)		(println "	"$reg1" = getelementptr %oop, %oop "$1", %word "$2)
				(println "	"$reg3" = load %oop, %oop "$1)))

;; args: baseptr, byteindex, value
(define-instruction STORE-I8	(true 5 true)
  ((LOCAL LOCAL LOCAL)		(emit/store-i8-local $1 $2 $3 $reg1 $reg2 $reg3 $reg4 $reg5 -c-)))

;; args: baseptr, byteindex, value
(when-at-expand (feature memory-block)
  (define-instruction STORE-CELL	(true 2 true)
    ((LOCAL LOCAL LOCAL)	(emit/store-cell-local $1 $2 $3 $reg1 $reg2 -c-))))

;; args: baseptr, cellindex, value
(define-instruction STORE-OOP	(true 2 true)
  ((LOCAL LOCAL LOCAL)		(emit/store-oop-local $1 $2 $3 $reg1 $reg2 -c-)))

;;;
;;; Compiler
;;;

(define-function new-reg-name (base -c-)
  (concat-string base (number->string (incr (<llvm-compiler>-reg-counter -c-)))))

(define-function new-label-name (-c-)
  (concat-string "L" (number->string (incr (<llvm-compiler>-label-counter -c-)))))

(define-function %gen (-c- factory args)
  (let* ((instr-proto (factory ()))
         (instr (factory (let ((temps ()))
                           (times-do (<instruction>-n-regs instr-proto)
                             (push temps (LOCAL (new-reg-name "r" -c-))))
                           (list->array temps)))))
    (when (<instruction>-has-input? instr)
      (push args (<compiler>-current-value -c-)))
    (emit-comment 2 "GEN of "instr", args: " args)
    ;; update current-value
    (when (<instruction>-produces-output? instr)
      (assert (> (<instruction>-n-regs instr) 0))
      (set (<compiler>-current-value -c-)
           (array-at (<instruction>-regs instr)
                     (- (<instruction>-n-regs instr) 1))))
    ;; v0.0013: STORE-CELL/STORE-OOP return the stored value operand ($3)
    (when (and (<instruction>-produces-output? instr)
               (or (is <STORE-CELL> instr) (is <STORE-OOP> instr)))
      (set (<compiler>-current-value -c-)
           (car (cdr (cdr args)))))
    ;; 0534: 기본 블록 경계에서 리터럴 캐시 무효화 (다른 블록의 레지스터 재사용 금지)
    (when (or (is <DEFLABEL> instr) (is <BR> instr) (is <BRIF> instr) (is <RET> instr))
      (set (<llvm-compiler>-lit-cache -c-) ()))
    ;; 0537: 현재 기본 블록 라벨 추적 (PHI 선행자 라벨용)
    (when (is <DEFLABEL> instr)
      (set (<llvm-compiler>-last-label -c-) (car args)))
    ;; save into the gen buffer
    (array-append (<compiler>-gen-buffer -c-) (cons instr args))
    ()))

(define-function gen-literal (-c- val)
  ;; 0534: 같은 기본 블록에서 이미 물질화된 long 리터럴 레지스터를 재사용
  (let ((hit (assq val (<llvm-compiler>-lit-cache -c-))))
    (if hit
        (set (<compiler>-current-value -c-) (cdr hit))
      (let ()
        (%gen -c- LOAD (list (LITERAL val) 0))
        (set (<llvm-compiler>-lit-cache -c-)
             (cons (cons val (<compiler>-current-value -c-))
                   (<llvm-compiler>-lit-cache -c-)))
        (<compiler>-current-value -c-)))))

(define-function previous-instruction (-c-)
  (let* ((buffer (<compiler>-gen-buffer -c-))
         (idx (- (array-length buffer) 1)))
    (when (<= 0 idx)
      (first (array-at buffer idx)))))

;;;
;;; Emitting objects
;;;
;;; if you want to grok this, then you better head over to the x86 backend first...

;; KLUDGE this shouldn't be done by hand, but automated based on the type meta-data

;; TODO? maybe rename to COMPILE-LITERAL
(define-selector compile-object)

(define-selector compile (self -c-)
  (gen LOAD (compile-object self -c-) self))

(define *cstr-cache* ())

(define-function %str-cache-get (s cache)
  (let ((cur cache) (res ()))
    (while (and (pair? cur) (not (pair? res)))
      (if (equal s (car (car cur))) (set res (car cur)))
      (set cur (cdr cur)))
    (if (pair? res) (cdr res) ())))

(define-function emit-object/C-string (self -c-)
  ;; 0542: 동일 C 문자열 상수 중복 제거 (내용이 같은 cstr 는 한 번만 방출)
  (let ((hit (%str-cache-get self *cstr-cache*)))
    (if hit
        hit
      (let ((const (CONSTANT (GLOBAL (unique-name "cstr")) self)))
        (emit DEFINE const self)
        (set *cstr-cache* (cons (cons self const) *cstr-cache*))
        const))))

(define-method compile-object <undefined> (-c-)
  (LITERAL (target-value false)))

(define-method compile-object <string> (-c-)
  (emit-object/C-string self -c-))

;;;
;;; Compiling lambdas
;;;

(define-function compile/prog-into-temp (prog -c-)
  (assert (pair? prog) "compile/prog-into-temp: prog is empty") ; against silently storing an uninitialized EAX while compiling e.g. (let (x) ...)
  (while (pair? prog)
    (comp (car prog))
    (set prog (cdr prog)))
  (let ((temp (alloc-stack-temp -c-)))
    (gen STORE temp)
    temp))

(define-function emit/comma-separated-%oops (params)
  (let ((first? true))
    (list-do param params
      (if first?
          (set first? ())
        (print ", "))
      (print "%oop ")
      (print param))))

(define-function %function-attributes (name)
  ;; 0541: 콜드패스 두 함수의 인라인 폭주를 막는다 (0538 .text +53.9KB 원인)
  (let ((n (if (is <GLOBAL> name) (<GLOBAL>-name name) "")))
    (if (or (equal n "error-prologue.code") (equal n "error-epilogue.code"))
        " noinline cold"
      "")))

(define-function emit/function-prologue (name params)
  (print "define %oop "name"(")
  (emit/comma-separated-%oops params)
  (println ")" (%function-attributes name) " {"))

(define-function emit/function-epilogue ()
  (println "}"))

(define-function %param-written? (var forms)
  ;; 0535: 파라미터 var 가 본문에서 set 또는 address-of 되는가 (재귀 탐색)
  (if (not (pair? forms))
      ()
      (let ((head (car forms)))
        (if (and (pair? head)
                 (or (and (= (car head) (target-value set))
                          (pair? (cdr head))
                          (= (second head) var))
                     (and (= (car head) (target-value address-of))
                          (pair? (cdr head))
                          (= (second head) var))))
            true
            (or (%param-written? var head)
                (%param-written? var (cdr forms)))))))

(define-function emit-expr-code (self entry-point-label parent-comp)
  (let* ((body		(<expr>-body self))
         (-c-		(llvm-compiler (+ 1 (<compiler>-level parent-comp))))
         (parameters	(<expr>-parameters self))
         (init-param	(lambda (var)
                          (set (<variable>-value var)
                               (if (or +function-parameters-are-read-only+
                                       (not (%param-written? var body)))
                                   (LOCAL (<variable>-name var))
                                 (alloc-stack-temp -c-)))))
         (param-locs	(map init-param parameters))
         (param-decls	(map (lambda (var)
                               (LOCAL (<variable>-name var)))
                             parameters)))
    (emit-comment 3 "emitting <expr> "self", code: "(<expr>-body self))
    (list-do e body
      (comp e))

    (emit/function-prologue entry-point-label param-decls)
    ;; 0539: 명시적 entry 라벨 (phi 선행자로 쓰기 위함)
    (println "entry:")
    (set (<llvm-compiler>-last-label -c-) (LABEL "entry"))

    (unless +function-parameters-are-read-only+
      (free-temps param-locs))

    ;; all temps must be free-temp'ed properly at this point.
    (map (lambda (tmp)
           (emit ALLOCA tmp))
         (<compiler>-free-stack-cells -c-))

    ;; store the parameters in the temps (0535: 불변 파라미터는 LOCAL 그대로 사용, STORE 생략)
    (unless +function-parameters-are-read-only+
      (let ((decls param-decls) (locs param-locs))
        (while (pair? locs)
          (if (temp? (car locs))
              (emit STORE (car decls) (car locs)))
          (set locs (cdr locs))
          (set decls (cdr decls)))))

    ;; make sure we finish off with a ret
    (unless (= <RET> (type-of (previous-instruction -c-)))
      (gen RET (or (<compiler>-current-value -c-)
                   (LITERAL 0))))

    ;; emit the body from the gen buffer
    (set *cur-fn-name* (<GLOBAL>-name entry-point-label))
    (emit-gen-buffer -c-)
    (set *cur-fn-name* ())

    (emit/function-epilogue)))

(define-function closure-code-label (name)
  (GLOBAL name))

(define-function compile-expr (self name -c-)
  (emit-comment 1 "compiling fn "name", "self)
  (let ((entry-point-label (GLOBAL (or name (unique-name "fn")))))
    (emit-expr-code self entry-point-label -c-)
    entry-point-label))

;;;
;;; Compiling calls
;;;

(define-function gen-C-type->llvm-type (c-type -c-)
  (if (and (pair? c-type)
           (= '* (first c-type)))
      (let ()
        ;; all good
        )
      (let ((llvm-type (C-type->llvm-type c-type)))
        (case llvm-type
          (%oop)                        ; all good
          (void
           (when (<= 2 *compiler-verbosity*)
             (gen COMMENT (list "	void FFI value")))
           (gen-literal -c- 0))
          (else
           (let ((bitsize	(llvm-type-bitsize llvm-type))
                 (word-size	(target-value target/cell-size/bits)))
             (cond
               ((< bitsize word-size)
                (gen SEXT llvm-type '%word))

               ((> bitsize word-size)
                (error "This shouldn't happen: (> bitsize target/cell-size/bits) for FFI type " c-type))))
           (gen INTTOPTR '%word))))))

(define-function compile-call-form (op args -c-)
  (emit-comment 2 "compile-call: "op", args: "args)
  (safety 2 (assert (or (pair? op) (variable? op))))
  (let ((arg-regs (map (lambda (arg)
                         (when (<= 2 *compiler-verbosity*)
                           (gen COMMENT (list "arg " arg)))
                         (comp arg)
                         (<compiler>-current-value -c-))
                       args)))

    (let* ((op-value	(if (variable? op)
                            (<variable>-value op)
                          op))
           (n-params	(compile-call-to op-value op arg-regs -c-))
          (arity	(list-length args)))
      (when (and n-params
                 (not (= n-params arity)))
        (error "compile: calling "op" with the wrong number of arguments: "
               args", while expecting "n-params)))))

(let ((program-code-offset (slave-value (record/slot-index <target-function> 'program-code))))
  (define-function compile-call-to-<target-function> (arg-regs -c-)
    ;; TODO assert the type to be <target-function>
    ;; TODO assert nr of args = params
    (when (feature emit-with-object-headers)
      ;; i.e. this is a full <target-function> object. when the
      ;; feature is disabled then it's just a raw function pointer to
      ;; be called.
      (gen BITCAST '%oop "%\"<target-function>\"*")
      (gen LOAD-OOP (LITERAL program-code-offset)))
    (gen CALL $ arg-regs)
    ()))

(define-function compile-call-to-global-function (op arg-regs -c-)
  (if (feature redefinable-functions-in-target)
      (let ()
        (comp op)
        (compile-call-to-<target-function> arg-regs -c-))
    (gen CALL (closure-code-label (<variable>-name op)) arg-regs))
  ())

(define-method compile-call-to (slave-value <target-function>) (op arg-regs -c-)
  (comp op)
  (compile-call-to-<target-function> arg-regs -c-)
  ())

(define-method compile-call-to <STACK-CELL> (op arg-regs -c-)
  (comp op)
  (compile-call-to-<target-function> arg-regs -c-)
  ())

(define-method compile-call-to <LOCAL> (op arg-regs -c-)   ;; 0535: 불변 파라미터(SSA 로컬)를 통한 동적 호출
  (comp op)
  (compile-call-to-<target-function> arg-regs -c-)
  ())

(define-method compile-call-to <pair> (op arg-regs -c-)
  (comp op)
  (compile-call-to-<target-function> arg-regs -c-)
  ())

(define-method compile-call-to <expr> (op arg-regs -c-)
  (compile-call-to-global-function op arg-regs -c-)
  (expr-n-required-parameters self))

(define-method compile-call-to <C-function> (op arg-regs -c-)
  (let ((param-types self.parameter-types))
    (when (<= 2 *compiler-verbosity*)
      (gen COMMENT (list "	casting FFI args")))
    ;; for FFI calls we need to cast the non-pointer llvm args
    ;; using ptrtoint to the specific llvm type.
    (let ((param-type	())
          (new-arg-regs	())
          (arg		())
          (arg-lst	arg-regs)
          (param-lst	param-types))
      (while (set arg (pop arg-lst))
        (set param-type (awhen (pop param-lst)
                          (C-type->llvm-type it)))
        (if (or (= ()    param-type) ; vararg calls have more args than params
                (= '%oop param-type))
            (push new-arg-regs arg)
          (let ((cast-reg (LOCAL (new-reg-name "ffi-cast" -c-))))
            ;; TODO check for value range issues?
            (gen INLINE (list "	"cast-reg" = ptrtoint %oop "arg" to "param-type"\n"))
            (push new-arg-regs cast-reg))))
      ;; gen the call itself
      (gen CALL self (list-reverse! new-arg-regs)))
    ;; convert return value
    (gen-C-type->llvm-type self.return-type -c-)
    (unless (<C-function>-vararg? self)
      (list-length param-types))))

(define-method compile-call-to (slave-value <selector>) (op arg-regs -c-)
  (compile-call-to-global-function op arg-regs -c-)
  ;; TODO extract and return n-params
  ())

;;;
;;; Special Forms
;;;

(define-function compile/let-binding (binding body -c-)
  ;; we unconditionally initialize empty bindings to () to avoid hidden bugs,
  ;; at a small cost of initializing temp locations even when it wouldn't be necessary.
  (unless (pair? binding)
    (set binding (list binding ())))
  (unless (cdr binding)
    (set binding (list (car binding) ())))
  (let ((var (car binding))
        (prg (cdr binding)))
    (assert (= (type-of var) <variable>) "compile/let-binding: encountered a non-variable: " var)
    ;; 0536: 본문에서 set/address-of 되지 않는 let 변수는 SSA LOCAL 값으로 바인딩(스택 셀 생략)
    (if (%param-written? var body)
        (set (<variable>-value var) (compile/prog-into-temp prg -c-))
      (let ()
        (while (pair? prg)
          (comp (car prg))
          (set prg (cdr prg)))
        (set (<variable>-value var) (<compiler>-current-value -c-))
        ()))))

(define-function compile/let (expr -c-)
  (let ((body (cdddr expr)))
    (let ((temps (map (lambda (b) (compile/let-binding b body -c-)) (third expr))))
      (list-do form body
        (comp form))
      (list-do temp temps
        (free-temp temp)))))

(define-function %last-instr-is-ret? (-c-)
  (let ((instr (previous-instruction -c-)))
    (and instr (is <RET> instr))))

(define-function %phi-pieces (entries first?)
  (if (not (pair? entries)) (list "\n")
      (let* ((e (car entries))
             (v (car e))
             (lab (cdr e))
             (prefix (if first? "[ " ", [ ")))
        (cons prefix
              (cons v
                    (cons ", %"
                          (cons lab
                                (cons " ]" (%phi-pieces (cdr entries) ())))))))))

(define-function %emit-phi (entries -c-)
  (let ((reg (LOCAL (new-reg-name "r" -c-))))
    (gen INLINE (cons "	" (cons reg
                  (cons " = phi %oop " (%phi-pieces entries true)))))
    (set (<compiler>-current-value -c-) reg)))

(define-function %compile/and-or (op expr -c-)
  ;; 0539: 단일 join 라벨 + 가변 arity phi (각 단락 분기 = 선행자 하나)
  (let ((args (rest expr)))
    (cond
      ((not (pair? args))
       (gen-literal -c- (case op (and (target-value true)) (or (target-value false)))))
      ((not (pair? (cdr args)))
       (comp (car args)))
      (else
       (let ((lend (UNIQUE-LABEL))
             (entries ())
             (stop ()))
         (while (and (pair? (cdr args)) (not stop))
           (comp (car args))
           (let ((v (<compiler>-current-value -c-)))
             (if (%last-instr-is-ret? -c-)
                 (set stop true)
               (let ((lpred (<llvm-compiler>-last-label -c-))
                     (lcont (UNIQUE-LABEL)))
                 ;; target A: direct truthiness branch on v (false == null oop);
                 ;; replaces false-literal + EQ + BRIF double-negation chain.
                 (if (equal op 'and)
                     (gen BRIF lcont lend)
                   (gen BRIF lend lcont))
                 (set entries (cons (cons v lpred) entries))
                 (gen DEFLABEL lcont)
                 (set args (cdr args))))))
         (if (not stop)
             (let ()
               (comp (car args))
               (if (not (%last-instr-is-ret? -c-))
                   (let ((lpred (<llvm-compiler>-last-label -c-)))
                     (set entries (cons (cons (<compiler>-current-value -c-) lpred) entries))
                     (gen BR lend)))))
         (gen DEFLABEL lend)
         (if (not (pair? entries))
             (gen-literal -c- (target-value false))
           (if (pair? (cdr entries))
               (%emit-phi entries -c-)
             (set (<compiler>-current-value -c-) (car (car entries))))))))))

(define-function compile/and (expr -c-)
  (%compile/and-or 'and expr -c-))

(define-function compile/or (expr -c-)
  (%compile/and-or 'or  expr -c-))

(define-function %const-true? (v)
  (if (not v) ()
    (if (long? v) (> v 0) true)))

(define-function %fold-op-name (op-value)
  ;; 0542: 컴파일 시점 상수 폴딩 대상 연산 이름
  (cond
    ((= op-value (eval-in-target '+)) 'add)
    ((= op-value (eval-in-target '-)) 'sub)
    ((= op-value (eval-in-target '*)) 'mul)
    ((= op-value (eval-in-target '/)) 'div)
    ((= op-value (eval-in-target 'bitwise-and)) 'and)
    ((= op-value (eval-in-target 'bitwise-or)) 'or)
    ((= op-value (eval-in-target 'bitwise-xor)) 'xor)
    ((= op-value (eval-in-target '<)) 'lt)
    ((= op-value (eval-in-target '<=)) 'le)
    ((= op-value (eval-in-target '=)) 'eq)
    ((= op-value (eval-in-target '>=)) 'ge)
    ((= op-value (eval-in-target '>)) 'gt)
    (else ())))

(define-function %fold-result (op a b)
  (case op
    (add (+ a b))
    (sub (- a b))
    (mul (* a b))
    (div (if (= 0 b) () (/ a b)))
    (and (bitwise-and a b))
    (or  (bitwise-or a b))
    (xor (bitwise-xor a b))
    (lt (if (<  a b) 1 0))
    (le (if (<= a b) 1 0))
    (eq (if (=  a b) 1 0))
    (ge (if (>= a b) 1 0))
    (gt (if (>  a b) 1 0))
    (else ())))

(define-function %const-eval (form)
  ;; 0543: 형태(form)가 컴파일 시점 상수로 접히면 (ok value), 아니면 ()
  (cond
    ((not form) (list 'ok ()))
    ((long? form) (list 'ok form))
    ((pair? form)
     (let* ((op (car form))
            (op-value (if (variable? op) (<variable>-value op) op))
            (fn (%fold-op-name op-value))
            (args (cdr form)))
       (if (and fn (= 2 (list-length args)))
           (let ((a (%const-eval (first args)))
                 (b (%const-eval (second args))))
             (if (and a b (long? (second a)) (long? (second b)))
                 (let ((r (%fold-result fn (second a) (second b))))
                   (if (equal r ()) ()
                     (list 'ok r)))
               ()))
         ())))
    (else ())))

(define-function %not-form-arg (form)
  ;; B8: detect (not X) unary special-operator condition.
  (if (and (pair? form) (pair? (cdr form)) (not (pair? (cddr form))))
      (let* ((op (car form))
             (op-value (if (variable? op) (<variable>-value op) op)))
        (if (equal op-value (eval-in-target 'not)) (car (cdr form)) ()))
      ()))

(define-function compile/if (expr -c-)
  (let ((ce (%const-eval (second expr))))
    (if ce
        ;; 0543: 상수 조건이면 분기/라벨/phi 없이 선택 가지만 컴파일
        (if (%const-true? (second ce))
            (comp (third expr))
          (let ((else-prg (cdddr expr)))
            (if else-prg
                (list-do stmt else-prg
                  (comp stmt))
              (gen-literal -c- (target-value false)))))
      (let* ((ltrue	(UNIQUE-LABEL))
        (lfalse	(UNIQUE-LABEL))
        (lend	(UNIQUE-LABEL))
        (cond-expr (second expr))
        (notarg (%not-form-arg cond-expr)))
    ;; B8: (not X) condition branches on X with swapped targets, avoiding the
    ;; LOGIC-NOT oop roundtrip and the BRIF null test.
    (if notarg
        (begin (comp notarg) (gen BRIF lfalse ltrue))
      (begin (comp cond-expr) (gen BRIF ltrue lfalse)))

    ;; true
    (gen DEFLABEL ltrue)
    (comp (third expr))
    (let ((vtrue (<compiler>-current-value -c-))
          (ltrue-end (if (%last-instr-is-ret? -c-)
                         ()
                       (let ((l (<llvm-compiler>-last-label -c-)))
                         (gen BR lend)
                         l))))

      ;; false
      (gen DEFLABEL lfalse)
      (let ((else-prg (cdddr expr)))
        (if else-prg
            (list-do stmt else-prg
              (comp stmt))
          (gen-literal -c- (target-value false))))
      (let ((vfalse (<compiler>-current-value -c-))
            (lfalse-end (if (%last-instr-is-ret? -c-)
                            ()
                          (let ((l (<llvm-compiler>-last-label -c-)))
                            (gen BR lend)
                            l))))

        ;; end: 0537 retval 스택 셀 대신 SSA 값 (양쪽 도달 시 phi)
        (gen DEFLABEL lend)
        (cond
          ((and ltrue-end lfalse-end)
           (gen PHI vtrue ltrue-end vfalse lfalse-end))
          (ltrue-end (set (<compiler>-current-value -c-) vtrue))
          (lfalse-end (set (<compiler>-current-value -c-) vfalse))
          (else (gen-literal -c- (target-value false))))))))))

(define-function compile/while (expr -c-)
  ;; TODO double-check the return value semantics
  (let ((l/body	(UNIQUE-LABEL))
        (l/cond	(UNIQUE-LABEL))
        (l/done	(UNIQUE-LABEL)))
    (gen BR l/cond)

    (gen DEFLABEL l/body)
    (list-do stmt (cddr expr)
      (and stmt (comp stmt)))
    (gen BR l/cond)

    (gen DEFLABEL l/cond)
    ;; B8: direct inverted branch for (not X) loop conditions.
    (let ((notarg (%not-form-arg (second expr))))
      (if notarg
          (begin (comp notarg) (gen BRIF l/done l/body))
        (begin (comp (second expr)) (gen BRIF l/body l/done))))

    (gen DEFLABEL l/done)))

(define-function compile/set (expr -c-)
  (let* ((var	(second expr))
         (value	(<variable>-value var)))
    (accessible-variable-or-die var -c-)
    (comp (third expr))
    (cond
      ;; NOTE the LLVM IR is SSA, LOCALs cannot be written
      ((temp? value)
       (gen STORE value))
      ((global-variable? var)
       (cond
         ((is <C-variable> value)
          (gen BITCAST '%oop (C-type->llvm-type (<C-variable>-type value)))
          (gen STORE value))
         (else
          (gen STORE (GLOBAL (<variable>-name var))))))
      (else
       (error "compile/set failed for variable " (<variable>-name var) ", holding value " value)))))

(define-function compile/lambda (form -c-)
  (let* ((expr	(eval form))
         (label	(compile-expr expr () -c-)))
    ;; NOTE compile-expr returns with a CONSTANT here
    (gen LOAD label expr)))

(define-function compile/return (form -c-)
  (assert (<= (list-length form) 2))
  (let ((value (second form)))
    (comp value)
    (gen RET (<compiler>-current-value -c-))))

(define-function compile/address-of (expr -c-)
  (let ((var (second expr)))
    (or (variable? var) (error "address-of: non-variable argument: "var))
    (let ((val (<variable>-value var)))
      (cond
        ((global-variable? var)
         (gen ADDR (GLOBAL (<variable>-name var)) val))
        ((temp? val)
         (gen ADDR val ()))
        (else
         (error "compile/address-of don't know how to handle "var", holding value "val))))))

(define-function compile/C-string (expr -c-)
  ;; just an optimization to compile string literals into a C string
  ;; when they would be immediately converted anyway.
  (safety 1 (assert (= (list-length expr) 2)))
  (let* ((str (second expr))
         (const (emit-object/C-string str -c-)))
    (gen ADDR const str)))

(define *quote-roots* ())

(define-function %quoted-root (val -c-)
  ;; 0541: 리스트 구성 중간값을 스택 셀에 넣고 GC 루트로 등록
  (let ((cell (alloc-stack-temp -c-)))
    (set (<compiler>-current-value -c-) val)
    (gen STORE cell)
    (gen ADDR cell ())
    (let ((aptr (<compiler>-current-value -c-)))
      (gen CALL (GLOBAL (concat-string "gc/push-root" ".code")) (list aptr))
      (set *quote-roots* (cons (cons cell aptr) *quote-roots*))
      ())))

(define-function %compile-quoted (datum -c-)
  (cond
    ((not datum) (gen-literal -c- (target-value false)))
    ((long? datum)
     ;; 0541: 런타임 Maru <long> 은 (n<<1)|1 태그 즉시값 — box 로 태그 입혀 방출
     (let ((boxed (eval-in-slave `(box <long> ,datum))))
       (gen LOAD (LITERAL boxed) boxed)))
    ((string? datum)
     (comp datum))
    ((symbol? datum)
     (comp (symbol->string datum))
     (let ((arg (<compiler>-current-value -c-)))
       (gen CALL (GLOBAL (concat-string "string->symbol" ".code")) (list arg))))
    ((pair? datum)
     (%compile-quoted (car datum) -c-)
     (let ((a (<compiler>-current-value -c-)))
       (if (pair? (car datum)) (%quoted-root a -c-))
       (%compile-quoted (cdr datum) -c-)
       (let ((b (<compiler>-current-value -c-)))
         (if (pair? (cdr datum)) (%quoted-root b -c-))
         (gen CALL (GLOBAL (concat-string "cons" ".code")) (list a b)))))
    (else
     (error "compile/quote: unsupported datum " datum))))

(define-function compile/quote (expr -c-)
  ;; 0540/0541: quote 리터럴 지원 — long(tagged)/string/symbol/()/pair(GC rooted)
  (let ((saved *quote-roots*))
    (set *quote-roots* ())
    (%compile-quoted (second expr) -c-)
    (let ((val (<compiler>-current-value -c-))
          (roots *quote-roots*))
      (set *quote-roots* saved)
      (list-do r roots
        (gen CALL (GLOBAL (concat-string "gc/pop-root" ".code")) (list (cdr r)))
        (free-temp (car r)))
      (set (<compiler>-current-value -c-) val)
      val)))

(define *special-forms* (list
  (cons (target-value quote)		compile/quote)
  (cons (target-value let)		compile/let)
  (cons (target-value and)		compile/and)
  (cons (target-value or)		compile/or)
  (cons (target-value if)		compile/if)
  (cons (target-value while)		compile/while)
  (cons (target-value set)		compile/set)
  (cons (target-value lambda)		compile/lambda)
  (cons (target-value return)		compile/return)
  (cons (target-value address-of)	compile/address-of)
  (cons (target-value C-string)		compile/C-string)
  (cons (target-value stack-pointer-on-entry)	(lambda (expr -c-) (gen SPONENTRY)))
  ))

;;;
;;; Special Operators
;;;

(define-function compile/unary-operator (op args -c-)
  (comp (car args))
  (gen op))

;; FIXME? these implement a right-to-left evaluation order, while
;; function calls implement the opposite. note that this is entangled
;; with e.g. the LOAD/STORE instructions above, as the ones that mark
;; that they have an input will receive <compiler>-current-value as
;; their first, $1 param. changing the order here needs to take care
;; of that.
(define-function compile/binary-operator (op args -c-)
  (comp (second args))
  (let ((arg2 (<compiler>-current-value -c-)))
    (comp (first args))
    (gen op arg2)))

(define-function compile/ternary-operator (op args -c-)
  (let ((tmp2 (let ()
                (comp (third  args))
                (<compiler>-current-value -c-)))
        (tmp1 (let ()
                (comp (second args))
                (<compiler>-current-value -c-))))
    (comp (first args))
    (gen op tmp1 tmp2)))

(define +operator-compilers+ (list->array (list () compile/unary-operator compile/binary-operator compile/ternary-operator)))

;; a vector of assoc lists indexed by operator arity
(define *special-operators*
    (let ((table
           `(;; nullary
             ()
             ;; unary
             ((-  ,NEG) (not ,LOGIC-NOT))
             ;; binary
             ((+  ,ADD) (-   ,SUB) (* ,MUL) (/ ,DIV)
              (bitwise-and  ,AND) (bitwise-or   ,OR ) (bitwise-xor ,XOR)
              (<  ,LT ) (<=  ,LE ) (= ,EQ ) (>= ,GE) (> ,GT) ; (!= ,NE)
              (arithmethic-shift-left ,ASL) (arithmethic-shift-right  ,ASR)
              (char-at		,LOAD-I8)
              (byte-at		,LOAD-I8)
              ,(when-at-expand (feature memory-block)
                 `(cell-at	,LOAD-CELL))
              (oop-at		,LOAD-OOP)
             )
             ;; ternary
             ((set-char-at	,STORE-I8)
              (set-byte-at	,STORE-I8)
              ,(when-at-expand (feature memory-block)
                 `(set-cell-at ,STORE-CELL))
              (set-oop-at	,STORE-OOP)
             ))))
      (list->array
       (map (lambda (arity-line)
              (map (lambda (entry)
                     (let* ((op-name (car entry))
                            (op (eval-in-target op-name)))
                       (assert op "operator not found while building *special-operators* "op)
                       (cons op (cdr entry))))
                   arity-line))
            table))))

(define-method compile <undefined> (-c-)
  (let ((false-value (target-value false)))
    (gen-literal -c- false-value)))

(define-method compile <long> (-c-)
  (gen-literal -c- self))

(define-method compile <variable> (-c-)
  (accessible-variable-or-die self -c-)
  (let ((value self.value))
    (cond
      ((local? value)		(set (<compiler>-current-value -c-) value))
      ((temp? value)		(gen LOAD value ()))
      ((global-variable? self)	(let ((value-type (type-of value)))
                                  (cond
                                    ((= 'true self.name)
                                     (let ((true-value (target-value true)))
                                       (gen-literal -c- true-value)))
                                    ((subtype? value-type <type>)
                                     ;; generics don't support inheritance yet, so let's short-circuit all <type>'s here into a LITERAL
                                     (gen-literal -c- (eval-in-slave `(<type>-slave-id ,value))))
                                    ((is <C-variable> value)
                                     (gen LOAD (EXTERNAL (<C-variable>-name value)) value)
                                     (gen-C-type->llvm-type (<C-variable>-type value) -c-))
                                    (else
                                     (gen LOAD (GLOBAL self.name) value)))))
      (else
       (error "compile of <variable> failed for " self ", holding the value " value)))))

(define-method compile <pair> (-c-)
  (let* ((op		(first self))
         (op-is-a-var?	(variable? op))
         (op-value	(if op-is-a-var?
                            (or (<variable>-value op)
                                (error "error: calling undefined function: "op))
                          op))
         (args		(rest self))
         (arity		(list-length args))
         (handler	())
         fold-name
         fold-val
         ea
         eb)
    (cond
      ((and (set fold-name (%fold-op-name op-value))
            (= 2 arity)
            (set ea (%const-eval (first args)))
            (set eb (%const-eval (second args)))
            (long? (second ea))
            (long? (second eb))
            (not (equal (set fold-val (%fold-result fold-name (second ea) (second eb))) ())))
       (gen-literal -c- fold-val))
      ((set handler (second (assq op-value (array-at *special-operators* arity))))
       ((array-at +operator-compilers+ arity) handler args -c-))
      ((is <fixed> op)
       (let ((handler (cdr (assq op *special-forms*))))
         (or handler (error "No handler for fixed form: " self))
         (handler self -c-)))
      (else
       (compile-call-form op args -c-)))))

;;;
;;; COMPILE-DEFINITION
;;;
(define-method compile-definition <type>		(name -c-)	(emit-comment 1 "type "name)) ; we don't need (target-value <type>) here because <type> is "reused" by the slave from the host
(define-method compile-definition <undefined>		(name -c-)	(compile-definition 0 name -c-))
(define-method compile-definition <C-function>		(name -c-)	(emit DECLARE self))
(define-method compile-definition <C-variable>		(name -c-)	(emit DECLARE self))
(define-method compile-definition <long>		(name -c-)	(emit DEFINE (GLOBAL name) self))

(define-method compile-definition <expr> (name -c-)
  (let ((object-label (compile-expr self name -c-)))
    (when (member? name '(main _start))
      ;; KLUDGE export special casing
      (print (EXTERNAL name)" = external alias ")
      (emit-llvm-fn-type-for-expr self)
      (print ", ")
      (emit-llvm-fn-type-for-expr self)
      (println "* "(closure-code-label name)))
    (when (feature redefinable-functions-in-target)
      ;; TODO? this here is an (emit DEFINE (GLOBAL ...) ...) inlined
      (print (GLOBAL name)" = global %oop ")
      (emit/header->payload/in-constants object-label))))

;; this, and the whole emit-object business is kinda KLUDGEy
(define-function compile-array (self -c-)
  (let ((compiled (array (array-length self))))
    (for (i 0 (array-length self))
      (let ((obj (array-at self i)))
        (set (array-at compiled i)
             (typecase obj
               (<long>		(compile-object obj -c-))
               (<expr>		(compile-expr   obj () -c-))
               (<undefined>	(compile-object obj -c-))
               (else (error "compile-array: don't know how to compile: "obj))))))
    compiled))

;; kinda KLUDGE
;; this is used when emitting the literal dispatch tables of <selectors>
;; FIXME merge this somehow into the compile-object protocol?
(define-method compile-definition <array> (name -c-)
  (let ((compiled	(compile-array self -c-)))
    (let ((first? true))
      (print (GLOBAL name)" = private unnamed_addr constant ["(array-length compiled)" x %oop] [")
      (array-do el compiled
        (if first? (set first? false) (print ", "))
        (print "%oop ")
        (if el
            (emit/header->payload/in-constants el)
          (print "null")))
      (println "]"))))

(define-method emit-prelude <llvm-compiler> ()
  (let (;;(target-triplet		(slave-value +target-triplet+))
        (word-size		(target-value target/cell-size/bits))
        (-c- self))
    (verbosity 1 (warn "\nCompiling to LLVM, word size: " word-size " bits\n\n"))
    ;;(assert (string?	target-triplet))
    (assert (long?	word-size))
    ;; our output is less specific, so allow the makefile, or whoever builds the
    ;; bitcode output to chose the proper target triplet.
    ;;(emit INLINE (concat-strings "target triple = \"" target-triplet "\"\n"))
    (emit INLINE (list "%word = type i"word-size"\n"))
    (emit INLINE "%oop = type ptr\n")
    ;; TODO this should be done by a general emitter
    (emit INLINE (list "%\"<header>\" = type { %word, %word"
                       (if (feature object-canary)
                           ", %word"
                         "")
                       " }\n"))
    (cond
      ((slave-value (is <immediate-type> <long>))
       ())
      ((slave-value (and (is <boxed-type> <long>)
                         (<boxed-type>-one-word? <long>)))
       (emit INLINE
             (list "%\"<long>\" = type { %word }\n"
                   "%\"<long-h>\" = type { %\"<header>\", %\"<long>\" }\n")))
      (else
       (error "LLVM emit-prelude: unexpected representation for <long>")))
    (emit INLINE
          (list "%\"<string>\" = type { "
                (if (slave-value (is <immediate-type> <long>))
                    "%word"
                  "%oop")
                ", ptr }\n"
                "%\"<string-h>\" = type { %\"<header>\", %\"<string>\" }\n"))
    (emit INLINE
          (list "%\"<target-function>\" = type { %oop "
                (if (feature track-expr-names)
                    ", %oop" "")
                (if (feature profiler)
                    ", %oop" "")
                "}\n"
                "%\"<target-function-h>\" = type { %\"<header>\", %\"<target-function>\"}\n"))
    ;; we represent libc's FILE* with an opaque type
    (emit INLINE "%m_libc-FILE = type opaque\n")
    ;; TODO KLUDGE introduce a cleaner mechanism to emit platform
    ;; specific literal code (in this case for memset).
    (when (defined? '*llvm-platform-specific-prelude*)
      (emit INLINE (eval '*llvm-platform-specific-prelude*)))
    ))

(define-function compile-env (env -c-)
  (verbosity 1
    (warn "begin compiling env with "(array-length (<env>-bindings env))" definitions\n\n")
    (map (lambda (sym)
           (warn (symbol->string sym)"	"(eval-in-slave sym)"\n"))
         '(target/os
           target/arch
           target/little-endian?
           target/cell-size/bits
           ;;oop/alignment-in-bytes oop/align-padding
           ;;oop/payload-mask oop/tag-mask
           )))
  (comment-features)
  (emit-prelude -c-)
  ;; NOTE this array-do will not pick up any new definitions added to
  ;; the env after the iterations has begun (see e.g. the
  ;; COMPILE-DEFINITION of <selector>).
  (array-do var (<env>-bindings env)
    (let* ((name		(<variable>-name  var))
           (value		(<variable>-value var))
           (type-blacklist	(list <form> <fixed>))
           (name-blacklist	'()))
      (unless (or (member? (type-of value) type-blacklist)
                  (member? name name-blacklist))
        (emit-comment 1 "defn "name)
        (verbosity 1 (warn name ", "))
        (compile-definition value name -c-))))
  (verbosity 1 (warn "\n"))
  (set *cur-fn-name* ())
  (emit-gen-buffer -c-))

(define-function run-compiler (env output-path)
  (with-open-stream (stream output-path "w")
    (let ((prev-stdout *standard-output*))
      (set *standard-output* stream)
      (compile-env env (llvm-compiler 1))
      (set *standard-output* prev-stdout))))

(require "source/compiler/emit-late.l")
