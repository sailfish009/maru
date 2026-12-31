#!/usr/bin/env python3
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; OUT.mkdir(exist_ok=True)
BASE=Path('/research/maru_v0.0036')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_obj(o): return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def main():
    r=subprocess.run([sys.executable,str(ROOT/'tools/analyze_llvm_ir_coverage_0037.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=180)
    (OUT/'llvm_coverage_0037_analyzer.log').write_text((r.stdout or '')+(r.stderr or ''))
    if r.returncode!=0:
        print('ANALYZER FAIL',r.returncode); print(r.stdout); print(r.stderr); sys.exit(1)
    data=json.loads((OUT/'llvm_coverage_0037.json').read_text())
    p=data.get('parsed',{}); prof=data.get('profiles',{}); sb=data.get('syntax_blockers',{})
    cert=data.get('certificates',{}); emit=data.get('emitter',{})
    checks={}
    frozen=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh']
    for f in frozen:
        checks['frozen_'+f.replace('/','_')]=sha(ROOT/f)==sha(BASE/f)
    checks['prereg_present']=(ROOT/'00-prereg-0037.sh').exists() and (ROOT/'00-prereg-0037.sha256').exists()
    checks['parser_selftest']=data.get('parser_selftest')==True
    checks['llvm_as_ok']=data.get('llvm_as',{}).get('returncode')==0
    checks['raw_lines_48597']=p.get('raw_lines')==48597
    checks['merged_lines_48417']=p.get('lines')==48417
    checks['functions_509']=p.get('functions')==509
    checks['blocks_5907']=p.get('blocks')==5907
    checks['instructions_38572']=p.get('instructions')==38572
    checks['declarations_84']=p.get('declarations')==84
    checks['globals_2818']=p.get('globals')==2818 and p.get('constant_globals')==2751
    checks['type_defs_8']=p.get('type_defs')==8
    checks['opcode_distinct_23']=len(p.get('op_counts',{}))==23
    lv=prof.get('lean_llvm',{}); nn=prof.get('lean_nano_llvm',{}); ml=prof.get('lean_mlir',{})
    checks['lean_llvm_coverage']=(abs(lv.get('instruction_weighted_coverage',0)-0.8436)<0.001 and lv.get('distinct_opcode_coverage')==1.0)
    checks['lean_nano_coverage']=(nn.get('instruction_weighted_coverage',0)>=0.99 and nn.get('distinct_opcode_coverage')==1.0)
    checks['lean_nano_better_than_lean_llvm']=nn.get('instruction_weighted_coverage',0)>=lv.get('instruction_weighted_coverage',0)
    checks['lean_mlir_not_applicable']=ml.get('direct_raw_llvm_ir_coverage')=='not_applicable'
    checks['profile_source_hashes_present']=all(bool(data.get('profile_sources',{}).get(k)) for k in ('lean_llvm','lean_nano_llvm','lean_mlir'))
    checks['syntax_blockers_recorded']=(sb.get('typed_pointer_syntax_occurrences')==7312 and sb.get('inline_asm_calls')==90 and sb.get('gep_named_or_pointer_elem')==5943 and sb.get('global_definitions')==2818 and sb.get('constant_array_globals')==1138 and sb.get('constant_struct_globals')==1613)
    checks['emitter_ops_22']=len(emit.get('opcodes',[]))==22 and emit.get('emitter_ops_not_in_runtime')==['sext']
    checks['emitter_graph_pass']=emit.get('graph',{}).get('pass')==True
    checks['certificate_count_7']=cert.get('count')==7 and cert.get('schema')=='maru-lowering-cert-v1'
    checks['cert_gap_recorded']=('getelementptr' in cert.get('runtime_ops_without_certificate',[]) and 'call' in cert.get('runtime_ops_without_certificate',[]))
    out_json=OUT/'llvm_coverage_0037.json'; report=OUT/'llvm_coverage_0037_report.txt'
    manifest={'version':'maru_v0.0037','gate':'G-MARU-LLVM-COVERAGE-0037',
      'runtime_ir':{'path':'runtime/maru-socket.ll','sha256':sha(ROOT/'runtime/maru-socket.ll')},
      'emitter_source':{'path':'src/maru/source/compiler/emit-llvm.l','sha256':sha(ROOT/'src/maru/source/compiler/emit-llvm.l')},
      'certificates':{'path':'data/compiler_lowering_certificates.json','sha256':sha(ROOT/'data/compiler_lowering_certificates.json')},
      'analyzer':{'path':'tools/analyze_llvm_ir_coverage_0037.py','sha256':sha(ROOT/'tools/analyze_llvm_ir_coverage_0037.py')},
      'verifier':{'path':'tools/verify_llvm_coverage_0037.py','sha256':sha(ROOT/'tools/verify_llvm_coverage_0037.py')},
      'report_sha256':sha(report),'json_sha256':sha(out_json),
      'profile_sources':data.get('profile_sources',{}),
      'prereg':{'path':'00-prereg-0037.sh','sha256':sha(ROOT/'00-prereg-0037.sh')},
      'frozen_base':'/research/maru_v0.0036',
    }
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'llvm_coverage_0037_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runtime_ir']['sha256']==sha(ROOT/'runtime/maru-socket.ll'),
      manifest['emitter_source']['sha256']==sha(ROOT/'src/maru/source/compiler/emit-llvm.l'),
      manifest['certificates']['sha256']==sha(ROOT/'data/compiler_lowering_certificates.json'),
      manifest['analyzer']['sha256']==sha(ROOT/'tools/analyze_llvm_ir_coverage_0037.py'),
      manifest['verifier']['sha256']==sha(ROOT/'tools/verify_llvm_coverage_0037.py'),
      manifest['report_sha256']==sha(report),manifest['json_sha256']==sha(out_json),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0037.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    ok=all(checks.values())
    audit={'version':'maru_v0.0037','gate':'G-MARU-LLVM-COVERAGE-0037','checks':checks,'manifest':manifest,'pass':ok}
    (OUT/'llvm_coverage_0037_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU37 checks',sum(1 for v in checks.values() if v is True),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LLVM-COVERAGE-0037','PASS' if ok else 'FAIL')
    if ok: print('V0037-MARU-COVERAGE-ALL-PASS')
    if not ok: sys.exit(1)
if __name__=='__main__': main()
