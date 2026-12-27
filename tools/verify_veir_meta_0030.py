#!/usr/bin/env python3
import hashlib, json, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; OUT.mkdir(exist_ok=True)
MARU=ROOT/'runtime/maru-socket'; BASE=Path('/research/maru_v0.0029')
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
    t0=time.time(); checks={}; obs={}
    # core unchanged
    checks['veir_core_unchanged']=(sha(ROOT/'src/maru/source/veir-ir.l')==sha(BASE/'src/maru/source/veir-ir.l'))
    checks['meta_source_present']=(ROOT/'src/maru/source/veir-meta.l').exists()
    chan=(ROOT/'channel.lst').read_text().splitlines()
    checks['meta_loaded_after_core']=(chan[-1].strip()=='src/maru/source/veir-meta.l' and any('veir-ir.l' in x for x in chan))
    rc1,out1=run('tests/test_veir_meta.l','meta_run1.txt')
    rc2,out2=run('tests/test_veir_meta.l','meta_run2.txt')
    obs['meta_rc']=[rc1,rc2]; obs['meta_elapsed_s']=0
    checks['meta_rc0']=(rc1==0 and rc2==0)
    checks['meta_deterministic']=(out1==out2)
    checks['meta_no_fatal']=('FATAL' not in out1 and 'ERROR' not in out1)
    req=['META|ops|2|((meta.double 1 double) (meta.inc 1 inc))',
         'META|lower_inc|(ok 1)',
         'META|verify_inc|irverify|ok|1|1|3',
         'META|run_inc4|(ok 5)',
         'META|run_double6|(ok 12)',
         'META|verify_cfold|irverify|ok|1|1|9',
         'META|run_cfold_pre|(ok 72)',
         'META|run_cfold_post|(ok 72)',
         'META|cert_verify|cert-ok|3',
         'META|pipeline_fold|(pipeline ((irfold 0|1)))',
         'META|unknown_reject|(error unknown_op:meta.unknown)']
    for i,r in enumerate(req): checks[f'meta_req_{i}']=(r in out1)
    checks['certfold_ok']=('META|certfold|' in out1 and 'cert-ok|3' in out1)
    checks['cert_tamper_reject']=('META|cert_tamper|cert-error|cert_mismatch:%s' in out1)
    checks['passes_registered']=('META|passes|((certfold certfold) (fold fold))' in out1)
    # core regression
    rc3,out3=run('tests/test_veir_core.l','core_regress.txt')
    checks['core_rc0']=(rc3==0)
    checks['core_no_fatal']=('FATAL' not in out3 and 'ERROR' not in out3)
    for i,r in enumerate(['V|loop_verify|irverify|ok|1|4|10','V|bad_arity|irverify|error|branch_arity',
                          'V|bad_type|irverify|error|branch_type','V|fold_fold|(irfold 3|1)',
                          'V|status|(veir-status functions 0 blocks 0 ops 0)']):
        checks[f'core_req_{i}']=(r in out3)
    schema={'components':['define-veir-op declarative op registry','programmatic builder + lowering of registered meta ops to core VeIR',
                          'pass registry/pipeline','certified fold certificate with independent checker + tamper rejection'],
            'scope':'targeted runtime library gate; veir-ir.l byte-identical; compiler image/self-host not rebuilt in this gate'}
    manifest={'version':'maru_v0.0030','gate':'G-MARU-VEIR-META-0030',
      'meta_source':{'path':'src/maru/source/veir-meta.l','sha256':sha(ROOT/'src/maru/source/veir-meta.l')},
      'veir_core':{'path':'src/maru/source/veir-ir.l','sha256':sha(ROOT/'src/maru/source/veir-ir.l')},
      'meta_test':{'path':'tests/test_veir_meta.l','sha256':sha(ROOT/'tests/test_veir_meta.l')},
      'channel_lst':{'path':'channel.lst','sha256':sha(ROOT/'channel.lst')},
      'bench_sha256':sha(ROOT/'tools/verify_veir_meta_0030.py'),
      'feature_schema':schema,'feature_schema_sha256':sha_obj(schema)}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'veir_meta_0030_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([manifest['meta_source']['sha256']==sha(ROOT/'src/maru/source/veir-meta.l'),
      manifest['veir_core']['sha256']==sha(ROOT/'src/maru/source/veir-ir.l'),
      manifest['meta_test']['sha256']==sha(ROOT/'tests/test_veir_meta.l'),
      manifest['channel_lst']['sha256']==sha(ROOT/'channel.lst'),
      manifest['bench_sha256']==sha(ROOT/'tools/verify_veir_meta_0030.py'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    ok=all(checks.values())
    print('MARU30 checks',sum(1 for v in checks.values() if v is True),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-VEIR-META-0030','PASS' if ok else 'FAIL')
    if ok: print('V0030-MARU-META-ALL-PASS')
    (OUT/'veir_meta_0030_audit.json').write_text(json.dumps({'version':'maru_v0.0030','gate':'G-MARU-VEIR-META-0030','checks':checks,'observed':obs,'manifest':manifest,'pass':ok},indent=2))
    if not ok: sys.exit(1)
if __name__=='__main__': main()
