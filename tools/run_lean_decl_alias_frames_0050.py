#!/usr/bin/env python3
"""maru_v0.0050 — declaration-alias materialization + combined external
return/memory-write frame matrix + more actual external-frame functions."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDORS={name:ROOT/'vendor'/path for name,path in [
 ('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),
 ('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),
 ('v0050','lean-nano-llvm-alias-0050')]}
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
F_DIAG='@"m_platform/diag-print-char.code"'
F_CONNP='@m_sock-connect-p.code'
F_WRITE='@"m_posix/write.code"'
F_CONN='@m_sock-connect.code'

PARSE_SCRIPT='''import LeanNanoLlvm.AST.Parser
import LeanNanoLlvm.Run
open LeanNanoLlvm
open LeanNanoLlvm.AST

def countEntities (top : LeanNanoLlvm.AST.TopLevel) : Nat × Nat × Nat :=
  top.entities.foldl (fun (d, dc, g) e =>
    match e with
    | LeanNanoLlvm.AST.TopLevelEntity.definition _ => (d+1, dc, g)
    | LeanNanoLlvm.AST.TopLevelEntity.declaration _ => (d, dc+1, g)
    | LeanNanoLlvm.AST.TopLevelEntity.global _ => (d, dc, g+1)
    | _ => (d, dc, g)) (0,0,0)

#eval do
  let s ← IO.FS.readFile "__NORM_PATH__"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let top := LeanNanoLlvm.Run.augmentAliases pm
      let (d, dc, g) := countEntities top
      IO.println s!"FULL_AUG_OK aliases={pm.aliasRecords.length} alias_types={pm.aliasTypes.length} definitions={d} declarations={dc} globals={g}"
  | .error e => IO.println s!"FULL_AUG_ERR {e}"

#eval do
  let s := "declare ptr @ext(ptr)\\n@alias_ext = alias ptr (ptr), ptr @ext\\n@alias_ext2 = alias ptr (ptr), ptr @alias_ext\\n@bad_decl_alias = alias ptr (), ptr @ext\\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let top := LeanNanoLlvm.Run.augmentAliases pm
      let declNames := top.entities.filterMap fun e =>
        match e with
        | LeanNanoLlvm.AST.TopLevelEntity.declaration d => some (LeanNanoLlvm.AST.RawId.toString d.name)
        | _ => none
      let has (n : String) := declNames.contains n
      IO.println s!"DECL_ALIAS alias_ext={has "alias_ext"} alias_ext2={has "alias_ext2"} bad_decl_alias={has "bad_decl_alias"} decl_count={declNames.length}"
  | .error e => IO.println s!"DECL_ALIAS_ERR {e}"
'''

def stub_return(num,nargs,k):
    args=', '.join(f'ptr %a{i}' for i in range(nargs))
    return f'''define ptr @maru_inlineasm_{num}({args}) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
WRAP_DIAG='''define i64 @main() {
entry:
  %p = inttoptr i64 77 to ptr
  %r = call ptr @"m_platform/diag-print-char.code"(ptr %p)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
WRAP_CONNP='''define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @m_sock-connect-p.code(ptr %z, ptr %z, ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
WRAP_WRITE='''define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @"m_posix/write.code"(ptr %z, ptr %z, ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
WRAP_CONN='''define i64 @main() {
entry:
  %base = alloca [2 x ptr]
  %p1 = getelementptr i8, ptr %base, i64 8
  %pv = inttoptr i64 777 to ptr
  store ptr %pv, ptr %p1
  %z = inttoptr i64 0 to ptr
  %r = call ptr @m_sock-connect.code(ptr %z, ptr %base, ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0049')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','tools/run_lean_alias_typecheck_0049.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','patches/lean_nano_llvm_alias_types_0047.patch','patches/lean_nano_llvm_alias_typecheck_0049.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt','out/lean_alias_types_frame_0047_report.txt','out/lean_external_tag_0048_report.txt','out/lean_alias_typecheck_0049_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0050.sh').exists() and (ROOT/'00-prereg-0050.sha256').exists() and (ROOT/'00-prereg-0050.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0050.sh')
    # vendor checks
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={k:th(tree_files(p)) for k,p in VENDORS.items()}
    base_v={k:th(tree_files(BASE/'vendor'/rel)) for k,rel in [('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049')]}
    v50_files=tree_files(VENDORS['v0050']); diff50=sorted(k for k in set(ref_files)|set(v50_files) if ref_files.get(k)!=v50_files.get(k))
    module_same_v49=v50_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==tree_files(VENDORS['v0049']).get('LeanNanoLlvm/AST/Parser/Module.lean')
    run_differs_v49=v50_files.get('LeanNanoLlvm/Run.lean')!=tree_files(VENDORS['v0049']).get('LeanNanoLlvm/Run.lean')
    patch=ROOT/'patches/lean_nano_llvm_decl_alias_0050.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDORS['v0050'],timeout=900)
    exe=VENDORS['v0050']/'.lake/build/bin/lean-nano-llvm'
    # parse/augment script
    parse_file=LEAN/'ParseDeclAlias0050.lean'; parse_file.write_text(PARSE_SCRIPT.replace('__NORM_PATH__',str(FULL_NORM)))
    pr=run([TOOLCHAIN/'lake','env','lean',str(parse_file)],cwd=VENDORS['v0050'],timeout=600)
    pout=(pr['stdout']+pr['stderr']).strip(); (OUT/'lean_decl_alias_parse_0050.log').write_text(pout+'\n')
    full_line=next((l for l in pout.splitlines() if 'FULL_AUG_OK' in l),None)
    decl_line=next((l for l in pout.splitlines() if 'DECL_ALIAS' in l),None)
    # alias chain valid tests
    funcs=extract_functions(NOALIAS.read_text()); base=funcs[F_FLUSH]
    aliases='@alias_base = alias ptr (), ptr @"m_platform/flush-streams.code"\n@alias_mid = alias ptr (), ptr @alias_base\n'
    entry_path=LEAN/'alias_chain_entry_0050.ll'; entry_path.write_text(base+'\n'+aliases+'@main = alias ptr (), ptr @alias_mid\n')
    call_path=LEAN/'alias_chain_call_0050.ll'; call_path.write_text(base+'\n'+aliases+'define ptr @call_alias() {\nentry:\n  %r = call ptr @alias_mid()\n  ret ptr %r\n}\n')
    er=run([exe,'run','--deterministic','--entry','main',str(entry_path)],cwd=VENDORS['v0050'],timeout=120)
    eout=(er['stdout']+er['stderr']).strip(); e_expected='OK: ptr(as=0) 0x0'; e_ok=(er['returncode']==0 and eout==e_expected)
    cr=run([exe,'run','--deterministic','--entry','call_alias',str(call_path)],cwd=VENDORS['v0050'],timeout=120)
    cout=(cr['stdout']+cr['stderr']).strip(); c_expected='OK: ptr(as=0) 0x0'; c_ok=(cr['returncode']==0 and cout==c_expected)
    # diag combined matrix
    funcs=extract_functions(NOALIAS.read_text())
    mat_dir=LEAN/'env_frame_matrix_0050'; mat_dir.mkdir(parents=True,exist_ok=True)
    mat_results={}; mat_files={}; mat_pass=0; mat_total=0
    actions=[('none',None,77)]+[(f'w{w}',w,w) for w in (0,1,7,255,555,999)]
    for r in (0,5,999):
        for aname,w,exp in actions:
            mat_total+=1; cid=f'ret{r}_{aname}'
            if w is None:
                stub=f'''define ptr @maru_inlineasm_0(ptr %a, ptr %b, ptr %c, ptr %d) {{
entry:
  %r = inttoptr i64 {r} to ptr
  ret ptr %r
}}
'''
            else:
                stub=f'''define ptr @maru_inlineasm_0(ptr %a, ptr %b, ptr %c, ptr %d) {{
entry:
  %v = inttoptr i64 {w} to ptr
  store ptr %v, ptr %c
  %r = inttoptr i64 {r} to ptr
  ret ptr %r
}}
'''
            mod=funcs[F_DIAG]+'\n'+stub+'\n'+WRAP_DIAG
            p=mat_dir/f'{cid}.ll'; p.write_text(mod)
            mat_files[cid]={'path':f'lean/env_frame_matrix_0050/{cid}.ll','sha256':sha(p),'ret':r,'action':aname,'expected':exp}
            rr=run([exe,'run','--deterministic',str(p)],cwd=VENDORS['v0050'],timeout=120)
            outtxt=(rr['stdout']+rr['stderr']).strip(); expected=f'OK: i64 {exp}'
            ok=(rr['returncode']==0 and outtxt==expected)
            if ok: mat_pass+=1
            mat_results[cid]={'ret':r,'action':aname,'expected':exp,'returncode':rr['returncode'],'output':outtxt[:200],'pass':ok}
    # sock-connect-p domain
    cp_dir=LEAN/'env_sock_connect_p_0050'; cp_dir.mkdir(parents=True,exist_ok=True)
    cp_results={}; cp_files={}; cp_pass=0
    for r in (0,1,5,20):
        exp=(r<<1)|1; cid=f'connp_r{r}'
        mod=funcs[F_CONNP]+stub_return(76,4,r)+WRAP_CONNP
        p=cp_dir/f'{cid}.ll'; p.write_text(mod)
        cp_files[cid]={'path':f'lean/env_sock_connect_p_0050/{cid}.ll','sha256':sha(p),'ret':r,'expected':exp}
        rr=run([exe,'run','--deterministic',str(p)],cwd=VENDORS['v0050'],timeout=120)
        outtxt=(rr['stdout']+rr['stderr']).strip(); expected=f'OK: i64 {exp}'
        ok=(rr['returncode']==0 and outtxt==expected)
        if ok: cp_pass+=1
        cp_results[cid]={'ret':r,'expected':exp,'returncode':rr['returncode'],'output':outtxt[:200],'pass':ok}
    # posix/write domain
    wr_dir=LEAN/'env_posix_write_0050'; wr_dir.mkdir(parents=True,exist_ok=True)
    wr_results={}; wr_files={}; wr_pass=0
    for r in (0,1,7):
        cid=f'write_r{r}'
        mod=funcs[F_WRITE]+stub_return(67,4,r)+WRAP_WRITE
        p=wr_dir/f'{cid}.ll'; p.write_text(mod)
        wr_files[cid]={'path':f'lean/env_posix_write_0050/{cid}.ll','sha256':sha(p),'ret':r,'expected':r}
        rr=run([exe,'run','--deterministic',str(p)],cwd=VENDORS['v0050'],timeout=120)
        outtxt=(rr['stdout']+rr['stderr']).strip(); expected=f'OK: i64 {r}'
        ok=(rr['returncode']==0 and outtxt==expected)
        if ok: wr_pass+=1
        wr_results[cid]={'ret':r,'expected':r,'returncode':rr['returncode'],'output':outtxt[:200],'pass':ok}
    # sock-connect domain
    cn_dir=LEAN/'env_sock_connect_0050'; cn_dir.mkdir(parents=True,exist_ok=True)
    cn_results={}; cn_files={}; cn_pass=0
    for r in (0,5):
        exp=(r<<1)|1; cid=f'conn_r{r}'
        mod=funcs[F_CONN]+stub_return(74,4,r)+WRAP_CONN
        p=cn_dir/f'{cid}.ll'; p.write_text(mod)
        cn_files[cid]={'path':f'lean/env_sock_connect_0050/{cid}.ll','sha256':sha(p),'ret':r,'expected':exp}
        rr=run([exe,'run','--deterministic',str(p)],cwd=VENDORS['v0050'],timeout=120)
        outtxt=(rr['stdout']+rr['stderr']).strip(); expected=f'OK: i64 {exp}'
        ok=(rr['returncode']==0 and outtxt==expected)
        if ok: cn_pass+=1
        cn_results[cid]={'ret':r,'expected':exp,'returncode':rr['returncode'],'output':outtxt[:200],'pass':ok}
    # combined driver
    stub0='''define ptr @maru_inlineasm_0(ptr %a, ptr %b, ptr %c, ptr %d) {
entry:
  %v = inttoptr i64 555 to ptr
  store ptr %v, ptr %c
  %r = inttoptr i64 0 to ptr
  ret ptr %r
}
'''
    combo=funcs[F_DIAG]+funcs[F_CONNP]+funcs[F_WRITE]+funcs[F_CONN]+stub0+stub_return(76,4,20)+stub_return(67,4,7)+stub_return(74,4,5)
    combo+='''define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %p77 = inttoptr i64 77 to ptr
  %base = alloca [2 x ptr]
  %p1 = getelementptr i8, ptr %base, i64 8
  %pv = inttoptr i64 777 to ptr
  store ptr %pv, ptr %p1
  %r1 = call ptr @"m_platform/diag-print-char.code"(ptr %p77)
  %v1 = ptrtoint ptr %r1 to i64
  %r2 = call ptr @m_sock-connect-p.code(ptr %z, ptr %z, ptr %z)
  %v2 = ptrtoint ptr %r2 to i64
  %r3 = call ptr @"m_posix/write.code"(ptr %z, ptr %z, ptr %z)
  %v3 = ptrtoint ptr %r3 to i64
  %r4 = call ptr @m_sock-connect.code(ptr %z, ptr %base, ptr %z)
  %v4 = ptrtoint ptr %r4 to i64
  %w1 = mul i64 %v1, 10000
  %w2 = mul i64 %v2, 1000
  %w3 = mul i64 %v3, 100
  %s1 = add i64 %w1, %w2
  %s2 = add i64 %s1, %w3
  %sum = add i64 %s2, %v4
  ret i64 %sum
}
'''
    combo_path=OUT/'maru_frame_matrix_driver_0050.ll'; combo_path.write_text(combo)
    comb=run([exe,'run','--deterministic',str(combo_path)],cwd=VENDORS['v0050'],timeout=120)
    comb_out=(comb['stdout']+comb['stderr']).strip(); comb_ok=(comb['returncode']==0 and comb_out=='OK: i64 5591711')
    summary={'version':'maru_v0.0050','gate':'G-MARU-LEAN-DECL-ALIAS-FRAMES-0050',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'reference_tree_sha256':ref_h,'tree_hashes':vh,'base_tree_hashes':base_v,'v50_diff_files':diff50,
        'module_same_as_v49':module_same_v49,'run_differs_from_v49':run_differs_v49,
        'patch_path':'patches/lean_nano_llvm_decl_alias_0050.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'parser':{'lean_file':'lean/ParseDeclAlias0050.lean','sha256':sha(parse_file),'returncode':pr['returncode'],'full_line':full_line,'decl_line':decl_line},
      'alias_chain':{
        'entry':{'module':'lean/alias_chain_entry_0050.ll','sha256':sha(entry_path),'returncode':er['returncode'],'output':eout[:200],'expected':e_expected,'pass':e_ok},
        'call_site':{'module':'lean/alias_chain_call_0050.ll','sha256':sha(call_path),'returncode':cr['returncode'],'output':cout[:200],'expected':c_expected,'pass':c_ok}},
      'frame_matrix':{'returns':[0,5,999],'actions':['none','w0','w1','w7','w255','w555','w999'],'count':mat_total,'pass':mat_pass,'results':mat_results,'files':mat_files},
      'sock_connect_p':{'count':4,'pass':cp_pass,'results':cp_results,'files':cp_files},
      'posix_write':{'count':3,'pass':wr_pass,'results':wr_results,'files':wr_files},
      'sock_connect':{'count':2,'pass':cn_pass,'results':cn_results,'files':cn_files},
      'combined_driver':{'path':'out/maru_frame_matrix_driver_0050.ll','sha256':sha(combo_path),'returncode':comb['returncode'],'output':comb_out[:200],'expected':'OK: i64 5591711','pass':comb_ok},
      'lean_cli_executions':2+mat_total+4+3+2+1,'elapsed_s':None}
    out_path=OUT/'lean_decl_alias_frames_0050.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN50 toolchain',summary['toolchain']['lean_version'],'v50 diff',diff50,'build',build['returncode'])
    print('LEAN50 parser',full_line); print('LEAN50 decl',decl_line)
    print('LEAN50 alias',eout,cout,'matrix',mat_pass,'/21','connp',cp_pass,'/4','write',wr_pass,'/3','conn',cn_pass,'/2','combined',comb_out)
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(vh['unpatched']==vh['unpatched']==base_v['unpatched'] and vh['v0044']==base_v['v0044'] and vh['v0045']==base_v['v0045'] and vh['v0046']==base_v['v0046'] and vh['v0047']==base_v['v0047'] and vh['v0049']==base_v['v0049'] and ref_h==base_v['unpatched'])
    checks['v50_diff_module_and_run']=diff50==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_same_v49 and run_differs_v49
    checks['decl_patch_saved']=patch.exists() and patch.stat().st_size>0 and 'AST.TopLevelEntity.declaration' in patch.read_text() and 'alias_ext' not in patch.read_text() and 'decls.find?' in patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v50_build_ok']=build['returncode']==0 and exe.exists()
    checks['parser_full_aug_ok']=pr['returncode']==0 and full_line is not None and 'aliases=2' in full_line and 'alias_types=2' in full_line and 'definitions=511' in full_line and 'declarations=191' in full_line and 'globals=2816' in full_line
    checks['decl_alias_materialization']=decl_line is not None and 'alias_ext=true' in decl_line and 'alias_ext2=true' in decl_line and 'bad_decl_alias=false' in decl_line
    checks['alias_chain_2_of_2']=e_ok and c_ok and er['returncode']==0 and cr['returncode']==0
    checks['frame_matrix_21_of_21']=mat_total==21 and mat_pass==21 and all(r['pass'] and r['returncode']==0 and r['output']==f"OK: i64 {r['expected']}" for r in mat_results.values())
    checks['sock_connect_p_4_of_4']=cp_pass==4 and all(r['pass'] and r['output']==f"OK: i64 {r['expected']}" for r in cp_results.values())
    checks['posix_write_3_of_3']=wr_pass==3 and all(r['pass'] and r['output']==f"OK: i64 {r['expected']}" for r in wr_results.values())
    checks['sock_connect_2_of_2']=cn_pass==2 and all(r['pass'] and r['output']==f"OK: i64 {r['expected']}" for r in cn_results.values())
    checks['combined_driver_exact']=comb_ok and comb_out=='OK: i64 5591711'
    checks['lean_executions_33']=summary['lean_cli_executions']==33
    report_lines=[
      '# maru_v0.0050 — declaration aliases + combined external-return/memory-write frame matrix',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044-v0049 untouched; v50 diff {diff50}; build RC {build['returncode']}",
      f"- parser/augment: {full_line}",
      f"- declaration alias check: {decl_line}",
      f"- alias chain entry/call: `{eout}` / `{cout}`",
      f"- combined return x memory-write matrix (3 returns x 7 actions): {mat_pass}/{mat_total} exact",
      f"- sock-connect-p {cp_pass}/4; posix/write {wr_pass}/3; sock-connect {cn_pass}/2; combined driver `{comb_out}` expected `OK: i64 5591711`; total CLI executions {summary['lean_cli_executions']}",
      '- scope: declaration aliases materialized as cloned declarations only when alias type matches; combined frame relation checked on bounded grids; external stubs/global memory assumptions explicit.',
    ]
    report=OUT/'lean_decl_alias_frames_0050_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0050','gate':'G-MARU-LEAN-DECL-ALIAS-FRAMES-0050',
      'runner':{'path':'tools/run_lean_decl_alias_frames_0050.py','sha256':sha(ROOT/'tools/run_lean_decl_alias_frames_0050.py')},
      'patch':{'path':'patches/lean_nano_llvm_decl_alias_0050.patch','sha256':sha(patch)},
      'parse_file':{'path':'lean/ParseDeclAlias0050.lean','sha256':sha(parse_file)},
      'alias_entry':{'path':'lean/alias_chain_entry_0050.ll','sha256':sha(entry_path)},
      'alias_call':{'path':'lean/alias_chain_call_0050.ll','sha256':sha(call_path)},
      'combined_driver':{'path':'out/maru_frame_matrix_driver_0050.ll','sha256':sha(combo_path)},
      'matrix_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in mat_files.items()},
      'connp_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in cp_files.items()},
      'write_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in wr_files.items()},
      'conn_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in cn_files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0050.sh','sha256':sha(ROOT/'00-prereg-0050.sh')},
      'frozen_base':'/research/maru_v0.0049'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_decl_alias_frames_0050_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_decl_alias_frames_0050.py'),
      manifest['patch']['sha256']==sha(patch),manifest['parse_file']['sha256']==sha(parse_file),
      manifest['alias_entry']['sha256']==sha(entry_path),manifest['alias_call']['sha256']==sha(call_path),
      manifest['combined_driver']['sha256']==sha(combo_path),
      all(manifest['matrix_files'][k]['sha256']==sha(ROOT/'lean/env_frame_matrix_0050'/f'{k}.ll') for k in mat_files),
      all(manifest['connp_files'][k]['sha256']==sha(ROOT/'lean/env_sock_connect_p_0050'/f'{k}.ll') for k in cp_files),
      all(manifest['write_files'][k]['sha256']==sha(ROOT/'lean/env_posix_write_0050'/f'{k}.ll') for k in wr_files),
      all(manifest['conn_files'][k]['sha256']==sha(ROOT/'lean/env_sock_connect_0050'/f'{k}.ll') for k in cn_files),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0050.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_alias_typecheck_0049.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0049_includes_v0036_to_v0048']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0049_gate']=r.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py'),('v0048','tools/run_lean_external_tag_0048.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0050','gate':'G-MARU-LEAN-DECL-ALIAS-FRAMES-0050','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_decl_alias_frames_0050_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU50 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-DECL-ALIAS-FRAMES-0050','PASS' if ok else 'FAIL')
    if ok: print('V0050-MARU-LEAN-DECL-ALIAS-FRAMES-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
