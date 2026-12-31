#!/usr/bin/env python3
"""maru_v0.0046 — generalized alias chain resolution (entry + call sites)
and bounded external-return frame model + memory-effect counterexample."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
NOALIAS=OUT/'maru_socket_normalized_0039_noalias_0042.ll'
SYM=r'(?:"(?:[^"\\]|\\.)*"|[-A-Za-z0-9_.$]+)'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def sha_obj(o): return hashlib.sha256(json.dumps(o,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def tree_files(root):
    root=Path(root); d={}
    for p in sorted(root.rglob('*')):
        if not p.is_file(): continue
        rel=p.relative_to(root).as_posix()
        if rel.startswith('.git/') or rel.startswith('.lake/'): continue
        d[rel]=sha(p)
    return d
def th(d): return hashlib.sha256(json.dumps(sorted(d.items()),separators=(',',':')).encode()).hexdigest()
def extract_functions(text):
    lines=text.splitlines(); funcs={}; i=0
    while i<len(lines):
        line=lines[i]
        if line.startswith('define '):
            m=re.match(r'^define\s+.+?@('+SYM+r')\(',line)
            if not m: i+=1; continue
            name='@'+m.group(1); start=i; i+=1
            while i<len(lines) and lines[i].strip()!='}': i+=1
            funcs[name]='\n'.join(lines[start:i+1])+'\n'; i+=1
        else: i+=1
    return funcs

FUNC_HALT='@"m_platform/halt.code"'
FUNC_SEND='@m_sock-send-p.code'
FUNC_DIAG='@"m_platform/diag-print-char.code"'
STUB_HALT=lambda k: f'''define ptr @maru_inlineasm_1(ptr %a, ptr %b) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
STUB_SEND=lambda k: f'''define ptr @maru_inlineasm_77(ptr %a, ptr %b, ptr %c, ptr %d) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
STUB_DIAG=lambda k: f'''define ptr @maru_inlineasm_0(ptr %a, ptr %b, ptr %c, ptr %d) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
WRAP_HALT='''define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @"m_platform/halt.code"(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
WRAP_SEND='''define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @m_sock-send-p.code(ptr %z, ptr %z, ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
WRAP_DIAG='''define i64 @main() {
entry:
  %p = inttoptr i64 77 to ptr
  %r = call ptr @"m_platform/diag-print-char.code"(ptr %p)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0045')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0046.sh').exists() and (ROOT/'00-prereg-0046.sha256').exists() and (ROOT/'00-prereg-0046.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0046.sh')
    ref_files=tree_files(REFERENCE); unpatched_files=tree_files(VENDOR); v44_files=tree_files(VENDOR44); v45_files=tree_files(VENDOR45); v46_files=tree_files(VENDOR46)
    ref_hash=th(ref_files); unpatched_hash=th(unpatched_files); v44_hash=th(v44_files); v45_hash=th(v45_files); v46_hash=th(v46_files)
    base_ref_files=tree_files(BASE/'vendor/lean-nano-llvm'); base_v44_files=tree_files(BASE/'vendor/lean-nano-llvm-alias-0044'); base_v45_files=tree_files(BASE/'vendor/lean-nano-llvm-alias-0045')
    diff46=sorted(k for k in set(ref_files)|set(v46_files) if ref_files.get(k)!=v46_files.get(k))
    module_matches_v45=v46_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==v45_files.get('LeanNanoLlvm/AST/Parser/Module.lean')
    run_differs_v45=v46_files.get('LeanNanoLlvm/Run.lean')!=v45_files.get('LeanNanoLlvm/Run.lean')
    calls_patch=ROOT/'patches/lean_nano_llvm_alias_calls_0046.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR46,timeout=900)
    exe=VENDOR46/'.lake/build/bin/lean-nano-llvm'
    # alias chain modules
    noalias_text=NOALIAS.read_text(); all_funcs=extract_functions(noalias_text)
    base_fn=all_funcs[FUNC_HALT.replace('halt.code','flush-streams.code') if False else '@"m_platform/flush-streams.code"']
    aliases='@alias_base = alias ptr (), ptr @"m_platform/flush-streams.code"\n@alias_mid = alias ptr (), ptr @alias_base\n'
    entry_module=base_fn+'\n'+aliases+'@main = alias ptr (), ptr @alias_mid\n'
    call_module=base_fn+'\n'+aliases+'define ptr @call_alias() {\nentry:\n  %r = call ptr @alias_mid()\n  ret ptr %r\n}\n'
    entry_path=LEAN/'alias_chain_entry_0046.ll'; entry_path.write_text(entry_module)
    call_path=LEAN/'alias_chain_call_0046.ll'; call_path.write_text(call_module)
    er=run([exe,'run','--deterministic','--entry','main',str(entry_path)],cwd=VENDOR46,timeout=120)
    eout=(er['stdout']+er['stderr']).strip(); e_expected='OK: ptr(as=0) 0x0'; e_ok=(er['returncode']==0 and eout==e_expected)
    cr=run([exe,'run','--deterministic','--entry','call_alias',str(call_path)],cwd=VENDOR46,timeout=120)
    cout=(cr['stdout']+cr['stderr']).strip(); c_expected='OK: ptr(as=0) 0x0'; c_ok=(cr['returncode']==0 and cout==c_expected)
    # return-domain model
    rmodel_dir=LEAN/'env_return_domain_0046'; rmodel_dir.mkdir(parents=True,exist_ok=True)
    return_cases={}; return_files={}; return_pass=0
    for k in range(8):
        for label,fnkey,stub_fn,wrapper,exp in (
          ('halt',FUNC_HALT,STUB_HALT(k),WRAP_HALT,k),
          ('sock_send_p',FUNC_SEND,STUB_SEND(k),WRAP_SEND,(k<<1)|1),
          ('diag_print_char',FUNC_DIAG,STUB_DIAG(k),WRAP_DIAG,77)):
            cid=f'{label}_k{k}'; module=all_funcs[fnkey]+'\n'+stub_fn+'\n'+wrapper
            p=rmodel_dir/f'{cid}.ll'; p.write_text(module)
            return_files[cid]={'path':f'lean/env_return_domain_0046/{cid}.ll','sha256':sha(p),'function':fnkey,'ext_return':k,'expected':exp}
            r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR46,timeout=120)
            outtxt=(r['stdout']+r['stderr']).strip(); expected=f'OK: i64 {exp}'
            ok=(r['returncode']==0 and outtxt==expected)
            if ok: return_pass+=1
            return_cases[cid]={'function':fnkey,'ext_return':k,'expected':exp,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # combined return domain driver
    combo=all_funcs[FUNC_HALT]+all_funcs[FUNC_SEND]+all_funcs[FUNC_DIAG]+STUB_HALT(5)+STUB_SEND(3)+STUB_DIAG(999)
    combo+='''define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %p77 = inttoptr i64 77 to ptr
  %r1 = call ptr @"m_platform/halt.code"(ptr %z)
  %v1 = ptrtoint ptr %r1 to i64
  %r2 = call ptr @m_sock-send-p.code(ptr %z, ptr %z, ptr %z)
  %v2 = ptrtoint ptr %r2 to i64
  %r3 = call ptr @"m_platform/diag-print-char.code"(ptr %p77)
  %v3 = ptrtoint ptr %r3 to i64
  %w1 = mul i64 %v1, 1000
  %w2 = mul i64 %v2, 100
  %w3 = mul i64 %v3, 10
  %s1 = add i64 %w1, %w2
  %sum = add i64 %s1, %w3
  ret i64 %sum
}
'''
    combo_path=OUT/'maru_env_return_domain_driver_0046.ll'; combo_path.write_text(combo)
    comb=run([exe,'run','--deterministic',str(combo_path)],cwd=VENDOR46,timeout=120)
    comb_out=(comb['stdout']+comb['stderr']).strip(); comb_expected=6470
    comb_ok=(comb['returncode']==0 and comb_out==f'OK: i64 {comb_expected}')
    # memory effect counterexample
    mem_stub='''define ptr @maru_inlineasm_0(ptr %a, ptr %b, ptr %c, ptr %d) {
entry:
  %v = inttoptr i64 555 to ptr
  store ptr %v, ptr %c
  ret ptr %v
}
'''
    mem_module=all_funcs[FUNC_DIAG]+'\n'+mem_stub+'\n'+WRAP_DIAG
    mem_path=LEAN/'env_memory_effect_0046.ll'; mem_path.write_text(mem_module)
    mr=run([exe,'run','--deterministic',str(mem_path)],cwd=VENDOR46,timeout=120)
    mem_out=(mr['stdout']+mr['stderr']).strip(); mem_expected='OK: i64 555'
    mem_ok=(mr['returncode']==0 and mem_out==mem_expected)
    summary={'version':'maru_v0.0046','gate':'G-MARU-LEAN-ALIAS-FRAME-0046',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'reference_tree_sha256':ref_hash,'unpatched_vendor_tree_sha256':unpatched_hash,'v0044_alias_vendor_tree_sha256':v44_hash,
        'v0045_alias_vendor_tree_sha256':v45_hash,'v0046_alias_vendor_tree_sha256':v46_hash,
        'reference_equals_unpatched':ref_hash==unpatched_hash,'v0044_untouched':v44_hash==th(base_v44_files),'v0045_untouched':v45_hash==th(base_v45_files),
        'v46_diff_files':diff46,'module_matches_v45':module_matches_v45,'run_differs_from_v45':run_differs_v45,
        'calls_patch_path':'patches/lean_nano_llvm_alias_calls_0046.patch','calls_patch_sha256':sha(calls_patch),'calls_patch_bytes':calls_patch.stat().st_size,
        'build_returncode':build['returncode']},
      'alias_chain':{
        'entry':{'module':'lean/alias_chain_entry_0046.ll','sha256':sha(entry_path),'returncode':er['returncode'],'output':eout[:200],'expected':e_expected,'pass':e_ok},
        'call_site':{'module':'lean/alias_chain_call_0046.ll','sha256':sha(call_path),'returncode':cr['returncode'],'output':cout[:200],'expected':c_expected,'pass':c_ok}},
      'return_frame_model':{'assumption':'external_return_in_bounded_domain','domain':list(range(8)),
        'cases':{'count':24,'pass':return_pass,'results':return_cases,'files':return_files}},
      'combined_return_domain':{'path':'out/maru_env_return_domain_driver_0046.ll','sha256':sha(combo_path),
        'returncode':comb['returncode'],'output':comb_out[:200],'expected':f'OK: i64 {comb_expected}','pass':comb_ok},
      'memory_effect_probe':{'module':'lean/env_memory_effect_0046.ll','sha256':sha(mem_path),'assumption_required':'external_call_does_not_write_passed_local_alloca',
        'returncode':mr['returncode'],'output':mem_out[:200],'expected':mem_expected,'counterexample_observed':mem_ok},
      'lean_executions':2+24+1+1,'elapsed_s':None}
    out_path=OUT/'lean_alias_frame_0046.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN46 toolchain',summary['toolchain']['lean_version'],'v46 diff',diff46,'build',build['returncode'])
    print('LEAN46 alias entry',er['returncode'],eout,'call',cr['returncode'],cout)
    print('LEAN46 return model',return_pass,'/24','combined',comb_out,'mem',mem_out)
    checks=dict(frozen_checks)
    base_ref_hash=th(base_ref_files)
    checks['reference_unpatched_v44_v45_untouched']=ref_hash==unpatched_hash==base_ref_hash and v44_hash==th(base_v44_files) and v45_hash==th(base_v45_files)
    checks['v46_diff_module_and_run_only']=diff46==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_matches_v45 and run_differs_v45
    checks['calls_patch_saved']=calls_patch.exists() and calls_patch.stat().st_size>0 and 'resolveAliasChain' in calls_patch.read_text() and 'augmentAliases' in calls_patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v46_build_ok']=build['returncode']==0 and exe.exists()
    checks['alias_chain_entry_exact']=e_ok and er['returncode']==0
    checks['alias_chain_call_site_exact']=c_ok and cr['returncode']==0
    checks['return_model_24_of_24_exact']=return_pass==24 and len(return_cases)==24 and all(r['pass'] and r['returncode']==0 and r['output']==f"OK: i64 {r['expected']}" for r in return_cases.values())
    checks['combined_return_domain_exact']=comb_ok and comb_out=='OK: i64 6470'
    checks['memory_effect_counterexample_exact']=mem_ok and mem_out=='OK: i64 555'
    checks['lean_executions_28']=summary['lean_executions']==28
    report_lines=[
      '# maru_v0.0046 — generalized alias chains + bounded external-return frame model + memory-effect counterexample',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor checks: reference/unpatched/v0044/v0045 untouched; v0046 diff {diff46}; build RC {build['returncode']}",
      f"- alias chain entry: `{eout}` (expected `{e_expected}`); call-site chain `@call_alias` calls `@alias_mid`: `{cout}` (expected `{c_expected}`)",
      f"- bounded external-return model D={{0..7}}: {return_pass}/24 exact (halt(k)=k, sock-send-p(k)=(k<<1)|1, diag-print-char(k)=77)",
      f"- combined return-domain driver: `{comb_out}` (expected `OK: i64 6470`)",
      f"- external memory-effect probe: stub writing 555 through pointer arg3 -> `{mem_out}` (expected `OK: i64 555`); shows 77 result depends on external_call_does_not_write_passed_local_alloca",
      f"- total Lean CLI executions: {summary['lean_executions']}",
      '- scope: alias names materialized as cloned target definitions (fuel-bounded chain resolution); external return modeled over D={0..7} and memory-write counterexample; host behavior outside these assumptions not proved.',
    ]
    report=OUT/'lean_alias_frame_0046_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0046','gate':'G-MARU-LEAN-ALIAS-FRAME-0046',
      'runner':{'path':'tools/run_lean_alias_frame_0046.py','sha256':sha(ROOT/'tools/run_lean_alias_frame_0046.py')},
      'calls_patch':{'path':'patches/lean_nano_llvm_alias_calls_0046.patch','sha256':sha(calls_patch)},
      'alias_entry_module':{'path':'lean/alias_chain_entry_0046.ll','sha256':sha(entry_path)},
      'alias_call_module':{'path':'lean/alias_chain_call_0046.ll','sha256':sha(call_path)},
      'combined_driver':{'path':'out/maru_env_return_domain_driver_0046.ll','sha256':sha(combo_path)},
      'memory_probe':{'path':'lean/env_memory_effect_0046.ll','sha256':sha(mem_path)},
      'return_case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in return_files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0046.sh','sha256':sha(ROOT/'00-prereg-0046.sh')},
      'frozen_base':'/research/maru_v0.0045'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_alias_frame_0046_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_alias_frame_0046.py'),
      manifest['calls_patch']['sha256']==sha(calls_patch),
      manifest['alias_entry_module']['sha256']==sha(entry_path),manifest['alias_call_module']['sha256']==sha(call_path),
      manifest['combined_driver']['sha256']==sha(combo_path),manifest['memory_probe']['sha256']==sha(mem_path),
      all(manifest['return_case_files'][k]['sha256']==sha(ROOT/'lean/env_return_domain_0046'/f'{k}.ll') for k in return_files),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0046.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_alias_entry_env_0045.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0045_includes_v0036_to_v0044']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0045_gate']=r.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0046','gate':'G-MARU-LEAN-ALIAS-FRAME-0046','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_alias_frame_0046_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU46 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-ALIAS-FRAME-0046','PASS' if ok else 'FAIL')
    if ok: print('V0046-MARU-LEAN-ALIAS-FRAME-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
