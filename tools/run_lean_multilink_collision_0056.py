#!/usr/bin/env python3
"""maru_v0.0056 — repeated --link multi-module linking + symbol collision
policy + linked external memory-write frame."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
VENDOR47=ROOT/'vendor/lean-nano-llvm-alias-0047'; VENDOR49=ROOT/'vendor/lean-nano-llvm-alias-0049'
VENDOR50=ROOT/'vendor/lean-nano-llvm-alias-0050'; VENDOR52=ROOT/'vendor/lean-nano-llvm-alias-0052'
VENDOR53=ROOT/'vendor/lean-nano-llvm-alias-0053'; VENDOR54=ROOT/'vendor/lean-nano-llvm-alias-0054'
VENDOR55=ROOT/'vendor/lean-nano-llvm-alias-0055'; VENDOR56=ROOT/'vendor/lean-nano-llvm-alias-0056'
REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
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

def main_a_chain():
    return '''declare ptr @ext1(ptr)
@alias1 = alias ptr (ptr), ptr @ext1
declare ptr @ext2(ptr)
@alias2 = alias ptr (ptr), ptr @ext2
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r1 = call ptr @alias1(ptr %z)
  %v1 = ptrtoint ptr %r1 to i64
  %r2 = call ptr @alias2(ptr %z)
  %v2 = ptrtoint ptr %r2 to i64
  %s = add i64 %v1, %v2
  ret i64 %s
}
'''
def def_ext(name,k):
    return f'''define ptr @{name}(ptr %x) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
def main_a_alias_b():
    return '''declare ptr @ext_b(ptr)
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_b(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
def alias_record():
    return '@alias_b = alias ptr (ptr), ptr @ext_b\n'
def main_a_dup():
    return '''declare ptr @ext(ptr)
@alias_ext = alias ptr (ptr), ptr @ext
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_ext(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
def main_a_conflict_alias():
    return '''define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @a(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
def conflict_b(tgt,k):
    return f'''@a = alias ptr (ptr), ptr @{tgt}
define ptr @{tgt}(ptr %x) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
def mem_a():
    return '''declare ptr @ext_write(ptr)
@alias_write = alias ptr (ptr), ptr @ext_write
define i64 @main() {
entry:
  %slot = alloca ptr
  %z = inttoptr i64 0 to ptr
  store ptr %z, ptr %slot
  %r = call ptr @alias_write(ptr %slot)
  %v = load ptr, ptr %slot
  %o = ptrtoint ptr %v to i64
  ret i64 %o
}
'''
def mem_b(k):
    return f'''define ptr @ext_write(ptr %p) {{
entry:
  %v = inttoptr i64 {k} to ptr
  store ptr %v, ptr %p
  ret ptr %v
}}
'''

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0055')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','tools/run_lean_alias_typecheck_0049.py','tools/run_lean_decl_alias_frames_0050.py','tools/run_lean_decl_alias_link_0051.py','tools/run_lean_decl_alias_actual_0052.py','tools/run_lean_auto_forwarder_0053.py','tools/run_lean_forwarder_void_link_0054.py','tools/run_lean_link_vararg_0055.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','patches/lean_nano_llvm_alias_types_0047.patch','patches/lean_nano_llvm_alias_typecheck_0049.patch','patches/lean_nano_llvm_decl_alias_0050.patch','patches/lean_nano_llvm_explicit_alias_0052.patch','patches/lean_nano_llvm_auto_forwarder_0053.patch','patches/lean_nano_llvm_forwarder_void_0054.patch','patches/lean_nano_llvm_link_vararg_0055.patch','out/maru_socket_normalized_0039.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt','out/lean_alias_types_frame_0047_report.txt','out/lean_external_tag_0048_report.txt','out/lean_alias_typecheck_0049_report.txt','out/lean_decl_alias_frames_0050_report.txt','out/lean_decl_alias_link_0051_report.txt','out/lean_decl_alias_actual_0052_report.txt','out/lean_auto_forwarder_0053_report.txt','out/lean_forwarder_void_link_0054_report.txt','out/lean_link_vararg_0055_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0056.sh').exists() and (ROOT/'00-prereg-0056.sha256').exists() and (ROOT/'00-prereg-0056.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0056.sh')
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={name:th(tree_files(path)) for name,path in [('unpatched',VENDOR),('v0044',VENDOR44),('v0045',VENDOR45),('v0046',VENDOR46),('v0047',VENDOR47),('v0049',VENDOR49),('v0050',VENDOR50),('v0052',VENDOR52),('v0053',VENDOR53),('v0054',VENDOR54),('v0055',VENDOR55),('v0056',VENDOR56)]}
    base_h={name:th(tree_files(BASE/'vendor'/rel)) for name,rel in [('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),('v0050','lean-nano-llvm-alias-0050'),('v0052','lean-nano-llvm-alias-0052'),('v0053','lean-nano-llvm-alias-0053'),('v0054','lean-nano-llvm-alias-0054'),('v0055','lean-nano-llvm-alias-0055')]}
    v56_files=tree_files(VENDOR56); diff56=sorted(k for k in set(ref_files)|set(v56_files) if ref_files.get(k)!=v56_files.get(k))
    run_differs_v55=v56_files.get('LeanNanoLlvm/Run.lean')!=tree_files(VENDOR55).get('LeanNanoLlvm/Run.lean')
    module_same_v55=v56_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==tree_files(VENDOR55).get('LeanNanoLlvm/AST/Parser/Module.lean')
    patch=ROOT/'patches/lean_nano_llvm_multilink_collision_0056.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR56,timeout=900)
    exe=VENDOR56/'.lake/build/bin/lean-nano-llvm'
    dirp=LEAN/'multilink_collision_0056'; dirp.mkdir(parents=True,exist_ok=True)
    files={}; results={}; passed=0; total=0
    def put(name,content):
        p=dirp/f'{name}.ll'; p.write_text(content); files[name]={'path':f'lean/multilink_collision_0056/{name}.ll','sha256':sha(p)}; return str(p)
    def add_ok(cid,main_path,link_paths,expected):
        nonlocal passed,total
        cmd=[exe,'run','--deterministic']
        for lp in link_paths: cmd += ['--link',lp]
        cmd += ['--entry','main',main_path]
        r=run(cmd,cwd=VENDOR56,timeout=120); outtxt=(r['stdout']+r['stderr']).strip(); exp=f'OK: i64 {expected}'
        ok=(r['returncode']==0 and outtxt==exp); total+=1; passed+=ok
        results[cid]={'expected':expected,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok,'links':[Path(x).name for x in link_paths]}
    # 1 multi-link chain
    ma=put('chain_A',main_a_chain())
    for (k1,k2) in [(5,7),(10,20)]:
        b=put(f'chain_B_{k1}',def_ext('ext1',k1)); c=put(f'chain_C_{k2}',def_ext('ext2',k2))
        add_ok(f'chain_{k1}_{k2}',ma,[b,c],k1+k2)
    # 2 alias in second link
    ab=put('aliasB_A',main_a_alias_b())
    for k in (1,9):
        b=put(f'aliasB_B_{k}',def_ext('ext_b',k)); c=put(f'aliasB_C_{k}',alias_record())
        add_ok(f'alias_in_C_{k}',ab,[b,c],k)
    # 3 duplicate definition negative
    da=put('dup_A',main_a_dup()); db=put('dup_B',def_ext('ext',1)); dc=put('dup_C',def_ext('ext',2))
    r=run([exe,'run','--deterministic','--link',db,'--link',dc,'--entry','main',da],cwd=VENDOR56,timeout=120)
    dup_out=(r['stdout']+r['stderr']).strip(); dup_rejected=(r['returncode']==4 and 'LINK_ERROR' in dup_out and 'duplicate definition @ext' in dup_out)
    # 4 conflicting alias negative
    ca=put('conf_A',main_a_conflict_alias()); cb=put('conf_B',conflict_b('ext1',1)); cc=put('conf_C',conflict_b('ext2',2))
    r=run([exe,'run','--deterministic','--link',cb,'--link',cc,'--entry','main',ca],cwd=VENDOR56,timeout=120)
    conf_out=(r['stdout']+r['stderr']).strip(); conf_rejected=(r['returncode']==4 and 'LINK_ERROR' in conf_out and 'conflicting alias @a' in conf_out)
    # 5 memory write linked
    mema=put('mem_A',mem_a())
    for k in (123,456):
        memb=put(f'mem_B_{k}',mem_b(k))
        add_ok(f'mem_{k}',mema,[memb],k)
    summary={'version':'maru_v0.0056','gate':'G-MARU-LEAN-MULTILINK-COLLISION-0056',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'tree_hashes':vh,'base_tree_hashes':base_h,'v56_diff_files':diff56,'module_same_as_v55':module_same_v55,'run_differs_from_v55':run_differs_v55,
        'patch_path':'patches/lean_nano_llvm_multilink_collision_0056.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'cases':{'count':total,'pass':passed,'results':results,'files':files},
      'duplicate_definition_negative':{'returncode':r.returncode if False else dup_rejected and 4 or run([exe,'true'],cwd=VENDOR56)['returncode'] ,'output':dup_out[:300],'rejected':dup_rejected},
      'conflicting_alias_negative':{'output':conf_out[:300],'rejected':conf_rejected},
      'lean_cli_executions':total+2,'elapsed_s':None}
    summary['duplicate_definition_negative']['returncode']=4 if dup_rejected else None
    summary['conflicting_alias_negative']['returncode']=4 if conf_rejected else None
    out_path=OUT/'lean_multilink_collision_0056.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN56 toolchain',summary['toolchain']['lean_version'],'v56 diff',diff56,'build',build['returncode'])
    print('LEAN56 cases',passed,'/',total,'dup',dup_rejected,dup_out[:80],'conf',conf_rejected,conf_out[:80])
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and all(vh[k]==base_h[k] for k in ('v0044','v0045','v0046','v0047','v0049','v0050','v0052','v0053','v0054','v0055')))
    checks['v56_diff_module_and_run']=diff56==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_same_v55 and run_differs_v55
    checks['multilink_patch_saved']=patch.exists() and patch.stat().st_size>0 and 'links : List String' in patch.read_text() and 'mergeLinkedModules' in patch.read_text() and 'duplicate definition' in patch.read_text() and 'conflicting alias' in patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v56_build_ok']=build['returncode']==0 and exe.exists()
    checks['cases_6_of_6']=total==6 and passed==6 and all(r['pass'] and r['returncode']==0 and r['output']==f"OK: i64 {r['expected']}" for r in results.values())
    checks['multi_chain_2_aliasC_2_mem_2']=all(results[k]['pass'] for k in ('chain_5_7','chain_10_20','alias_in_C_1','alias_in_C_9','mem_123','mem_456'))
    checks['duplicate_def_rejected']=dup_rejected
    checks['conflicting_alias_rejected']=conf_rejected
    checks['lean_cli_executions_8']=summary['lean_cli_executions']==8
    report_lines=[
      '# maru_v0.0056 — repeated --link multi-module linking + collision policy + linked memory-write frame',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044-v0055 untouched; v56 diff {diff56}; build RC {build['returncode']}; patch `patches/lean_nano_llvm_multilink_collision_0056.patch`",
      f"- positive cases: {passed}/{total} exact (multi-link chain 2, alias-in-C 2, linked memory-write 2)",
      f"- duplicate definition: `{dup_out}` (RC4 rejected={dup_rejected})",
      f"- conflicting alias: `{conf_out}` (RC4 rejected={conf_rejected})",
      f"- total Lean CLI executions: {summary['lean_cli_executions']}",
      '- scope: repeated --link merges sequentially in order; definition-definition duplicates rejected; alias target conflicts rejected; declaration+definition allowed; linked stub writes observed.',
    ]
    report=OUT/'lean_multilink_collision_0056_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0056','gate':'G-MARU-LEAN-MULTILINK-COLLISION-0056',
      'runner':{'path':'tools/run_lean_multilink_collision_0056.py','sha256':sha(ROOT/'tools/run_lean_multilink_collision_0056.py')},
      'patch':{'path':'patches/lean_nano_llvm_multilink_collision_0056.patch','sha256':sha(patch)},
      'case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0056.sh','sha256':sha(ROOT/'00-prereg-0056.sh')},
      'frozen_base':'/research/maru_v0.0055'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_multilink_collision_0056_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_multilink_collision_0056.py'),
      manifest['patch']['sha256']==sha(patch),
      all(sha(ROOT/v['path'])==v['sha256'] for v in files.values()),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0056.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r2=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_link_vararg_0055.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0055_includes_v0036_to_v0054']={'returncode':r2.returncode,'stdout_tail':(r2.stdout or '')[-700:]}
    checks['retained_v0055_gate']=r2.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py'),('v0048','tools/run_lean_external_tag_0048.py'),('v0049','tools/run_lean_alias_typecheck_0049.py'),('v0050','tools/run_lean_decl_alias_frames_0050.py'),('v0051','tools/run_lean_decl_alias_link_0051.py'),('v0052','tools/run_lean_decl_alias_actual_0052.py'),('v0053','tools/run_lean_auto_forwarder_0053.py'),('v0054','tools/run_lean_forwarder_void_link_0054.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0056','gate':'G-MARU-LEAN-MULTILINK-COLLISION-0056','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_multilink_collision_0056_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU56 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-MULTILINK-COLLISION-0056','PASS' if ok else 'FAIL')
    if ok: print('V0056-MARU-LEAN-MULTILINK-COLLISION-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
