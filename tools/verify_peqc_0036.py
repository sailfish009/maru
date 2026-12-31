#!/usr/bin/env python3
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; OUT.mkdir(exist_ok=True)
BASE=Path('/research/maru_v0.0034'); CORE=Path('/research/maru_v0.0029'); MARU=ROOT/'runtime/maru-socket'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_obj(o): return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def run(test,outname):
    files=[str(ROOT/l.strip()) for l in (ROOT/'channel.lst').read_text().splitlines() if l.strip()]+[str(ROOT/'tests/support.l'),str(ROOT/test)]
    p=subprocess.run([str(MARU)]+files,capture_output=True,text=True,timeout=180,cwd=str(ROOT),errors='replace')
    out=(p.stdout or '')+(p.stderr or ''); (OUT/outname).write_text(out); return p.returncode,out
def main():
    checks={}
    checks['veir_core_unchanged']=sha(ROOT/'src/maru/source/veir-ir.l')==sha(CORE/'src/maru/source/veir-ir.l')
    checks['veir_meta_lang_unchanged']=(sha(ROOT/'src/maru/source/veir-meta.l')==sha(BASE/'src/maru/source/veir-meta.l') and sha(ROOT/'src/maru/source/veir-lang.l')==sha(BASE/'src/maru/source/veir-lang.l'))
    checks['peqc_source_present']=(ROOT/'src/maru/source/peqc.l').exists()
    chan=[l.strip() for l in (ROOT/'channel.lst').read_text().splitlines() if l.strip()]
    checks['peqc_loaded_after_veir']=(chan[-1]=='src/maru/source/peqc.l' and 'src/maru/source/veir-lang.l' in chan)
    bs=(ROOT/'src/maru/tools-for-build/build-compiler-image.sh').read_text()
    checks['build_image_peqc_linked']=('source/veir-lang.l source/peqc.l' in bs)
    rc1,o1=run('tests/test_peqc.l','peqc_run1.txt')
    rc2,o2=run('tests/test_peqc.l','peqc_run2.txt')
    checks['peqc_rc0']=(rc1==0 and rc2==0)
    checks['peqc_deterministic']=(o1==o2)
    checks['peqc_no_fatal']=('FATAL' not in o1 and 'ERROR' not in o1)
    req=[
      'PEQC|norm1|s:a',
      'PEQC|norm2|(mul s:a s:b)',
      'PEQC|norm3|c:0',
      'PEQC|verify1|(peqc-result equivalent ',
      'PEQC|verify2|(peqc-result mismatch ',
      'PEQC|verify3|(peqc-result equivalent ',
      'PEQC|normprog|(peqc-result equivalent ',
      'PEQC|symif|(peqc-result error ',
      'A|symbolic_control_flow',
      'PEQC|symidx|(peqc-result error ',
      'A|symbolic_index',
      'PEQC|symloop|(peqc-result error ',
      'A|symbolic_loop_bound',
      'PEQC|certok|cert-ok',
      'PEQC|tamper|cert-error|field_mismatch',
      'PEQC|fp|',
      'PEQC|cert|(peqc-cert equivalent ',
      'PEQC|async_equiv|(peqc-result equivalent ',
      'PEQC|deadlock|(peqc-result error ',
      'A|deadlock',
      'PEQC|race|(peqc-result error ',
      'A|shared_write_race',
      'PEQC|scalartask|(peqc-result error ',
      'A|async_scalar_write',
      'PEQC|symsem|(peqc-result error ',
      'A|symbolic_semaphore',
    ]
    for i,r in enumerate(req): checks[f'peqc_req_{i}']=(r in o1)
    # ensure negative mismatch witness actually shows add vs sub expressions
    checks['mismatch_witness_exprs']=('add s:A0 s:B0' in o1 and 'sub s:A0 s:B0' in o1)
    # regressions from v0034
    rc3,o3=run('tests/test_veir_lang.l','lang_regress.txt')
    checks['v0034_lang_rc0']=(rc3==0)
    for i,r in enumerate(['LANG|ops|8|','LANG|check1|lnverify|ok','LANG|emit1|(action kind=answer|','LANG|tamper1|cert-error|field_mismatch','LANG|sr3|(lnread food none)']):
        checks[f'v0034_lang_req_{i}']=(r in o3)
    rc4,o4=run('tests/test_veir_meta3.l','meta3_regress.txt')
    checks['v0033_meta_rc0']=(rc4==0)
    for i,r in enumerate(['V3|fuel0|0|fuel_exhausted|true','V3|certfold|(vm-cert-rewrite-fold 1 1 0 cert-ok|1)','V3|coreok|true','V3|typedtamper|cert-error|bad_type_cert']):
        checks[f'v0033_meta_req_{i}']=(r in o4)
    rc5,o5=run('tests/test_veir_core.l','core_regress.txt')
    checks['v0029_core_rc0']=(rc5==0)
    for i,r in enumerate(['V|loop_verify|irverify|ok|1|4|10','V|fold_fold|(irfold 3|1)']):
        checks[f'v0029_core_req_{i}']=(r in o5)
    schema={'v0036_additions':['restricted PEQC-inspired hybrid concrete-symbolic equivalence verifier plus deterministic async/semaphore subset: FIFO task scheduler, task-local scalar env/shared arrays, concrete semaphores, deadlock/race/scalar/nested/symbolic-semaphore rejection'],
            'scope':'restricted prototype; no full MLIR/PEQC concurrency; core VeIR unchanged'}
    manifest={'version':'maru_v0.0036','gate':'G-MARU-PEQC-ASYNC-0036',
      'peqc_source':{'path':'src/maru/source/peqc.l','sha256':sha(ROOT/'src/maru/source/peqc.l')},
      'peqc_test':{'path':'tests/test_peqc.l','sha256':sha(ROOT/'tests/test_peqc.l')},
      'veir_core':{'path':'src/maru/source/veir-ir.l','sha256':sha(ROOT/'src/maru/source/veir-ir.l')},
      'veir_meta':{'path':'src/maru/source/veir-meta.l','sha256':sha(ROOT/'src/maru/source/veir-meta.l')},
      'veir_lang':{'path':'src/maru/source/veir-lang.l','sha256':sha(ROOT/'src/maru/source/veir-lang.l')},
      'channel_lst':{'path':'channel.lst','sha256':sha(ROOT/'channel.lst')},
      'build_image_script':{'path':'src/maru/tools-for-build/build-compiler-image.sh','sha256':sha(ROOT/'src/maru/tools-for-build/build-compiler-image.sh')},
      'build_log':{'path':'out/build_peqc_0036.log','sha256':sha(OUT/'build_peqc_0036.log')},
      'selfhost_log':{'path':'out/selfhost_0036.log','sha256':sha(OUT/'selfhost_0036.log')},
      'bench_sha256':sha(ROOT/'tools/verify_peqc_0036.py'),'feature_schema':schema,'feature_schema_sha256':sha_obj(schema)}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'peqc_0036_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    pairs=[('peqc_source','sha256'),('peqc_test','sha256'),('veir_core','sha256'),('veir_meta','sha256'),('veir_lang','sha256'),('channel_lst','sha256'),('build_image_script','sha256'),('build_log','sha256'),('selfhost_log','sha256')]
    checks['runtime_build_log']=('BUILT' in (OUT/'build_peqc_0036.log').read_text())
    checks['selfhost_gen2']=('PASS: self-host fixed point at generation 2' in (OUT/'selfhost_0036.log').read_text())
    checks['manifest_hashes']=(all(manifest[k][f]==sha(ROOT/manifest[k]['path']) for k,f in pairs) and
      manifest['bench_sha256']==sha(ROOT/'tools/verify_peqc_0036.py') and manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'}))
    ok=all(checks.values())
    print('MARU36 checks',sum(1 for v in checks.values() if v is True),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-PEQC-ASYNC-0036','PASS' if ok else 'FAIL')
    if ok: print('V0036-MARU-PEQC-ASYNC-ALL-PASS')
    (OUT/'peqc_0036_audit.json').write_text(json.dumps({'version':'maru_v0.0036','gate':'G-MARU-PEQC-ASYNC-0036','checks':checks,'manifest':manifest,'pass':ok},indent=2))
    if not ok: sys.exit(1)
if __name__=='__main__': main()
