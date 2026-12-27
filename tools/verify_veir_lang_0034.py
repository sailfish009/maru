#!/usr/bin/env python3
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; OUT.mkdir(exist_ok=True)
BASE=Path('/research/maru_v0.0029'); MARU=ROOT/'runtime/maru-socket'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_obj(o): return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def run(test,outname):
    files=[str(ROOT/l.strip()) for l in (ROOT/'channel.lst').read_text().splitlines() if l.strip()]+[str(ROOT/'tests/support.l'),str(ROOT/test)]
    p=subprocess.run([str(MARU)]+files,capture_output=True,text=True,timeout=120,cwd=str(ROOT),errors='replace')
    out=(p.stdout or '')+(p.stderr or ''); (OUT/outname).write_text(out); return p.returncode,out
def main():
    checks={}
    checks['veir_core_unchanged']=(sha(ROOT/'src/maru/source/veir-ir.l')==sha(BASE/'src/maru/source/veir-ir.l'))
    checks['lang_source_present']=(ROOT/'src/maru/source/veir-lang.l').exists()
    chan=(ROOT/'channel.lst').read_text().splitlines()
    checks['lang_loaded_after_meta']=(chan[-1].strip()=='src/maru/source/veir-lang.l' and any('veir-meta.l' in x for x in chan))
    bs=(ROOT/'src/maru/tools-for-build/build-compiler-image.sh').read_text()
    checks['build_image_lang_linked']=('source/veir-meta.l source/veir-lang.l' in bs)
    rc1,o1=run('tests/test_veir_lang.l','lang_run1.txt')
    rc2,o2=run('tests/test_veir_lang.l','lang_run2.txt')
    checks['lang_rc0']=(rc1==0 and rc2==0)
    checks['lang_deterministic']=(o1==o2)
    checks['lang_no_fatal']=('FATAL' not in o1 and 'ERROR' not in o1)
    req=[
      'LANG|ops|8|((ln.retract 1 slot) (ln.emit 1 action) (ln.slot-read 1 slot) (ln.slot-write 2 slot) (ln.check 1 i1) (ln.bind 2 binding) (ln.parse 1 frame) (ln.frame 8 frame))',
      'LANG|frame1|(ln-frame 1 statement user eat toast past 0 ((obj toast)))',
      'LANG|check1|lnverify|ok',
      'LANG|emit1|(action kind=answer|intent=statement|actor=user|verb=eat|object=toast|time=past|neg=0|cert=cert-ok (ln-cert 1 statement eat toast past 0))',
      'LANG|cert1|cert-ok',
      'LANG|tamper1|cert-error|field_mismatch',
      'LANG|frame2|(ln-frame 2 statement user eat toast past 1 ((obj toast)))',
      'LANG|check2|lnverify|ok',
      'LANG|emit2|(action kind=answer|intent=statement|actor=user|verb=eat|object=toast|time=past|neg=1|cert=cert-ok (ln-cert 2 statement eat toast past 1))',
      'LANG|frame3|(ln-frame 3 query user eat any none 0 ((obj any)))',
      'LANG|check3|lnverify|ok',
      'LANG|emit3|(action kind=answer|intent=query|actor=user|verb=eat|object=any|time=none|neg=0|cert=cert-ok (ln-cert 3 query eat any none 0))',
      'LANG|badintent|lnverify|error|bad_intent',
      'LANG|badverb|lnverify|error|bad_verb',
      'LANG|badneg|lnverify|error|bad_neg',
      'LANG|badarity|lnverify|error|bad_arity',
      'LANG|sw1|(lnwrite food toast)',
      'LANG|sr1|(lnread food toast)',
      'LANG|sw2|(lnwrite food rice)',
      'LANG|sr2|(lnread food rice)',
      'LANG|srt|(lnretract food)',
      'LANG|sr3|(lnread food none)']
    for i,r in enumerate(req): checks[f'lang_req_{i}']=(r in o1)
    # v0033 meta3 regression + v0029 core
    rc3,o3=run('tests/test_veir_meta3.l','meta3_regress.txt')
    checks['meta3_rc0']=(rc3==0)
    for i,r in enumerate(['V3|fuel0|0|fuel_exhausted|true','V3|certfold|(vm-cert-rewrite-fold 1 1 0 cert-ok|1)',
                          'V3|coreok|true','V3|typedtamper|cert-error|bad_type_cert']):
        checks[f'meta3_req_{i}']=(r in o3)
    rc4,o4=run('tests/test_veir_core.l','core_regress.txt')
    checks['core_rc0']=(rc4==0)
    for i,r in enumerate(['V|loop_verify|irverify|ok|1|4|10','V|fold_fold|(irfold 3|1)']):
        checks[f'core_req_{i}']=(r in o4)
    schema={'v0034_additions':['VeIR Language Dialect v0: ln op registry, token->typed semantic frame parser, total frame verifier, certificate+emit lowering, slot memory write/overwrite/retract'],
            'scope':'targeted runtime gate; core veir-ir.l unchanged; pure Maru no DLM dependency'}
    manifest={'version':'maru_v0.0034','gate':'G-MARU-VEIR-LANG-0034',
      'lang_source':{'path':'src/maru/source/veir-lang.l','sha256':sha(ROOT/'src/maru/source/veir-lang.l')},
      'meta_source':{'path':'src/maru/source/veir-meta.l','sha256':sha(ROOT/'src/maru/source/veir-meta.l')},
      'veir_core':{'path':'src/maru/source/veir-ir.l','sha256':sha(ROOT/'src/maru/source/veir-ir.l')},
      'lang_test':{'path':'tests/test_veir_lang.l','sha256':sha(ROOT/'tests/test_veir_lang.l')},
      'channel_lst':{'path':'channel.lst','sha256':sha(ROOT/'channel.lst')},
      'build_image_script':{'path':'src/maru/tools-for-build/build-compiler-image.sh','sha256':sha(ROOT/'src/maru/tools-for-build/build-compiler-image.sh')},
      'bench_sha256':sha(ROOT/'tools/verify_veir_lang_0034.py'),'feature_schema':schema,'feature_schema_sha256':sha_obj(schema)}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'veir_lang_0034_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([manifest['lang_source']['sha256']==sha(ROOT/'src/maru/source/veir-lang.l'),
      manifest['meta_source']['sha256']==sha(ROOT/'src/maru/source/veir-meta.l'),
      manifest['veir_core']['sha256']==sha(ROOT/'src/maru/source/veir-ir.l'),
      manifest['lang_test']['sha256']==sha(ROOT/'tests/test_veir_lang.l'),
      manifest['channel_lst']['sha256']==sha(ROOT/'channel.lst'),
      manifest['build_image_script']['sha256']==sha(ROOT/'src/maru/tools-for-build/build-compiler-image.sh'),
      manifest['bench_sha256']==sha(ROOT/'tools/verify_veir_lang_0034.py'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    ok=all(checks.values())
    print('MARU34 checks',sum(1 for v in checks.values() if v is True),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-VEIR-LANG-0034','PASS' if ok else 'FAIL')
    if ok: print('V0034-MARU-LANG-ALL-PASS')
    (OUT/'veir_lang_0034_audit.json').write_text(json.dumps({'version':'maru_v0.0034','gate':'G-MARU-VEIR-LANG-0034','checks':checks,'manifest':manifest,'pass':ok},indent=2))
    if not ok: sys.exit(1)
if __name__=='__main__': main()
