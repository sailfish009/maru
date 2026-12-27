# maru v0.0029 — VeIR core audit fixes

Base: `maru_v0.0028`. Prereg: `00-prereg-0029.sh`
(`00-prereg-0029.sha256`). Gate: `G-MARU-VEIR-IR-CORE-0029`;
suite `V0029-MARU-ALL-PASS`.

## Defects found and fixed

Audit probes in `maru_v0.0028/src/maru/source/veir-ir.l` exposed:

1. **i1 zero was truthy**. `vc-truth` treated numeric `0` as true, so
   `%c = arith.constant 0 : i1; cf.cond_br %c, ^t, ^f` ran the true
   branch (returned 111 instead of 222), and constant folding selected
   the wrong branch. Fixed: `()` / `false` / numeric `0` are false.
   Observed after fix: pre-fold and post-fold run both return 222.
2. **Parser swallowed errors and accepted malformed tokens**.
   `vc-parse-op` cleared `pv-veir-parse-error` at every operation, so an
   earlier error could disappear; `arith.constant abc : i32` parsed as 0
   and verified; extra tokens after constants/ops were ignored. Fixed:
   parse error is reset only per parse; exact token shape is required
   for constant/binop/cmpi/return and integer syntax is validated
   (`constant abc`/`constant 3 junk` -> `constant_syntax`); an earlier
   `unknown_op` is retained even if later lines are valid.
3. **Missing closing brace silently dropped functions**. EOF while
   parsing is now `missing_closing_brace`; a new `func` before closing
   `}` also records an error.
4. **Dominator iteration cap accepted invalid IR**. A fixed 32-iteration
   cap left stale dominator sets for a 40-block main chain, so a value
   defined only in a side block was accepted in a non-dominated block.
   Bound is now based on block count plus margin, with
   `dominator_no_converge` on failure; the 40-block probe is rejected
   with `dominance`.
5. **Duplicate function names** are rejected with
   `duplicate_function:<name>`.

## Verification

- New gate: **20/20 PASS** (~3 min 14 s, includes self-host fixed point
  generation 2), `out/final_verify_0029.txt`,
  `out/veir_core_0029_audit.json`.
- Existing v0.0028 fixture regressions (`tests/test_veir_core.l`,
  independent Python `veir_oracle` agreement, fold/branch/div checks)
  all pass; library purity/API/build/channel integration checks pass.
- Self-host fixed point remains generation 2 (`out/selfhost29.log`).

## Limits

VeIR remains a bounded scalar subset: no i32/i64 overflow/range checks,
no memory/aggregates/poison, branch operand syntax is less strict than
arithmetic op syntax, and certified folding only covers add/mul against
verified web axioms plus cmpi/branch builtins.
