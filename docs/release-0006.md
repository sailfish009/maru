# maru v0.0006 — additive brevity pack (Arc/Bel/Shen/ADT-style surface)

Base: maru_v0.0005. This release is additive: existing core syntax and gates
are unchanged. It fills the remaining high-value abbreviation gaps measured
against the Arc/Bel/Shen/ADT forms already present in the tree.

## Added forms (`src/maru/source/brevity.l`)
- `(do f1 f2 ...)` — `begin`/`progn` spelling (Arc `do`), returns last form.
- `(let1 x expr body...)` — single binding without binding-list parens.
- `(each x xs body...)` — list iteration; delegates to `list-do` and accepts
  destructuring patterns such as `(each (a b) pairs ...)`.
- `(:= a 1 b (+ a 1))` — sequential assignment expansion to `set` forms.
  `=` remains the equality primitive; `:=` avoids that conflict.
- `(-> x (f a) g)` — first-argument pipeline: `(g (f x a))`.
- `(->> x (f a) g)` — last-argument pipeline: `(g (f a x))`.
- `(if* c1 e1 c2 e2 ... else)` — Arc-style alternating condition/result chain.
  Core `if` remains the fixed VM special form with its existing multi-else
  sequential semantics.

## Reader extension
- `[...]` placeholder recognition extended from `_`, `_1`..`_3` to
  `_4`..`_9` in `src/maru/source/evaluator/reader.l`.

## Gates
- `tests/test_brevity.l` + `G-BREVITY`: covers `do`, `let1`, `each`,
  destructuring `each`, `:=`, `->`, `->>`, `if*` (all branches), placeholder
  `_4` and `_9`, and reruns existing Arc/pattern/ADT gates to confirm the `->`
  symbol does not disturb `match-case` clause parsing.
- `bash verify.sh` -> `V0006-MARU-ALL-PASS` (45 gates including `G-UNIQUE`).
- `bash tools/selfhost_fixedpoint.sh` -> fixed point at generation 2
  (`out/selfhost6.log`).
- `bash verify_all.sh` -> `V0006-ALL-SUITES-PASS`.

## Compatibility
- No existing special form, function name, or gate is replaced.
- Boot load order: `source/brevity.l` is required after
  `source/iteration-min.l`, before user code; `define-form` expands at load time.
- `->` already appears as data in `pattern.l` clause syntax; it is only expanded
  in head position, and the full existing suite remains green.
