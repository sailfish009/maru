#!/usr/bin/env python3
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; OUT.mkdir(exist_ok=True)
BASE=Path('/research/maru_v0.0029'); MARU=ROOT/'runtime/maru-socket'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_obj(o): return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def run(test,outname):
    files=(ROOT/'channel.lst').read_text().splitlines()
    files=[str(ROOT/l.strip()) for l in files if l.strip()]+[str(ROOT/'tests/support.l'),str(ROOT/test)]
    p=subprocess.run([str(MARU)]+files,capture_output=True,text=True,timeout=90,cwd=str(ROOT),errors='replace')
    out=(p.stdout or '')+(p.stderr or '')
    (OUT/outname).write_text(out)
    return p.returncode,out
def main():
    checks={}
    checks['veir_core_unchanged']=(sha(ROOT/'src/maru/source/veir-ir.l')==sha(BASE/'src/maru/source/veir-ir.l'))
    checks['meta_source_present']=(ROOT/'src/maru/source/veir-meta.l').exists()
    rc1,o1=run('tests/test_veir_meta_rules.l','rules_run1.txt')
    rc2,o2=run('tests/test_veir_meta_rules.l','rules_run2.txt')
    checks['rules_rc0']=(rc1==0 and rc2==0)
    checks['rules_deterministic']=(o1==o2)
    checks['rules_no_fatal']=('FATAL' not in o1 and 'ERROR' not in o1)
    req=[
      'RULE|list|((sub-self arith.subi self_zero) (mul-zero arith.muli zero_result) (mul-one arith.muli one_side) (add-zero arith.addi zero_side))',
      'RULE|rw_verify_pre|irverify|ok|1|1|7',
      'RULE|rw_run_pre|(ok 0)',
      'RULE|rw_certfold|(vm-cert-rewrite-fold 4 4 0 cert-ok|4)',
      'RULE|rw_verify_post|irverify|ok|1|1|5',
      'RULE|rw_run_post|(ok 0)',
      'RULE|rw_cert_verify|cert-ok|4',
      'RULE|rw_cert_tamper|cert-error|bad_zero_side',
      'RULE|br_verify_pre|irverify|ok|1|3|6',
      'RULE|br_run_pre|(ok 222)',
      'RULE|br_certfold|(vm-cert-rewrite-fold 1 0 1 cert-ok|1)',
      'RULE|br_verify_post|irverify|ok|1|2|4',
      'RULE|br_run_post|(ok 222)',
      'RULE|br_cert_verify|cert-ok|1',
      'RULE|br_cert_tamper|cert-error|bad_branch_cert:^bb0']
    for i,r in enumerate(req): checks[f'rule_req_{i}']=(r in o1)
    # v0030 meta regression
    rc3,o3=run('tests/test_veir_meta.l','meta0030_regress.txt')
    checks['meta0030_rc0']=(rc3==0)
    for i,r in enumerate(['META|run_inc4|(ok 5)','META|run_double6|(ok 12)',
                          'META|certfold|(vm-cert-fold irfold 3|1 3 cert-ok|3)',
                          'META|unknown_reject|(error unknown_op:meta.unknown)']):
        checks[f'meta0030_req_{i}']=(r in o3)
    # v0029 core regression
    rc4,o4=run('tests/test_veir_core.l','core_regress.txt')
    checks['core_rc0']=(rc4==0)
    for i,r in enumerate(['V|loop_verify|irverify|ok|1|4|10','V|fold_fold|(irfold 3|1)',
                          'V|bad_arity|irverify|error|branch_arity','V|status|(veir-status functions 0 blocks 0 ops 0)']):
        checks[f'core_req_{i}']=(r in o4)
    schema={'v0031_additions':['define-veir-rule registry','vm-rewrite-functions local rule rewrite with SSA resolution',
                               'certified rewrite/branch fold vm-cert-rewrite-fold + vm-verify-cert'],
            'scope':'targeted runtime gate; veir-ir.l byte-identical; no compiler-image/self-host rebuild claim'}
    manifest={'version':'maru_v0.0031','gate':'G-MARU-VEIR-META-0031',
      'meta_source':{'path':'src/maru/source/veir-meta.l','sha256':sha(ROOT/'src/maru/source/veir-meta.l')},
      'veir_core':{'path':'src/maru/source/veir-ir.l','sha256':sha(ROOT/'src/maru/source/veir-ir.l')},
      'rules_test':{'path':'tests/test_veir_meta_rules.l','sha256':sha(ROOT/'tests/test_veir_meta_rules.l')},
      'meta_test_v0030':{'path':'tests/test_veir_meta.l','sha256':sha(ROOT/'tests/test_veir_meta.l')},
      'channel_lst':{'path':'channel.lst','sha256':sha(ROOT/'channel.lst')},
      'bench_sha256':sha(ROOT/'tools/verify_veir_meta_0031.py'),
      'feature_schema':schema,'feature_schema_sha256':sha_obj(schema)}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'veir_meta_0031_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([manifest['meta_source']['sha256']==sha(ROOT/'src/maru/source/veir-meta.l'),
      manifest['veir_core']['sha256']==sha(ROOT/'src/maru/source/veir-ir.l'),
      manifest['rules_test']['sha256']==sha(ROOT/'tests/test_veir_meta_rules.l'),
      manifest['meta_test_v0030']['sha256']==sha(ROOT/'tests/test_veir_meta.l'),
      manifest['channel_lst']['sha256']==sha(ROOT/'channel.lst'),
      manifest['bench_sha256']==sha(ROOT/'tools/verify_veir_meta_0031.py'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    ok=all(checks.values())
    print('MARU31 checks',sum(1 for v in checks.values() if v is True),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-VEIR-META-0031','PASS' if ok else 'FAIL')
    if ok: print('V0031-MARU-META-ALL-PASS')
    (OUT/'veir_meta_0031_audit.json').write_text(json.dumps({'version':'maru_v0.0031','gate':'G-MARU-VEIR-META-0031','checks':checks,'manifest':manifest,'pass':ok},indent=2))
    if not ok: sys.exit(1)
if __name__=='__main__': main()
