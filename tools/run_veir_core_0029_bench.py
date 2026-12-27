#!/usr/bin/env python3
"""G-MARU-VEIR-IR-CORE-0029: hardened Maru VeIR core gate."""
import json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import veir_oracle as VO
OUT=ROOT/'out'; OUT.mkdir(exist_ok=True)
LIBSRC=ROOT/'src/maru/source/veir-ir.l'
SELFHOST=ROOT/'tools/selfhost_fixedpoint.sh'
def run(args,timeout=500,cwd=None):
    p=subprocess.run(args,capture_output=True,text=True,timeout=timeout,cwd=cwd)
    return p.returncode,(p.stdout or '')+(p.stderr or '')
def parse_v(out):
    d={}
    for line in out.splitlines():
        if not line.startswith('V|'): continue
        parts=line.split('|'); tag=parts[1]
        if len(parts)>2: d[tag]='|'.join(parts[2:]).strip()
    return d
def main():
    checks={}
    files=[str(ROOT/l.strip()) for l in (ROOT/'channel.lst').read_text().splitlines() if l.strip()]
    rc,out=run([str(ROOT/'runtime/maru-socket')]+files+[str(ROOT/'tests/test_veir_core.l')],timeout=120,cwd=str(ROOT))
    (OUT/'veir_core_0029_runtime.log').write_text(out)
    v=parse_v(out)
    checks['runtime_rc0']=rc==0
    checks['reg_loop']=(v.get('loop_verify','').startswith('irverify|ok|') and v.get('loop_run5')=='(ok 15)' and v.get('loop_run10')=='(ok 55)' and v.get('loop_run5f')=='(ok 15)' and v.get('loop_fold')=='(irfold 0|4)')
    checks['reg_ba']=(v.get('ba_verify','').startswith('irverify|ok|') and v.get('ba_run3')=='(ok 8)' and v.get('ba_fold')=='(irfold 0|3)')
    checks['reg_bad']=(v.get('bad_arity')=='irverify|error|branch_arity' and v.get('bad_type')=='irverify|error|branch_type')
    checks['reg_fold']=(v.get('fold_verify','').startswith('irverify|ok|') and v.get('fold_run')=='(ok 190)' and v.get('fold_run2')=='(ok 190)' and v.get('fold_fold')=='(irfold 3|1)')
    checks['reg_branch']=(v.get('branch_verify','').startswith('irverify|ok|') and v.get('branch_run')=='(ok 10)' and v.get('branch_run2')=='(ok 10)' and v.get('branch_fold')=='(irfold 2|2)')
    checks['reg_div']=(v.get('div_verify','').startswith('irverify|ok|') and v.get('div_run4')=='(ok 4)' and v.get('div_ub')=='(ub div0)')
    # oracle agreement for baseline semantics
    sem=True
    for fn,name,args,expect in [('loop_sum.mlir','sum',[5],('ok',15)),('branch_args.mlir','ba',[3],('ok',8)),('branch.mlir','branch',[0],('ok',10)),('divub.mlir','div',[8,2],('ok',4))]:
        fs=VO.parse_ir(ROOT/'fixtures'/fn)
        if VO.eval_ir(fs,name,args)!=expect: sem=False
    checks['oracle_regression']=sem
    # new negative / semantic files via a small driver test file
    tmp=OUT/'veir_core_0029_new.l'
    def T(tag,path): return [f'(print "V|{tag}|" (veir-parse-file "{path}") "\\n")']
    # easier: call runtime per fixture with a generated lisp that prints results
    def eval_file(prelude,body):
        script='\n'.join(prelude+body)+'\n'
        p=OUT/'tmp_probe.l'; p.write_text(script)
        rc2,o2=run([str(ROOT/'runtime/maru-socket')]+files+[str(p)],timeout=60,cwd=str(ROOT))
        return rc2,o2
    truth=OUT/'truth29.mlir'; truth.write_text('''func @truth(%x: i32) -> i32 {
^bb0:
  %c = arith.constant 0 : i1
  cf.cond_br %c, ^t, ^f
^t:
  %a = arith.constant 111 : i32
  func.return %a : i32
^f:
  %b = arith.constant 222 : i32
  func.return %b : i32
}
''')
    rc2,o2=eval_file([], [
      f'(print "P|parse|" (veir-parse-file "{truth}") "\\n")',
      '(print "P|verify1|" (veir-verify) "\\n")',
      '(print "P|run1|" (veir-run "truth" (list "0") 100) "\\n")',
      '(print "P|fold|" (veir-fold) "\\n")',
      '(print "P|verify2|" (veir-verify) "\\n")',
      '(print "P|run2|" (veir-run "truth" (list "0") 100) "\\n")'])
    checks['truth_i1_zero_false']=rc2==0 and 'P|run1|(ok 222)' in o2 and 'P|run2|(ok 222)' in o2 and 'P|verify1|irverify|ok|' in o2
    def parse_bad(name,text):
        p=OUT/name; p.write_text(text)
        rc3,o3=eval_file([], [f'(print "Q|parse|" (veir-parse-file "{p}") "\\n")'])
        return rc3,o3
    base='func @f(%x: i32) -> i32 {\n^bb0:\n  %a = arith.constant 3 : i32\n  func.return %a : i32\n}\n'
    rc3,o3=parse_bad('badconst29.mlir',base.replace('constant 3','constant abc')); checks['parse_bad_constant']=rc3==0 and 'Q|parse|(error constant_syntax)' in o3
    rc3,o3=parse_bad('extra29.mlir',base.replace('constant 3','constant 3 junk')); checks['parse_extra_tokens']=rc3==0 and 'Q|parse|(error constant_syntax)' in o3
    rc3,o3=parse_bad('missing29.mlir',base.rstrip()[:-1]); checks['parse_missing_brace']=rc3==0 and 'Q|parse|(error missing_closing_brace)' in o3
    rc3,o3=parse_bad('badop29.mlir',base.replace('%a = arith.constant 3 : i32','%a = arith.constant 3 : i32\n  %b = arith.foo %a : i32')); checks['parse_error_not_swallowed']=rc3==0 and 'Q|parse|(error unknown_op:arith.foo)' in o3
    dup=OUT/'dup29.mlir'; dup.write_text(base+base)
    rc3,o3=eval_file([], [f'(print "D|parse|" (veir-parse-file "{dup}") "\\n")', '(print "D|verify|" (veir-verify) "\\n")'])
    checks['duplicate_function']=rc3==0 and 'D|parse|(ok ' in o3 and 'D|verify|irverify|error|duplicate_function' in o3
    dom=OUT/'dom29.mlir'
    lines=['func @dombug(%p: i32) -> i32 {','^entry:','  %c = arith.constant 1 : i1','  cf.cond_br %c, ^side, ^m1','^side:','  %x = arith.constant 7 : i32','  func.return %x : i32']
    N=40
    for i in range(1,N): lines += [f'^m{i}:',f'  %a{i} = arith.constant {i} : i32',f'  cf.br ^m{i+1}']
    lines += [f'^m{N}:','  func.return %x : i32','}']
    dom.write_text('\n'.join(lines)+'\n')
    rc3,o3=eval_file([], [f'(print "M|parse|" (veir-parse-file "{dom}") "\\n")', '(print "M|verify|" (veir-verify) "\\n")'])
    checks['dominator_convergence']=rc3==0 and 'M|verify|irverify|error|dominance' in o3
    src=LIBSRC.read_text()
    bad=r'\b(pv-wax|wax-|extra-repl-hook|md-join|wpm-|l-nth|l-append|l-len|l-member\?|mll-read-file|dual-parse-int|:veir)\b'
    checks['library_clean']=not re.search(bad,src)
    checks['library_api']=all(x in src for x in ['(define-function veir-parse-file','(define-function veir-verify','(define-function veir-run','(define-function veir-fold','(define-function veir-print-text'])
    checks['channel_integration']=any(l.strip()=='src/maru/source/veir-ir.l' for l in (ROOT/'channel.lst').read_text().splitlines())
    checks['build_integration']='source/veir-ir.l' in (ROOT/'src/maru/tools-for-build/build-compiler-image.sh').read_text()
    sh_rc,sh_out=run(['bash',str(SELFHOST)],timeout=500,cwd=str(ROOT))
    (OUT/'selfhost29.log').write_text(sh_out)
    checks['selfhost_fixedpoint']=sh_rc==0 and 'PASS: self-host fixed point at generation 2' in sh_out
    ok=all(v is True for v in checks.values())
    res={'version':'maru_v0.0029','observed':v,'checks':checks,'pass':ok}
    (OUT/'veir_core_0029_audit.json').write_text(json.dumps(res,indent=2))
    print('MVEIR29 checks',sum(1 for x in checks.values() if x is True),'/',len(checks))
    if not ok: print('FAILS',','.join(k for k,x in checks.items() if x is not True))
    print('G-MARU-VEIR-IR-CORE-0029','PASS' if ok else 'FAIL')
    if not ok: sys.exit(1)
if __name__=='__main__': main()
