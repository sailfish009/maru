#!/usr/bin/env python3
"""maru_v0.0055 — CLI --link multi-module linking + vararg fixed-arg
declaration-alias forwarder."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
VENDOR47=ROOT/'vendor/lean-nano-llvm-alias-0047'; VENDOR49=ROOT/'vendor/lean-nano-llvm-alias-0049'
VENDOR50=ROOT/'vendor/lean-nano-llvm-alias-0050'; VENDOR52=ROOT/'vendor/lean-nano-llvm-alias-0052'
VENDOR53=ROOT/'vendor/lean-nano-llvm-alias-0053'; VENDOR54=ROOT/'vendor/lean-nano-llvm-alias-0054'
VENDOR55=ROOT/'vendor/lean-nano-llvm-alias-0055'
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
def rename_func(func_text,old_sym,new_sym):
    lines=func_text.splitlines(); header=lines[0]
    return '\n'.join([header.replace(old_sym,new_sym,1)]+lines[1:])+'\n'

VARARG_PARSE='''import LeanNanoLlvm.AST.Parser
import LeanNanoLlvm.Run
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s := "declare i64 @ext_var(i64, ...)\\n@alias_var = alias i64 (i64, ...), ptr @ext_var\\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let top := LeanNanoLlvm.Run.augmentAliases pm
      let defs : List LeanNanoLlvm.AST.Definition := top.entities.filterMap fun e =>
        match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some d
        | _ => none
      let names := defs.map fun d =>
        let p := LeanNanoLlvm.AST.Definition.prototype d
        LeanNanoLlvm.AST.RawId.toString (LeanNanoLlvm.AST.Declaration.name p)
      let vararg := defs.any fun d =>
        let p := LeanNanoLlvm.AST.Definition.prototype d
        match LeanNanoLlvm.AST.Declaration.type p with
        | .function _ _ true => true
        | _ => false
      IO.println s!"VARARG_FORWARD alias_var={names.contains "alias_var"} defs={names.length} vararg_type={vararg}"
  | .error e => IO.println s!"PARSE_ERR {e}"
'''
def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0054')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','tools/run_lean_alias_typecheck_0049.py','tools/run_lean_decl_alias_frames_0050.py','tools/run_lean_decl_alias_link_0051.py','tools/run_lean_decl_alias_actual_0052.py','tools/run_lean_auto_forwarder_0053.py','tools/run_lean_forwarder_void_link_0054.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','patches/lean_nano_llvm_alias_types_0047.patch','patches/lean_nano_llvm_alias_typecheck_0049.patch','patches/lean_nano_llvm_decl_alias_0050.patch','patches/lean_nano_llvm_explicit_alias_0052.patch','patches/lean_nano_llvm_auto_forwarder_0053.patch','patches/lean_nano_llvm_forwarder_void_0054.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt','out/lean_alias_types_frame_0047_report.txt','out/lean_external_tag_0048_report.txt','out/lean_alias_typecheck_0049_report.txt','out/lean_decl_alias_frames_0050_report.txt','out/lean_decl_alias_link_0051_report.txt','out/lean_decl_alias_actual_0052_report.txt','out/lean_auto_forwarder_0053_report.txt','out/lean_forwarder_void_link_0054_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0055.sh').exists() and (ROOT/'00-prereg-0055.sha256').exists() and (ROOT/'00-prereg-0055.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0055.sh')
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={name:th(tree_files(path)) for name,path in [('unpatched',VENDOR),('v0044',VENDOR44),('v0045',VENDOR45),('v0046',VENDOR46),('v0047',VENDOR47),('v0049',VENDOR49),('v0050',VENDOR50),('v0052',VENDOR52),('v0053',VENDOR53),('v0054',VENDOR54),('v0055',VENDOR55)]}
    base_h={name:th(tree_files(BASE/'vendor'/rel)) for name,rel in [('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),('v0050','lean-nano-llvm-alias-0050'),('v0052','lean-nano-llvm-alias-0052'),('v0053','lean-nano-llvm-alias-0053'),('v0054','lean-nano-llvm-alias-0054')]}
    v55_files=tree_files(VENDOR55); diff55=sorted(k for k in set(ref_files)|set(v55_files) if ref_files.get(k)!=v55_files.get(k))
    run_differs_v54=v55_files.get('LeanNanoLlvm/Run.lean')!=tree_files(VENDOR54).get('LeanNanoLlvm/Run.lean')
    module_same_v54=v55_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==tree_files(VENDOR54).get('LeanNanoLlvm/AST/Parser/Module.lean')
    patch=ROOT/'patches/lean_nano_llvm_link_vararg_0055.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR55,timeout=900)
    exe=VENDOR55/'.lake/build/bin/lean-nano-llvm'
    # vararg forwarder parser script
    vp=LEAN/'ParseVarargForward0055.lean'; vp.write_text(VARARG_PARSE)
    vr=run([TOOLCHAIN/'lake','env','lean',str(vp)],cwd=VENDOR55,timeout=600)
    vout=(vr['stdout']+vr['stderr']).strip(); (OUT/'lean_link_vararg_parse_0055.log').write_text(vout+'\n')
    var_line=next((l for l in vout.splitlines() if 'VARARG_FORWARD' in l),None)
    dirp=LEAN/'link_vararg_0055'; dirp.mkdir(parents=True,exist_ok=True)
    files={}; results={}; passed=0; total=0
    def store(name,content,key=None):
        p=dirp/f'{name}.ll'; p.write_text(content); files[f'{key or name}']={'path':f'lean/link_vararg_0055/{name}.ll','sha256':sha(p)}
        return str(p)
    def add_link_case(cid,a_mod,b_mod,expected):
        nonlocal passed,total
        pa=store(cid+'_a',a_mod,cid+'_A'); pb=store(cid+'_b',b_mod,cid+'_B')
        r=run([exe,'run','--deterministic','--link',pb,'--entry','main',pa],cwd=VENDOR55,timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); exp=f'OK: i64 {expected}'
        ok=(r['returncode']==0 and outtxt==exp); total+=1; passed+=ok
        results[cid]={'a':pa,'b':pb,'expected':expected,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # 1 link stub
    A_stub='''declare ptr @ext(ptr)
@alias_ext = alias ptr (ptr), ptr @ext
@alias_ext2 = alias ptr (ptr), ptr @alias_ext
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_ext2(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
    for k in (0,7,42):
        B=f'''define ptr @ext(ptr %x) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
        add_link_case(f'link_stub_{k}',A_stub,B,k)
    # 2 link actual lower
    allf=extract_functions(NOALIAS.read_text())
    impl=rename_func(allf['@"m_lower-cell->long.code"'],'@"m_lower-cell->long.code"','@ext_lower')
    A_lower='''declare ptr @ext_lower(ptr)
@alias_lower = alias ptr (ptr), ptr @ext_lower
@alias_lower2 = alias ptr (ptr), ptr @alias_lower
define i64 @main() {
entry:
  %p = inttoptr i64 __VAL__ to ptr
  %r = call ptr @alias_lower2(ptr %p)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}
'''
    for v,ev in [(0,1),(5,11),(7,15)]:
        add_link_case(f'link_actual_{v}',A_lower.replace('__VAL__',str(v)),impl,ev)
    # 3 alias in linked module
    A_aliasB='''declare ptr @ext_b(ptr)
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_b(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
    for k in (1,9):
        B=f'''@alias_b = alias ptr (ptr), ptr @ext_b
define ptr @ext_b(ptr %x) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
        add_link_case(f'link_alias_in_b_{k}',A_aliasB,B,k)
    # 4 negative linked no implementation
    negA=store('link_neg_a','''declare ptr @ext(ptr)
@alias_ext = alias ptr (ptr), ptr @ext
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_ext(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
''','link_neg_A')
    negB=store('link_neg_b','','link_neg_B')
    nr=run([exe,'run','--deterministic','--link',negB,'--entry','main',negA],cwd=VENDOR55,timeout=120)
    nout=(nr['stdout']+nr['stderr']).strip(); neg_rejected=(nr['returncode']==2 and 'STATIC_ERROR' in nout and 'undefined external function @ext' in nout)
    # 5 vararg link cases
    A_var='''declare i64 @ext_var(i64, ...)
@alias_var = alias i64 (i64, ...), ptr @ext_var
define i64 @main() {
entry:
  %r = call i64 (i64, ...) @alias_var(i64 __VAL__)
  ret i64 %r
}
'''
    for x,ev in [(5,105),(7,107)]:
        B=f'''define i64 @ext_var(i64 %x, ...) {{
entry:
  %r = add i64 %x, 100
  ret i64 %r
}}
'''
        add_link_case(f'link_vararg_{x}',A_var.replace('__VAL__',str(x)),B,ev)
    summary={'version':'maru_v0.0055','gate':'G-MARU-LEAN-LINK-VARARG-0055',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'tree_hashes':vh,'base_tree_hashes':base_h,'v55_diff_files':diff55,'module_same_as_v54':module_same_v54,'run_differs_from_v54':run_differs_v54,
        'patch_path':'patches/lean_nano_llvm_link_vararg_0055.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'vararg_forward':{'lean_file':'lean/ParseVarargForward0055.lean','sha256':sha(vp),'returncode':vr['returncode'],'line':var_line},
      'cases':{'count':total,'pass':passed,'results':results,'files':files},
      'negative_link':{'returncode':nr['returncode'],'output':nout[:300],'rejected':neg_rejected},
      'lean_cli_executions':total+1,'elapsed_s':None}
    out_path=OUT/'lean_link_vararg_0055.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN55 toolchain',summary['toolchain']['lean_version'],'v55 diff',diff55,'build',build['returncode'])
    print('LEAN55 vararg forward',var_line)
    print('LEAN55 cases',passed,'/',total,'negative',nr['returncode'],nout)
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and vh['v0044']==base_h['v0044'] and vh['v0045']==base_h['v0045'] and vh['v0046']==base_h['v0046'] and vh['v0047']==base_h['v0047'] and vh['v0049']==base_h['v0049'] and vh['v0050']==base_h['v0050'] and vh['v0052']==base_h['v0052'] and vh['v0053']==base_h['v0053'] and vh['v0054']==base_h['v0054'])
    checks['v55_diff_module_and_run']=diff55==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_same_v54 and run_differs_v54
    checks['link_patch_saved']=patch.exists() and patch.stat().st_size>0 and '--link' in patch.read_text() and 'link? : Option String' in patch.read_text() and '_isVarArg' in patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v55_build_ok']=build['returncode']==0 and exe.exists()
    checks['vararg_forwarder_def']=vr['returncode']==0 and var_line is not None and 'alias_var=true' in var_line and 'defs=1' in var_line and 'vararg_type=true' in var_line
    checks['cases_10_of_10']=total==10 and passed==10 and all(r['pass'] and r['returncode']==0 and r['output']==f"OK: i64 {r['expected']}" for r in results.values())
    checks['stub_3_actual_3_aliasB_2_vararg_2']=(all(results[f'link_stub_{k}']['pass'] for k in (0,7,42)) and all(results[f'link_actual_{v}']['pass'] for v in (0,5,7)) and all(results[f'link_alias_in_b_{k}']['pass'] for k in (1,9)) and all(results[f'link_vararg_{x}']['pass'] for x in (5,7)))
    checks['negative_link_rejected']=neg_rejected
    checks['lean_cli_executions_11']=summary['lean_cli_executions']==11
    report_lines=[
      '# maru_v0.0055 — CLI --link multi-module linking + vararg fixed-arg declaration-alias forwarder',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044-v0054 untouched; v55 diff {diff55}; build RC {build['returncode']}; patch `patches/lean_nano_llvm_link_vararg_0055.patch`",
      f"- vararg forwarder parser: {var_line}",
      f"- --link cases: {passed}/{total} exact (stub 3, actual lower 3, alias-in-B 2, vararg 2)",
      f"- negative link no implementation: RC {nr['returncode']} `{nout}`",
      f"- total Lean CLI executions: {summary['lean_cli_executions']}",
      '- scope: --link merges entities + aliasRecords/aliasTypes from second module before alias materialization; vararg forwarder handles fixed args only (extra varargs not forwarded); negative shows linked implementation still required.',
    ]
    report=OUT/'lean_link_vararg_0055_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0055','gate':'G-MARU-LEAN-LINK-VARARG-0055',
      'runner':{'path':'tools/run_lean_link_vararg_0055.py','sha256':sha(ROOT/'tools/run_lean_link_vararg_0055.py')},
      'patch':{'path':'patches/lean_nano_llvm_link_vararg_0055.patch','sha256':sha(patch)},
      'vararg_parse_file':{'path':'lean/ParseVarargForward0055.lean','sha256':sha(vp)},
      'case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0055.sh','sha256':sha(ROOT/'00-prereg-0055.sh')},
      'frozen_base':'/research/maru_v0.0054'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_link_vararg_0055_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_link_vararg_0055.py'),
      manifest['patch']['sha256']==sha(patch),manifest['vararg_parse_file']['sha256']==sha(vp),
      all(manifest['case_files'][k]['sha256']==sha(ROOT/'lean/link_vararg_0055'/f'{k.split("_")[0] if False else ""}') for k in []),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0055.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    # verify case files explicitly
    manifest_case_ok=True
    for k,v in files.items():
        # file names in cases results map not directly; use path from manifest
        manifest_case_ok=manifest_case_ok and sha(ROOT/v['path'])==v['sha256']
    checks['manifest_hashes']=checks['manifest_hashes'] and manifest_case_ok
    retained={}
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_forwarder_void_link_0054.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0054_includes_v0036_to_v0053']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0054_gate']=r.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py'),('v0048','tools/run_lean_external_tag_0048.py'),('v0049','tools/run_lean_alias_typecheck_0049.py'),('v0050','tools/run_lean_decl_alias_frames_0050.py'),('v0051','tools/run_lean_decl_alias_link_0051.py'),('v0052','tools/run_lean_decl_alias_actual_0052.py'),('v0053','tools/run_lean_auto_forwarder_0053.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0055','gate':'G-MARU-LEAN-LINK-VARARG-0055','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_link_vararg_0055_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU55 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-LINK-VARARG-0055','PASS' if ok else 'FAIL')
    if ok: print('V0055-MARU-LEAN-LINK-VARARG-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
