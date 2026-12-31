#!/usr/bin/env python3
"""maru_v0.0054 — auto forwarder void/zero-arg extension, vararg rejection,
and Lean-side multi-module link merge."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
VENDOR47=ROOT/'vendor/lean-nano-llvm-alias-0047'; VENDOR49=ROOT/'vendor/lean-nano-llvm-alias-0049'
VENDOR50=ROOT/'vendor/lean-nano-llvm-alias-0050'; VENDOR52=ROOT/'vendor/lean-nano-llvm-alias-0052'
VENDOR53=ROOT/'vendor/lean-nano-llvm-alias-0053'; VENDOR54=ROOT/'vendor/lean-nano-llvm-alias-0054'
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
def rename_func(func_text, old_sym, new_sym):
    lines=func_text.splitlines(); header=lines[0]
    if old_sym not in header: return None
    return '\n'.join([header.replace(old_sym,new_sym,1)]+lines[1:])+'\n'

LINK_SCRIPT='''import LeanNanoLlvm.AST.Parser
import LeanNanoLlvm.Run
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let aStr := "declare ptr @ext(ptr)\\n@alias_ext = alias ptr (ptr), ptr @ext\\n"
  let bStr := "define ptr @ext(ptr %x) {\\nentry:\\n  %r = inttoptr i64 42 to ptr\\n  ret ptr %r\\n}\\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule aStr, LeanNanoLlvm.AST.Parser.parseLlvmModule bStr with
  | .ok ma, .ok mb =>
      let linked : LeanNanoLlvm.AST.Parser.ParsedModule := {
        topLevel := { entities := ma.topLevel.entities ++ mb.topLevel.entities }
        dataLayout := ma.dataLayout
        aliasRecords := ma.aliasRecords
        aliasTypes := ma.aliasTypes
      }
      let top := LeanNanoLlvm.Run.augmentAliases linked
      let defNames := top.entities.filterMap fun e =>
        match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some (LeanNanoLlvm.AST.RawId.toString d.prototype.name)
        | _ => none
      IO.println s!"LINK_LEAN alias_ext_def={defNames.contains "alias_ext"} ext_def={defNames.contains "ext"} total_defs={defNames.length}"
  | _, _ => IO.println "LINK_LEAN_ERR parse"
'''

def void_mod(chain=False):
    aliases='@alias_void = alias void (ptr), ptr @ext_void\n'
    if chain: aliases+='@alias_void2 = alias void (ptr), ptr @alias_void\n'
    call='@alias_void2(ptr %slot)' if chain else '@alias_void(ptr %slot)'
    return '''declare void @ext_void(ptr)
'''+aliases+'''define void @ext_void(ptr %p) {
entry:
  %v = inttoptr i64 77 to ptr
  store ptr %v, ptr %p
  ret void
}
define i64 @main() {
entry:
  %slot = alloca ptr
  %z = inttoptr i64 0 to ptr
  store ptr %z, ptr %slot
  call void '''+call+'''
  %r = load ptr, ptr %slot
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}
'''
def zeroarg_mod():
    return '''declare ptr @ext0()
@alias0 = alias ptr (), ptr @ext0
define ptr @ext0() {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}
define i64 @main() {
entry:
  %r = call ptr @alias0()
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}
'''
def vararg_mod():
    return '''declare i64 @ext_var(i64, ...)
@alias_var = alias i64 (i64, ...), ptr @ext_var
define i64 @main() {
entry:
  %r = call i64 @alias_var(i64 1)
  ret i64 %r
}
'''
def link_a_mod():
    return '''declare ptr @ext_lower(ptr)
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
def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0053')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','tools/run_lean_alias_typecheck_0049.py','tools/run_lean_decl_alias_frames_0050.py','tools/run_lean_decl_alias_link_0051.py','tools/run_lean_decl_alias_actual_0052.py','tools/run_lean_auto_forwarder_0053.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','patches/lean_nano_llvm_alias_types_0047.patch','patches/lean_nano_llvm_alias_typecheck_0049.patch','patches/lean_nano_llvm_decl_alias_0050.patch','patches/lean_nano_llvm_explicit_alias_0052.patch','patches/lean_nano_llvm_auto_forwarder_0053.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt','out/lean_alias_types_frame_0047_report.txt','out/lean_external_tag_0048_report.txt','out/lean_alias_typecheck_0049_report.txt','out/lean_decl_alias_frames_0050_report.txt','out/lean_decl_alias_link_0051_report.txt','out/lean_decl_alias_actual_0052_report.txt','out/lean_auto_forwarder_0053_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0054.sh').exists() and (ROOT/'00-prereg-0054.sha256').exists() and (ROOT/'00-prereg-0054.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0054.sh')
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={name:th(tree_files(path)) for name,path in [('unpatched',VENDOR),('v0044',VENDOR44),('v0045',VENDOR45),('v0046',VENDOR46),('v0047',VENDOR47),('v0049',VENDOR49),('v0050',VENDOR50),('v0052',VENDOR52),('v0053',VENDOR53),('v0054',VENDOR54)]}
    base_h={name:th(tree_files(BASE/'vendor'/rel)) for name,rel in [('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),('v0050','lean-nano-llvm-alias-0050'),('v0052','lean-nano-llvm-alias-0052'),('v0053','lean-nano-llvm-alias-0053')]}
    v54_files=tree_files(VENDOR54); diff54=sorted(k for k in set(ref_files)|set(v54_files) if ref_files.get(k)!=v54_files.get(k))
    run_differs_v53=v54_files.get('LeanNanoLlvm/Run.lean')!=tree_files(VENDOR53).get('LeanNanoLlvm/Run.lean')
    module_same_v53=v54_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==tree_files(VENDOR53).get('LeanNanoLlvm/AST/Parser/Module.lean')
    patch=ROOT/'patches/lean_nano_llvm_forwarder_void_0054.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR54,timeout=900)
    exe=VENDOR54/'.lake/build/bin/lean-nano-llvm'
    # Lean link script
    link_file=LEAN/'ParseLeanLink0054.lean'; link_file.write_text(LINK_SCRIPT)
    lr=run([TOOLCHAIN/'lake','env','lean',str(link_file)],cwd=VENDOR54,timeout=600)
    lout=(lr['stdout']+lr['stderr']).strip(); (OUT/'lean_forwarder_link_parse_0054.log').write_text(lout+'\n')
    link_line=next((l for l in lout.splitlines() if 'LINK_LEAN' in l),None)
    dirp=LEAN/'forwarder_void_link_0054'; dirp.mkdir(parents=True,exist_ok=True)
    files={}; results={}; passed=0; total=0
    def add_case(cid,module,expected):
        nonlocal passed,total
        p=dirp/f'{cid}.ll'; p.write_text(module)
        files[cid]={'path':f'lean/forwarder_void_link_0054/{cid}.ll','sha256':sha(p),'expected':expected}
        r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR54,timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); exp=f'OK: i64 {expected}'
        ok=(r['returncode']==0 and outtxt==exp); total+=1; passed+=ok
        results[cid]={'expected':expected,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # void direct & chain
    add_case('void_direct',void_mod(False),77)
    add_case('void_chain',void_mod(True),77)
    # zeroarg
    add_case('zeroarg',zeroarg_mod(),42)
    # vararg negative separate
    neg_path=LEAN/'forwarder_vararg_alias_0054.ll'; neg_path.write_text(vararg_mod())
    nr=run([exe,'run','--deterministic',str(neg_path)],cwd=VENDOR54,timeout=120)
    nout=(nr['stdout']+nr['stderr']).strip(); neg_rejected=(nr['returncode']==2 and 'STATIC_ERROR' in nout and 'undefined external function @alias_var' in nout)
    # linked actual body module A+B
    allf=extract_functions(NOALIAS.read_text())
    impl=rename_func(allf['@"m_lower-cell->long.code"'],'@"m_lower-cell->long.code"','@ext_lower')
    for v,ev in [(0,1),(5,11),(7,15)]:
        cid=f'link_{v}'
        mod=link_a_mod().replace('__VAL__',str(v))+impl
        add_case(cid,mod,ev)
    summary={'version':'maru_v0.0054','gate':'G-MARU-LEAN-FORWARDER-VOID-LINK-0054',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'tree_hashes':vh,'base_tree_hashes':base_h,'v54_diff_files':diff54,'module_same_as_v53':module_same_v53,'run_differs_from_v53':run_differs_v53,
        'patch_path':'patches/lean_nano_llvm_forwarder_void_0054.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'lean_link':{'lean_file':'lean/ParseLeanLink0054.lean','sha256':sha(link_file),'returncode':lr['returncode'],'line':link_line},
      'cases':{'count':total,'pass':passed,'results':results,'files':files},
      'vararg_negative':{'module':'lean/forwarder_vararg_alias_0054.ll','sha256':sha(neg_path),'returncode':nr['returncode'],'output':nout[:300],'rejected':neg_rejected},
      'lean_cli_executions':total+1,'elapsed_s':None}
    out_path=OUT/'lean_forwarder_void_link_0054.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN54 toolchain',summary['toolchain']['lean_version'],'v54 diff',diff54,'build',build['returncode'])
    print('LEAN54 link',link_line)
    print('LEAN54 cases',passed,'/',total,'vararg',nr['returncode'],nout)
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and vh['v0044']==base_h['v0044'] and vh['v0045']==base_h['v0045'] and vh['v0046']==base_h['v0046'] and vh['v0047']==base_h['v0047'] and vh['v0049']==base_h['v0049'] and vh['v0050']==base_h['v0050'] and vh['v0052']==base_h['v0052'] and vh['v0053']==base_h['v0053'])
    checks['v54_diff_module_and_run']=diff54==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_same_v53 and run_differs_v53
    checks['void_patch_saved']=patch.exists() and patch.stat().st_size>0 and 'InstructionId.void 0' in patch.read_text() and 'InstructionId.void 1' in patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v54_build_ok']=build['returncode']==0 and exe.exists()
    checks['lean_link_script_ok']=lr['returncode']==0 and link_line is not None and 'alias_ext_def=true' in link_line and 'ext_def=true' in link_line and 'total_defs=2' in link_line
    checks['cases_6_of_6']=total==6 and passed==6 and all(r['pass'] and r['returncode']==0 and r['output']==f"OK: i64 {r['expected']}" for r in results.values())
    checks['void_2_zeroarg_1_link_3']=(results['void_direct']['pass'] and results['void_chain']['pass'] and results['zeroarg']['pass'] and all(results[f'link_{v}']['pass'] for v in (0,5,7)))
    checks['vararg_rejected']=neg_rejected
    checks['lean_cli_executions_7']=summary['lean_cli_executions']==7
    report_lines=[
      '# maru_v0.0054 — auto forwarder void/zero-arg extension + vararg rejection + Lean-side multi-module link merge',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044-v0053 untouched; v54 diff {diff54}; build RC {build['returncode']}; patch `patches/lean_nano_llvm_forwarder_void_0054.patch`",
      f"- Lean-side link merge: {link_line}",
      f"- cases: {passed}/{total} exact: void direct/chain 2 (77), zero-arg 1 (42), linked actual lower 3 (0,5,7 -> 1,11,15)",
      f"- vararg alias: RC {nr['returncode']} `{nout}` (no forwarder generated; rejected)",
      f"- total Lean CLI executions: {summary['lean_cli_executions']}",
      '- scope: vendor mkForwardDef void call uses void InstructionId and ret void; zero-arg forwarding works; vararg alias intentionally skipped and fails undefined external; Lean script links ParsedModule A+B entity merge before augmentAliases.',
    ]
    report=OUT/'lean_forwarder_void_link_0054_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0054','gate':'G-MARU-LEAN-FORWARDER-VOID-LINK-0054',
      'runner':{'path':'tools/run_lean_forwarder_void_link_0054.py','sha256':sha(ROOT/'tools/run_lean_forwarder_void_link_0054.py')},
      'patch':{'path':'patches/lean_nano_llvm_forwarder_void_0054.patch','sha256':sha(patch)},
      'link_file':{'path':'lean/ParseLeanLink0054.lean','sha256':sha(link_file)},
      'vararg_module':{'path':'lean/forwarder_vararg_alias_0054.ll','sha256':sha(neg_path)},
      'case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0054.sh','sha256':sha(ROOT/'00-prereg-0054.sh')},
      'frozen_base':'/research/maru_v0.0053'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_forwarder_void_link_0054_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_forwarder_void_link_0054.py'),
      manifest['patch']['sha256']==sha(patch),manifest['link_file']['sha256']==sha(link_file),
      manifest['vararg_module']['sha256']==sha(neg_path),
      all(manifest['case_files'][k]['sha256']==sha(ROOT/'lean/forwarder_void_link_0054'/f'{k}.ll') for k in files),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0054.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_auto_forwarder_0053.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0053_includes_v0036_to_v0052']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0053_gate']=r.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py'),('v0048','tools/run_lean_external_tag_0048.py'),('v0049','tools/run_lean_alias_typecheck_0049.py'),('v0050','tools/run_lean_decl_alias_frames_0050.py'),('v0051','tools/run_lean_decl_alias_link_0051.py'),('v0052','tools/run_lean_decl_alias_actual_0052.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0054','gate':'G-MARU-LEAN-FORWARDER-VOID-LINK-0054','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_forwarder_void_link_0054_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU54 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-FORWARDER-VOID-LINK-0054','PASS' if ok else 'FAIL')
    if ok: print('V0054-MARU-LEAN-FORWARDER-VOID-LINK-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
