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
    p=subprocess.run([str(MARU)]+files,capture_output=True,text=True,timeout=120,cwd=str(ROOT),errors='replace')
    out=(p.stdout or '')+(p.stderr or '')
    (OUT/outname).write_text(out)
    return p.returncode,out
def main():
    checks={}
    checks['veir_core_unchanged']=(sha(ROOT/'src/maru/source/veir-ir.l')==sha(BASE/'src/maru/source/veir-ir.l'))
    checks['meta_source_present']=(ROOT/'src/maru/source/veir-meta.l').exists()
    bs=(ROOT/'src/maru/tools-for-build/build-compiler-image.sh').read_text()
    checks['build_image_meta_linked']=('source/veir-ir.l source/veir-meta.l' in bs)
    chan=(ROOT/'channel.lst').read_text().splitlines()
    checks['meta_loaded_last']=(chan[-1].strip()=='src/maru/source/veir-meta.l')
    rc1,o1=run('tests/test_veir_meta2.l','meta2_run1.txt')
    rc2,o2=run('tests/test_veir_meta2.l','meta2_run2.txt')
    checks['meta2_rc0']=(rc1==0 and rc2==0)
    checks['meta2_deterministic']=(o1==o2)
    checks['meta2_no_fatal']=('FATAL' not in o1 and 'ERROR' not in o1)
    req=[
      'V2|dup|(error duplicate_rule)',
      'V2|invalid|(error invalid_rule)',
      'V2|parse|(ok ((veir-func m',
      'V2|pverify|irverify|ok|1|1|3',
      'V2|prun4|(ok 5)',
      'V2|reparse|(ok ((veir-func m',
      'V2|rverify|irverify|ok|1|1|3',
      'V2|rrun4|(ok 5)',
      'V2|badmeta|(error unknown_meta_op:meta.nope)',
      'V2|trusted_bogus|cert-error|untrusted_or_unknown_rule',
      'V2|fresh_lower|(ok 1)',
      'V2|fresh_verify|irverify|ok|1|1|4',
      'V2|fresh_run|(ok 10)',
      'V2|builder_verify|irverify|ok|1|3|6',
      'V2|builder_run|(ok 7)',
      'V2|tx_run_pre|(ok 14)',
      'V2|tx_pipeline|(pipeline-tx ok ((irfold 1|1))',
      'V2|tx_run_post|(ok 14)',
      'V2|tx_fail|(pipeline-tx error unknown_pass:no_such_pass',
      'V2|tx_rollback|true',
      'V2|tx_runafter|(ok 14)']
    for i,r in enumerate(req): checks[f'meta2_req_{i}']=(r in o1)
    checks['fresh_temp_symbol']=('V2|fresh_ops|' in o1 and '%vm_f1' in o1)
    # v0031 regression
    rc3,o3=run('tests/test_veir_meta_rules.l','rules_regress.txt')
    checks['rules_rc0']=(rc3==0)
    for i,r in enumerate(['RULE|rw_certfold|(vm-cert-rewrite-fold 4 4 0 cert-ok|4)',
                          'RULE|rw_run_post|(ok 0)','RULE|rw_cert_verify|cert-ok|4',
                          'RULE|rw_cert_tamper|cert-error|bad_zero_side',
                          'RULE|br_certfold|(vm-cert-rewrite-fold 1 0 1 cert-ok|1)',
                          'RULE|br_run_post|(ok 222)',
                          'RULE|br_cert_verify|cert-ok|1',
                          'RULE|br_cert_tamper|cert-error|bad_branch_cert:^bb0']):
        checks[f'rules_req_{i}']=(r in o3)
    # v0030 meta regression
    rc4,o4=run('tests/test_veir_meta.l','meta0030_regress.txt')
    checks['meta0030_rc0']=(rc4==0)
    for i,r in enumerate(['META|run_inc4|(ok 5)','META|run_double6|(ok 12)',
                          'META|certfold|(vm-cert-fold irfold 3|1 3 cert-ok|3)',
                          'META|unknown_reject|(error unknown_op:meta.unknown)']):
        checks[f'meta0030_req_{i}']=(r in o4)
    # v0029 core regression
    rc5,o5=run('tests/test_veir_core.l','core_regress.txt')
    checks['core_rc0']=(rc5==0)
    for i,r in enumerate(['V|loop_verify|irverify|ok|1|4|10','V|fold_fold|(irfold 3|1)',
                          'V|bad_arity|irverify|error|branch_arity','V|status|(veir-status functions 0 blocks 0 ops 0)']):
        checks[f'core_req_{i}']=(r in o5)
    schema={'v0032_additions':['build-compiler-image links veir-meta.l','trusted immutable rule checker',
        'meta text parser vm-parse-text/file','fresh SSA allocator + duplicate/invalid rule rejection + builder branch helpers',
        'IR fingerprint + transaction pass pipeline rollback'],
        'scope':'targeted runtime gate; veir-ir.l unchanged; full self-host build attempted separately if permitted'}
    manifest={'version':'maru_v0.0032','gate':'G-MARU-VEIR-META-0032',
      'meta_source':{'path':'src/maru/source/veir-meta.l','sha256':sha(ROOT/'src/maru/source/veir-meta.l')},
      'veir_core':{'path':'src/maru/source/veir-ir.l','sha256':sha(ROOT/'src/maru/source/veir-ir.l')},
      'meta2_test':{'path':'tests/test_veir_meta2.l','sha256':sha(ROOT/'tests/test_veir_meta2.l')},
      'rules_test':{'path':'tests/test_veir_meta_rules.l','sha256':sha(ROOT/'tests/test_veir_meta_rules.l')},
      'channel_lst':{'path':'channel.lst','sha256':sha(ROOT/'channel.lst')},
      'build_image_script':{'path':'src/maru/tools-for-build/build-compiler-image.sh','sha256':sha(ROOT/'src/maru/tools-for-build/build-compiler-image.sh')},
      'bench_sha256':sha(ROOT/'tools/verify_veir_meta_0032.py'),
      'feature_schema':schema,'feature_schema_sha256':sha_obj(schema)}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'veir_meta_0032_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([manifest['meta_source']['sha256']==sha(ROOT/'src/maru/source/veir-meta.l'),
      manifest['veir_core']['sha256']==sha(ROOT/'src/maru/source/veir-ir.l'),
      manifest['meta2_test']['sha256']==sha(ROOT/'tests/test_veir_meta2.l'),
      manifest['rules_test']['sha256']==sha(ROOT/'tests/test_veir_meta_rules.l'),
      manifest['channel_lst']['sha256']==sha(ROOT/'channel.lst'),
      manifest['build_image_script']['sha256']==sha(ROOT/'src/maru/tools-for-build/build-compiler-image.sh'),
      manifest['bench_sha256']==sha(ROOT/'tools/verify_veir_meta_0032.py'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    ok=all(checks.values())
    print('MARU32 checks',sum(1 for v in checks.values() if v is True),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-VEIR-META-0032','PASS' if ok else 'FAIL')
    if ok: print('V0032-MARU-META-ALL-PASS')
    (OUT/'veir_meta_0032_audit.json').write_text(json.dumps({'version':'maru_v0.0032','gate':'G-MARU-VEIR-META-0032','checks':checks,'manifest':manifest,'pass':ok},indent=2))
    if not ok: sys.exit(1)
if __name__=='__main__': main()
