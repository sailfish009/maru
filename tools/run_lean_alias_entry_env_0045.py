#!/usr/bin/env python3
"""maru_v0.0045 — alias-resolved Lean CLI entry + explicit external-call
stub environment execution of actual Maru functions."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'; VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'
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
def tree_hash(root):
    d=tree_files(root); return hashlib.sha256(json.dumps(sorted(d.items()),separators=(',',':')).encode()).hexdigest(),len(d)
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

ENV_CASES=[
 ('halt','@"m_platform/halt.code"',42),
 ('sock_send_p','@m_sock-send-p.code',41),
 ('diag_print_char','@"m_platform/diag-print-char.code"',77),
 ('mb_index_free','@"m_mb-index-free/evaluator-stub.code"',0),
]
STUBS={
 'halt':'define ptr @maru_inlineasm_1(ptr %a, ptr %b) {\nentry:\n  %r = inttoptr i64 42 to ptr\n  ret ptr %r\n}\n',
 'sock_send_p':'define ptr @maru_inlineasm_77(ptr %a, ptr %b, ptr %c, ptr %d) {\nentry:\n  %r = inttoptr i64 20 to ptr\n  ret ptr %r\n}\n',
 'diag_print_char':'define ptr @maru_inlineasm_0(ptr %a, ptr %b, ptr %c, ptr %d) {\nentry:\n  %r = inttoptr i64 999 to ptr\n  ret ptr %r\n}\n',
 'mb_index_free':'define void @maru_index_free() {\nentry:\n  ret void\n}\n',
}
def env_wrapper(cid):
    if cid=='halt':
        body=['  %z = inttoptr i64 0 to ptr','  %r = call ptr @"m_platform/halt.code"(ptr %z)',
              '  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    elif cid=='sock_send_p':
        body=['  %z = inttoptr i64 0 to ptr','  %r = call ptr @m_sock-send-p.code(ptr %z, ptr %z, ptr %z)',
              '  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    elif cid=='diag_print_char':
        body=['  %p = inttoptr i64 77 to ptr','  %r = call ptr @"m_platform/diag-print-char.code"(ptr %p)',
              '  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    elif cid=='mb_index_free':
        body=['  %z = inttoptr i64 0 to ptr','  %r = call ptr @"m_mb-index-free/evaluator-stub.code"(ptr %z, ptr %z)',
              '  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    else: raise KeyError(cid)
    return 'define i64 @main() {\nentry:\n'+'\n'.join(body)+'\n}\n'

def combined_module(actual):
    parts=[]
    for cid,fnkey,exp in ENV_CASES:
        parts.append(actual[fnkey]); parts.append(STUBS[cid])
    body=['define i64 @main() {','entry:','  %z = inttoptr i64 0 to ptr','  %p77 = inttoptr i64 77 to ptr',
      '  %r1 = call ptr @"m_platform/halt.code"(ptr %z)','  %v1 = ptrtoint ptr %r1 to i64',
      '  %r2 = call ptr @m_sock-send-p.code(ptr %z, ptr %z, ptr %z)','  %v2 = ptrtoint ptr %r2 to i64',
      '  %r3 = call ptr @"m_platform/diag-print-char.code"(ptr %p77)','  %v3 = ptrtoint ptr %r3 to i64',
      '  %r4 = call ptr @"m_mb-index-free/evaluator-stub.code"(ptr %z, ptr %z)','  %v4 = ptrtoint ptr %r4 to i64',
      '  %w1 = mul i64 %v1, 1000','  %w2 = mul i64 %v2, 100','  %w3 = mul i64 %v3, 10',
      '  %s1 = add i64 %w1, %w2','  %s2 = add i64 %s1, %w3','  %sum = add i64 %s2, %v4',
      '  ret i64 %sum','}']
    return '\n'.join(parts)+'\n'+'\n'.join(body)+'\n'

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0044')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','patches/lean_nano_llvm_alias_0044.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0045.sh').exists() and (ROOT/'00-prereg-0045.sha256').exists() and (ROOT/'00-prereg-0045.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0045.sh')
    # vendor/reference checks
    ref_files=tree_files(REFERENCE); unpatched_files=tree_files(VENDOR); v44_files=tree_files(VENDOR44); v45_files=tree_files(VENDOR45)
    def th(d): return hashlib.sha256(json.dumps(sorted(d.items()),separators=(',',':')).encode()).hexdigest()
    ref_hash=th(ref_files); unpatched_hash=th(unpatched_files); v44_hash=th(v44_files); v45_hash=th(v45_files)
    base_unpatched_files=tree_files(BASE/'vendor/lean-nano-llvm'); base_v44_files=tree_files(BASE/'vendor/lean-nano-llvm-alias-0044')
    base_unpatched_hash=th(base_unpatched_files); base_v44_hash=th(base_v44_files)
    diff45=sorted(k for k in set(ref_files)|set(v45_files) if ref_files.get(k)!=v45_files.get(k))
    module_same_as_v44=v45_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==v44_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==ref_files.get('LeanNanoLlvm/AST/Parser/Module.lean') or v45_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==v44_files.get('LeanNanoLlvm/AST/Parser/Module.lean')
    run_patch=ROOT/'patches/lean_nano_llvm_alias_entry_0045.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR45,timeout=900)
    exe=VENDOR45/'.lake/build/bin/lean-nano-llvm'
    # alias entry test
    noalias_text=NOALIAS.read_text(); all_funcs=extract_functions(noalias_text)
    alias_module=all_funcs['@"m_platform/flush-streams.code"']+'\n@main = alias ptr (), ptr @"m_platform/flush-streams.code"\n'
    alias_path=LEAN/'alias_entry_0045.ll'; alias_path.write_text(alias_module)
    ar=run([exe,'run','--deterministic','--entry','main',str(alias_path)],cwd=VENDOR45,timeout=120)
    alias_out=(ar['stdout']+ar['stderr']).strip(); alias_expected='OK: ptr(as=0) 0x0'
    alias_ok=(ar['returncode']==0 and alias_out==alias_expected)
    # env cases
    env_dir=LEAN/'env_funcs_0045'; env_dir.mkdir(parents=True,exist_ok=True)
    case_files={}; case_results={}; passed=0
    for cid,fnkey,exp in ENV_CASES:
        src=all_funcs[fnkey]
        module=src+'\n'+STUBS[cid]+'\n'+env_wrapper(cid)
        path=env_dir/f'{cid}.ll'; path.write_text(module)
        case_files[cid]={'path':f'lean/env_funcs_0045/{cid}.ll','sha256':sha(path),'function':fnkey,'expected':exp,'function_sha256':hashlib.sha256(src.encode()).hexdigest()}
        r=run([exe,'run','--deterministic',str(path)],cwd=VENDOR45,timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); expected=f'OK: i64 {exp}'
        ok=(r['returncode']==0 and outtxt==expected)
        if ok: passed+=1
        case_results[cid]={'function':fnkey,'expected':exp,'expected_line':expected,'returncode':r['returncode'],'output':outtxt[:300],'pass':ok}
    # combined env driver
    combined_text=combined_module(all_funcs)
    combined_path=OUT/'maru_normalized_env_stub_driver_0045.ll'; combined_path.write_text(combined_text)
    cr=run([exe,'run','--deterministic',str(combined_path)],cwd=VENDOR45,timeout=120)
    comb_out=(cr['stdout']+cr['stderr']).strip(); comb_expected=46870
    comb_ok=(cr['returncode']==0 and comb_out==f'OK: i64 {comb_expected}')
    summary={'version':'maru_v0.0045','gate':'G-MARU-LEAN-ALIAS-ENV-0045',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'reference_tree_sha256':ref_hash,'unpatched_vendor_tree_sha256':unpatched_hash,'v0044_alias_vendor_tree_sha256':v44_hash,
        'v0045_alias_vendor_tree_sha256':v45_hash,'base_unpatched_vendor_tree_sha256':base_unpatched_hash,'base_v0044_alias_vendor_tree_sha256':base_v44_hash,
        'reference_equals_unpatched':ref_hash==unpatched_hash,'base_v44_untouched':v44_hash==base_v44_hash,
        'v45_diff_files':diff45,'module_matches_v44':module_same_as_v44,
        'entry_patch_path':'patches/lean_nano_llvm_alias_entry_0045.patch','entry_patch_sha256':sha(run_patch),'entry_patch_bytes':run_patch.stat().st_size,
        'build_returncode':build['returncode']},
      'alias_entry':{'module':'lean/alias_entry_0045.ll','sha256':sha(alias_path),'alias':'@main = alias ptr (), ptr @"m_platform/flush-streams.code"',
        'returncode':ar['returncode'],'output':alias_out[:300],'expected':alias_expected,'pass':alias_ok},
      'external_env':{'assumption':'external_call_stub_environment',
        'stubs':{'@maru_inlineasm_1':'returns ptr 42','@maru_inlineasm_77':'returns ptr 20','@maru_inlineasm_0':'returns ptr 999 (result ignored)','@maru_index_free':'void no-op'},
        'cases':{'count':len(ENV_CASES),'pass':passed,'results':case_results,'files':case_files}},
      'combined_env_driver':{'path':'out/maru_normalized_env_stub_driver_0045.ll','sha256':sha(combined_path),
        'returncode':cr['returncode'],'output':comb_out[:300],'expected':f'OK: i64 {comb_expected}','pass':comb_ok},
      'lean_executions':1+len(ENV_CASES)+1,'elapsed_s':None}
    out_path=OUT/'lean_alias_entry_env_0045.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN45 toolchain',summary['toolchain']['lean_version'],'v45 diff',diff45,'build',build['returncode'])
    print('LEAN45 alias entry',ar['returncode'],alias_out,'ok',alias_ok)
    print('LEAN45 env cases',passed,'/',len(ENV_CASES),'combined',comb_out)
    checks=dict(frozen_checks)
    checks['reference_unpatched_v44_vendor_untouched']=ref_hash==unpatched_hash==base_unpatched_hash and v44_hash==base_v44_hash and len(ref_files)==len(unpatched_files)
    checks['v45_diff_only_module_and_run']=diff45==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_same_as_v44
    checks['entry_patch_saved']=run_patch.exists() and run_patch.stat().st_size>0 and 'aliasRecords' in run_patch.read_text() and 'opts.entry' in run_patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v45_build_ok']=build['returncode']==0 and exe.exists()
    checks['alias_entry_exact']=alias_ok and ar['returncode']==0 and alias_out=='OK: ptr(as=0) 0x0'
    checks['external_env_cases_4_of_4']=len(ENV_CASES)==4 and passed==4 and all(r['pass'] and r['returncode']==0 and r['output']==r['expected_line'] for r in case_results.values())
    checks['combined_env_checksum_exact']=comb_ok and cr['returncode']==0 and comb_out=='OK: i64 46870'
    checks['lean_executions_6']=summary['lean_executions']==6
    report_lines=[
      '# maru_v0.0045 — alias-resolved Lean entry + external-call stub environment execution',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor checks: reference=unpatched=base {ref_hash==unpatched_hash==base_unpatched_hash}; v0044 alias vendor untouched {v44_hash==base_v44_hash}; v0045 diff {diff45}; build RC {build['returncode']}",
      f"- entry alias patch `patches/lean_nano_llvm_alias_entry_0045.patch` sha `{sha(run_patch)}`",
      f"- alias entry test: module `lean/alias_entry_0045.ll` with actual `@m_platform/flush-streams.code` + `@main` alias; CLI --entry main output `{alias_out}` (expected `{alias_expected}`)",
      f"- external-call stub environment ({len(ENV_CASES)} actual functions, stubs deterministic): {passed}/{len(ENV_CASES)} exact: { {k:v['expected'] for k,v in case_results.items()} }",
      f"- combined env driver: `{comb_out}` (expected `OK: i64 {comb_expected}`); actual functions: halt, sock-send-p, diag-print-char, mb-index-free/evaluator-stub; stubs maru_inlineasm_1/77/0, maru_index_free",
      '- scope: stub definitions replace external declarations explicitly (assumption external_call_stub_environment); alias entry resolution is one-level lookup through ParsedModule.aliasRecords; no host syscall semantics modeled.',
    ]
    report=OUT/'lean_alias_entry_env_0045_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0045','gate':'G-MARU-LEAN-ALIAS-ENV-0045',
      'runner':{'path':'tools/run_lean_alias_entry_env_0045.py','sha256':sha(ROOT/'tools/run_lean_alias_entry_env_0045.py')},
      'entry_patch':{'path':'patches/lean_nano_llvm_alias_entry_0045.patch','sha256':sha(run_patch)},
      'alias_module':{'path':'lean/alias_entry_0045.ll','sha256':sha(alias_path)},
      'combined_driver':{'path':'out/maru_normalized_env_stub_driver_0045.ll','sha256':sha(combined_path)},
      'case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in case_files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0045.sh','sha256':sha(ROOT/'00-prereg-0045.sh')},
      'frozen_base':'/research/maru_v0.0044'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_alias_entry_env_0045_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_alias_entry_env_0045.py'),
      manifest['entry_patch']['sha256']==sha(run_patch),manifest['alias_module']['sha256']==sha(alias_path),
      manifest['combined_driver']['sha256']==sha(combined_path),
      all(manifest['case_files'][k]['sha256']==sha(ROOT/'lean/env_funcs_0045'/f'{k}.ll') for k in case_files),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0045.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    # v0044 gate transitively re-runs v0036-v0043; run it once (verify.sh also lists all gates explicitly)
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_alias_callgraph_0044.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=900)
    retained['v0044_includes_v0036_to_v0043']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0044_gate']=r.returncode==0
    # v0044 gate transitively runs v0036-v0043; also assert their tool files are unchanged vs base tree
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0045','gate':'G-MARU-LEAN-ALIAS-ENV-0045','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_alias_entry_env_0045_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU45 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-ALIAS-ENV-0045','PASS' if ok else 'FAIL')
    if ok: print('V0045-MARU-LEAN-ALIAS-ENV-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
