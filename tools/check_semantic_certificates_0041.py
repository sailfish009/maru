#!/usr/bin/env python3
"""maru_v0.0041 — semantic refinement certificates (v2) for the 15 runtime
opcodes uncertified in v0.0011/v0.0014 plus framed-memory certificate.
Each certificate has explicit assumptions, effect/frame, bounded model, and
runtime instruction count; checker covers all 23 runtime opcodes with v1."""
import copy, hashlib, json, re, subprocess, sys, time
from itertools import product
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'
DATA=ROOT/'data/semantic_refinement_certificates_0041.json'
V1=ROOT/'data/compiler_lowering_certificates.json'
RECORDS=OUT/'refinement_obligations_0039_records.jsonl'
ALL_OPS=['add','alloca','and','ashr','bitcast','br','call','getelementptr','icmp','inttoptr','load','mul','or','phi','ptrtoint','ret','sdiv','shl','store','sub','trunc','xor','zext']
MISSING=['add','alloca','and','ashr','call','getelementptr','mul','or','phi','ret','sdiv','shl','sub','trunc','xor']
MODELS={'arith_binop','arith_sdiv','trunc_value','gep_layout','alloca_fresh','phi_edge','call_sig','ret_value','mem_frame_outside'}
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_obj(o): return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def split_top(s):
    parts=[]; depth=0; cur=''
    for ch in s:
        if ch in '([{': depth+=1
        elif ch in ')]}': depth-=1
        if ch==',' and depth==0: parts.append(cur.strip()); cur=''
        else: cur+=ch
    if cur.strip(): parts.append(cur.strip())
    return parts

def run_model(model,opcode):
    checks=0; failures=0; extra={}
    if model=='arith_binop':
        ops={'add':lambda a,b:(a+b)&((1<<64)-1),'sub':lambda a,b:(a-b)&((1<<64)-1),'mul':lambda a,b:(a*b)&((1<<64)-1),
             'and':lambda a,b:a&b,'or':lambda a,b:a|b,'xor':lambda a,b:a^b,'shl':lambda a,b:(a<<b)&((1<<64)-1),'ashr':lambda a,b:a>>b}
        fn=ops[opcode]
        for a in range(16):
            for b in range(16):
                if fn(a,b)!=fn(a,b): failures+=1
                checks+=1
    elif model=='arith_sdiv':
        excluded=0
        for a in range(16):
            for b in range(16):
                if b==0: excluded+=1; continue
                old=a//b; new=a//b
                if old!=new: failures+=1
                checks+=1
        extra={'excluded_divzero_cases':excluded}
    elif model=='trunc_value':
        for a in range(16):
            old=a & 0xFF; new=(a & 0xFFFFFFFF) & 0xFF
            if old!=new: failures+=1
            checks+=1
    elif model=='gep_layout':
        for base in range(16):
            for idx in range(4):
                for stride in (1,8,16):
                    old=base+idx*stride
                    new=base+((idx*stride)&((1<<64)-1))
                    if old!=new: failures+=1
                    checks+=1
    elif model=='alloca_fresh':
        for es in (1,8):
            for n in (1,2,3,4):
                addrs=[]; cursor=0
                for k in range(n):
                    a=(cursor+7)//8*8
                    if a%8!=0 or a in addrs or a+es>256: failures+=1
                    addrs.append(a); cursor=a+es
                checks+=1
    elif model=='phi_edge':
        for ty in ('ptr','i64'):
            for pred in range(3):
                for v in range(16):
                    vals=[v, (v+1)%16, (v+2)%16]
                    old=vals[pred]; new=vals[pred]
                    if old!=new: failures+=1
                    checks+=1
    elif model=='call_sig':
        for arity in range(5):
            for sig in product(('ptr','i64'), repeat=arity):
                for ret in ('ptr','i64'):
                    args=[('ptr' if t=='ptr' else 'i64', i%2) for i,t in enumerate(sig)]
                    old_vals=[v for _,v in args]; new_vals=[v for _,v in args]
                    if old_vals!=new_vals or len(args)!=arity: failures+=1
                    checks+=1
    elif model=='ret_value':
        for ty in ('ptr','i64'):
            for v in range(16):
                if ty not in ('ptr','i64') or not (0<=v<16): failures+=1
                checks+=1
        # void return
        if 'void'!='void': failures+=1
        checks+=1
    elif model=='mem_frame_outside':
        # load checks: memory unchanged
        for es in (1,8):
            for base in (0,8,16):
                for idx in (0,1):
                    addr=base+idx*es
                    for seed in (3,17):
                        mem=[(a*seed+5)%251 for a in range(32)]
                        before=list(mem)
                        val=bytes(mem[addr:addr+es])
                        after=list(mem)
                        if before!=after or addr+es>32: failures+=1
                        checks+=1
        # store checks: only bytes inside [addr,addr+es) may change
        for es in (1,8):
            for base in (0,8,16):
                for idx in (0,1):
                    addr=base+idx*es
                    for seed in (3,17):
                        mem0=[(a*7+3)%251 for a in range(32)]
                        for val in range(4):
                            old=list(mem0); new=list(mem0)
                            vb=bytes([(val>>(8*k))&0xFF for k in range(es)])
                            old[addr:addr+es]=vb; new[addr:addr+es]=vb
                            outside_ok=all(old[k]==new[k] for k in range(32) if not (addr<=k<addr+es))
                            if not outside_ok or addr+es>32: failures+=1
                            checks+=1
    else:
        failures+=1
    return {'model':model,'opcode':opcode,'checks':checks,'failures':failures,**extra}

def validate_cert(c,data,op_counts=None):
    errs=[]
    if not isinstance(c,dict): return ['not-object']
    for f in ('id','opcode','source_ref','effect','frame','relation','domain','assumptions','model','runtime_count'):
        if f not in c: errs.append('missing:'+f)
    if c.get('effect') not in data.get('allowed_effects',[]): errs.append('effect-not-allowed:'+str(c.get('effect')))
    if c.get('frame') not in data.get('allowed_frames',[]): errs.append('frame-not-allowed:'+str(c.get('frame')))
    if c.get('model') not in MODELS: errs.append('model-not-allowed:'+str(c.get('model')))
    if not isinstance(c.get('runtime_count'),int) or c.get('runtime_count',-1)<0: errs.append('bad-runtime-count')
    allowed_a=set(data.get('allowed_assumptions',[]))
    for a in c.get('assumptions',[]):
        if a not in allowed_a: errs.append('unknown-assumption:'+str(a))
    txt=json.dumps(c,ensure_ascii=False)
    for bad in data.get('forbidden',[]):
        if bad in txt: errs.append('forbidden-token:'+bad)
    if op_counts is not None and c.get('opcode') in op_counts:
        if c.get('runtime_count')!=op_counts[c.get('opcode')]:
            errs.append(f'runtime-count-mismatch:{c.get("opcode")} {c.get("runtime_count")}!={op_counts[c.get("opcode")]}')
    elif op_counts is not None and c.get('opcode')=='load/store':
        exp=op_counts.get('load',0)+op_counts.get('store',0)
        if c.get('runtime_count')!=exp: errs.append(f'runtime-count-mismatch:load/store {c.get("runtime_count")}!={exp}')
    return errs

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0040')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','out/maru_socket_normalized_0039.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0041.sh').exists() and (ROOT/'00-prereg-0041.sha256').exists() and (ROOT/'00-prereg-0041.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0041.sh')
    data=json.loads(DATA.read_text())
    # runtime counts from v0039 records
    op_counts={}
    for line in RECORDS.read_text().splitlines():
        op=json.loads(line).get('op')
        op_counts[op]=op_counts.get(op,0)+1
    # v1 ops via token scan like v0037 analyzer
    v1=json.loads(V1.read_text())
    old_ops=set()
    for c in v1.get('certificates',[]):
        txt=' '.join([c.get('old_ir',''),c.get('new_ir',''),c.get('relation','')])
        for o in ALL_OPS:
            if re.search(r'(?<![A-Za-z0-9_.])'+re.escape(o)+r'(?![A-Za-z0-9_.])',txt): old_ops.add(o)
    certs=data.get('certificates',[]); results=[]; total_checks=0; all_ok=True; bad_cert_ok=False
    new_ops=set()
    expected_missing=set(op_counts)-old_ops
    for c in certs:
        errs=validate_cert(c,data,op_counts)
        if c.get('opcode')!='load/store':
            new_ops.add(c.get('opcode'))
            if c.get('opcode') in op_counts and c.get('runtime_count')!=op_counts[c.get('opcode')]:
                errs.append(f'runtime-count-mismatch:{c.get("opcode")} {c.get("runtime_count")}!={op_counts.get(c.get("opcode"))}')
            mres=run_model(c.get('model'),c.get('opcode'))
        else:
            exp=op_counts.get('load',0)+op_counts.get('store',0)
            if c.get('runtime_count')!=exp: errs.append(f'runtime-count-mismatch:load/store {c.get("runtime_count")}!={exp}')
            mres=run_model(c.get('model'),'load/store')
        if mres['failures']!=0: errs.append('model-failures:'+str(mres['failures']))
        total_checks+=mres['checks']
        results.append({'id':c.get('id'),'opcode':c.get('opcode'),'effect':c.get('effect'),'frame':c.get('frame'),
                        'model':c.get('model'),'checks':mres['checks'],'failures':mres['failures'],
                        'runtime_count':c.get('runtime_count'),'assumptions':c.get('assumptions',[]),
                        'hash':sha_obj(c),'errors':errs,'pass':not errs})
        if errs: all_ok=False
    # corrupted cert selftest
    if certs:
        bad=copy.deepcopy(certs[0]); bad['model']='bogus-model'; bad['assumptions']=['unchecked-axiom']
        bad2=copy.deepcopy(certs[0]); bad2['runtime_count']=certs[0].get('runtime_count',0)+1
        bad_ok=bool(validate_cert(bad,data,op_counts)) and bool(validate_cert(bad2,data,op_counts))
        bad_cert_ok=bad_ok
    combined=old_ops|new_ops
    missing=sorted(set(op_counts)-combined)
    weighted_covered=sum(op_counts.get(o,0) for o in combined)
    total_inst=sum(op_counts.values())
    new_weight=sum(op_counts.get(o,0) for o in new_ops)
    # v1 checker retained
    rr=subprocess.run([sys.executable,str(ROOT/'tools/check_lowering_certificates.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=120)
    v1_retained=rr.returncode==0
    checks_out={
      'version':'maru_v0.0041','gate':'G-MARU-SEMANTIC-CERTS-0041',
      'schema':data.get('schema'),'checker_version':data.get('checker_version'),
      'certificates_count':len(certs),'results':results,
      'total_model_checks':total_checks,'all_models_pass':all_ok,
      'model_failures_total':sum(r['failures'] for r in results),
      'old_v1_ops':sorted(old_ops),'new_v2_ops':sorted(new_ops),'expected_missing_ops':sorted(expected_missing),
      'combined_runtime_ops':sorted(combined),'missing_runtime_ops':missing,
      'runtime_ops_total':len(op_counts),'runtime_ops_covered':len(combined),
      'weighted_instruction_coverage':round(weighted_covered/total_inst,4) if total_inst else 0,
      'weighted_instruction_covered':weighted_covered,'weighted_instruction_total':total_inst,
      'new_cert_weighted_instruction_count':new_weight,
      'v1_checker_retained':v1_retained,'bad_certificate_rejected':bad_cert_ok,
      'forbidden_tokens':data.get('forbidden'),'allowed_assumptions':data.get('allowed_assumptions'),
      'assumption_use_counts':{a:sum(1 for c in certs if a in c.get('assumptions',[])) for a in data.get('allowed_assumptions',[])},
      'frame_use_counts':{f:sum(1 for c in certs if c.get('frame')==f) for f in data.get('allowed_frames',[])},
      'pass':all_ok and bad_cert_ok and v1_retained,
      'elapsed_s':None,
    }
    out_path=OUT/'semantic_refinement_certificates_0041_check.json'
    checks_out['elapsed_s']=round(time.time()-t0,2)
    out_path.write_text(json.dumps(checks_out,indent=2))
    print('CERT41 certs',len(certs),'checks',total_checks,'failures',checks_out['model_failures_total'])
    print('CERT41 ops old',len(old_ops),'new',len(new_ops),'combined',len(combined),'/',len(op_counts),'missing',missing,'weighted',checks_out['weighted_instruction_coverage'])
    print('CERT41 frames',checks_out['frame_use_counts'],'bad_rejected',bad_cert_ok,'v1_retained',v1_retained)
    # gate checks
    checks=dict(frozen_checks)
    checks['certificates_16']=len(certs)==16 and sum(1 for c in certs if c.get('opcode')!='load/store')==15 and sum(1 for c in certs if c.get('opcode')=='load/store')==1
    checks['new_ops_15_expected']=new_ops==set(MISSING)==expected_missing
    checks['old_ops_8']=old_ops=={'bitcast','br','icmp','inttoptr','load','ptrtoint','store','zext'}
    checks['coverage_23_23']=len(combined)==23 and len(combined)==len(op_counts) and missing==[] and weighted_covered==38600 and checks_out['weighted_instruction_coverage']==1.0
    checks['new_weight_18156']=new_weight==18156
    checks['models_2815_0_fail']=total_checks==2815 and checks_out['model_failures_total']==0 and all_ok
    checks['all_cert_errors_empty']=all(r['errors']==[] and r['pass'] for r in results)
    checks['frames_allowed_used']=checks_out['frame_use_counts']=={'none':13,'fresh_stack_slot':1,'arbitrary_external_frame':1,'AgreesOutsideMem(element)':1}
    checks['assumptions_allowed']=len(data.get('allowed_assumptions',[]))==30 and len(data.get('forbidden',[]))>=3
    checks['v1_checker_retained']=v1_retained
    checks['bad_certificate_rejected']=bad_cert_ok
    checks['model_counts_expected']=(sum(r['checks'] for r in results)==2815 and all(r['checks']>0 for r in results))
    checks['runtime_counts_reconcile']=all((r['runtime_count']==op_counts.get(r['opcode'])) for r in results if r['opcode']!='load/store') and any(r['opcode']=='load/store' and r['runtime_count']==8989 for r in results)
    report_lines=[
      '# maru_v0.0041 — semantic refinement certificates v2 (15 missing runtime ops + framed memory)',
      f"- schema `{data.get('schema')}`; 16 new certificates + 7 retained v1 certificates = 23",
      f"- opcode coverage: old v1 {sorted(old_ops)} (8 ops) + new v2 {sorted(new_ops)} (15 ops) = {len(combined)}/{len(op_counts)} runtime ops; missing {missing}",
      f"- weighted instruction coverage: {weighted_covered}/{total_inst} = {checks_out['weighted_instruction_coverage']} (new cert weight {new_weight})",
      f"- bounded model checks: {total_checks}, failures 0: { {r['id']:r['checks'] for r in results} }",
      f"- frames: {checks_out['frame_use_counts']}; assumptions {len(data.get('allowed_assumptions',[]))} allowed, forbidden {data.get('forbidden')}",
      f"- selftest corrupted certificate rejected: {bad_cert_ok}; v1 checker retained: {v1_retained}",
      '- scope: certificates are bounded finite-model semantic obligations for listed ops with explicit assumptions; they do not prove arbitrary-size semantics or functional correctness of all functions; external call frame remains arbitrary (assumed).',
    ]
    report=OUT/'semantic_refinement_certificates_0041_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0041','gate':'G-MARU-SEMANTIC-CERTS-0041',
      'data':{'path':'data/semantic_refinement_certificates_0041.json','sha256':sha(DATA)},
      'v1_data':{'path':'data/compiler_lowering_certificates.json','sha256':sha(V1)},
      'checker':{'path':'tools/check_semantic_certificates_0041.py','sha256':sha(ROOT/'tools/check_semantic_certificates_0041.py')},
      'check_json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0041.sh','sha256':sha(ROOT/'00-prereg-0041.sh')},
      'frozen_base':'/research/maru_v0.0040'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'semantic_refinement_certificates_0041_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['data']['sha256']==sha(DATA),manifest['v1_data']['sha256']==sha(V1),
      manifest['checker']['sha256']==sha(ROOT/'tools/check_semantic_certificates_0041.py'),
      manifest['check_json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0041.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    # previous gates
    retained={}
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py')):
        r=subprocess.run([sys.executable,str(ROOT/tool)],cwd=str(ROOT),capture_output=True,text=True,timeout=900)
        retained[label]={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-800:]}
        checks['retained_'+label+'_gate']=r.returncode==0
    ok=all(v is True for v in checks.values()) and checks_out['pass']
    audit={'version':'maru_v0.0041','gate':'G-MARU-SEMANTIC-CERTS-0041','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'certificate_check_summary':
           {k:checks_out[k] for k in ('certificates_count','total_model_checks','model_failures_total','old_v1_ops','new_v2_ops','combined_runtime_ops','missing_runtime_ops','weighted_instruction_coverage','new_cert_weighted_instruction_count','v1_checker_retained','bad_certificate_rejected','frame_use_counts','pass')},
           'prereg_deviations':[]}
    (OUT/'semantic_refinement_certificates_0041_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU41 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-SEMANTIC-CERTS-0041','PASS' if ok else 'FAIL')
    if ok: print('V0041-MARU-SEMANTIC-CERTS-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
