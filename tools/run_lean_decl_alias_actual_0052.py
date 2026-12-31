#!/usr/bin/env python3
"""maru_v0.0052 — declaration-alias linking to actual Maru function
implementations (verbatim-renamed) + explicit alias definition respect."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
VENDOR47=ROOT/'vendor/lean-nano-llvm-alias-0047'; VENDOR49=ROOT/'vendor/lean-nano-llvm-alias-0049'
VENDOR50=ROOT/'vendor/lean-nano-llvm-alias-0050'; VENDOR52=ROOT/'vendor/lean-nano-llvm-alias-0052'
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

PARSE_SCRIPT='''import LeanNanoLlvm.AST.Parser
import LeanNanoLlvm.Run
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s := "declare ptr @ext(ptr)\\n@alias_ext = alias ptr (ptr), ptr @ext\\ndefine ptr @alias_ext(ptr %a0) {\\nentry:\\n  %r = call ptr @ext(ptr %a0)\\n  ret ptr %r\\n}\\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let top := LeanNanoLlvm.Run.augmentAliases pm
      let defNames := top.entities.filterMap fun e =>
        match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some (LeanNanoLlvm.AST.RawId.toString d.prototype.name)
        | _ => none
      let cnt := defNames.count "alias_ext"
      IO.println s!"EXPLICIT_ALIAS_DEFS alias_ext_count={cnt} total_defs={defNames.length}"
  | .error e => IO.println s!"PARSE_ERR {e}"
'''

def rename_func(func_text, old_sym, new_sym):
    lines=func_text.splitlines()
    header=lines[0]
    if old_sym not in header: return None,False
    new_header=header.replace(old_sym,new_sym,1)
    return '\n'.join([new_header]+lines[1:])+'\n', '\n'.join(lines[1:])=='\n'.join(lines[1:])

def lower_module(impl_text, values):
    mod='declare ptr @ext_lower(ptr)\n@alias_lower = alias ptr (ptr), ptr @ext_lower\n@alias_lower2 = alias ptr (ptr), ptr @alias_lower\n'
    mod+=impl_text
    mod+='''define ptr @alias_lower(ptr %a0) {
entry:
  %r = call ptr @ext_lower(ptr %a0)
  ret ptr %r
}
define ptr @alias_lower2(ptr %a0) {
entry:
  %r = call ptr @alias_lower(ptr %a0)
  ret ptr %r
}
'''
    return mod
def digit_module(impl_text):
    mod='declare ptr @ext_digit(ptr)\n@alias_digit = alias ptr (ptr), ptr @ext_digit\n'+impl_text
    mod+='''define ptr @alias_digit(ptr %a0) {
entry:
  %r = call ptr @ext_digit(ptr %a0)
  ret ptr %r
}
'''
    return mod
def length_module(impl_text):
    mod='declare ptr @ext_length(ptr)\n@alias_length = alias ptr (ptr), ptr @ext_length\n'+impl_text
    mod+='''define ptr @alias_length(ptr %a0) {
entry:
  %r = call ptr @ext_length(ptr %a0)
  ret ptr %r
}
'''
    return mod
def lower_main(v):
    return lower_module('',None)+f'''define i64 @main() {{
entry:
  %p = inttoptr i64 {v} to ptr
  %r = call ptr @alias_lower2(ptr %p)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}}
'''
def digit_main(d):
    return digit_module('')+f'''define i64 @main() {{
entry:
  %p = inttoptr i64 {d} to ptr
  %r = call ptr @alias_digit(ptr %p)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}}
'''
def length_main(x):
    return length_module('')+f'''define i64 @main() {{
entry:
  %slot = alloca ptr
  %val = inttoptr i64 {x} to ptr
  store ptr %val, ptr %slot
  %r = call ptr @alias_length(ptr %slot)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}}
'''

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0051')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','tools/run_lean_alias_typecheck_0049.py','tools/run_lean_decl_alias_frames_0050.py','tools/run_lean_decl_alias_link_0051.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','patches/lean_nano_llvm_alias_types_0047.patch','patches/lean_nano_llvm_alias_typecheck_0049.patch','patches/lean_nano_llvm_decl_alias_0050.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt','out/lean_alias_types_frame_0047_report.txt','out/lean_external_tag_0048_report.txt','out/lean_alias_typecheck_0049_report.txt','out/lean_decl_alias_frames_0050_report.txt','out/lean_decl_alias_link_0051_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0052.sh').exists() and (ROOT/'00-prereg-0052.sha256').exists() and (ROOT/'00-prereg-0052.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0052.sh')
    # vendors
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={name:th(tree_files(path)) for name,path in [('unpatched',VENDOR),('v0044',VENDOR44),('v0045',VENDOR45),('v0046',VENDOR46),('v0047',VENDOR47),('v0049',VENDOR49),('v0050',VENDOR50),('v0052',VENDOR52)]}
    base_h={name:th(tree_files(BASE/'vendor'/rel)) for name,rel in [('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),('v0050','lean-nano-llvm-alias-0050')]}
    v52_files=tree_files(VENDOR52); diff52=sorted(k for k in set(ref_files)|set(v52_files) if ref_files.get(k)!=v52_files.get(k))
    run_differs_v50=v52_files.get('LeanNanoLlvm/Run.lean')!=tree_files(VENDOR50).get('LeanNanoLlvm/Run.lean')
    module_same_v50=v52_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==tree_files(VENDOR50).get('LeanNanoLlvm/AST/Parser/Module.lean')
    patch=ROOT/'patches/lean_nano_llvm_explicit_alias_0052.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR52,timeout=900)
    exe=VENDOR52/'.lake/build/bin/lean-nano-llvm'
    # explicit alias parser script
    parse_file=LEAN/'ParseExplicitAlias0052.lean'; parse_file.write_text(PARSE_SCRIPT)
    pr=run([TOOLCHAIN/'lake','env','lean',str(parse_file)],cwd=VENDOR52,timeout=600)
    pout=(pr['stdout']+pr['stderr']).strip(); (OUT/'lean_explicit_alias_parse_0052.log').write_text(pout+'\n')
    expl_line=next((l for l in pout.splitlines() if 'EXPLICIT_ALIAS_DEFS' in l),None)
    # actual function extraction & rename
    allf=extract_functions(NOALIAS.read_text())
    specs=[('lower','@"m_lower-cell->long.code"','@ext_lower'),
           ('digit','@"m_digit->char.code"','@ext_digit'),
           ('length','@m_array-length.code','@ext_length')]
    impls={}; rename_info={}
    for label,old,new in specs:
        orig=allf[old]
        renamed,body_ok=rename_func(orig,old,new)
        impls[label]=renamed
        orig_lines=orig.splitlines(); new_lines=renamed.splitlines()
        body_equal=orig_lines[1:]==new_lines[1:]
        rename_info[label]={'original_symbol':old,'new_symbol':new,'original_sha256':hashlib.sha256(orig.encode()).hexdigest(),'renamed_sha256':hashlib.sha256(renamed.encode()).hexdigest(),'body_lines_equal':body_equal,'orig_lines':len(orig_lines)}
    # cases
    case_dir=LEAN/'decl_alias_actual_0052'; case_dir.mkdir(parents=True,exist_ok=True)
    results={}; files={}; passed=0; total=0
    cases=[]
    for v,exp in [(0,1),(5,11),(7,15),(100,201)]: cases.append(('lower',f'lower_{v}',v,exp))
    for d,exp in [(0,48),(9,57),(10,97),(35,122)]: cases.append(('digit',f'digit_{d}',d,exp))
    for x,exp in [(84,42),(85,42)]: cases.append(('length',f'length_{x}',x,exp))
    for label,cid,arg,exp in cases:
        total+=1
        if label=='lower': mod=lower_module(impls['lower'],None)+f'''define i64 @main() {{
entry:
  %p = inttoptr i64 {arg} to ptr
  %r = call ptr @alias_lower2(ptr %p)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}}
'''
        elif label=='digit': mod=digit_module(impls['digit'])+f'''define i64 @main() {{
entry:
  %p = inttoptr i64 {arg} to ptr
  %r = call ptr @alias_digit(ptr %p)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}}
'''
        else: mod=length_module(impls['length'])+f'''define i64 @main() {{
entry:
  %slot = alloca ptr
  %val = inttoptr i64 {arg} to ptr
  store ptr %val, ptr %slot
  %r = call ptr @alias_length(ptr %slot)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}}
'''
        p=case_dir/f'{cid}.ll'; p.write_text(mod)
        files[cid]={'path':f'lean/decl_alias_actual_0052/{cid}.ll','sha256':sha(p),'label':label,'arg':arg,'expected':exp}
        r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR52,timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); expected=f'OK: i64 {exp}'
        ok=(r['returncode']==0 and outtxt==expected)
        if ok: passed+=1
        results[cid]={'label':label,'arg':arg,'expected':exp,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # combined driver
    combo='declare ptr @ext_lower(ptr)\n@alias_lower = alias ptr (ptr), ptr @ext_lower\n@alias_lower2 = alias ptr (ptr), ptr @alias_lower\n'
    combo+='declare ptr @ext_digit(ptr)\n@alias_digit = alias ptr (ptr), ptr @ext_digit\n'
    combo+='declare ptr @ext_length(ptr)\n@alias_length = alias ptr (ptr), ptr @ext_length\n'
    combo+=impls['lower']+impls['digit']+impls['length']
    combo+='''define ptr @alias_lower(ptr %a0) {
entry:
  %r = call ptr @ext_lower(ptr %a0)
  ret ptr %r
}
define ptr @alias_lower2(ptr %a0) {
entry:
  %r = call ptr @alias_lower(ptr %a0)
  ret ptr %r
}
define ptr @alias_digit(ptr %a0) {
entry:
  %r = call ptr @ext_digit(ptr %a0)
  ret ptr %r
}
define ptr @alias_length(ptr %a0) {
entry:
  %r = call ptr @ext_length(ptr %a0)
  ret ptr %r
}
define i64 @main() {
entry:
  %p5 = inttoptr i64 5 to ptr
  %r1 = call ptr @alias_lower2(ptr %p5)
  %v1 = ptrtoint ptr %r1 to i64
  %p10 = inttoptr i64 10 to ptr
  %r2 = call ptr @alias_digit(ptr %p10)
  %v2 = ptrtoint ptr %r2 to i64
  %slot = alloca ptr
  %v84 = inttoptr i64 84 to ptr
  store ptr %v84, ptr %slot
  %r3 = call ptr @alias_length(ptr %slot)
  %v3 = ptrtoint ptr %r3 to i64
  %w1 = mul i64 %v1, 10000
  %w2 = mul i64 %v2, 100
  %s1 = add i64 %w1, %w2
  %sum = add i64 %s1, %v3
  ret i64 %sum
}
'''
    combo_path=OUT/'maru_decl_alias_actual_driver_0052.ll'; combo_path.write_text(combo)
    comb=run([exe,'run','--deterministic',str(combo_path)],cwd=VENDOR52,timeout=120)
    comb_out=(comb['stdout']+comb['stderr']).strip(); comb_ok=(comb['returncode']==0 and comb_out=='OK: i64 119742')
    summary={'version':'maru_v0.0052','gate':'G-MARU-LEAN-DECL-ALIAS-ACTUAL-0052',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'tree_hashes':vh,'base_tree_hashes':base_h,'v52_diff_files':diff52,'module_same_as_v50':module_same_v50,'run_differs_from_v50':run_differs_v50,
        'patch_path':'patches/lean_nano_llvm_explicit_alias_0052.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'explicit_alias':{'lean_file':'lean/ParseExplicitAlias0052.lean','sha256':sha(parse_file),'returncode':pr['returncode'],'line':expl_line},
      'actual_functions':rename_info,
      'cases':{'count':total,'pass':passed,'results':results,'files':files},
      'combined_driver':{'path':'out/maru_decl_alias_actual_driver_0052.ll','sha256':sha(combo_path),'returncode':comb['returncode'],'output':comb_out[:200],'expected':'OK: i64 119742','pass':comb_ok},
      'lean_cli_executions':total+1,'elapsed_s':None}
    out_path=OUT/'lean_decl_alias_actual_0052.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN52 toolchain',summary['toolchain']['lean_version'],'v52 diff',diff52,'build',build['returncode'])
    print('LEAN52 explicit',expl_line)
    print('LEAN52 actual funcs', {k:v['body_lines_equal'] for k,v in rename_info.items()})
    print('LEAN52 cases',passed,'/',total,'combined',comb_out)
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and vh['v0044']==base_h['v0044'] and vh['v0045']==base_h['v0045'] and vh['v0046']==base_h['v0046'] and vh['v0047']==base_h['v0047'] and vh['v0049']==base_h['v0049'] and vh['v0050']==base_h['v0050'])
    checks['v52_diff_module_and_run']=diff52==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_same_v50 and run_differs_v50
    checks['explicit_patch_saved']=patch.exists() and patch.stat().st_size>0 and 'hasExplicitDef' in patch.read_text() and 'hasExplicitDecl' in patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v52_build_ok']=build['returncode']==0 and exe.exists()
    checks['explicit_alias_def_count_1']=pr['returncode']==0 and expl_line is not None and 'alias_ext_count=1' in expl_line and 'total_defs=1' in expl_line
    checks['actual_bodies_verbatim_after_rename']=len(rename_info)==3 and all(v['body_lines_equal'] and v['orig_lines']>2 for v in rename_info.values())
    checks['cases_10_of_10']=total==10 and passed==10 and all(r['pass'] and r['returncode']==0 and r['output']==f"OK: i64 {r['expected']}" for r in results.values())
    checks['combined_driver_119742']=comb_ok and comb_out=='OK: i64 119742'
    checks['lean_executions_11']=summary['lean_cli_executions']==11
    report_lines=[
      '# maru_v0.0052 — declaration-alias linking to actual Maru implementations (verbatim-renamed) + explicit alias respect',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044-v0051 untouched; v52 diff {diff52}; build RC {build['returncode']}",
      f"- explicit alias respect: `{expl_line}`",
      f"- actual implementations renamed verbatim body: { {k:(v['original_symbol']+'->'+v['new_symbol'],v['body_lines_equal']) for k,v in rename_info.items()} }",
      f"- cases: {passed}/{total} exact: lower {{0,5,7,100}}->{{1,11,15,201}}, digit {{0,9,10,35}}->{{48,57,97,122}}, length {{84,85}}->{{42,42}}",
      f"- combined driver: `{comb_out}` expected `OK: i64 119742`; total Lean CLI executions {summary['lean_cli_executions']}",
      '- scope: actual function bodies executed behind declaration aliases via explicit forwarding definitions; explicit alias definitions preserved and not duplicated by alias materialization.',
    ]
    report=OUT/'lean_decl_alias_actual_0052_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0052','gate':'G-MARU-LEAN-DECL-ALIAS-ACTUAL-0052',
      'runner':{'path':'tools/run_lean_decl_alias_actual_0052.py','sha256':sha(ROOT/'tools/run_lean_decl_alias_actual_0052.py')},
      'patch':{'path':'patches/lean_nano_llvm_explicit_alias_0052.patch','sha256':sha(patch)},
      'parse_file':{'path':'lean/ParseExplicitAlias0052.lean','sha256':sha(parse_file)},
      'combined_driver':{'path':'out/maru_decl_alias_actual_driver_0052.ll','sha256':sha(combo_path)},
      'case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0052.sh','sha256':sha(ROOT/'00-prereg-0052.sh')},
      'frozen_base':'/research/maru_v0.0051'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_decl_alias_actual_0052_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_decl_alias_actual_0052.py'),
      manifest['patch']['sha256']==sha(patch),manifest['parse_file']['sha256']==sha(parse_file),
      manifest['combined_driver']['sha256']==sha(combo_path),
      all(manifest['case_files'][k]['sha256']==sha(ROOT/'lean/decl_alias_actual_0052'/f'{k}.ll') for k in files),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0052.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_decl_alias_link_0051.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0051_includes_v0036_to_v0050']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0051_gate']=r.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py'),('v0048','tools/run_lean_external_tag_0048.py'),('v0049','tools/run_lean_alias_typecheck_0049.py'),('v0050','tools/run_lean_decl_alias_frames_0050.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0052','gate':'G-MARU-LEAN-DECL-ALIAS-ACTUAL-0052','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_decl_alias_actual_0052_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU52 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-DECL-ALIAS-ACTUAL-0052','PASS' if ok else 'FAIL')
    if ok: print('V0052-MARU-LEAN-DECL-ALIAS-ACTUAL-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
