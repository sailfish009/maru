#!/usr/bin/env python3
"""G-MARU-VEIR-IR-CORE: native Maru core VeIR IR library + selfhost gate."""
import json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import veir_oracle as VO
OUT=ROOT/'out'; OUT.mkdir(exist_ok=True)
SELFHOST=ROOT/'tools/selfhost_fixedpoint.sh'
LIBSRC=ROOT/'src/maru/source/veir-ir.l'

def run_cmd(args,timeout=500,cwd=None):
    p=subprocess.run(args,capture_output=True,text=True,timeout=timeout,cwd=cwd)
    return p.returncode,(p.stdout or '')+(p.stderr or '')
def parse_v(out):
    d={}
    for line in out.splitlines():
        if not line.startswith('V|'): continue
        parts=line.split('|')
        tag=parts[1]
        if len(parts)>2: d[tag]='|'.join(parts[2:]).strip()
    return d
def parse_run_list(s):
    # '(ok 15)' / '(ub div0)' / '(fuel 10)'
    m=re.match(r'^\(([a-zA-Z]+) ?(.*)\)$',s.strip())
    if not m: return None
    return m.group(1),m.group(2)
def parse_irfold(s):
    m=re.match(r'^\(irfold ([0-9]+)\|([0-9]+)\)$',s.strip())
    return (int(m.group(1)),int(m.group(2))) if m else None

def main():
    checks={}
    # 1. native runtime test
    files=[str(ROOT/l.strip()) for l in (ROOT/'channel.lst').read_text().splitlines() if l.strip()]
    st=time.time()
    rc,out=run_cmd([str(ROOT/'runtime/maru-socket')]+files+[str(ROOT/'tests/test_veir_core.l')],timeout=120,cwd=str(ROOT))
    (OUT/'veir_core_runtime.log').write_text(out)
    checks['runtime_rc0']=rc==0
    v=parse_v(out)
    # oracle fixtures
    loop=VO.parse_ir(ROOT/'fixtures/loop_sum.mlir'); loop_ok,_=VO.validate(loop)
    ba=VO.parse_ir(ROOT/'fixtures/branch_args.mlir'); ba_ok,_=VO.validate(ba)
    foldf=VO.parse_ir(ROOT/'fixtures/fold.mlir'); fold_ok,_=VO.validate(foldf)
    brf=VO.parse_ir(ROOT/'fixtures/branch.mlir'); br_ok,_=VO.validate(brf)
    divf=VO.parse_ir(ROOT/'fixtures/divub.mlir'); div_ok,_=VO.validate(divf)
    checks['oracle_fixtures_valid']=all([loop_ok,ba_ok,fold_ok,br_ok,div_ok])
    checks['loop_load']=v.get('loop_load')==f"{len(loop)}|{len(loop[0]['blocks'])}|{sum(len(b['ops']) for b in loop[0]['blocks'])}"
    checks['loop_verify']=v.get('loop_verify')==f"irverify|ok|1|{len(loop[0]['blocks'])}|{sum(len(b['ops']) for b in loop[0]['blocks'])}"
    checks['loop_runs']= (parse_run_list(v.get('loop_run5',''))==('ok','15')
        and parse_run_list(v.get('loop_run0',''))==('ok','0')
        and parse_run_list(v.get('loop_run10',''))==('ok','55'))
    fold_loop,lrw=VO.fold_ir(loop)
    checks['loop_fold']=parse_irfold(v.get('loop_fold',''))==(lrw,len(fold_loop[0]['blocks']))
    checks['loop_run_after_fold']=parse_run_list(v.get('loop_run5f',''))==('ok','15')
    checks['ba_load_verify']=v.get('ba_verify')==f"irverify|ok|1|{len(ba[0]['blocks'])}|{sum(len(b['ops']) for b in ba[0]['blocks'])}"
    checks['ba_runs']=parse_run_list(v.get('ba_run0',''))==('ok','0') and parse_run_list(v.get('ba_run3',''))==('ok','8')
    fold_ba,barw=VO.fold_ir(ba)
    checks['ba_fold']=parse_irfold(v.get('ba_fold',''))==(barw,len(fold_ba[0]['blocks']))
    ok1,w1=VO.validate(VO.parse_ir(ROOT/'fixtures/bad_branch_arity.mlir'))
    ok2,w2=VO.validate(VO.parse_ir(ROOT/'fixtures/bad_branch_type.mlir'))
    checks['bad_arity']=(not ok1 and w1=='branch_arity' and v.get('bad_arity')=='irverify|error|branch_arity')
    checks['bad_type']=(not ok2 and w2=='branch_type' and v.get('bad_type')=='irverify|error|branch_type')
    checks['fold_verify']=v.get('fold_verify')==f"irverify|ok|1|{len(foldf[0]['blocks'])}|{sum(len(b['ops']) for b in foldf[0]['blocks'])}"
    checks['fold_run']=parse_run_list(v.get('fold_run',''))==('ok','190')
    fold_f,frw=VO.fold_ir(foldf)
    checks['fold_pass']=parse_irfold(v.get('fold_fold',''))==(frw,len(fold_f[0]['blocks']))
    checks['fold_run2']=parse_run_list(v.get('fold_run2',''))==('ok','190')
    checks['branch_verify']=v.get('branch_verify')==f"irverify|ok|1|{len(brf[0]['blocks'])}|{sum(len(b['ops']) for b in brf[0]['blocks'])}"
    checks['branch_run']=parse_run_list(v.get('branch_run',''))==('ok','10')
    fold_b,brw=VO.fold_ir(brf)
    checks['branch_fold']=parse_irfold(v.get('branch_fold',''))==(brw,len(fold_b[0]['blocks']))
    checks['branch_run2']=parse_run_list(v.get('branch_run2',''))==('ok','10')
    checks['div_runs']=v.get('div_verify','').startswith('irverify|ok|') and parse_run_list(v.get('div_run4',''))==('ok','4') and parse_run_list(v.get('div_ub',''))==('ub','div0')
    # oracle semantics agreement for run values
    sem_ok=True
    for funcs,name,args,expect in [
        (loop,'sum',[5],('ok',15)),(loop,'sum',[0],('ok',0)),(loop,'sum',[10],('ok',55)),
        (ba,'ba',[0],('ok',0)),(ba,'ba',[3],('ok',8)),
        (foldf,'fold',[5],('ok',190)),(brf,'branch',[0],('ok',10)),
        (divf,'div',[8,2],('ok',4)),(divf,'div',[8,0],('ub','div0'))]:
        if VO.eval_ir(funcs,name,args)!=expect: sem_ok=False
    for funcs in [fold_loop,fold_ba,fold_f,fold_b]:
        ok,_=VO.validate(funcs)
        if not ok: sem_ok=False
    checks['oracle_semantics']=sem_ok
    # printed canonical files
    canon_ok=True
    for src,name,cases in [('loop_sum.mlir','sum',[[5],[0],[10]]),('branch_args.mlir','ba',[[0],[3]])]:
        p=Path('/tmp/maru_'+src.replace('.mlir','.canon.mlir'))
        if not p.exists(): canon_ok=False; continue
        pf=VO.parse_ir(p); ok,_=VO.validate(pf)
        if not ok: canon_ok=False
        orig=VO.parse_ir(ROOT/'fixtures'/src)
        for a in cases:
            if VO.eval_ir(pf,name,a)!=VO.eval_ir(orig,name,a): canon_ok=False
    checks['printed_canonical_valid']=canon_ok
    # 2. library purity / integration
    src=LIBSRC.read_text()
    bad_pat=r'\b(pv-wax|wax-|extra-repl-hook|md-join|wpm-|l-nth|l-append|l-len|l-member\?|mll-read-file|dual-parse-int|:veir)\b'
    checks['library_clean']=not re.search(bad_pat,src)
    checks['library_has_api']=all(x in src for x in ['(define-function veir-parse-file','(define-function veir-verify','(define-function veir-run','(define-function veir-fold','(define-function veir-print-text'])
    checks['channel_integration']=any(l.strip()=='src/maru/source/veir-ir.l' for l in (ROOT/'channel.lst').read_text().splitlines())
    checks['build_integration']='source/veir-ir.l' in (ROOT/'src/maru/tools-for-build/build-compiler-image.sh').read_text()
    checks['boot_unchanged_no_require']='veir-ir.l' not in (ROOT/'src/maru/boot.l').read_text()
    # 3. selfhost fixed point
    sh_rc,sh_out=run_cmd(['bash',str(SELFHOST)],timeout=500,cwd=str(ROOT))
    (OUT/'selfhost28.log').write_text(sh_out)
    checks['selfhost_fixedpoint']=sh_rc==0 and 'PASS: self-host fixed point at generation 2' in sh_out
    ok=all(v is True for k,v in checks.items())
    res={'version':'maru_v0.0028','timing':{'runtime_test':round(time.time()-st,2)},
         'observed':v,'checks':checks,'pass':ok}
    (OUT/'veir_core_0028_audit.json').write_text(json.dumps(res,indent=2))
    print('MVEIR observed',len(v),'tags')
    print('MVEIR checks',sum(1 for x in checks.values() if x is True),'/',len(checks))
    if not ok: print('PREREG-MISS',','.join(k for k,x in checks.items() if x is not True))
    print('G-MARU-VEIR-IR-CORE','PASS' if ok else 'FAIL')
    if not ok: sys.exit(1)
if __name__=='__main__': main()
