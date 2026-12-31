#!/usr/bin/env python3
"""maru_v0.0047 — alias type/signature compatibility + global/external frame
actual-function probes + bounded external memory-write frame model."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
VENDOR47=ROOT/'vendor/lean-nano-llvm-alias-0047'
REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
FULL_NORM=OUT/'maru_socket_normalized_0039.ll'; NOALIAS=OUT/'maru_socket_normalized_0039_noalias_0042.ll'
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

FUNC_FLUSH='@"m_platform/flush-streams.code"'
FUNC_FILE_CLOSE='@m_file-close.code'
FUNC_SOCK_CLOSE='@m_sock-close.code'
FUNC_DIAG='@"m_platform/diag-print-char.code"'

def stub_file_close(k):
    return f'''define ptr @maru_inlineasm_68(ptr %a, ptr %b) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
def stub_sock_close(k):
    return f'''define ptr @maru_inlineasm_79(ptr %a, ptr %b) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
def stub_diag_write(w):
    return f'''define ptr @maru_inlineasm_0(ptr %a, ptr %b, ptr %c, ptr %d) {{
entry:
  %v = inttoptr i64 {w} to ptr
  store ptr %v, ptr %c
  ret ptr %v
}}
'''
def wrapper_close(fncall):
    return f'''define i64 @main() {{
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr {fncall}
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}}
'''
def wrapper_diag():
    return '''define i64 @main() {
entry:
  %p = inttoptr i64 77 to ptr
  %r = call ptr @"m_platform/diag-print-char.code"(ptr %p)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''

PARSE_LEAN='''import LeanNanoLlvm.AST.Parser
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s ← IO.FS.readFile "__NORM_PATH__"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let defs := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some d.prototype.name
        | _ => none
      let decls := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.declaration d => some d.name
        | _ => none
      let globs := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.global g => some g.name
        | _ => none
      let als := pm.aliasRecords.map fun (a,b) => (LeanNanoLlvm.AST.RawId.toString a, LeanNanoLlvm.AST.RawId.toString b)
      let pairStr := String.intercalate "," (als.map fun (a,b) => a ++ ":" ++ b)
      IO.println s!"FULL_PARSE_OK entities={pm.topLevel.entities.length} definitions={defs.length} declarations={decls.length} globals={globs.length} aliases={pm.aliasRecords.length} alias_types={pm.aliasTypes.length} tokens={pm.tokens.size} alias_pairs={pairStr}"
      let defs2 : List (RawId × LlvmType) := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d => some (d.prototype.name, d.prototype.type)
        | _ => none
      let rows := pm.aliasTypes.map fun (a, ty) =>
        match pm.aliasRecords.find? (fun (p : RawId × RawId) => p.1 == a) with
        | some (_, tgt) =>
          match defs2.find? (fun (p : RawId × LlvmType) => p.1 == tgt) with
          | some (_, tty) => (a, tgt, ty == tty)
          | none => (a, tgt, false)
        | none => (a, a, false)
      let sigOk := rows.all fun (r : RawId × RawId × Bool) => r.2.2
      let conns := rows.map fun (r : RawId × RawId × Bool) =>
        LeanNanoLlvm.AST.RawId.toString r.1 ++ ":" ++ LeanNanoLlvm.AST.RawId.toString r.2.1 ++ ":" ++ toString r.2.2
      IO.println s!"ALIAS_SIG sig_ok={sigOk} details={String.intercalate "," conns}"
  | .error e => IO.println s!"FULL_PARSE_ERR {e}"
'''

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0046')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0047.sh').exists() and (ROOT/'00-prereg-0047.sha256').exists() and (ROOT/'00-prereg-0047.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0047.sh')
    ref_files=tree_files(REFERENCE); unpatched_files=tree_files(VENDOR); v44_files=tree_files(VENDOR44); v45_files=tree_files(VENDOR45); v46_files=tree_files(VENDOR46); v47_files=tree_files(VENDOR47)
    ref_hash=th(ref_files); unpatched_hash=th(unpatched_files); v44_hash=th(v44_files); v45_hash=th(v45_files); v46_hash=th(v46_files); v47_hash=th(v47_files)
    diff47=sorted(k for k in set(ref_files)|set(v47_files) if ref_files.get(k)!=v47_files.get(k))
    module_differs_v46=v47_files.get('LeanNanoLlvm/AST/Parser/Module.lean')!=v46_files.get('LeanNanoLlvm/AST/Parser/Module.lean')
    run_same_v46=v47_files.get('LeanNanoLlvm/Run.lean')==v46_files.get('LeanNanoLlvm/Run.lean')
    type_patch=ROOT/'patches/lean_nano_llvm_alias_types_0047.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR47,timeout=900)
    exe=VENDOR47/'.lake/build/bin/lean-nano-llvm'
    # parser+alias type check
    parse_file=LEAN/'ParseAliasTypes0047.lean'; parse_file.write_text(PARSE_LEAN.replace('__NORM_PATH__',str(FULL_NORM)))
    pr=run([TOOLCHAIN/'lake','env','lean',str(parse_file)],cwd=VENDOR47,timeout=600)
    pout=(pr['stdout']+pr['stderr']).strip(); (OUT/'lean_alias_types_parse_0047.log').write_text(pout+'\n')
    parse_line=next((l for l in pout.splitlines() if 'FULL_PARSE_OK' in l),None)
    sig_line=next((l for l in pout.splitlines() if 'ALIAS_SIG' in l),None)
    def pkv(k):
        if not parse_line: return None
        m=re.search(rf'{k}=([^\s]+)',parse_line); return m.group(1) if m else None
    parse_stats={k:pkv(k) for k in ('entities','definitions','declarations','globals','aliases','alias_types','tokens','alias_pairs')}
    # alias chain tests
    noalias_text=NOALIAS.read_text(); all_funcs=extract_functions(noalias_text)
    base_fn=all_funcs[FUNC_FLUSH]
    aliases='@alias_base = alias ptr (), ptr @"m_platform/flush-streams.code"\n@alias_mid = alias ptr (), ptr @alias_base\n'
    entry_module=base_fn+'\n'+aliases+'@main = alias ptr (), ptr @alias_mid\n'
    call_module=base_fn+'\n'+aliases+'define ptr @call_alias() {\nentry:\n  %r = call ptr @alias_mid()\n  ret ptr %r\n}\n'
    entry_path=LEAN/'alias_chain_entry_0047.ll'; entry_path.write_text(entry_module)
    call_path=LEAN/'alias_chain_call_0047.ll'; call_path.write_text(call_module)
    er=run([exe,'run','--deterministic','--entry','main',str(entry_path)],cwd=VENDOR47,timeout=120)
    eout=(er['stdout']+er['stderr']).strip(); e_expected='OK: ptr(as=0) 0x0'; e_ok=(er['returncode']==0 and eout==e_expected)
    cr=run([exe,'run','--deterministic','--entry','call_alias',str(call_path)],cwd=VENDOR47,timeout=120)
    cout=(cr['stdout']+cr['stderr']).strip(); c_expected='OK: ptr(as=0) 0x0'; c_ok=(cr['returncode']==0 and cout==c_expected)
    # global+external cases
    gl_dir=LEAN/'env_global_ext_0047'; gl_dir.mkdir(parents=True,exist_ok=True)
    gl_cases=[]; gl_results={}; gl_files={}; gl_pass=0
    for cid,fnkey,stub_fn,exp in [
      ('file_close_k0',FUNC_FILE_CLOSE,stub_file_close(0),777),
      ('file_close_k1',FUNC_FILE_CLOSE,stub_file_close(1),0),
      ('file_close_k7',FUNC_FILE_CLOSE,stub_file_close(7),0),
      ('sock_close_k0',FUNC_SOCK_CLOSE,stub_sock_close(0),777),
      ('sock_close_k1',FUNC_SOCK_CLOSE,stub_sock_close(1),0)]:
        gl_cases.append((cid,fnkey,exp))
        sig='ptr %fd'
        module='@"m_symbol/true" = global i64 777\n'+all_funcs[fnkey]+'\n'+stub_fn+'\n'+wrapper_close('@'+fnkey.lstrip('@')+'(ptr %z)')
        p=gl_dir/f'{cid}.ll'; p.write_text(module)
        gl_files[cid]={'path':f'lean/env_global_ext_0047/{cid}.ll','sha256':sha(p),'function':fnkey,'expected':exp}
        r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR47,timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); expected=f'OK: i64 {exp}'
        ok=(r['returncode']==0 and outtxt==expected)
        if ok: gl_pass+=1
        gl_results[cid]={'function':fnkey,'expected':exp,'expected_line':expected,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # memory write domain
    mem_dir=LEAN/'env_mem_write_domain_0047'; mem_dir.mkdir(parents=True,exist_ok=True)
    mem_cases=[]; mem_results={}; mem_files={}; mem_pass=0
    for w in (0,1,7,255,555,999):
        cid=f'diag_write_{w}'; mem_cases.append(cid)
        module=all_funcs[FUNC_DIAG]+'\n'+stub_diag_write(w)+'\n'+wrapper_diag()
        p=mem_dir/f'{cid}.ll'; p.write_text(module)
        mem_files[cid]={'path':f'lean/env_mem_write_domain_0047/{cid}.ll','sha256':sha(p),'function':FUNC_DIAG,'write_value':w,'expected':w}
        r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR47,timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); expected=f'OK: i64 {w}'
        ok=(r['returncode']==0 and outtxt==expected)
        if ok: mem_pass+=1
        mem_results[cid]={'write_value':w,'expected':w,'expected_line':expected,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # combined driver
    combo='@"m_symbol/true" = global i64 777\n'
    combo+=all_funcs[FUNC_FILE_CLOSE]+all_funcs[FUNC_SOCK_CLOSE]+all_funcs[FUNC_DIAG]
    combo+=stub_file_close(0)+stub_sock_close(1)+stub_diag_write(555)
    combo+='''define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %p77 = inttoptr i64 77 to ptr
  %r1 = call ptr @m_file-close.code(ptr %z)
  %v1 = ptrtoint ptr %r1 to i64
  %r2 = call ptr @m_sock-close.code(ptr %z)
  %v2 = ptrtoint ptr %r2 to i64
  %r3 = call ptr @"m_platform/diag-print-char.code"(ptr %p77)
  %v3 = ptrtoint ptr %r3 to i64
  %w1 = mul i64 %v1, 1000
  %w2 = mul i64 %v2, 100
  %s1 = add i64 %w1, %w2
  %sum = add i64 %s1, %v3
  ret i64 %sum
}
'''
    combo_path=OUT/'maru_global_ext_mem_driver_0047.ll'; combo_path.write_text(combo)
    comb=run([exe,'run','--deterministic',str(combo_path)],cwd=VENDOR47,timeout=120)
    comb_out=(comb['stdout']+comb['stderr']).strip(); comb_expected=777555
    comb_ok=(comb['returncode']==0 and comb_out==f'OK: i64 {comb_expected}')
    summary={'version':'maru_v0.0047','gate':'G-MARU-LEAN-ALIAS-TYPES-FRAME-0047',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'reference_tree_sha256':ref_hash,'unpatched_vendor_tree_sha256':unpatched_hash,'v0044_alias_vendor_tree_sha256':v44_hash,
        'v0045_alias_vendor_tree_sha256':v45_hash,'v0046_alias_vendor_tree_sha256':v46_hash,'v0047_alias_vendor_tree_sha256':v47_hash,
        'reference_equals_unpatched':ref_hash==unpatched_hash,'v0046_untouched':v46_hash==th(tree_files(BASE/'vendor/lean-nano-llvm-alias-0046')),
        'v47_diff_files':diff47,'module_differs_from_v46':module_differs_v46,'run_same_as_v46':run_same_v46,
        'type_patch_path':'patches/lean_nano_llvm_alias_types_0047.patch','type_patch_sha256':sha(type_patch),'type_patch_bytes':type_patch.stat().st_size,
        'build_returncode':build['returncode']},
      'alias_parser':{'lean_file':'lean/ParseAliasTypes0047.lean','sha256':sha(parse_file),'returncode':pr['returncode'],
        'parse_line':parse_line,'parse_stats':parse_stats,'sig_line':sig_line,'sig_ok':bool(sig_line and 'sig_ok=true' in sig_line and 'main:m_main.code:true' in sig_line and '_start:m__start.code:true' in sig_line)},
      'alias_chain':{
        'entry':{'module':'lean/alias_chain_entry_0047.ll','sha256':sha(entry_path),'returncode':er['returncode'],'output':eout[:200],'expected':e_expected,'pass':e_ok},
        'call_site':{'module':'lean/alias_chain_call_0047.ll','sha256':sha(call_path),'returncode':cr['returncode'],'output':cout[:200],'expected':c_expected,'pass':c_ok}},
      'global_external_model':{'assumption':'external_return_in_bounded_domain + concrete_global_initializer',
        'cases':{'count':len(gl_cases),'pass':gl_pass,'results':gl_results,'files':gl_files}},
      'memory_write_model':{'assumption':'external_call_writes_bounded_value_to_arg_ptr',
        'write_domain':[0,1,7,255,555,999],'cases':{'count':len(mem_cases),'pass':mem_pass,'results':mem_results,'files':mem_files}},
      'combined_driver':{'path':'out/maru_global_ext_mem_driver_0047.ll','sha256':sha(combo_path),
        'returncode':comb['returncode'],'output':comb_out[:200],'expected':f'OK: i64 {comb_expected}','pass':comb_ok},
      'lean_executions':2+len(gl_cases)+len(mem_cases)+1,'elapsed_s':None}
    out_path=OUT/'lean_alias_types_frame_0047.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN47 toolchain',summary['toolchain']['lean_version'],'v47 diff',diff47,'build',build['returncode'])
    print('LEAN47 parse',parse_line); print('LEAN47 sig',sig_line)
    print('LEAN47 alias',eout,cout,'global',gl_pass,'/5','memwrite',mem_pass,'/6','combined',comb_out)
    checks=dict(frozen_checks)
    base_ref=th(tree_files(BASE/'vendor/lean-nano-llvm')); base_v44=th(tree_files(BASE/'vendor/lean-nano-llvm-alias-0044')); base_v45=th(tree_files(BASE/'vendor/lean-nano-llvm-alias-0045')); base_v46=th(tree_files(BASE/'vendor/lean-nano-llvm-alias-0046'))
    checks['reference_unpatched_v44_v45_v46_untouched']=ref_hash==unpatched_hash==base_ref and v44_hash==base_v44 and v45_hash==base_v45 and v46_hash==base_v46
    checks['v47_diff_module_and_run_only']=diff47==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_differs_v46 and run_same_v46
    checks['type_patch_saved']=type_patch.exists() and type_patch.stat().st_size>0 and 'aliasTypes' in type_patch.read_text() and 'parseRetType' in type_patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v47_build_ok']=build['returncode']==0 and exe.exists()
    checks['alias_parse_exact']=(pr['returncode']==0 and parse_line is not None and parse_stats.get('entities')=='3516' and parse_stats.get('definitions')=='509' and parse_stats.get('declarations')=='191' and parse_stats.get('globals')=='2816' and parse_stats.get('aliases')=='2' and parse_stats.get('alias_types')=='2' and parse_stats.get('tokens')=='344639' and parse_stats.get('alias_pairs')=='main:m_main.code,_start:m__start.code')
    checks['alias_signature_compatible']=summary['alias_parser']['sig_ok']
    checks['alias_chain_2_of_2']=e_ok and c_ok and er['returncode']==0 and cr['returncode']==0 and eout==e_expected and cout==c_expected
    checks['global_external_5_of_5']=len(gl_cases)==5 and gl_pass==5 and all(r['pass'] and r['returncode']==0 and r['output']==r['expected_line'] for r in gl_results.values())
    checks['memory_write_6_of_6']=len(mem_cases)==6 and mem_pass==6 and all(r['pass'] and r['returncode']==0 and r['output']==r['expected_line'] for r in mem_results.values())
    checks['combined_driver_exact']=comb_ok and comb_out=='OK: i64 777555'
    checks['lean_executions_14']=summary['lean_executions']==14
    report_lines=[
      '# maru_v0.0047 — alias types/signature compatibility + global/external and memory-write frame probes',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044/v0045/v0046 untouched; v47 diff {diff47}; build RC {build['returncode']}",
      f"- parser: {parse_line}",
      f"- alias signature check: {sig_line}",
      f"- alias chain: entry `{eout}`; call-site `{cout}` (both expected `{e_expected}`)",
      f"- global+external model ({len(gl_cases)} actual cases): {gl_pass}/{len(gl_cases)} exact: file-close k=0->777, k=1/7->0; sock-close k=0->777, k=1->0",
      f"- memory-write model ({len(mem_cases)} write values): {mem_pass}/{len(mem_cases)} exact (write w -> output w for w in 0,1,7,255,555,999)",
      f"- combined driver: `{comb_out}` expected `OK: i64 777555`; total Lean CLI executions {summary['lean_executions']}",
      '- scope: alias types checked for compatibility with target definition signatures; global initializer concrete (777) and external frame bounded; memory-write model shows result dependence over bounded values.',
    ]
    report=OUT/'lean_alias_types_frame_0047_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0047','gate':'G-MARU-LEAN-ALIAS-TYPES-FRAME-0047',
      'runner':{'path':'tools/run_lean_alias_types_frame_0047.py','sha256':sha(ROOT/'tools/run_lean_alias_types_frame_0047.py')},
      'type_patch':{'path':'patches/lean_nano_llvm_alias_types_0047.patch','sha256':sha(type_patch)},
      'parse_file':{'path':'lean/ParseAliasTypes0047.lean','sha256':sha(parse_file)},
      'alias_entry_module':{'path':'lean/alias_chain_entry_0047.ll','sha256':sha(entry_path)},
      'alias_call_module':{'path':'lean/alias_chain_call_0047.ll','sha256':sha(call_path)},
      'combined_driver':{'path':'out/maru_global_ext_mem_driver_0047.ll','sha256':sha(combo_path)},
      'global_case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in gl_files.items()},
      'memory_case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in mem_files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0047.sh','sha256':sha(ROOT/'00-prereg-0047.sh')},
      'frozen_base':'/research/maru_v0.0046'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_alias_types_frame_0047_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_alias_types_frame_0047.py'),
      manifest['type_patch']['sha256']==sha(type_patch),manifest['parse_file']['sha256']==sha(parse_file),
      manifest['alias_entry_module']['sha256']==sha(entry_path),manifest['alias_call_module']['sha256']==sha(call_path),
      manifest['combined_driver']['sha256']==sha(combo_path),
      all(manifest['global_case_files'][k]['sha256']==sha(ROOT/'lean/env_global_ext_0047'/f'{k}.ll') for k in gl_files),
      all(manifest['memory_case_files'][k]['sha256']==sha(ROOT/'lean/env_mem_write_domain_0047'/f'{k}.ll') for k in mem_files),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0047.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_alias_frame_0046.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0046_includes_v0036_to_v0045']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0046_gate']=r.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0047','gate':'G-MARU-LEAN-ALIAS-TYPES-FRAME-0047','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_alias_types_frame_0047_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU47 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-ALIAS-TYPES-FRAME-0047','PASS' if ok else 'FAIL')
    if ok: print('V0047-MARU-LEAN-ALIAS-TYPES-FRAME-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
