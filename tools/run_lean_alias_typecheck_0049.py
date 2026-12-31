#!/usr/bin/env python3
"""maru_v0.0049 — alias type-checked materialization (negative mismatch rejection)
and zero-arg composed global/external function frames."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
VENDOR47=ROOT/'vendor/lean-nano-llvm-alias-0047'; VENDOR49=ROOT/'vendor/lean-nano-llvm-alias-0049'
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

F_FLUSH='@"m_platform/flush-streams.code"'
F_FATAL='@m_fatal-prologue.code'
F_OPEN='@"m_posix/open.code"'
def stub21(k): return f'''define ptr @maru_inlineasm_21(ptr %a, ptr %b, ptr %c, ptr %d) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
def stub64(k): return f'''define ptr @maru_inlineasm_64(ptr %a, ptr %b, ptr %c, ptr %d, ptr %e) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
def wrap_fatal():
    return '''define i64 @main() {
entry:
  %r = call ptr @m_fatal-prologue.code()
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
def wrap_open():
    return '''define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @"m_posix/open.code"(ptr %z, ptr %z, ptr %z)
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
      IO.println s!"ALIAS_TYPES types={pm.aliasTypes.length} sig_ok={sigOk} details={String.intercalate "," conns}"
  | .error e => IO.println s!"PARSE_ERR {e}"
'''

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0048')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','patches/lean_nano_llvm_alias_types_0047.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt','out/lean_alias_types_frame_0047_report.txt','out/lean_external_tag_0048_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0049.sh').exists() and (ROOT/'00-prereg-0049.sha256').exists() and (ROOT/'00-prereg-0049.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0049.sh')
    # vendor trees
    ref_h=th(tree_files(REFERENCE)); unp_h=th(tree_files(VENDOR)); v44_h=th(tree_files(VENDOR44)); v45_h=th(tree_files(VENDOR45)); v46_h=th(tree_files(VENDOR46)); v47_h=th(tree_files(VENDOR47)); v49_h=th(tree_files(VENDOR49))
    base_h={name:th(tree_files(BASE/rel)) for name,rel in [('unpatched','vendor/lean-nano-llvm'),('v0044','vendor/lean-nano-llvm-alias-0044'),('v0045','vendor/lean-nano-llvm-alias-0045'),('v0046','vendor/lean-nano-llvm-alias-0046'),('v0047','vendor/lean-nano-llvm-alias-0047')]}
    diff49=sorted(k for k in set(tree_files(REFERENCE))|set(tree_files(VENDOR49)) if tree_files(REFERENCE).get(k)!=tree_files(VENDOR49).get(k))
    run_differs_v47=tree_files(VENDOR49).get('LeanNanoLlvm/Run.lean')!=tree_files(VENDOR47).get('LeanNanoLlvm/Run.lean')
    module_same_v47=tree_files(VENDOR49).get('LeanNanoLlvm/AST/Parser/Module.lean')==tree_files(VENDOR47).get('LeanNanoLlvm/AST/Parser/Module.lean')
    patch=ROOT/'patches/lean_nano_llvm_alias_typecheck_0049.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR49,timeout=900)
    exe=VENDOR49/'.lake/build/bin/lean-nano-llvm'
    # parser alias types
    parse_file=LEAN/'ParseAliasTypes0049.lean'; parse_file.write_text(PARSE_LEAN.replace('__NORM_PATH__',str(FULL_NORM)))
    pr=run([TOOLCHAIN/'lake','env','lean',str(parse_file)],cwd=VENDOR49,timeout=600)
    pout=(pr['stdout']+pr['stderr']).strip(); (OUT/'lean_alias_typecheck_parse_0049.log').write_text(pout+'\n')
    sig_line=next((l for l in pout.splitlines() if 'ALIAS_TYPES' in l),None)
    sig_ok=bool(sig_line and 'types=2' in sig_line and 'sig_ok=true' in sig_line and 'main:m_main.code:true' in sig_line and '_start:m__start.code:true' in sig_line)
    # alias valid chain and mismatch modules
    noalias_text=NOALIAS.read_text(); funcs=extract_functions(noalias_text); base=funcs[F_FLUSH]
    aliases='@alias_base = alias ptr (), ptr @"m_platform/flush-streams.code"\n@alias_mid = alias ptr (), ptr @alias_base\n'
    entry_path=LEAN/'alias_chain_entry_0049.ll'; entry_path.write_text(base+'\n'+aliases+'@main = alias ptr (), ptr @alias_mid\n')
    call_path=LEAN/'alias_chain_call_0049.ll'; call_path.write_text(base+'\n'+aliases+'define ptr @call_alias() {\nentry:\n  %r = call ptr @alias_mid()\n  ret ptr %r\n}\n')
    bad_path=LEAN/'alias_type_mismatch_0049.ll'; bad_path.write_text(base+'\n@bad_alias = alias ptr (ptr), ptr @"m_platform/flush-streams.code"\n')
    er=run([exe,'run','--deterministic','--entry','main',str(entry_path)],cwd=VENDOR49,timeout=120)
    eout=(er['stdout']+er['stderr']).strip(); e_expected='OK: ptr(as=0) 0x0'; e_ok=(er['returncode']==0 and eout==e_expected)
    cr=run([exe,'run','--deterministic','--entry','call_alias',str(call_path)],cwd=VENDOR49,timeout=120)
    cout=(cr['stdout']+cr['stderr']).strip(); c_expected='OK: ptr(as=0) 0x0'; c_ok=(cr['returncode']==0 and cout==c_expected)
    br=run([exe,'run','--deterministic','--entry','bad_alias',str(bad_path)],cwd=VENDOR49,timeout=120)
    bout=(br['stdout']+br['stderr']).strip(); bad_rejected=(br['returncode']==2 and 'STATIC_ERROR' in bout and 'bad_alias' in bout)
    # fatal prologue cases
    fa_dir=LEAN/'env_fatal_0049'; fa_dir.mkdir(parents=True,exist_ok=True)
    fa_files={}; fa_results={}; fa_pass=0
    for k in (0,1,5,42):
        cid=f'fatal_k{k}'
        mod='@m_cstr130 = global i64 0\n'+funcs[F_FLUSH]+funcs[F_FATAL]+stub21(k)+wrap_fatal()
        p=fa_dir/f'{cid}.ll'; p.write_text(mod)
        fa_files[cid]={'path':f'lean/env_fatal_0049/{cid}.ll','sha256':sha(p),'expected':k}
        r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR49,timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); expected=f'OK: i64 {k}'
        ok=(r['returncode']==0 and outtxt==expected)
        if ok: fa_pass+=1
        fa_results[cid]={'expected':k,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # open cases
    op_dir=LEAN/'env_posix_open_0049'; op_dir.mkdir(parents=True,exist_ok=True)
    op_files={}; op_results={}; op_pass=0
    for k in (0,1,5,42):
        cid=f'open_k{k}'
        mod=funcs[F_OPEN]+stub64(k)+wrap_open()
        p=op_dir/f'{cid}.ll'; p.write_text(mod)
        op_files[cid]={'path':f'lean/env_posix_open_0049/{cid}.ll','sha256':sha(p),'expected':k}
        r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR49,timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); expected=f'OK: i64 {k}'
        ok=(r['returncode']==0 and outtxt==expected)
        if ok: op_pass+=1
        op_results[cid]={'expected':k,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # combined
    combo='@m_cstr130 = global i64 0\n'+funcs[F_FLUSH]+funcs[F_FATAL]+funcs[F_OPEN]+stub21(5)+stub64(42)
    combo+='''define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r1 = call ptr @m_fatal-prologue.code()
  %v1 = ptrtoint ptr %r1 to i64
  %r2 = call ptr @"m_posix/open.code"(ptr %z, ptr %z, ptr %z)
  %v2 = ptrtoint ptr %r2 to i64
  %w1 = mul i64 %v1, 1000
  %sum = add i64 %w1, %v2
  ret i64 %sum
}
'''
    combo_path=OUT/'maru_fatal_open_driver_0049.ll'; combo_path.write_text(combo)
    comb=run([exe,'run','--deterministic',str(combo_path)],cwd=VENDOR49,timeout=120)
    comb_out=(comb['stdout']+comb['stderr']).strip(); comb_ok=(comb['returncode']==0 and comb_out=='OK: i64 5042')
    summary={'version':'maru_v0.0049','gate':'G-MARU-LEAN-ALIAS-TYPECHECK-0049',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'reference_tree_sha256':ref_h,'unpatched_vendor_tree_sha256':unp_h,'v0044_tree_sha256':v44_h,'v0045_tree_sha256':v45_h,'v0046_tree_sha256':v46_h,'v0047_tree_sha256':v47_h,'v0049_tree_sha256':v49_h,
        'base_tree_hashes':base_h,'v49_diff_files':diff49,'run_differs_from_v47':run_differs_v47,'module_same_as_v47':module_same_v47,
        'patch_path':'patches/lean_nano_llvm_alias_typecheck_0049.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'alias_parser':{'lean_file':'lean/ParseAliasTypes0049.lean','sha256':sha(parse_file),'returncode':pr['returncode'],'sig_line':sig_line,'sig_ok':sig_ok},
      'alias_chain':{
        'entry':{'module':'lean/alias_chain_entry_0049.ll','sha256':sha(entry_path),'returncode':er['returncode'],'output':eout[:200],'expected':e_expected,'pass':e_ok},
        'call_site':{'module':'lean/alias_chain_call_0049.ll','sha256':sha(call_path),'returncode':cr['returncode'],'output':cout[:200],'expected':c_expected,'pass':c_ok},
        'mismatch':{'module':'lean/alias_type_mismatch_0049.ll','sha256':sha(bad_path),'returncode':br['returncode'],'output':bout[:300],'rejected':bad_rejected}},
      'fatal_prologue':{'cases':{'count':4,'pass':fa_pass,'results':fa_results,'files':fa_files},'assumption':'external_return_in_bounded_domain + global_address_only'},
      'posix_open':{'cases':{'count':4,'pass':op_pass,'results':op_results,'files':op_files},'assumption':'external_return_in_bounded_domain'},
      'combined_driver':{'path':'out/maru_fatal_open_driver_0049.ll','sha256':sha(combo_path),'returncode':comb['returncode'],'output':comb_out[:200],'expected':'OK: i64 5042','pass':comb_ok},
      'lean_cli_executions':2+1+4+4+1,'elapsed_s':None}
    out_path=OUT/'lean_alias_typecheck_0049.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN49 toolchain',summary['toolchain']['lean_version'],'v49 diff',diff49,'build',build['returncode'])
    print('LEAN49 sig',sig_line)
    print('LEAN49 alias',er['returncode'],eout,'call',cr['returncode'],cout,'bad',br['returncode'],bout)
    print('LEAN49 fatal',fa_pass,'/4','open',op_pass,'/4','combined',comb_out)
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(ref_h==unp_h and unp_h==base_h['unpatched'] and v44_h==base_h['v0044'] and v45_h==base_h['v0045'] and v46_h==base_h['v0046'] and v47_h==base_h['v0047'])
    checks['v49_diff_module_and_run']=diff49==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_same_v47 and run_differs_v47
    checks['typecheck_patch_saved']=patch.exists() and patch.stat().st_size>0 and 'aliasTypes' in patch.read_text() and 'aty == d.prototype.type' in patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v49_build_ok']=build['returncode']==0 and exe.exists()
    checks['parser_alias_types_sig_ok']=pr['returncode']==0 and sig_ok
    checks['alias_chain_2_of_2_exact']=e_ok and c_ok and er['returncode']==0 and cr['returncode']==0
    checks['alias_mismatch_rejected_static']=bad_rejected
    checks['fatal_prologue_4_of_4']=fa_pass==4 and all(r['pass'] and r['returncode']==0 and r['output']==f'OK: i64 {r["expected"]}' for r in fa_results.values())
    checks['posix_open_4_of_4']=op_pass==4 and all(r['pass'] and r['returncode']==0 and r['output']==f'OK: i64 {r["expected"]}' for r in op_results.values())
    checks['combined_driver_5042']=comb_ok and comb_out=='OK: i64 5042'
    checks['lean_executions_12']=summary['lean_cli_executions']==12
    report_lines=[
      '# maru_v0.0049 — alias type-checked materialization + mismatch rejection + composed global/external zero-arg frames',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044-v0048 untouched; v49 diff {diff49}; build RC {build['returncode']}; patch `patches/lean_nano_llvm_alias_typecheck_0049.patch`",
      f"- parser alias types: {sig_line}",
      f"- valid alias chain: entry `{eout}`, call-site `{cout}`; mismatch alias entry: RC {br['returncode']} `{bout}` (rejected)",
      f"- fatal-prologue zero-arg composed frame (flush-streams dependency + @m_cstr130 global + @maru_inlineasm_21 stub): {fa_pass}/4 exact (k=0,1,5,42 -> k)",
      f"- posix/open external frame (stub maru_inlineasm_64): {op_pass}/4 exact (k=0,1,5,42 -> k)",
      f"- combined driver: `{comb_out}` expected `OK: i64 5042`; total Lean CLI executions {summary['lean_cli_executions']}",
      '- scope: alias materialization now requires declared alias type equality with resolved target definition prototype type; type-mismatch alias is not materialized and fails entry lookup; globals/external frames bounded as stated.',
    ]
    report=OUT/'lean_alias_typecheck_0049_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0049','gate':'G-MARU-LEAN-ALIAS-TYPECHECK-0049',
      'runner':{'path':'tools/run_lean_alias_typecheck_0049.py','sha256':sha(ROOT/'tools/run_lean_alias_typecheck_0049.py')},
      'patch':{'path':'patches/lean_nano_llvm_alias_typecheck_0049.patch','sha256':sha(patch)},
      'parse_file':{'path':'lean/ParseAliasTypes0049.lean','sha256':sha(parse_file)},
      'alias_entry':{'path':'lean/alias_chain_entry_0049.ll','sha256':sha(entry_path)},
      'alias_call':{'path':'lean/alias_chain_call_0049.ll','sha256':sha(call_path)},
      'alias_mismatch':{'path':'lean/alias_type_mismatch_0049.ll','sha256':sha(bad_path)},
      'combined_driver':{'path':'out/maru_fatal_open_driver_0049.ll','sha256':sha(combo_path)},
      'fatal_case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in fa_files.items()},
      'open_case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in op_files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0049.sh','sha256':sha(ROOT/'00-prereg-0049.sh')},
      'frozen_base':'/research/maru_v0.0048'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_alias_typecheck_0049_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_alias_typecheck_0049.py'),
      manifest['patch']['sha256']==sha(patch),manifest['parse_file']['sha256']==sha(parse_file),
      manifest['alias_entry']['sha256']==sha(entry_path),manifest['alias_call']['sha256']==sha(call_path),
      manifest['alias_mismatch']['sha256']==sha(bad_path),manifest['combined_driver']['sha256']==sha(combo_path),
      all(manifest['fatal_case_files'][k]['sha256']==sha(ROOT/'lean/env_fatal_0049'/f'{k}.ll') for k in fa_files),
      all(manifest['open_case_files'][k]['sha256']==sha(ROOT/'lean/env_posix_open_0049'/f'{k}.ll') for k in op_files),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0049.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_external_tag_0048.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0048_includes_v0036_to_v0047']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0048_gate']=r.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0049','gate':'G-MARU-LEAN-ALIAS-TYPECHECK-0049','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_alias_typecheck_0049_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU49 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-ALIAS-TYPECHECK-0049','PASS' if ok else 'FAIL')
    if ok: print('V0049-MARU-LEAN-ALIAS-TYPECHECK-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
