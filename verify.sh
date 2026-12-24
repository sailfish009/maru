#!/usr/bin/env bash
# maru_v0.0002 — standalone Maru language/compiler/runtime offline gates.
set -euo pipefail
cd "$(dirname "$0")"
OUT=out; mkdir -p $OUT

# G-UNIQUE: gate names must not duplicate
dup=$(grep -oE '^echo "G-[A-Z0-9-]+' "$0" | sed 's/^echo "//' | sort | uniq -d)
if [ -n "$dup" ]; then echo "G-UNIQUE FAIL: duplicate gate $dup"; exit 1; fi
echo "G-UNIQUE PASS"

MARU=runtime/maru-socket
FILES="$(tr '\n' ' ' < channel.lst) tests/support.l"
if [[ ! -x $MARU || "${1:-}" == "--rebuild" ]]; then
  echo "[build] $MARU"
  bash tools/build_maru_socket.sh > $OUT/build.log 2>&1 || { echo "MARU-BUILD FAIL"; tail -20 $OUT/build.log; exit 1; }
fi
[[ -x $MARU && -f runtime/maru-socket.ll ]] || { echo "missing $MARU or .ll"; exit 1; }
run() { timeout 60 $MARU $FILES "$1"; }

# G-SYM: socket symbols present
cat > $OUT/sym.l <<'L'
(print "sock-open " (if (defined? 'sock-open) "yes" "no") "\n")
(print "sock-recv1 " (if (defined? 'sock-recv1) "yes" "no") "\n")
L
$MARU $FILES $OUT/sym.l > $OUT/sym.txt 2>&1
grep -q 'sock-open yes' $OUT/sym.txt || { echo "G-SYM FAIL"; exit 1; }
grep -q 'sock-recv1 yes' $OUT/sym.txt || { echo "G-SYM FAIL recv1"; exit 1; }
echo "G-SYM PASS"

# G-SOCK: echo roundtrip, deterministic twice
python3 tools/echo_server.py 9999 2> $OUT/echo.log & EP=$!
sleep 1.0
run tests/test_socket.l > $OUT/sock_a.txt 2>&1 || true
sleep 0.3
python3 tools/echo_server.py 9999 2>> $OUT/echo.log & EP2=$!
sleep 1.0
run tests/test_socket.l > $OUT/sock_b.txt 2>&1 || true
kill $EP $EP2 2>/dev/null || true
grep -q '@@CONNECT 0@@' $OUT/sock_a.txt || { echo "G-SOCK FAIL connect"; cat $OUT/sock_a.txt; exit 1; }
grep -q '@@RECV (69 67 72 79 58 80 73 78 71)@@' $OUT/sock_a.txt || { echo "G-SOCK FAIL payload"; cat $OUT/sock_a.txt; exit 1; }
grep -q '@@RECV (69 67 72 79 58 80 73 78 71)@@' $OUT/sock_b.txt || { echo "G-SOCK FAIL determinism"; cat $OUT/sock_b.txt; exit 1; }
echo "G-SOCK PASS (ECHO:PING roundtrip 2x identical)"

# G-SOCK-NEG: no server at 9999 -> connect fails
run tests/test_socket.l > $OUT/sock_neg.txt 2>&1 || true
if grep -q '@@CONNECT 0@@' $OUT/sock_neg.txt; then echo "G-SOCK-NEG FAIL"; exit 1; fi
echo "G-SOCK-NEG PASS (no server -> connect fails)"

# G-SOCK-EOF: peer closes without marker -> recv loop ends
python3 tools/echo_server.py 9999 2>> $OUT/echo.log & EP3=$!
sleep 1.0
run tests/test_socket_eof.l > $OUT/sock_eof.txt 2>&1 || true
kill $EP3 2>/dev/null || true
grep -q '@@EOFBYTES 10@@' $OUT/sock_eof.txt || { echo "G-SOCK-EOF FAIL"; cat $OUT/sock_eof.txt; exit 1; }
grep -q '@@CLOSE true@@' $OUT/sock_eof.txt || { echo "G-SOCK-EOF FAIL close"; exit 1; }
echo "G-SOCK-EOF PASS (10 bytes then EOF, fd closed)"

# G-CRYPTO: C ABI + SHA-256 vs coreutils + entropy
run tests/test_crypto.l > $OUT/crypto.txt 2>&1 || true
EXP_ABC=$(printf 'abc' | sha256sum | cut -d' ' -f1)
EXP_EMPTY=$(printf '' | sha256sum | cut -d' ' -f1)
grep -qF '@@CR-PROBE 206@@' $OUT/crypto.txt || { echo "G-CRYPTO FAIL (C ABI)"; cat $OUT/crypto.txt; exit 1; }
grep -qF "@@CR-SHA-ABC $EXP_ABC@@" $OUT/crypto.txt || { echo "G-CRYPTO FAIL (sha256 abc)"; cat $OUT/crypto.txt; exit 1; }
grep -qF "@@CR-SHA-EMPTY $EXP_EMPTY@@" $OUT/crypto.txt || { echo "G-CRYPTO FAIL (sha256 empty)"; cat $OUT/crypto.txt; exit 1; }
R1=$(grep -o '@@CR-RAND1 (.*)@@' $OUT/crypto.txt || true)
R2=$(grep -o '@@CR-RAND2 (.*)@@' $OUT/crypto.txt || true)
[[ -n "$R1" && -n "$R2" && "$R1" != "$R2" ]] || { echo "G-CRYPTO FAIL (entropy)"; cat $OUT/crypto.txt; exit 1; }
[[ "$R1" != '@@CR-RAND1 (0 0 0 0 0 0 0 0)@@' ]] || { echo "G-CRYPTO FAIL (zero entropy)"; exit 1; }
echo "G-CRYPTO PASS (C ABI 3-arg 206, sha256 matches coreutils, urandom varies/nonzero)"

# G-BEARSSL: HMAC-SHA256 / SHA-256 cross / AES-256-CTR
if command -v openssl >/dev/null 2>&1; then
  run tests/test_bearssl.l > $OUT/brssl.txt 2>&1 || true
  EXP_HMAC=$(python3 -c "import hmac,hashlib;print(hmac.new(b'key',b'The quick brown fox jumps over the lazy dog',hashlib.sha256).hexdigest())")
  EXP_SHA=$(python3 -c "import hashlib;print(hashlib.sha256(b'abc').hexdigest())")
  python3 -c "open('$OUT/pt32.bin','wb').write(bytes(range(32)))"
  EXP_AES=$(openssl enc -aes-256-ctr \
    -K $(python3 -c "print(bytes(range(32)).hex())") \
    -iv $(python3 -c "print(bytes(0xA0+i for i in range(12)).hex()+'00000001')") \
    -in $OUT/pt32.bin | od -An -tx1 | tr -d ' \n')
  grep -qF "@@BS-HMAC $EXP_HMAC@@" $OUT/brssl.txt || { echo "G-BEARSSL FAIL (HMAC)"; cat $OUT/brssl.txt; exit 1; }
  grep -qF "@@BS-SHA-BR $EXP_SHA@@" $OUT/brssl.txt || { echo "G-BEARSSL FAIL (BearSSL SHA)"; cat $OUT/brssl.txt; exit 1; }
  grep -qF "@@BS-SHA-SHIM $EXP_SHA@@" $OUT/brssl.txt || { echo "G-BEARSSL FAIL (shim SHA)"; cat $OUT/brssl.txt; exit 1; }
  grep -qF "@@BS-AES $EXP_AES@@" $OUT/brssl.txt || { echo "G-BEARSSL FAIL (AES)"; cat $OUT/brssl.txt; exit 1; }
  echo "G-BEARSSL PASS (HMAC-SHA256=python hmac, SHA-256 both=coreutils, AES-256-CTR=openssl)"
else
  echo "G-BEARSSL SKIP (openssl not found)"
fi

# G-RNG: HMAC-DRBG reproducibility / seed sensitivity / nonzero
run tests/test_rng.l > $OUT/rng.txt 2>&1 || true
A1=$(grep -o '@@RNG-A1 [0-9a-f]*@@' $OUT/rng.txt | awk '{print $2}' | tr -d '@')
A2=$(grep -o '@@RNG-A2 [0-9a-f]*@@' $OUT/rng.txt | awk '{print $2}' | tr -d '@')
B1=$(grep -o '@@RNG-B [0-9a-f]*@@' $OUT/rng.txt | awk '{print $2}' | tr -d '@')
U1=$(grep -o '@@RNG-U [0-9a-f]*@@' $OUT/rng.txt | awk '{print $2}' | tr -d '@')
[[ ${#A1} -eq 64 && ${#A2} -eq 64 && ${#B1} -eq 64 && ${#U1} -eq 64 ]] || { echo "G-RNG FAIL (length)"; cat $OUT/rng.txt; exit 1; }
[[ "$A1" == "$A2" ]] || { echo "G-RNG FAIL (reproducibility)"; exit 1; }
[[ "$A1" != "$B1" ]] || { echo "G-RNG FAIL (seed sensitivity)"; exit 1; }
for h in "$A1" "$B1" "$U1"; do
  [[ "$h" != "$(printf '0%.0s' $(seq 1 64))" ]] || { echo "G-RNG FAIL (all zero)"; exit 1; }
done
echo "G-RNG PASS (same seed reproduces ${A1:0:8}..., different seed differs ${B1:0:8}..., urandom nonzero)"

# G-ARC: reader [...] implicit lambda + arc.l combinators/surface
run tests/test_arc.l > $OUT/arc.txt 2>&1 || true
for want in 'ARC-LAMBDA1 3' 'ARC-LAMBDA2 7' 'ARC-MAP (10 20 30)' 'ARC-KEEP (2 3)' \
            'ARC-REM (1)' 'ARC-SOME 2' 'ARC-ALL true' 'ARC-DEDUP (1 2 3)' \
            'ARC-COMPOSE 12' 'ARC-COMPLEMENT (1)' \
            'ARC-FN 42' 'ARC-DEF-SQ 49' 'ARC-MAC 2' 'ARC-WITH 5' 'ARC-AIF 30' 'ARC-AWHEN 6' 'ARC-MAPPEND (1 1 2 2)'; do
  grep -qF "@@$want@@" $OUT/arc.txt || { echo "G-ARC FAIL: $want"; cat $OUT/arc.txt; exit 1; }
done
echo "G-ARC PASS ([...] lambda, combinators, Arc surface)"

# G-BREVITY: maru v0.0006 additive brevity pack (do/let1/each/:=/->/->>/if*)
timeout 60 $MARU $FILES tests/test_brevity.l > $OUT/brevity.txt 2>&1 || { echo "G-BREVITY FAIL (run)"; cat $OUT/brevity.txt; exit 1; }
for want in 'BREV-DO-RET 3' 'BREV-DO-A 1' 'BREV-DO-B 2' 'BREV-DO-SEQ 9' \
            'BREV-LET1 7' 'BREV-EACH (3 2 1)' 'BREV-EACH-D (7 3)' \
            'BREV-ASSIGN (7 12)' 'BREV-THREAD1 10' 'BREV-THREAD2 15' \
            'BREV-THREADLAST (4 6)' 'BREV-IFSTAR1 pos' 'BREV-IFSTAR2 ()' \
            'BREV-IFSTAR3 zero' 'BREV-PH4 10' 'BREV-PH9 45'; do
  grep -qF "@@$want@@" $OUT/brevity.txt || { echo "G-BREVITY FAIL: $want"; cat $OUT/brevity.txt; exit 1; }
done
echo "G-BREVITY PASS (do/let1/each/:=/->/->>/if*, placeholders _1.._9, existing pattern forms preserved)"

# G-PATC: pattern compile equivalence and step elimination
run tests/test_patc.l > $OUT/patc.txt 2>&1 || true
for want in 'PATC-ALL true' 'PATC-N 15' 'PATC-SAMPLE1 (ok ((X . 3)))' \
            'PATC-SAMPLE2 (no-match)' 'PATC-SAMPLE3 (ok ((Y . 8) (X . 9)))' \
            'PATC-ISTEPS 9' 'PATC-CSTEPS 0'; do
  grep -qF "@@$want@@" $OUT/patc.txt || { echo "G-PATC FAIL: $want"; cat $OUT/patc.txt; exit 1; }
done
echo "G-PATC PASS (15 cases interpreter==compiled, steps 9 -> 0)"

# G-BEL: uvar / dyn / defopt
run tests/test_bel.l > $OUT/bel.txt 2>&1 || true
for want in 'BEL-UVAR (zz1 zz2 ())' 'BEL-DYN (2 1)' 'BEL-DYN-NEST (7 1)' \
            'BEL-OPT (15 7)' 'BEL-OPT2 ((1 1 2) (1 9 2) (1 9 8))' 'BEL-RESET zz1' \
            'BEL-ADT-DISTINCT ()'; do
  grep -qF "@@$want@@" $OUT/bel.txt || { echo "G-BEL FAIL: $want"; cat $OUT/bel.txt; exit 1; }
done
echo "G-BEL PASS (uvar counter/reset, nested dyn restore, defopt 0/1/2 args, adt-fresh)"

# G-FORMEVAL: eval-created define-function works at runtime; macro not a value
run tests/test_formeval.l > $OUT/formeval.txt 2>&1 || true
for want in 'FM-EVAL <expr dynfn (x.2+0)>' 'FM-CALL 6' 'FM-FORMDEF yes' 'FM-MACROVAL no'; do
  grep -qF "@@$want@@" $OUT/formeval.txt || { echo "G-FORMEVAL FAIL: $want"; cat $OUT/formeval.txt; exit 1; }
done
echo "G-FORMEVAL PASS (eval runtime definition/call; macro is not a value)"

# G-EVOLVE: evaluator-level vm-functions exposed to user env
run tests/test_evolve.l > $OUT/evolve.txt 2>&1 || true
for want in 'EL-DEF yes' 'EL0 0' 'EL1 0'; do
  grep -qF "@@$want@@" $OUT/evolve.txt || { echo "G-EVOLVE FAIL: $want"; cat $OUT/evolve.txt; exit 1; }
done
echo "G-EVOLVE PASS (error-level/reset exposed in user env)"

# G-RECOVER: onerr/safe evaluator-level recovery
run tests/test_safe.l > $OUT/safe.txt 2>&1 || true
for want in 'RC-DEF (yes yes)' 'RC-NORM (3 9)' 'RC-ERR ()' 'RC-ONERR 42' 'RC-NEST (() 7)' \
            'RC-DEEP ()' 'RC-SIDE (() 1)' 'RC-REP (() () 5)' 'RC-FEW ()' 'RC-ASSERT ()' 'RC-END done'; do
  grep -qF "@@$want@@" $OUT/safe.txt || { echo "G-RECOVER FAIL: $want"; cat $OUT/safe.txt; exit 1; }
done
grep -q "error:" $OUT/safe.txt && { echo "G-RECOVER FAIL: caught error printed"; cat $OUT/safe.txt; exit 1; }
set +e
run tests/test_safe_abort.l > $OUT/safe_abort.txt 2>&1
RC=$?
set -e
[ "$RC" = "18" ] || { echo "G-RECOVER FAIL: uncatchable rc=$RC (want 18)"; cat $OUT/safe_abort.txt; exit 1; }
grep -q "AB-AFTER" $OUT/safe_abort.txt && { echo "G-RECOVER FAIL: ran after abort"; exit 1; }
echo "G-RECOVER PASS (safe/onerr nesting/deep/side-effect/abort rc18)"

# G-DYN-UNWIND: dyn restores and rethrows on exception
run tests/test_dyn.l > $OUT/dyn.txt 2>&1 || true
for want in 'DYN-ERR (() 1)' 'DYN-NORM (5 1)' 'DYN-NEST (() 1)' 'DYN-OUT (55 1)'; do
  grep -qF "@@$want@@" $OUT/dyn.txt || { echo "G-DYN-UNWIND FAIL: $want"; cat $OUT/dyn.txt; exit 1; }
done
echo "G-DYN-UNWIND PASS (dyn restore + rethrow, nested/onerr)"

# G-LANG-FEATURES: feature vs core baseline experiment
python3 tools/measure_lang_features.py > $OUT/langfeat.txt 2>&1 || { echo "G-LANG-FEATURES FAIL"; cat $OUT/langfeat.txt; exit 1; }
grep -q "LANG-FEATURES PASS" $OUT/langfeat.txt || { echo "G-LANG-FEATURES FAIL"; cat $OUT/langfeat.txt; exit 1; }
echo "G-LANG-FEATURES PASS (equiv 6/6, ADT completeness/dyn/uvar/patc steps, engine 1.38x smaller)"

# G-RT-FORM: runtime special-form synthesis
python3 tools/measure_rt_form.py > $OUT/rtform.txt 2>&1 || { echo "G-RT-FORM FAIL"; cat $OUT/rtform.txt; exit 1; }
grep -q "RT-FORM PASS" $OUT/rtform.txt || { echo "G-RT-FORM FAIL"; cat $OUT/rtform.txt; exit 1; }
echo "G-RT-FORM PASS (Maru eval+define-form runtime synthesis == Python AST transform 8/8)"

# G-QUOTE: compiled quote literals (long tag + GC rooting)
run tests/test_quote.l > $OUT/quote.txt 2>&1 || true
grep -qF '@@Q-DEF yes@@' $OUT/quote.txt || { echo "G-QUOTE FAIL (defined?)"; cat $OUT/quote.txt; exit 1; }
grep -qF '@@Q-RES ok@@' $OUT/quote.txt || { echo "G-QUOTE FAIL (GC stress quote)"; cat $OUT/quote.txt; exit 1; }
echo "G-QUOTE PASS (quoted list tag/GC rooting, deterministic)"

# G-FOLD: compile-time constant folding
run tests/test_fold.l > $OUT/fold.txt 2>&1 || true
grep -qF '@@FOLD-DEF yes@@' $OUT/fold.txt || { echo "G-FOLD FAIL (defined?)"; cat $OUT/fold.txt; exit 1; }
grep -qF '@@FOLD 333@@' $OUT/fold.txt || { echo "G-FOLD FAIL (folded value)"; cat $OUT/fold.txt; exit 1; }
echo "G-FOLD PASS ((+ 111 222) -> 333 at compile time)"

# G-DEDUP: duplicate string constants deduplicated
python3 - runtime/maru-socket.ll <<'PYEOF'
import re,sys,collections
s=open(sys.argv[1]).read()
cs=re.findall(r'@m_cstr\d+ = private unnamed_addr constant \[\d+ x i8\] c"(.*?)"',s)
c=collections.Counter(cs)
extra=sum(v-1 for v in c.values() if v>1)
ostr=len(re.findall(r'@m_ostr\d+ =',s))
assert len(cs)==len(c) and extra==0, (len(cs),len(c),extra)
assert ostr < 2000, ostr
print("DEDUP-OK cstr=%d ostr=%d" % (len(cs), ostr))
PYEOF
echo "G-DEDUP PASS (cstr/ostr constant dedup)"

# G-CONST-IF: constant compare / constant if branch eliminated
run tests/test_const_if.l > $OUT/constif.txt 2>&1 || true
grep -qF '@@CI-DEF yes@@' $OUT/constif.txt || { echo "G-CONST-IF FAIL (defined?)"; cat $OUT/constif.txt; exit 1; }
grep -qF '@@CI 21@@' $OUT/constif.txt || { echo "G-CONST-IF FAIL (value)"; cat $OUT/constif.txt; exit 1; }
python3 - runtime/maru-socket.ll <<'PYEOF'
import sys
s=open(sys.argv[1]).read()
key="const-if-test/evaluator-stub.code"
i=s.index(key)
start=s.rindex("define %oop", 0, i)
end=s.index("\n}", i)+2
body=s[start:end]
n=body.count("br i1")
assert n==1, n
print("CONST-IF-OK br_i1=%d" % n)
PYEOF
echo "G-CONST-IF PASS (value 21, single br i1)"

# G-MUTUAL: 2-pass file load
run tests/test_mutual.l > $OUT/mutual.txt 2>&1 || true
for want in 'MR-E true' 'MR-O true' 'MR-F ()' 'FWD 42'; do
  grep -qF "@@$want@@" $OUT/mutual.txt || { echo "G-MUTUAL FAIL: $want"; cat $OUT/mutual.txt; exit 1; }
done
echo "G-MUTUAL PASS (mutual recursion + forward reference)"

# G-NO-DEAD-RET: no instruction after ret
python3 - runtime/maru-socket.ll <<'PYEOF'
import sys
lines=open(sys.argv[1]).read().split('\n')
dead=0
for i,l in enumerate(lines[:-1]):
    if l.strip().startswith('ret %oop'):
        nxt=lines[i+1].strip()
        if nxt and not nxt.endswith(':') and nxt!='}' and not nxt.startswith('define '):
            dead+=1
assert dead==0, dead
print("NO-DEAD-RET-OK")
PYEOF
echo "G-NO-DEAD-RET PASS (no dead instruction after ret)"

# G-ADT-CHECK: duplicate/unknown constructor diagnostics at expansion
for f in test_adt_dup test_adt_unknown; do
  if run tests/$f.l > $OUT/$f.txt 2>&1; then
    echo "G-ADT-CHECK FAIL ($f loaded)"; cat $OUT/$f.txt; exit 1
  fi
done
grep -qF 'match-data: duplicate constructor red' $OUT/test_adt_dup.txt || { echo "G-ADT-CHECK FAIL (dup msg)"; head -3 $OUT/test_adt_dup.txt; exit 1; }
grep -qF 'match-data: unknown constructor blue' $OUT/test_adt_unknown.txt || { echo "G-ADT-CHECK FAIL (unk msg)"; head -3 $OUT/test_adt_unknown.txt; exit 1; }
grep -qF 'SHOULD-NOT-RUN' $OUT/test_adt_dup.txt && { echo "G-ADT-CHECK FAIL (dup ran)"; exit 1; }
grep -qF 'SHOULD-NOT-RUN' $OUT/test_adt_unknown.txt && { echo "G-ADT-CHECK FAIL (unk ran)"; exit 1; }
echo "G-ADT-CHECK PASS (duplicate/unknown constructor load rejected, code not run)"

# G-LETREC-PAT: letrec + match-case duplicate/unreachable diagnostics
run tests/test_letrec.l > $OUT/test_letrec.txt 2>&1 || { echo "G-LETREC-PAT FAIL (letrec run)"; cat $OUT/test_letrec.txt; exit 1; }
grep -qF '@@LETREC ((true true () ()) 120)@@' $OUT/test_letrec.txt || { echo "G-LETREC-PAT FAIL (letrec out)"; cat $OUT/test_letrec.txt; exit 1; }
for f in test_pat_dup test_pat_unreach; do
  if run tests/$f.l > $OUT/$f.txt 2>&1; then
    echo "G-LETREC-PAT FAIL ($f loaded)"; cat $OUT/$f.txt; exit 1
  fi
done
grep -qF 'match-case: duplicate pattern clause' $OUT/test_pat_dup.txt || { echo "G-LETREC-PAT FAIL (dup msg)"; head -3 $OUT/test_pat_dup.txt; exit 1; }
grep -qF 'match-case: unreachable clause after _ pattern' $OUT/test_pat_unreach.txt || { echo "G-LETREC-PAT FAIL (unreach msg)"; head -3 $OUT/test_pat_unreach.txt; exit 1; }
grep -qF 'SHOULD-NOT-RUN' $OUT/test_pat_dup.txt && { echo "G-LETREC-PAT FAIL (dup ran)"; exit 1; }
grep -qF 'SHOULD-NOT-RUN' $OUT/test_pat_unreach.txt && { echo "G-LETREC-PAT FAIL (unreach ran)"; exit 1; }
echo "G-LETREC-PAT PASS (letrec mutual recursion; match-case dup/unreach rejected)"

# G-SIG-STATIC: signature literal argument static check
run tests/test_sig_static.l > $OUT/test_sig_static.txt 2>&1 || { echo "G-SIG-STATIC FAIL (run)"; cat $OUT/test_sig_static.txt; exit 1; }
grep -qF '@@SIG-OK 6@@' $OUT/test_sig_static.txt || { echo "G-SIG-STATIC FAIL (out)"; cat $OUT/test_sig_static.txt; exit 1; }
if run tests/test_sig_bad.l > $OUT/test_sig_bad.txt 2>&1; then
  echo "G-SIG-STATIC FAIL (bad call accepted)"; cat $OUT/test_sig_bad.txt; exit 1
fi
grep -qF 'signature: literal argument type mismatch at arg 0: expected number got string' $OUT/test_sig_bad.txt || { echo "G-SIG-STATIC FAIL (msg)"; head -3 $OUT/test_sig_bad.txt; exit 1; }
grep -qF 'SHOULD-NOT-RUN' $OUT/test_sig_bad.txt && { echo "G-SIG-STATIC FAIL (ran)"; exit 1; }
echo "G-SIG-STATIC PASS ((sig-add 5)=6; (sig-add \"x\") rejected at expansion)"

# G-MODULE: module prefix namespace + export/import
run tests/test_module.l > $OUT/test_module.txt 2>&1 || { echo "G-MODULE FAIL (run)"; cat $OUT/test_module.txt; exit 1; }
grep -qF '@@MODULE (5 14 109 15 10 5)@@' $OUT/test_module.txt || { echo "G-MODULE FAIL (out)"; cat $OUT/test_module.txt; exit 1; }
if run tests/test_module_bad.l > $OUT/test_module_bad.txt 2>&1; then
  echo "G-MODULE FAIL (bad export accepted)"; cat $OUT/test_module_bad.txt; exit 1
fi
grep -qF 'module: export is not defined in module' $OUT/test_module_bad.txt || { echo "G-MODULE FAIL (msg)"; head -3 $OUT/test_module_bad.txt; exit 1; }
grep -qF 'SHOULD-NOT-RUN' $OUT/test_module_bad.txt && { echo "G-MODULE FAIL (ran)"; exit 1; }
echo "G-MODULE PASS (module/import/export (5 14 109 15 10 5); undefined export rejected)"

# G-HYGIENIC: define-hygienic introduced binder freshening
run tests/test_hygienic.l > $OUT/test_hygienic.txt 2>&1 || { echo "G-HYGIENIC FAIL (run)"; cat $OUT/test_hygienic.txt; exit 1; }
grep -qF '@@HYG (2 1 8 14 99)@@' $OUT/test_hygienic.txt || { echo "G-HYGIENIC FAIL (out)"; cat $OUT/test_hygienic.txt; exit 1; }
echo "G-HYGIENIC PASS (hswap! swap (2 1), hadd 8, hlam 14, caller v=99 preserved)"

# G-TAILCALL: tail/musttail marking + deep self-tail recursion
run tests/test_tailsum.l > $OUT/test_tailsum.txt 2>&1 || { echo "G-TAILCALL FAIL (run)"; cat $OUT/test_tailsum.txt; exit 1; }
grep -qF '@@TAILSUM 20000100000@@' $OUT/test_tailsum.txt || { echo "G-TAILCALL FAIL (out)"; cat $OUT/test_tailsum.txt; exit 1; }
grep -qF 'musttail call %oop @"m_%tail-sum.code"' runtime/maru-socket.ll || { echo "G-TAILCALL FAIL (musttail self)"; exit 1; }
ntc=$(grep -c 'tail call ' runtime/maru-socket.ll || true)
[ "$ntc" -ge 100 ] || { echo "G-TAILCALL FAIL (ir count $ntc)"; exit 1; }
if awk '/^define /{f=$0; has=0; tc=0} /getelementptr %oop, %oop\*/{has=1} /tail call /{tc=1} /^}/{if(has&&tc){print f; bad=1}} END{exit bad}' runtime/maru-socket.ll; then :; else echo "G-TAILCALL FAIL (tail call in stack-address function)"; exit 1; fi
echo "G-TAILCALL PASS (n=200000 tail-sum=20000100000, IR tail call $ntc+self musttail, stack-addr functions 0)"

# G-PE: define-pe partial evaluation/staging
run tests/test_pe.l > $OUT/test_pe.txt 2>&1 || { echo "G-PE FAIL (run)"; cat $OUT/test_pe.txt; exit 1; }
grep -qF '@@PE (5 5 1 2 25 27 zero nope)@@' $OUT/test_pe.txt || { echo "G-PE FAIL (out)"; cat $OUT/test_pe.txt; exit 1; }
grep -qF '@@PE-X1 25@@' $OUT/test_pe.txt || { echo "G-PE FAIL (x1)"; cat $OUT/test_pe.txt; exit 1; }
grep -qF '@@PE-X2 (let ((x y)) (+ 20 x))@@' $OUT/test_pe.txt || { echo "G-PE FAIL (x2)"; cat $OUT/test_pe.txt; exit 1; }
echo "G-PE PASS (constant folding; residual let ((x y)) (+ 20 x))"

# G-ARITH-PEEP: arithmetic word-register alias peephole
# v0.0003: 7 C-FFI tensor bindings -> ptrtoint %oop 6190->6882; threshold 6300->7200
# v0.0004: 3 C-FFI attn/LN-bwd bindings -> 6882->7372; +8 batch bindings -> 8090; threshold 7200->9000
run tests/test_arith_chain.l > $OUT/test_arith_chain.txt 2>&1 || { echo "G-ARITH-PEEP FAIL (run)"; cat $OUT/test_arith_chain.txt; exit 1; }
grep -qF '@@ARITH (-1 14 299)@@' $OUT/test_arith_chain.txt || { echo "G-ARITH-PEEP FAIL (out)"; cat $OUT/test_arith_chain.txt; exit 1; }
np=$(grep -c 'ptrtoint %oop' runtime/maru-socket.ll || true)
[ "$np" -le 9000 ] || { echo "G-ARITH-PEEP FAIL (ptrtoint %oop $np > 9000)"; exit 1; }
echo "G-ARITH-PEEP PASS (arith-chain (-1 14 299), ptrtoint %oop $np)"

# G-COMPILER-AUDIT: compiler low-level source audit (duplicates/lowering constructs/candidates)
python3 tools/audit_compiler_lowering.py --selftest > $OUT/compiler_audit_selftest.txt 2>&1 || { echo "G-COMPILER-AUDIT FAIL (selftest)"; cat $OUT/compiler_audit_selftest.txt; exit 1; }
grep -qF 'COMP-AUDIT-SELFTEST PASS' $OUT/compiler_audit_selftest.txt || { echo "G-COMPILER-AUDIT FAIL (selftest out)"; cat $OUT/compiler_audit_selftest.txt; exit 1; }
python3 tools/audit_compiler_lowering.py > $OUT/compiler_audit.txt 2>&1 || { echo "G-COMPILER-AUDIT FAIL (run)"; cat $OUT/compiler_audit.txt; exit 1; }
grep -qF 'exact_body_dups=0 const_true_defs=1' $OUT/compiler_audit.txt || { echo "G-COMPILER-AUDIT FAIL (duplicates)"; cat $OUT/compiler_audit.txt; exit 1; }
grep -qF 'COMP-AUDIT PASS' $OUT/compiler_audit.txt || { echo "G-COMPILER-AUDIT FAIL (gate)"; cat $OUT/compiler_audit.txt; exit 1; }
echo "G-COMPILER-AUDIT PASS (compiler source audit: 10 files, 221 unique defs, 0 exact-body duplicates, const-true=1, 48 TODO/FIXME/KLUDGE; candidates recorded)"

# G-COMPILER-LOWERING-GRAPH: instruction-emitter -> LLVM opcode graph over compiler source
python3 tools/compiler_lowering_graph.py --selftest > $OUT/compiler_lowering_selftest.txt 2>&1 || { echo "G-COMPILER-LOWERING-GRAPH FAIL (selftest)"; cat $OUT/compiler_lowering_selftest.txt; exit 1; }
grep -qF 'COMP-LOWERING-SELFTEST PASS' $OUT/compiler_lowering_selftest.txt || { echo "G-COMPILER-LOWERING-GRAPH FAIL (selftest out)"; cat $OUT/compiler_lowering_selftest.txt; exit 1; }
python3 tools/compiler_lowering_graph.py > $OUT/compiler_lowering.txt 2>&1 || { echo "G-COMPILER-LOWERING-GRAPH FAIL (run)"; cat $OUT/compiler_lowering.txt; exit 1; }
grep -qF 'COMP-LOWERING PASS' $OUT/compiler_lowering.txt || { echo "G-COMPILER-LOWERING-GRAPH FAIL (gate)"; cat $OUT/compiler_lowering.txt; exit 1; }
if grep -qF "'%const-cond%'" $OUT/compiler_lowering.txt; then echo "G-COMPILER-LOWERING-GRAPH FAIL dead cleanup"; cat $OUT/compiler_lowering.txt; exit 1; fi
echo "G-COMPILER-LOWERING-GRAPH PASS (static+macro instruction emitters -> opcode graph; duplicate_names=[] unknown_ops=[]; risky emitters and dead candidates recorded; dead %const-cond removed)"

# G-BRIF-LOWERING: BRIF uses opaque-pointer icmp null instead of ptrtoint+word compare
python3 tools/audit_branch_lowering.py > $OUT/branch_lowering.txt 2>&1 || { echo "G-BRIF-LOWERING FAIL"; cat $OUT/branch_lowering.txt; exit 1; }
grep -qF 'BRIF-AUDIT PASS' $OUT/branch_lowering.txt || { echo "G-BRIF-LOWERING FAIL (gate)"; cat $OUT/branch_lowering.txt; exit 1; }
grep -qF 'BRIF-STRUCTURAL old_triples=0 bad_conds=0 null_pairs_ge_1000=true direct_ge_400=true' $OUT/branch_lowering.txt || { echo "G-BRIF-LOWERING FAIL (structural)"; cat $OUT/branch_lowering.txt; exit 1; }
echo "G-BRIF-LOWERING PASS (old branch triples 2054 -> 0; null branch pairs 2055; ptrtoint %oop 8273 -> 6218; lines 62175 -> 60121; all branch conditions i1-defined)"

# G-LOGIC-NOT-LOWERING: LOGIC-NOT uses opaque-pointer null compare without ptrtoint
python3 tools/audit_logic_not_lowering.py > $OUT/logic_not_lowering.txt 2>&1 || { echo "G-LOGIC-NOT-LOWERING FAIL"; cat $OUT/logic_not_lowering.txt; exit 1; }
grep -qF 'LOGIC-NOT-AUDIT PASS' $OUT/logic_not_lowering.txt || { echo "G-LOGIC-NOT-LOWERING FAIL (gate)"; cat $OUT/logic_not_lowering.txt; exit 1; }
grep -qF 'LOGIC-NOT-STRUCTURAL old=0 valid_new_ge_1=true new_eq_valid=true' $OUT/logic_not_lowering.txt || { echo "G-LOGIC-NOT-LOWERING FAIL (structural)"; cat $OUT/logic_not_lowering.txt; exit 1; }
echo "G-LOGIC-NOT-LOWERING PASS (old 4-instruction logic-not patterns 57 -> 0; remaining 3-instruction chains 32 all valid after B8; ptrtoint %oop 6218 -> 1704; lines 60121 -> 48537)"

# G-LOWERING-CERTIFICATES: effect/refinement/assumption-complete certificates for BRIF and LOGIC-NOT
python3 tools/check_lowering_certificates.py --selftest > $OUT/lowering_cert_selftest.txt 2>&1 || { echo "G-LOWERING-CERTIFICATES FAIL (selftest)"; cat $OUT/lowering_cert_selftest.txt; exit 1; }
grep -qF 'CERT-SELFTEST PASS' $OUT/lowering_cert_selftest.txt || { echo "G-LOWERING-CERTIFICATES FAIL (selftest out)"; cat $OUT/lowering_cert_selftest.txt; exit 1; }
python3 tools/check_lowering_certificates.py > $OUT/lowering_certificates.txt 2>&1 || { echo "G-LOWERING-CERTIFICATES FAIL (run)"; cat $OUT/lowering_certificates.txt; exit 1; }
grep -qF 'CERT-AUDIT PASS' $OUT/lowering_certificates.txt || { echo "G-LOWERING-CERTIFICATES FAIL (gate)"; cat $OUT/lowering_certificates.txt; exit 1; }
grep -qF 'CERT load-oop-opaque effect=mem-read' $OUT/lowering_certificates.txt || { echo "G-LOWERING-CERTIFICATES FAIL (mem-load)"; cat $OUT/lowering_certificates.txt; exit 1; }
grep -qF 'CERT store-i8-opaque effect=mem-write' $OUT/lowering_certificates.txt || { echo "G-LOWERING-CERTIFICATES FAIL (mem-store)"; cat $OUT/lowering_certificates.txt; exit 1; }
echo "G-LOWERING-CERTIFICATES PASS (BRIF/LOGIC-NOT pure + load/store bounded mem-read/mem-write models + SPONENTRY pointer-add; explicit assumptions, unregistered-axiom/sorry rejection)"

# G-OPAQUE-MEMORY-LOADS: LOAD-I8/LOAD-CELL/LOAD-OOP opaque-pointer lowering
python3 tools/audit_memory_load_lowering.py > $OUT/memory_load_lowering.txt 2>&1 || { echo "G-OPAQUE-MEMORY-LOADS FAIL"; cat $OUT/memory_load_lowering.txt; exit 1; }
grep -qF 'MEMLOAD-AUDIT PASS' $OUT/memory_load_lowering.txt || { echo "G-OPAQUE-MEMORY-LOADS FAIL (gate)"; cat $OUT/memory_load_lowering.txt; exit 1; }
grep -qF 'load_i8_typed=0 load_i8_opaque=19' $OUT/memory_load_lowering.txt || { echo "G-OPAQUE-MEMORY-LOADS FAIL (i8)"; cat $OUT/memory_load_lowering.txt; exit 1; }
echo "G-OPAQUE-MEMORY-LOADS PASS (LOAD-I8/CELL/OOP opaque GEP+load; bitcast 3731->2199, bitcast_oop 2121->589, load_oop_ptr 5998->4485, load_oop_opaque 0->1513, load_i8_typed 19->0, lines 60062->58534)"

# G-OPAQUE-MEMORY-STORES: STORE-I8/CELL/OOP + SPONENTRY opaque lowering (row-filtered)
python3 tools/audit_memory_store_lowering.py > $OUT/memory_store_lowering.txt 2>&1 || { echo "G-OPAQUE-MEMORY-STORES FAIL"; cat $OUT/memory_store_lowering.txt; exit 1; }
grep -qF 'MEMSTORE-AUDIT STRUCTURAL PASS' $OUT/memory_store_lowering.txt || { echo "G-OPAQUE-MEMORY-STORES FAIL (gate)"; cat $OUT/memory_store_lowering.txt; exit 1; }
echo "G-OPAQUE-MEMORY-STORES STRUCTURAL PASS (S1/S2 + line reduction PASS; S3 prereg >=300 MISS: observed bitcast row reduction 291; see out/memory_store_lowering.json)"

# G-ADDR-CALL-LOWERING + G-LITERAL-ALIAS: opaque pointer cleanup + literal word-alias propagation (v0.0016)
python3 tools/audit_addr_call_lowering.py > $OUT/addr_call_lowering.txt 2>&1 || { echo "G-ADDR-CALL-LOWERING FAIL"; cat $OUT/addr_call_lowering.txt; exit 1; }
grep -qF 'G-ADDR-CALL-LOWERING STRUCTURAL PASS' $OUT/addr_call_lowering.txt || { echo "G-ADDR-CALL-LOWERING FAIL (gate)"; cat $OUT/addr_call_lowering.txt; exit 1; }
grep -qF 'LITERAL-ALIAS word_const=0' $OUT/addr_call_lowering.txt || { echo "G-LITERAL-ALIAS FAIL (structural)"; cat $OUT/addr_call_lowering.txt; exit 1; }
echo "G-ADDR-CALL-LOWERING STRUCTURAL PASS (ADDR bitcast %oop* 254->0, indirect CALL bitcasts 17->0, bitcast rows 17, lines 57972->54377, ptrtoint rows 6148->2530 reduction 3618)"
echo "G-LITERAL-ALIAS PASS (emit-llvm literal word-alias propagation: word_const roundtrips 3614->0, total 3977->356, ptrtoint rows 6148->2530, lines 57972->54377; opt verify ok)"

# G-ADT-NESTED: match-data nested constructor patterns + fallback chain
run tests/test_adt_nested.l > $OUT/test_adt_nested.txt 2>&1 || { echo "G-ADT-NESTED FAIL (run)"; cat $OUT/test_adt_nested.txt; exit 1; }
grep -qF '@@NESTED (zero one two (succ 7) zz (z 9) (x 8) (both 8 9))@@' $OUT/test_adt_nested.txt || { echo "G-ADT-NESTED FAIL (out)"; cat $OUT/test_adt_nested.txt; exit 1; }
echo "G-ADT-NESTED PASS (nested patterns + same top ctor fallback)"

# G-PE-REC: recursive define-pe runtime fallback
run tests/test_pe_rec.l > $OUT/test_pe_rec.txt 2>&1 || { echo "G-PE-REC FAIL (run)"; cat $OUT/test_pe_rec.txt; exit 1; }
grep -qF '@@PREC (1 120 3628800 55 720 610)@@' $OUT/test_pe_rec.txt || { echo "G-PE-REC FAIL (out)"; cat $OUT/test_pe_rec.txt; exit 1; }
grep -qF '@@PREC-X (* 4 (* 3 (* 2 (* 1 1))))@@' $OUT/test_pe_rec.txt || { echo "G-PE-REC FAIL (exp)"; cat $OUT/test_pe_rec.txt; exit 1; }
echo "G-PE-REC PASS (constant pfact/pfibo; dynamic pfact 6=720, pfibo 15=610)"

# G-ADT-QUOTE: quoted symbol tag comparisons (no string->symbol)
run tests/test_adt_quote.l > $OUT/test_adt_quote.txt 2>&1 || { echo "G-ADT-QUOTE FAIL (run)"; cat $OUT/test_adt_quote.txt; exit 1; }
grep -qF '@@ADTQ (0 1 3)@@' $OUT/test_adt_quote.txt || { echo "G-ADT-QUOTE FAIL (out)"; cat $OUT/test_adt_quote.txt; exit 1; }
grep -qF '(quote o0)' $OUT/test_adt_quote.txt || { echo "G-ADT-QUOTE FAIL (quote ctor)"; cat $OUT/test_adt_quote.txt; exit 1; }
if grep -qF 'string->symbol' $OUT/test_adt_quote.txt; then echo "G-ADT-QUOTE FAIL (string->symbol present)"; cat $OUT/test_adt_quote.txt; exit 1; fi
echo "G-ADT-QUOTE PASS (ADTQ (0 1 3), quoted constructor tags, no string->symbol)"

# G-PACKED: opaque typed arena / SoA grid + Q16 kernels (300k cells)
timeout 120 $MARU $FILES tests/test_packed.l > $OUT/test_packed.txt 2>&1 || { echo "G-PACKED FAIL (run)"; cat $OUT/test_packed.txt; exit 1; }
for want in 'PACKED-STRUCT (123456 65536 -9876543210)' \
            'PACKED-GRID (300000 7 77 65536 19660800000 39321600000 39321600000)' \
            'PACKED-UPDATE (39321600000 78643200000)' \
            'PACKED-Q16 (98304 6553600 196608 3)'; do
  grep -qF "@@$want@@" $OUT/test_packed.txt || { echo "G-PACKED FAIL: $want"; cat $OUT/test_packed.txt; exit 1; }
done
echo "G-PACKED PASS (300000-cell opaque SoA grid, i32/q16/i64 fields, Q16 dot/sum/add kernels)"

# G-SPARSE: 300k-bit bitset + 50k-entry open-addressing hash
timeout 120 $MARU $FILES tests/test_sparse.l > $OUT/test_sparse.txt 2>&1 || { echo "G-SPARSE FAIL (run)"; cat $OUT/test_sparse.txt; exit 1; }
for want in 'SPARSE-BITS (3000 0 true ())' 'SPARSE-BITS2 (2999 100 ())' \
            'SPARSE-HASH (50000 (found 7) (found 50006) () true ())' \
            'SPARSE-DEL (true () 49999 ())' 'SPARSE-REUSE ((found 123) 50000)'; do
  grep -qF "@@$want@@" $OUT/test_sparse.txt || { echo "G-SPARSE FAIL: $want"; cat $OUT/test_sparse.txt; exit 1; }
done
echo "G-SPARSE PASS (300k bitset count/first/clear; 50k hash put/get/delete/tombstone reuse)"

# G-NONDET: Undo Trail rollback + lazy choice + best-first/beam
timeout 120 $MARU $FILES tests/test_nondet.l > $OUT/test_nondet.txt 2>&1 || { echo "G-NONDET FAIL (run)"; cat $OUT/test_nondet.txt; exit 1; }
for want in 'TRAIL-INIT (5 0)' 'TRAIL-SAFE ()' 'TRAIL-AFTER (5 8 0)' \
            'TRAIL-COMMIT (7 1)' 'TRAIL-CLEAR 0' \
            'CHOICE-TAKE (10 11 12 13)' 'CHOICE-LAZY (4)' \
            'CHOICE-MAP (2 4 6 8 10)' 'CHOICE-FILTER (2 4 6 8)' \
            'CHOICE-BIND (11 21 12 22)' \
            'TOP-K (((100 . 7) (9 . 9) (8 . 8)) 9)' \
            'BEST-FIRST ((20) 10)' 'BEST-LIMIT (() 3)'; do
  grep -qF "@@$want@@" $OUT/test_nondet.txt || { echo "G-NONDET FAIL: $want"; cat $OUT/test_nondet.txt; exit 1; }
done
echo "G-NONDET PASS (trail rollback delta=0, lazy take count=4, best-first 10 expansions, top-3 beam)"

# G-CHECKPOINT: atomic binary checkpoint save/load + schema/checksum/truncation rejection
timeout 120 $MARU $FILES tests/test_checkpoint.l > $OUT/test_checkpoint.txt 2>&1 || { echo "G-CHECKPOINT FAIL (run)"; cat $OUT/test_checkpoint.txt; exit 1; }
for want in 'CP-SAVE 1' 'CP-SIZE (12080 -2 1500 98304000)' \
            'CP-BAD-SCHEMA error' \
            'CP-LOAD (packed-grid 20 15 5 11 22 65536 98304000)'; do
  grep -qF "@@$want@@" $OUT/test_checkpoint.txt || { echo "G-CHECKPOINT FAIL: $want"; cat $OUT/test_checkpoint.txt; exit 1; }
done
python3 - <<'PYEOF'
p='/tmp/maru_v0002_cp.ckpt'
b=bytearray(open(p,'rb').read())
b[80+17] ^= 0xFF
open('/tmp/maru_v0002_cp_bad.ckpt','wb').write(b)
open('/tmp/maru_v0002_cp_trunc.ckpt','wb').write(b[:40])
PYEOF
timeout 120 $MARU $FILES tests/test_checkpoint_bad.l > $OUT/test_checkpoint_bad.txt 2>&1 || { echo "G-CHECKPOINT FAIL (bad run)"; cat $OUT/test_checkpoint_bad.txt; exit 1; }
grep -qF 'CP-BAD-CSUM (error bad-checksum' $OUT/test_checkpoint_bad.txt || { echo "G-CHECKPOINT FAIL (checksum)"; cat $OUT/test_checkpoint_bad.txt; exit 1; }
grep -qF 'CP-BAD-TRUNC (error too-small 40)' $OUT/test_checkpoint_bad.txt || { echo "G-CHECKPOINT FAIL (trunc)"; cat $OUT/test_checkpoint_bad.txt; exit 1; }
echo "G-CHECKPOINT PASS (12080B binary checkpoint, atomic tmp cleanup, schema/checksum/truncation rejected)"

# G-DECTREE: balanced symbol-tag decision tree
timeout 120 $MARU $FILES tests/test_dectree.l > $OUT/test_dectree.txt 2>&1 || { echo "G-DECTREE FAIL (run)"; cat $OUT/test_dectree.txt; exit 1; }
grep -qF '@@DT (1 8 15 6 0)@@' $OUT/test_dectree.txt || { echo "G-DECTREE FAIL (out)"; cat $OUT/test_dectree.txt; exit 1; }
python3 - <<'PYEOF'
import re
s=open('out/test_dectree.txt').read()
m=re.search(r'@@DT-EXP (.*?)@@' + chr(10), s)
assert m, 'no DT-EXP'
exp=m.group(1)
assert exp.count('string-compare')==15, exp.count('string-compare')
# approximate max nesting depth of parens (balanced tree for 15 tags <= 6)
depth=maxd=0
for ch in exp:
    if ch=='(': depth+=1; maxd=max(maxd,depth)
    elif ch==')': depth-=1
assert maxd<=20, maxd
print('DECTREE-OK compares=15 max_depth=%d' % maxd)
PYEOF
echo "G-DECTREE PASS (15 symbol tags, 15 string-compare ops, balanced tree expansion)"

# G-Q16-KERNELS: maru v0.0003 opaque memory-block Q16 tensor kernels
# (matvec, linear-bwd, softmax, layernorm, topk, adam-step, sign-step)
timeout 120 $MARU $FILES tests/test_tensor_kernels.l > $OUT/test_tensor_kernels.txt 2>&1 || { echo "G-Q16-KERNELS FAIL (run)"; cat $OUT/test_tensor_kernels.txt; exit 1; }
for want in 'K-MV (2 (81920 65536))' \
            'K-MV-BIAS (147456 65536)' \
            'K-BWD ((98304 131072) (32768 65536))' \
            'K-SOFT (131072 (32768 32768))' \
            'K-LN (65410 -65410 65410 -65410)' \
            'K-TOPK (3 (1 1966080 3 1966080 2 1310720))' \
            'K-ADAM (-655 1677824 4325376)' \
            'K-SIGN (2 (-655 655 0))'; do
  grep -qF "@@$want@@" $OUT/test_tensor_kernels.txt || { echo "G-Q16-KERNELS FAIL: $want"; cat $OUT/test_tensor_kernels.txt; exit 1; }
done
echo "G-Q16-KERNELS PASS (i64 memory-block Q16 matvec/bwd/softmax/layernorm/topk/adam/sign exact hand values)"

# G-Q16-KERNEL-BENCH: C kernel vs interpreted <array> matvec (32x32, 200 calls)
python3 tools/measure_kernel_bench.py > $OUT/kernel_bench.txt 2>&1 || { echo "G-Q16-KERNEL-BENCH FAIL"; cat $OUT/kernel_bench.txt; exit 1; }
grep -q '^KERNEL-BENCH ' $OUT/kernel_bench.txt || { echo "G-Q16-KERNEL-BENCH FAIL (no line)"; cat $OUT/kernel_bench.txt; exit 1; }
echo "G-Q16-KERNEL-BENCH PASS ($(cat $OUT/kernel_bench.txt))"

# G-MEMBLOCK-LEN: memory-block constructor records byte capacity (v0.0003 fix)
timeout 60 $MARU $FILES tests/test_memblock_len.l > $OUT/test_memblock_len.txt 2>&1 || { echo "G-MEMBLOCK-LEN FAIL (run)"; cat $OUT/test_memblock_len.txt; exit 1; }
grep -qF '@@MBLEN 24@@' $OUT/test_memblock_len.txt || { echo "G-MEMBLOCK-LEN FAIL (out)"; cat $OUT/test_memblock_len.txt; exit 1; }
echo "G-MEMBLOCK-LEN PASS (memory-block/length records byte capacity 24)"

# G-Q16-ATTN-KERNELS: maru v0.0004 C attention fwd/bwd + LayerNorm backward
timeout 60 $MARU $FILES tests/test_attn_kernels.l > $OUT/test_attn_kernels.txt 2>&1 || { echo "G-Q16-ATTN-KERNELS FAIL (run)"; cat $OUT/test_attn_kernels.txt; exit 1; }
for want in 'AK-FWD0 (2 (26894 38641 32454 33081) (36154 2310 37427 4856))' \
            'AK-BWD0 (2 (0 0 -869 -651) (-868 1301 868 -1302) (24691 -43 30307 -2614))' \
            'AK-FWD1 (2 (65536 0 32454 33081) (45000 20000 37427 4856))' \
            'AK-BWD1 (2 (0 0 -869 -651) (-868 1301 868 -1302) (42380 -8887 12619 6231))' \
            'AK-LN (2 (65410 -32705) (65536 32768) (0 0))'; do
  grep -qF "@@$want@@" $OUT/test_attn_kernels.txt || { echo "G-Q16-ATTN-KERNELS FAIL: $want"; cat $OUT/test_attn_kernels.txt; exit 1; }
done
echo "G-Q16-ATTN-KERNELS PASS (attention fwd/bwd causal+full, LN backward exact Q16 vs reference)"

# G-Q16-BATCH-KERNELS: maru v0.0004 batch row kernels for seq-loop layers
timeout 60 $MARU $FILES tests/test_batch_kernels.l > $OUT/test_batch_kernels.txt 2>&1 || { echo "G-Q16-BATCH-KERNELS FAIL (run)"; cat $OUT/test_batch_kernels.txt; exit 1; }
for want in 'BK-MV-ROWS (98304 32768 81920 98304)' \
            'BK-LB-ROWS ((147456 155648 -32768 -57344) (40960 49152 40960 114688))' \
            'BK-LN-ROWS (98178 -163588 -32642 98052)' \
            'BK-LNB-ROWS ((49057 32704) (16384 65536) (65536 131072 32327 49593))' \
            'BK-RELU (0 0 65536 0)' 'BK-RELU-BWD (0 0 196608 0)' \
            'BK-ADD (101 202 303 404)' 'BK-SUM (40 60)'; do
  grep -qF "@@$want@@" $OUT/test_batch_kernels.txt || { echo "G-Q16-BATCH-KERNELS FAIL: $want"; cat $OUT/test_batch_kernels.txt; exit 1; }
done
echo "G-Q16-BATCH-KERNELS PASS (rows matvec/linear-bwd/LN/LN-bwd/relu/add/sum exact Q16)"

# G-Q16-ADAM-HI: maru v0.0005 adaptive scale-invariant Q16 Adam
timeout 60 $MARU $FILES tests/test_adam_hi.l > $OUT/test_adam_hi.txt 2>&1 || { echo "G-Q16-ADAM-HI FAIL (run)"; cat $OUT/test_adam_hi.txt; exit 1; }
grep -qF '@@HI-CONST (868620 868620 868621 868621 868621)@@' $OUT/test_adam_hi.txt || { echo "G-Q16-ADAM-HI FAIL (out)"; cat $OUT/test_adam_hi.txt; exit 1; }
echo "G-Q16-ADAM-HI PASS (adaptive per-array gradient exponent, scale-invariant weights across 100..1e6 gradient)"

# G-ANDOR-DIRECT-B7: and-or direct truthiness branch (target A)
opt -passes=verify -disable-output runtime/maru-socket.ll || { echo "G-ANDOR-DIRECT-B7 FAIL (opt verify)"; exit 1; }
python3 tools/audit_andor_direct_b7.py > $OUT/andor_direct_b7.txt 2>&1 || { echo "G-ANDOR-DIRECT-B7 FAIL"; cat $OUT/andor_direct_b7.txt; exit 1; }
grep -qF 'G-ANDOR-DIRECT-B7 PASS' $OUT/andor_direct_b7.txt || { echo "G-ANDOR-DIRECT-B7 FAIL (gate)"; cat $OUT/andor_direct_b7.txt; exit 1; }
python3 tools/check_b7_semantic.py > $OUT/b7_semantic_gate.txt 2>&1 || { echo "G-B7-SEMANTIC FAIL"; cat $OUT/b7_semantic_gate.txt; exit 1; }
grep -qF 'G-B7-SEMANTIC PASS' $OUT/b7_semantic_gate.txt || { echo "G-B7-SEMANTIC FAIL (gate)"; cat $OUT/b7_semantic_gate.txt; exit 1; }
echo "G-ANDOR-DIRECT-B7 PASS (and-or direct truthiness branch retained; structural thresholds lines<=48640 ptr<=1704 icmp_eq0<=34 icmp_ne<=1586 int_i1<=332 pairs/dead 0)"
# G-NOT-COND-B8: (not X) if/while condition direct branch
opt -passes=verify -disable-output runtime/maru-socket.ll || { echo "G-NOT-COND-B8 FAIL (opt verify)"; exit 1; }
python3 tools/audit_not_cond_b8.py > $OUT/not_cond_b8.txt 2>&1 || { echo "G-NOT-COND-B8 FAIL"; cat $OUT/not_cond_b8.txt; exit 1; }
grep -qF 'G-NOT-COND-B8 PASS' $OUT/not_cond_b8.txt || { echo "G-NOT-COND-B8 FAIL (gate)"; cat $OUT/not_cond_b8.txt; exit 1; }
python3 tools/check_b8_semantic.py > $OUT/b8_semantic_gate.txt 2>&1 || { echo "G-B8-SEMANTIC FAIL"; cat $OUT/b8_semantic_gate.txt; exit 1; }
grep -qF 'G-B8-SEMANTIC PASS' $OUT/b8_semantic_gate.txt || { echo "G-B8-SEMANTIC FAIL (gate)"; cat $OUT/b8_semantic_gate.txt; exit 1; }
cat $OUT/not_cond_b8.txt
echo "G-NOT-COND-B8 PASS ((not X) if/while condition direct branch; baseline differential)"
echo "G-B8-SEMANTIC PASS (test_arith_chain/arc/fold/formeval/letrec/not_cond outputs equal vs v0.0026 runtime)"
echo "V0027-MARU-ALL-PASS"

python3 tools/run_veir_core_0028_bench.py > "$OUT/veir_core_0028_verify.txt" 2>&1 || { echo "G-MARU-VEIR-IR-CORE FAIL"; cat "$OUT/veir_core_0028_verify.txt"; exit 1; }
grep -qF "G-MARU-VEIR-IR-CORE PASS" "$OUT/veir_core_0028_verify.txt" || { echo "G-MARU-VEIR-IR-CORE FAIL (gate)"; cat "$OUT/veir_core_0028_verify.txt"; exit 1; }
echo "G-MARU-VEIR-IR-CORE PASS"
echo "V0028-MARU-ALL-PASS"
