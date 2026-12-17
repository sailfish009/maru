#!/usr/bin/env python3
"""maru_v0.0001 — arc/shen/bel/adt feature-vs-core experiment measurement.
Same nondeterministic branch evaluator implemented in two forms:
feature version (exp_lang_feat.l) vs core-only baseline (exp_lang_base.l).
Checks result equivalence, code size, step counts, capability gaps (ADT exhaustiveness,
dyn restore, uvar fresh names)."""
import os, re, subprocess, sys, time

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(root)
files = [l.strip() for l in open("channel.lst") if l.strip()] + ["tests/support.l"]
maru = "./runtime/maru-socket"

def run(path, timeout=60):
    t0 = time.time()
    p = subprocess.run([maru] + files + [path], capture_output=True, text=True, timeout=timeout)
    dt = (time.time() - t0) * 1000.0
    out = (p.stdout or "") + (p.stderr or "")
    tags = {}
    for m in re.finditer(r"@@([A-Z0-9-]+) (.*?)@@", out):
        tags[m.group(1)] = m.group(2)
    return p.returncode, tags, out, dt

def code_metrics(path):
    lines = [l for l in open(path).read().split("\n")]
    code = []
    for l in lines:
        l2 = l.split(";;")[0].rstrip()
        if l2.strip():
            code.append(l2)
    text = "\n".join(code)
    return {"lines": len(code), "chars": len(text), "tokens": len(text.replace("(", " ( ").replace(")", " ) ").split())}

frc, ft, fout, fmt = run("tests/exp_lang_feat.l")
brc, bt, bout, bmt = run("tests/exp_lang_base.l")
ok = True
def check(cond, msg):
    global ok
    if not cond:
        ok = False
        print("FAIL:", msg)

check(frc == 0 and brc == 0, f"exit codes feat={frc} base={brc}")
for i in range(1, 7):
    check(ft.get(f"LF-RES{i}") == bt.get(f"LB-RES{i}"), f"RES{i} feat={ft.get(f'LF-RES{i}')} base={bt.get(f'LB-RES{i}')}")
check(ft.get("LF-OK-TOTAL") == bt.get("LB-OK-TOTAL") == "11", f"OK total {ft.get('LF-OK-TOTAL')} {bt.get('LB-OK-TOTAL')}")
check(ft.get("LF-FAIL-TOTAL") == bt.get("LB-FAIL-TOTAL") == "7", f"FAIL total {ft.get('LF-FAIL-TOTAL')} {bt.get('LB-FAIL-TOTAL')}")
check(ft.get("LF-CLASS") == bt.get("LB-CLASS") == "(C V A A A V)", f"CLASS {ft.get('LF-CLASS')} {bt.get('LB-CLASS')}")
for k, v in [("LF-DYN-RESTORED", "true"), ("LF-DYN-INNER", "99"), ("LF-DYN-ERR", "(() true)"),
             ("LF-UVAR", "(br1 br2 br3)"), ("LF-PATC-EQ", "true"),
             ("LF-ISTEPS", "11"), ("LF-CSTEPS", "0")]:
    check(ft.get(k) == v, f"{k} = {ft.get(k)} (want {v})")
arc_, at, aout, _ = run("tests/exp_adt_gap.l")
check(arc_ != 0, f"ADT missing did not fail rc={arc_}")
check("match-data: non-exhaustive TERM missing app" in aout, "ADT error message missing")
check("AGAP-SHOULD-NOT-RUN" not in aout, "ADT missing file executed")
grc_, gt, gout, _ = run("tests/exp_base_gap.l")
check(grc_ == 0 and gt.get("BGAP-RUN") == "(() C)", f"baseline gap behavior {grc_} {gt.get('BGAP-RUN')}")

fm = code_metrics("tests/exp_lang_feat.l")
bm = code_metrics("tests/exp_lang_base.l")
def slice_metrics(path, stop_marker):
    txt = open(path).read()
    txt = txt[:txt.index(stop_marker)]
    tmp = "/tmp/_maru_lang_engine_slice.l"
    open(tmp, "w").write(txt)
    return code_metrics(tmp)
fe = slice_metrics("tests/exp_lang_feat.l", "(define terms ")
be = slice_metrics("tests/exp_lang_base.l", "(define bc 0)")
snippets = {
    "arc-lambda": ("(l-map [* _ 10] xs)", "(l-map (lambda (x) (* x 10)) xs)"),
    "bel-dyn": ("(dyn *env* e body)", "(let ((o *env*)) (set *env* e) (let ((r body)) (set *env* o) r))"),
    "bel-defopt": ("(defopt f (a (o b 10)) (+ a b))",
                   "(define-function f (a . rest) (let ((b (if (pair? rest) (car rest) 10))) (+ a b)))"),
    "shen-match": ('(match-case t ((const C) -> "C") ((var X) -> "V") ((app F A) -> "A") (_ -> "?"))',
                   '(let ((tag (car t))) (if (equal tag (quote const)) "C" (if (equal tag (quote var)) "V" (if (equal tag (quote app)) "A" "?"))))'),
    "adt-match": ('(match-data TERM t ((const c) c) ((var x) 0) ((app f a) 0))',
                  '(let ((tag (car t))) (if (equal tag (quote const)) (car (cdr t)) (if (equal tag (quote var)) 0 (if (equal tag (quote app)) 0 0))))'),
}
print("LANG-FEATURE-CODE feat lines=%d chars=%d tokens=%d | base lines=%d chars=%d tokens=%d | ratio=%.2f" %
      (fm["lines"], fm["chars"], fm["tokens"], bm["lines"], bm["chars"], bm["tokens"], fm["chars"] / bm["chars"]))
print("LANG-ENGINE feat lines=%d chars=%d tokens=%d | base lines=%d chars=%d tokens=%d | base/feat=%.2fx" %
      (fe["lines"], fe["chars"], fe["tokens"], be["lines"], be["chars"], be["tokens"], be["chars"] / fe["chars"]))
for k, (a, b) in snippets.items():
    print("LANG-MICRO %s feature=%d base=%d saved=%d" % (k, len(a), len(b), len(b) - len(a)))
print("LANG-TIME feat_ms=%d base_ms=%d (channel load included)" % (fmt, bmt))
print("LANG-DIFF-FEAT feat_only=safe/onerr-dyn-restore,uvar,adt-exhaustive,shen-compiled-steps; base_only=none")
if ok:
    print("LANG-FEATURES PASS (동치 결과 6/6, OK 11/FAIL 7, ADT 격차·dyn·uvar·patc 확인)")
else:
    print("LANG-FEATURES FAIL")
    print(fout); print(bout)
    sys.exit(1)
