# Maru dialect — syntax and language manual (maru_v0.0001)

This manual describes the Maru dialect in this standalone tree (`/research/maru_v0.0001`,
extracted from `dlm_v0.0556`). The core is upstream Maru; the additions marked *dialect*
live in `src/maru/source/` (`arc.l`, `patc.l`, `pattern.l`, `adt.l`, `bel.l`,
`signature.l`, `boot.l`, etc.).

Run a file or the REPL:

    cd /research/maru_v0.0001
    ./runtime/maru-socket $(tr '\n' ' ' < channel.lst) your.l
    ./maru-repl.sh

`channel.lst` loads `src/maru/boot.l`, `src/maru/source/arc.l`, and
`src/maru/source/conversion.l`. `boot.l` itself requires the core language modules
(`bel.l`, `adt.l`, `pattern.l`, `patc.l`, `signature.l`, ...).
`tests/support.l` is a test-only helper file (`emit`, `l-len`, `l-nth`, `l-map`,
`l-append`), not part of the core channel.

---

## 1. Read syntax

| token | meaning |
|---|---|
| `;` … | comment to end of line |
| `( … )` | list / call form |
| `[ … ]` | *dialect* Arc implicit lambda — see §6 |
| `'x` | `(quote x)` |
| `` ` `` `,` `,@` | quasiquote / unquote / unquote-splicing |
| `"abc"` | string, with `\n \t \r \" \\` escapes |
| `?a` | character literal — **an integer** ( `(= ?a 97)` → true ) |
| `123`, `-3` | integer only (no decimal literals; `0.25` reads as two tokens) |
| `x`, `Abc`, `p?` | symbol (case-sensitive, uppercase allowed) |
| `()` | empty list; truthy is anything else |

Truthiness: `()` is **false**; `0` and `"a"` are truthy. `not` returns `true` or `()`.

Numbers: `+ - * / < > <= >= =` are integer ops; **`/` truncates** (`(/ 7 2)` → 3, `(/ 6 3)` → 2).
There is no `mod` and no `l-rem`; write a subtract loop. Equality is `=` for objects/numbers and
`equal` for structural lists.

---

## 2. Core forms and definitions

Only five special forms are fixed in the evaluator (`src/maru/source/evaluator/eval.l`):

    (define x EXPR)          ; top-level variable, evaluated at expand time
    (lambda (a b) BODY ...)  ; multiple body forms allowed (implicit begin)
    (let ((a 1) (b 2)) BODY ...)
    (quote X)
    (set x EXPR)             ; assign an existing variable, returns the value

Everything else (`if`, `cond`, `while`, `define-function`, `define-form`, ...) is a
**`define-form` macro** expanded at load time.

    (define a 1) (define b (+ a 1))     ; ok — expansion is sequential
    (set zzz 1)                          ; ERROR: set: undefined variable: zzz
    (let ((x 1)) (set x 5))              ; → 5

### define-function

    (define-function f (x) BODY ...)

- body may have several forms (last is the value)
- recursive self-calls fine
- **file loading is 2-pass (since 0544)**: `expand-encode-eval-stream` reads all forms in a
  file and pre-registers top-level `define` / `define-function` / `def` names before evaluating
  any form. Forward references and mutual recursion inside a file therefore work:

      (define-function my-even (n) (if (= n 0) true (my-odd (- n 1))))
      (define-function my-odd  (n) (if (= n 0) ()   (my-even (- n 1))))
      (define-function get-fwd () later-val)
      (define later-val 42)

- forms evaluated one-by-one through `eval` / `(load ...)` remain sequential; a single
  top-level definition still needs its callees defined or pre-registered in the same file.

### define-constant

    (define-constant K 10)

- `define-constant` expands to a form returning the value at expansion time.
- Inside `module` bodies it is lowered to `define` (see §12).

### define-form and runtime synthesis

`(define-form NAME (ARGS...) BODY...)` defines a macro/special form whose `BODY` computes the
replacement form at expansion time; `*env*` is available in the expander.
`(eval '(define-form rf ...))` registers a new special form in the live environment at runtime
(0530), and `(eval '(define-function dynfn (x) (+ x 1)))` defines and calls a function at
runtime (`G-FORMEVAL`). A macro is not a first-class value (`(defined? 'macro)` style usage does
not make forms callable values).

---

## 3. Control

    (if c a)                     ; false branch omitted → ()
    (if c a b)
    (cond (c1 b1) (c2 b2) (else b))      ; `else` is supported (also `true` as a catch-all)
    (case v ((1 2) 'a) ((3) 'b) (else 'c))
    (when c body...)   (unless c body...)
    (and a b ...)      (or a b ...)      ; return the last value, not a boolean
    (begin e1 e2 ...)

`when` / `unless` have no `else`. `cond` clauses need no `else` clause; if none matches the value is `()`.
`and` / `or` short-circuit; compiler constant folding handles literal conditions in compiled code.

### Local mutual recursion: `letrec` (since 0546)

    (letrec ((ev (lambda (n) (if (= n 0) true (od (- n 1)))))
             (od (lambda (n) (if (= n 0) ()   (ev (- n 1))))))
      (list (ev 10) (od 7)))

`letrec` binds all names to `()` first, then assigns each binding with `set`, then evaluates the
body. Local lambdas can call each other; the same restrictions as `lambda` apply. Evaluator
closure capture works; the compiler's lambda-lifting/closure support is not complete (see §14).

### Errors and recovery: `safe` / `onerr` (since 0523)

    (safe expr)              ; → value of expr, or () if an error is thrown
    (onerr handler expr)     ; → value of expr, or value of handler if an error is thrown
    (error "message")        ; throw an error
    (assert test "message")  ; throw if test is ()
    (error-level)            ; 0 normally; (error-reset) resets
    (error-throw)            ; re-raise the pending error inside a handler

- Implemented by evaluator sentinel propagation (`*throw*`/`*catch*`, `error-hook`), not host C
  `setjmp`: nested `safe`/`onerr`, deep calls, repeated recovery and side-effect blocking work.
- Caught errors print nothing; uncatchable errors still print `error:` and exit with rc 18.
- `error` / `assert` remain fatal when not inside `safe`/`onerr`.
- Bootstrap note: `runtime/seed/maru-seed` predates `safe`/`onerr`; code executed by the seed
  during bootstrap must not call them (user programs and the built runtime may use them).

### `dyn` — dynamic binding (since 0520/0525)

    (dyn VAR VALUE BODY...)

Temporarily sets `VAR` to `VALUE` for `BODY`, then restores the old value. If `BODY` throws,
`dyn` restores the previous value and re-raises the error (0525), so nested `dyn` and
`safe`/`onerr` unwind safely.

### Other macro names

- `loop` is a built-in macro name (`iteration-min.l`); do not name a user function `loop`.
- `for` takes a **list** in first position: `(for (i INIT LIMIT STEP) BODY ...)`.
- `times-do`, `list-do`, `while`, `until` are available (see §4).

---

## 4. Iteration

    (while COND BODY ...)
    (until COND BODY ...)
    (loop ((i 0 (+ i 1))) COND BODY ...)          ; loop vars are (var init step)
    (list-do x LIST BODY ...)                     ; x bound to each element
    (for (i INIT LIMIT STEP) BODY ...)            ; NOTE: first argument is a LIST, 4 elements
    (times-do N BODY ...)

`(for i 0 4 1 body)` crashes — the form is `(for (i 0 4 1) body)`.

---

## 5. Lists, strings, conversions, misc

Core list/sequence primitives include:

    car cdr cons pair? list equal assq member? apply map
    concat-string concat-strings concat-symbol concat-symbols
    list-length list-reverse map map-with list-do

- **missing in core**: `null? length append reverse filter mod abs number? boolean?` (note:
  `assert` **does** exist as a form; use `(not (pair? x))` for an empty-list test).
- `l-len`, `l-nth`, `l-map`, `l-append` are **not** core Maru functions; they live in
  `tests/support.l` for the standalone tests (in the former DLM tree they were in
  `src/dlm/logic.l`).
- `(pair? ())` → `()` ; `(equal '(1 2) (list 1 2))` → true
- strings: `concat-strings`, `string-length`, `string-at` (char code), `set-string-at`,
  `string-compare` (negative/0/positive), `string->symbol`, `symbol->string`,
  `number->string`, `string->number`
- `src/maru/source/conversion.l` (loaded by `channel.lst`) adds `list->string`,
  `list->array`, `array->string`, `integer->hex-string`, `character->string`
- `(defined? 'sym)` → truthy variable object or `()`

---

## 6. *Dialect* — Arc surface (`src/maru/source/arc.l`, reader in `evaluator/reader.l`)

    [f a b]        ≡  (f a b)                 ; prefix, not infix
    [* _ 2]        ≡  (lambda (x) (* x 2))    ; `_` is the single placeholder
    [+ _1 _2]      ≡  (lambda (a b) (+ a b))  ; `_1.._3` for several args
    (fn (a b) (+ a b))        ≡ (lambda (a b) (+ a b))
    (def (sq x) (* x x))      ≡ (define-function sq (x) (* x x))
    (mac name (params...) body...)  ≡ (define-form name (params...) body...)
    (with ((a 1) (b 2)) body) ≡ (let ((a 1) (b 2)) body)
    (aif test then else)      ; binds `it` to test
    (awhen test body...)
    (mac twice (x) `(+ ,x ,x))    ; user macro — (twice 4) → 8

Combinators in `arc.l`: `arc-keep arc-rem arc-some arc-all arc-dedup arc-mappend arc-compose
arc-complement arc-append arc-accum`. Un-prefixed aliases exist for several of them
(`keep rem some all dedup mappend`).

Gotchas (measured):
- `[(and ...)]` is 2 tokens longer than `[and ...]` — the bracket replaces the call parens only when
  the body has more than one form.
- **Never use `[...]` in a pattern position.** `(match [a b] x t f)` is read as the literal pattern
  `(lambda () (a b))` and silently yields `()`, with no error.

---

## 7. *Dialect* — Shen-style pattern matching (`patc.l`, `pattern.l`)

Two implementations, same pattern language:

- `patc.l` — `(match PAT VEXPR THEN ELSE)` — a **`define-form`**: compiles to direct `let` bindings,
  0 interpreter steps. Exactly 4 arguments (no clause list).
- `pattern.l` — `(match-case V (PAT [where GUARD] -> BODY) ...)` — runtime pattern interpreter
  with a step budget; `(pat-match PAT VALUE)` returns `(ok bindings)` / `(no-match)` /
  `(invalid reason)` / `(exhausted)`. `(define-rules NAME (ARGS_PAT...) -> BODY ...)` defines a
  function; all clauses must have the same arity.

Pattern syntax: `_` wildcard, `X` (uppercase symbol) pattern variable — a repeated variable must
be equal; literals (numbers, strings, lowercase symbols, `()`); `(quote e)`; exact-length list
patterns `(p1 p2 …)` with optional dotted tail `(p1 . R)`.

Static diagnostics added to `match-case` / `define-rules` (0546):
- duplicate unguarded pattern clause → expansion error
  `match-case: duplicate pattern clause`;
- any clause after an unguarded `_` wildcard → expansion error
  `match-case: unreachable clause after _ pattern`.

    (define-function m1 (x) (match (var N) x (symbol? N) false))
    (define-function mc (x) (match-case x ((var N) -> (symbol? N)) (_ -> false)))

---

## 8. *Dialect* — ADT declarations and matching (`adt.l`, since 0512, extended 0545–0556)

    (defdata COLOR (red 0) (green 1) (blue 2))
    (define-function describe (c)
      (match-data COLOR c
        ((red) "R")
        ((green x) "G")
        ((blue x) (list 'B x))))

Values are tagged lists `(ctor arg1 ...)`; 0-arity constructors are `(ctor)`. `defdata` records
constructor names and arities; `match-data` expands to constructor-tag dispatch.

### Static checks at expansion time
- missing constructor (no `_` wildcard): `match-data: non-exhaustive TYPE missing ctor`
- unknown type: `match-data: unknown type TYPE`
- duplicate simple constructor clause: `match-data: duplicate constructor ctor`
  (a duplicate is diagnosed when both clauses for a constructor are "simple": only
  variables/`_`/literals in their fields)
- unknown constructor in a clause: `match-data: unknown constructor ctor`

### Nested constructor patterns (0553)
Field patterns may be `_`, a variable symbol, a literal (`long`/`string`/quoted), or a nested
constructor pattern `(ctor sub...)` (0-arity nested is `(ctor)`):

    (defdata TERM (zero 0) (succ 1) (add 2))
    (match-data TERM e
      ((zero) 'zero)
      ((succ (zero)) 'one)
      ((succ (succ (zero))) 'two)
      ((succ x) (list 'succ x))
      ((add (zero) (zero)) 'zz)
      ((add x y) (list 'both x y)))

- Nested patterns compile to `pair?` + tag checks and field extraction; a failed nested pattern
  falls through to later clauses via a fallback thunk.
- Several clauses may share the same top-level constructor when they distinguish nested shapes
  (e.g. `(succ (zero))` before `(succ x)`). Simple duplicate clauses remain rejected.
- Nested exhaustiveness is not checked (defdata has no field type declarations).

### Tag comparison optimization (0556)
Constructor tag tests are emitted as `(= tag 'ctor)` (quoted symbol), so there is no runtime
`string->symbol` call per clause. `match-data` still reads `(car value)` once per match.

---

## 9. *Dialect* — Bel forms (`bel.l`, since 0520–0525)

    (uvar-of "zz")       ; fresh unique symbol zz1, zz2, ... (counter per prefix)
    (uvar-reset "zz")    ; reset that prefix counter to start at zz1
    (dyn var value body...)     ; dynamic binding, restored on normal/error exit
    (defopt f (a (o b 10)) (+ a b))   ; optional args with defaults

- `uvar-of` returns fresh symbols; `adt-fresh` uses the same fresh-name machinery, so ADT
  variables do not collide with `uvar-of` results.
- `defopt` supports 0/1/2 optional arguments selected by arity:
  `(defopt two (a (o b 1) (o c 2)) (list a b c))` → `(two 1)` = `(1 1 2)`,
  `(two 1 9)` = `(1 9 2)`, `(two 1 9 8)` = `(1 9 8)`.
- `safe` / `onerr` are described in §3.

---

## 10. *Dialect* — Optional signatures and static checks (`signature.l`, since 0405/0547)

Forms:

    (signature NAME TYPE)         ; register a function signature
    (define-typed NAME TYPE (lambda (args...) body...))
    (tc +) / (tc -)               ; runtime argument/result contracts on/off
    (sig-of 'NAME)                ; registered type or ()

Type language: `number symbol string boolean any`, `(list T)`, `(pair A B)`,
`(--> A B)`, `(fn (T1 T2 ...) R)`, uppercase type variables `A, B, ...`.

- `define-typed` checks the lambda body statically (skolemized type variables) at expansion
  time and optionally enforces runtime contracts when `(tc +)` is active; violations return
  `(invalid name reason)` as data.
- Since 0547, registered `(signature NAME (fn (PARAMS...) RET))` entries are also checked on
  **literal arguments** at expansion time:
  `(sig-add "x")` where `sig-add` has `(fn (number) number)` raises
  `signature: literal argument type mismatch at arg 0: expected number got string` before running.
  Only literal `long`/`string` arguments against base `number`/`string` are rejected; unknown
  variables and expressions pass, and `lambda`/`let`/`let*`/`define-function` bindings shadow
  the check.

---

## 11. *Dialect* — Hygienic macros (`define-hygienic`, since 0549)

    (define-hygienic hswap! (a b)
      `(let ((tmp ,a)) (set ,a ,b) (set ,b tmp)))
    (define-hygienic hadd (x y)
      `(let ((acc ,x)) (+ acc ,y)))

At macro-definition time, top-level `quasiquote` body templates have binders introduced by
`lambda`, `let`, `let*`, and `define-function` alpha-renamed to fresh names (`<name>_hN`), and
references in the template are renamed consistently. `quote`, `unquote`, and `unquote-splicing`
are opaque, so caller argument forms are substituted after renaming and cannot be captured.
Example: `(let ((tmp 1) (x 2)) (hswap! tmp x) ...)` swaps the caller's variables correctly.

Limits: only top-level quasiquote body templates are transformed (arbitrary computed templates
are not); fresh names are allocated once per macro definition; `letrec`/destructuring binders in
templates are not alpha-converted.

---

## 12. *Dialect* — Modules / namespaces (`module`, `import`, since 0548)

    (module mathm (add twice)
      (define-function add (x y) (+ x y))
      (define-function twice (x) (add x x))
      (define-function secret (x) (+ x 100)))

    (import mathm add twice)
    (twice 7)        ; → 14
    (mathm__secret 9) ; → 109 (internal prefixed name is reachable)

- `(module NAME (EXPORT...) body...)` collects top-level `define-function`, `define`,
  `define-constant` names in `body`, mangles non-quote references to them as `NAME__sym`, and
  emits export aliases `(define EXPORT NAME__EXPORT)` after the definitions.
- Lexical shadowing in `lambda`/`let`/`let*`/`define-function` is respected; `quote` and
  `define-form` are not rewritten.
- `(import NAME sym...)` defines unprefixed aliases `(define sym NAME__sym)`.
- Exporting an undefined name is an expansion error:
  `module: export is not defined in module ...`.
- Limits: this is a prefix namespace, not a first-class runtime `<env>` module; a module's
  `define-constant` is lowered to `define`; macro/`define-form` export and nested module scoping
  are not implemented. Imported names must be defined before use at evaluation time.

---

## 13. *Dialect* — Partial evaluation / staging (`define-pe`, since 0551/0555)

    (define-pe pe-linear (k x) (+ (* 2 k) x))
    (pe-linear 10 5)   ; → 25 (constant-folded at expansion)
    (pe-linear 10 y)   ; → (let ((x y)) (+ 20 x)) (residual form)
    (define-pe pfact (n) (if (= n 0) 1 (* n (pfact (- n 1)))))
    (pfact 5)          ; → 120 (recursive constant expansion)
    (define-function dyn-fact (y) (pfact y))
    (dyn-fact 6)       ; → 720 (runtime fallback pfact__pe)

- `define-pe` is an expansion form: it partial-evaluates literal arguments and folds:
  - literal `+ - * /` (division by zero left residual) and comparisons `< <= = >= >`
    (result `true` / `()`);
  - `if` with a constant `true`/`()` condition;
  - literal `let` bindings when the body has no `set`; `lambda` params shadow the pe environment.
- Dynamic arguments are bound once in a residual `let` (`(let ((x y)) ...)`) so argument forms are
  not duplicated.
- Recursive `define-pe` calls with constant args expand at compile time; calls with dynamic args
  are rewritten to a runtime fallback function `NAME__pe`, and the original body is also emitted
  as that normal runtime function (0555). Bodies containing `set` are handled conservatively
  (no constant substitution).
- Limits: `define-pe` names are forms, not first-class function values; residual constant calls
  may leave one unreduced arithmetic layer (pe-simplify is not rerun after inner expansion);
  `pe-rewrite-rt` does not perform lexical shadow analysis for local binders matching a `define-pe`
  name.

---

## 14. Compiler / runtime notes (0521–0556)

- **2-pass file loading** (0544) pre-registers top-level definitions per file; mutual recursion
  and forward references work (`G-MUTUAL`). `expand-encode-eval-stream` roots the read forms via
  `gc/let*` because GC is precise mark-and-sweep.
- **Compile-time optimizations** in `emit-llvm.l`: comparison/arithmetic constant folding,
  constant `if` branch elimination (`G-CONST-IF`), string constant dedup (`G-DEDUP`),
  `compile/quote` for long/string/symbol/`()`/pair with GC-rooted pair construction (`G-QUOTE`),
  arithmetic `%word` register aliasing to remove redundant `ptrtoint` (`G-ARITH-PEEP`),
  and LLVM `tail call` marking with `musttail` for self-recursive tail calls (`G-TAILCALL`).
- **Tail calls**: direct GLOBAL calls immediately returned are marked `tail`; self-recursive
  ones are marked `musttail`, provided the function takes no stack-cell address (`ADDR` of a
  `STACK-CELL`). No evaluator trampoline is implemented; interpreted recursion uses the explicit
  `*call-stack*` array with its depth guard.
- **Compiled closures / lambda lifting are not supported** in the target compiler:
  non-capturing lambdas compile, but accessing an outer local across a lambda boundary fails
  with `cannot access variable ... closures are not yet supported by the compiler`.
- **Static constant pools** for quoted pairs are not used: quoted pairs are mutable via
  `set-car`/`set-cdr`, so each evaluation constructs fresh GC-rooted pairs; quoted longs are
  tagged immediates and strings/symbols use constant/dedup emission.
- `tests/` contains the standalone Maru fixtures and `tests/support.l`; run gates with
  `bash verify.sh` and the fixed-point check with `bash tools/selfhost_fixedpoint.sh`.
  The DLM layer (`src/dlm`, `clause`/`deduce-query`/`l-rule`, etc. from the former tree) is not
  part of this standalone tree.

---

## 15. Pitfalls that cost real debugging time

| trap | rule |
|---|---|
| definition order | file loader pre-registers top-level definitions (2-pass), so mutual recursion works within a file; `eval`/`load` of single forms stays sequential |
| `define` | evaluated at expand time; use `set` to assign later |
| `cond` / `case` fallthrough | use `else` (or `true`); without it the form yields `()` |
| `match` arity | exactly 4 args: pattern, expr, then-branch, else-branch |
| `match-case` clauses | duplicate unguarded pattern or clause after unguarded `_` is an expansion error |
| `match-data` | missing constructor / duplicate simple ctor / unknown ctor are expansion errors; multiple clauses for one top-level ctor need nested patterns |
| `for` arg | `(for (i init limit step) body)` — a list in first position |
| `loop` | a built-in macro name (`iteration-min.l`). Naming a function `loop` crashes at load |
| variables in data | Maru compares variables (e.g. `(list 'var 'x)`) **by value**; sharing the same var object across two rules makes them the same variable — always build fresh var objects per rule; use `uvar-of` for fresh names |
| `[...]` | prefix only, and never in a pattern position |
| `pair?` vs `null?` | `null?` does not exist — use `(not (pair? x))` |
| numbers | integers only; `/` truncates; no decimal literals |
| missing names | `number?`, `append`, `reverse`, `filter`, `length`, `mod`, `abs`, `null?` are absent; test helpers `l-len`/`l-nth`/`l-map`/`l-append` are in `tests/support.l`, not core |
| errors | use `safe`/`onerr` for recovery; an uncaught `error` prints and exits rc 18 (no restart) |
| `define-pe` | names are forms (not first-class values); dynamic args use `NAME__pe` fallback |
| `module` | prefix namespace only; `define-constant` becomes `define`; no macro export |
| bootstrap | the seed predates `safe`/`onerr`; do not call them in code executed by `runtime/seed/maru-seed` during bootstrap |
