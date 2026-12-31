#!/usr/bin/env python3
"""maru_v0.0053 — vendor-side automatic declaration-alias forwarding
definitions (no explicit forwarder lowering) + stub/actual implementation runs."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
VENDOR47=ROOT/'vendor/lean-nano-llvm-alias-0047'; VENDOR49=ROOT/'vendor/lean-nano-llvm-alias-0049'
VENDOR50=ROOT/'vendor/lean-nano-llvm-alias-0050'; VENDOR52=ROOT/'vendor/lean-nano-llvm-alias-0052'
VENDOR53=ROOT/'vendor/lean-nano-llvm-alias-0053'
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
  let s := "declare ptr @ext(ptr)\\n@alias_ext = alias ptr (ptr), ptr @ext\\n@alias_ext2 = alias ptr (ptr), ptr @alias_ext\\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let top := LeanNanoLlvm.Run.augmentAliases pm
      let defNames := top.entities.filterMap fun e =>
        match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some (LeanNanoLlvm.AST.RawId.toString d.prototype.name)
        | _ => none
      IO.println s!"AUTO_FORWARD_DEFS defs={defNames.length} names={String.intercalate "," defNames} alias_ext={defNames.contains "alias_ext"} alias_ext2={defNames.contains "alias_ext2"}"
  | .error e => IO.println s!"PARSE_ERR {e}"
'''
def rename_func(func_text, old_sym, new_sym):
    lines=func_text.splitlines(); header=lines[0]
    if old_sym not in header: return None
    new_header=header.replace(old_sym,new_sym,1)
    return '\n'.join([new_header]+lines[1:])+'\n'

def stub_module(k):
    return f'''declare ptr @ext(ptr)
@alias_ext = alias ptr (ptr), ptr @ext
@alias_ext2 = alias ptr (ptr), ptr @alias_ext
define ptr @ext(ptr %x) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
define i64 @main() {{
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_ext2(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}}
'''
def actual_module(decl_sym, aliases, impl_text, main_body):
    return 'declare ptr @'+decl_sym+'(ptr)\n'+aliases+impl_text+'define i64 @main() {\nentry:\n'+main_body+'}\n'

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0052')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','tools/run_lean_alias_typecheck_0049.py','tools/run_lean_decl_alias_frames_0050.py','tools/run_lean_decl_alias_link_0051.py','tools/run_lean_decl_alias_actual_0052.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','patches/lean_nano_llvm_alias_types_0047.patch','patches/lean_nano_llvm_alias_typecheck_0049.patch','patches/lean_nano_llvm_decl_alias_0050.patch','patches/lean_nano_llvm_explicit_alias_0052.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt','out/lean_alias_types_frame_0047_report.txt','out/lean_external_tag_0048_report.txt','out/lean_alias_typecheck_0049_report.txt','out/lean_decl_alias_frames_0050_report.txt','out/lean_decl_alias_link_0051_report.txt','out/lean_decl_alias_actual_0052_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0053.sh').exists() and (ROOT/'00-prereg-0053.sha256').exists() and (ROOT/'00-prereg-0053.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0053.sh')
    # vendors
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={name:th(tree_files(path)) for name,path in [('unpatched',VENDOR),('v0044',VENDOR44),('v0045',VENDOR45),('v0046',VENDOR46),('v0047',VENDOR47),('v0049',VENDOR49),('v0050',VENDOR50),('v0052',VENDOR52),('v0053',VENDOR53)]}
    base_h={name:th(tree_files(BASE/'vendor'/rel)) for name,rel in [('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),('v0050','lean-nano-llvm-alias-0050'),('v0052','lean-nano-llvm-alias-0052')]}
    v53_files=tree_files(VENDOR53); diff53=sorted(k for k in set(ref_files)|set(v53_files) if ref_files.get(k)!=v53_files.get(k))
    run_differs_v52=v53_files.get('LeanNanoLlvm/Run.lean')!=tree_files(VENDOR52).get('LeanNanoLlvm/Run.lean')
    module_same_v52=v53_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==tree_files(VENDOR52).get('LeanNanoLlvm/AST/Parser/Module.lean')
    patch=ROOT/'patches/lean_nano_llvm_auto_forwarder_0053.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR53,timeout=900)
    exe=VENDOR53/'.lake/build/bin/lean-nano-llvm'
    # parser auto forwarder
    parse_file=LEAN/'ParseAutoForwarder0053.lean'; parse_file.write_text(PARSE_SCRIPT)
    pr=run([TOOLCHAIN/'lake','env','lean',str(parse_file)],cwd=VENDOR53,timeout=600)
    pout=(pr['stdout']+pr['stderr']).strip(); (OUT/'lean_auto_forwarder_parse_0053.log').write_text(pout+'\n')
    af_line=next((l for l in pout.splitlines() if 'AUTO_FORWARD_DEFS' in l),None)
    # extraction actual functions
    allf=extract_functions(NOALIAS.read_text())
    impls={
      'lower':rename_func(allf['@"m_lower-cell->long.code"'],'@"m_lower-cell->long.code"','@ext_lower'),
      'digit':rename_func(allf['@"m_digit->char.code"'],'@"m_digit->char.code"','@ext_digit'),
      'length':rename_func(allf['@m_array-length.code'],'@m_array-length.code','@ext_length'),
    }
    case_dir=LEAN/'auto_forwarder_0053'; case_dir.mkdir(parents=True,exist_ok=True)
    files={}; results={}; passed=0; total=0
    # stub cases
    for k in (0,1,7,42):
        cid=f'stub_k{k}'; mod=stub_module(k)
        p=case_dir/f'{cid}.ll'; p.write_text(mod); files[cid]={'path':f'lean/auto_forwarder_0053/{cid}.ll','sha256':sha(p),'expected':k,'kind':'stub'}
        r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR53,timeout=120); outtxt=(r['stdout']+r['stderr']).strip(); exp=f'OK: i64 {k}'
        ok=(r['returncode']==0 and outtxt==exp); passed+=ok; total+=1; results[cid]={'expected':k,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # actual lower cases
    for v,ev in [(0,1),(5,11),(7,15),(100,201)]:
        cid=f'lower_{v}'
        mod='declare ptr @ext_lower(ptr)\n@alias_lower = alias ptr (ptr), ptr @ext_lower\n@alias_lower2 = alias ptr (ptr), ptr @alias_lower\n'+impls['lower']+f'''define i64 @main() {{
entry:
  %p = inttoptr i64 {v} to ptr
  %r = call ptr @alias_lower2(ptr %p)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}}
'''
        p=case_dir/f'{cid}.ll'; p.write_text(mod); files[cid]={'path':f'lean/auto_forwarder_0053/{cid}.ll','sha256':sha(p),'expected':ev,'kind':'actual_lower'}
        r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR53,timeout=120); outtxt=(r['stdout']+r['stderr']).strip(); exp=f'OK: i64 {ev}'
        ok=(r['returncode']==0 and outtxt==exp); passed+=ok; total+=1; results[cid]={'expected':ev,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # actual digit cases
    for d,ev in [(0,48),(10,97),(35,122)]:
        cid=f'digit_{d}'
        mod='declare ptr @ext_digit(ptr)\n@alias_digit = alias ptr (ptr), ptr @ext_digit\n'+impls['digit']+f'''define i64 @main() {{
entry:
  %p = inttoptr i64 {d} to ptr
  %r = call ptr @alias_digit(ptr %p)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}}
'''
        p=case_dir/f'{cid}.ll'; p.write_text(mod); files[cid]={'path':f'lean/auto_forwarder_0053/{cid}.ll','sha256':sha(p),'expected':ev,'kind':'actual_digit'}
        r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR53,timeout=120); outtxt=(r['stdout']+r['stderr']).strip(); exp=f'OK: i64 {ev}'
        ok=(r['returncode']==0 and outtxt==exp); passed+=ok; total+=1; results[cid]={'expected':ev,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # actual length case
    cid='length_84'; ev=42
    mod='declare ptr @ext_length(ptr)\n@alias_length = alias ptr (ptr), ptr @ext_length\n'+impls['length']+'''define i64 @main() {
entry:
  %slot = alloca ptr
  %val = inttoptr i64 84 to ptr
  store ptr %val, ptr %slot
  %r = call ptr @alias_length(ptr %slot)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}
'''
    p=case_dir/f'{cid}.ll'; p.write_text(mod); files[cid]={'path':f'lean/auto_forwarder_0053/{cid}.ll','sha256':sha(p),'expected':ev,'kind':'actual_length'}
    r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR53,timeout=120); outtxt=(r['stdout']+r['stderr']).strip(); exp=f'OK: i64 {ev}'
    ok=(r['returncode']==0 and outtxt==exp); passed+=ok; total+=1; results[cid]={'expected':ev,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # negative unimplemented
    neg_path=LEAN/'auto_forwarder_unimplemented_0053.ll'
    neg_path.write_text('''declare ptr @ext(ptr)
@alias_ext = alias ptr (ptr), ptr @ext
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_ext(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
''')
    nr=run([exe,'run','--deterministic',str(neg_path)],cwd=VENDOR53,timeout=120); nout=(nr['stdout']+nr['stderr']).strip()
    neg_rejected=(nr['returncode']==2 and 'STATIC_ERROR' in nout and 'undefined external function @ext' in nout)
    # combined driver
    combo='declare ptr @ext_lower(ptr)\n@alias_lower = alias ptr (ptr), ptr @ext_lower\n@alias_lower2 = alias ptr (ptr), ptr @alias_lower\n'
    combo+='declare ptr @ext_digit(ptr)\n@alias_digit = alias ptr (ptr), ptr @ext_digit\n'
    combo+='declare ptr @ext_length(ptr)\n@alias_length = alias ptr (ptr), ptr @ext_length\n'
    combo+=impls['lower']+impls['digit']+impls['length']
    combo+='''define i64 @main() {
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
    combo_path=OUT/'maru_auto_forwarder_driver_0053.ll'; combo_path.write_text(combo)
    comb=run([exe,'run','--deterministic',str(combo_path)],cwd=VENDOR53,timeout=120); comb_out=(comb['stdout']+comb['stderr']).strip(); comb_ok=(comb['returncode']==0 and comb_out=='OK: i64 119742')
    summary={'version':'maru_v0.0053','gate':'G-MARU-LEAN-AUTO-FORWARDER-0053',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'tree_hashes':vh,'base_tree_hashes':base_h,'v53_diff_files':diff53,'module_same_as_v52':module_same_v52,'run_differs_from_v52':run_differs_v52,
        'patch_path':'patches/lean_nano_llvm_auto_forwarder_0053.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'auto_forwarder':{'lean_file':'lean/ParseAutoForwarder0053.lean','sha256':sha(parse_file),'returncode':pr['returncode'],'line':af_line},
      'cases':{'count':total,'pass':passed,'results':results,'files':files,'explicit_forwarding_defs_present':False},
      'unimplemented':{'module':'lean/auto_forwarder_unimplemented_0053.ll','sha256':sha(neg_path),'returncode':nr['returncode'],'output':nout[:300],'rejected':neg_rejected},
      'combined_driver':{'path':'out/maru_auto_forwarder_driver_0053.ll','sha256':sha(combo_path),'returncode':comb['returncode'],'output':comb_out[:200],'expected':'OK: i64 119742','pass':comb_ok},
      'lean_cli_executions':total+1+1,'elapsed_s':None}
    out_path=OUT/'lean_auto_forwarder_0053.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN53 toolchain',summary['toolchain']['lean_version'],'v53 diff',diff53,'build',build['returncode'])
    print('LEAN53 auto forwarder',af_line)
    print('LEAN53 cases',passed,'/',total,'negative',nr['returncode'],nout,'combined',comb_out)
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and vh['v0044']==base_h['v0044'] and vh['v0045']==base_h['v0045'] and vh['v0046']==base_h['v0046'] and vh['v0047']==base_h['v0047'] and vh['v0049']==base_h['v0049'] and vh['v0050']==base_h['v0050'] and vh['v0052']==base_h['v0052'])
    checks['v53_diff_module_and_run']=diff53==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_same_v52 and run_differs_v52
    checks['auto_forwarder_patch_saved']=patch.exists() and patch.stat().st_size>0 and 'mkForwardDef' in patch.read_text() and 'Instruction.call' in patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v53_build_ok']=build['returncode']==0 and exe.exists()
    checks['auto_forwarder_defs_2']=pr['returncode']==0 and af_line is not None and 'defs=2' in af_line and 'alias_ext=true' in af_line and 'alias_ext2=true' in af_line
    checks['cases_12_of_12']=total==12 and passed==12 and all(r['pass'] and r['returncode']==0 and r['output']==f"OK: i64 {r['expected']}" for r in results.values())
    checks['stub_4_lower_4_digit_3_length_1']=(len([k for k in files if k.startswith('stub_')])==4 and len([k for k in files if k.startswith('lower_')])==4 and len([k for k in files if k.startswith('digit_')])==3 and len([k for k in files if k.startswith('length_')])==1)
    checks['unimplemented_rejected']=neg_rejected
    checks['combined_driver_119742']=comb_ok and comb_out=='OK: i64 119742'
    checks['lean_executions_14']=summary['lean_cli_executions']==14
    report_lines=[
      '# maru_v0.0053 — vendor automatic forwarding definitions for declaration aliases',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044-v0052 untouched; v53 diff {diff53}; build RC {build['returncode']}; patch `patches/lean_nano_llvm_auto_forwarder_0053.patch`",
      f"- auto forwarder parser: {af_line}",
      f"- cases: {passed}/{total} exact (stub 4, actual lower 4, actual digit 3, actual length 1) with NO explicit forwarding definitions in modules",
      f"- unimplemented: RC {nr['returncode']} `{nout}`",
      f"- combined driver: `{comb_out}` expected `OK: i64 119742`; total Lean CLI executions {summary['lean_cli_executions']}",
      '- scope: vendor augmentAliases now constructs forwarding Definition AST for declaration aliases automatically; explicit alias respect retained; forwarding body calls resolved target declaration/definition.',
    ]
    report=OUT/'lean_auto_forwarder_0053_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0053','gate':'G-MARU-LEAN-AUTO-FORWARDER-0053',
      'runner':{'path':'tools/run_lean_auto_forwarder_0053.py','sha256':sha(ROOT/'tools/run_lean_auto_forwarder_0053.py')},
      'patch':{'path':'patches/lean_nano_llvm_auto_forwarder_0053.patch','sha256':sha(patch)},
      'parse_file':{'path':'lean/ParseAutoForwarder0053.lean','sha256':sha(parse_file)},
      'unimplemented_module':{'path':'lean/auto_forwarder_unimplemented_0053.ll','sha256':sha(neg_path)},
      'combined_driver':{'path':'out/maru_auto_forwarder_driver_0053.ll','sha256':sha(combo_path)},
      'case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0053.sh','sha256':sha(ROOT/'00-prereg-0053.sh')},
      'frozen_base':'/research/maru_v0.0052'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_auto_forwarder_0053_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_auto_forwarder_0053.py'),
      manifest['patch']['sha256']==sha(patch),manifest['parse_file']['sha256']==sha(parse_file),
      manifest['unimplemented_module']['sha256']==sha(neg_path),manifest['combined_driver']['sha256']==sha(combo_path),
      all(manifest['case_files'][k]['sha256']==sha(ROOT/'lean/auto_forwarder_0053'/f'{k}.ll') for k in files),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0053.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_decl_alias_actual_0052.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0052_includes_v0036_to_v0051']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0052_gate']=r.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py'),('v0048','tools/run_lean_external_tag_0048.py'),('v0049','tools/run_lean_alias_typecheck_0049.py'),('v0050','tools/run_lean_decl_alias_frames_0050.py'),('v0051','tools/run_lean_decl_alias_link_0051.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0053','gate':'G-MARU-LEAN-AUTO-FORWARDER-0053','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_auto_forwarder_0053_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU53 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-AUTO-FORWARDER-0053','PASS' if ok else 'FAIL')
    if ok: print('V0053-MARU-LEAN-AUTO-FORWARDER-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
