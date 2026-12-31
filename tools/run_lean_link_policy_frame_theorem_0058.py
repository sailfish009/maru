#!/usr/bin/env python3
"""maru_v0.0058 — link declaration/signature compatibility policy +
quantified external-frame precondition Lean theorems."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
VENDOR47=ROOT/'vendor/lean-nano-llvm-alias-0047'; VENDOR49=ROOT/'vendor/lean-nano-llvm-alias-0049'
VENDOR50=ROOT/'vendor/lean-nano-llvm-alias-0050'; VENDOR52=ROOT/'vendor/lean-nano-llvm-alias-0052'
VENDOR53=ROOT/'vendor/lean-nano-llvm-alias-0053'; VENDOR54=ROOT/'vendor/lean-nano-llvm-alias-0054'
VENDOR55=ROOT/'vendor/lean-nano-llvm-alias-0055'; VENDOR56=ROOT/'vendor/lean-nano-llvm-alias-0056'
VENDOR57=ROOT/'vendor/lean-nano-llvm-alias-0057'; VENDOR58=ROOT/'vendor/lean-nano-llvm-alias-0058'
REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
NOALIAS=OUT/'maru_socket_normalized_0039_noalias_0042.ll'
SYM=r'(?:"(?:[^"\\]|\\.)*"|[-A-Za-z0-9_.$]+)'
THEOREMS=['diag_no_write_ignores_ext_return','diag_write_returns_written_value','diag_result_independent_of_ext_return']
ALLOWED_AXIOMS={'propext','Classical.choice','Quot.sound'}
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

THEOREM_FILE='''inductive ExtFrameAction
  | noWrite
  | write (value : Nat)

def diagFrameModel (input extReturn : Nat) : ExtFrameAction → Nat
  | .noWrite => input
  | .write w => w

theorem diag_no_write_ignores_ext_return (input extReturn : Nat) :
    diagFrameModel input extReturn .noWrite = input := rfl

theorem diag_write_returns_written_value (input extReturn w : Nat) :
    diagFrameModel input extReturn (.write w) = w := rfl

theorem diag_result_independent_of_ext_return (input extReturn1 extReturn2 : Nat)
    (act : ExtFrameAction) :
    diagFrameModel input extReturn1 act = diagFrameModel input extReturn2 act := by
  cases act <;> rfl

#print axioms diag_no_write_ignores_ext_return
#print axioms diag_write_returns_written_value
#print axioms diag_result_independent_of_ext_return
'''
def frame_b(write_w):
    if write_w is None:
        return '''define ptr @maru_inlineasm_0(ptr %a, ptr %b, ptr %c, ptr %d) {
entry:
  %r = inttoptr i64 0 to ptr
  ret ptr %r
}
'''
    return f'''define ptr @maru_inlineasm_0(ptr %a, ptr %b, ptr %c, ptr %d) {{
entry:
  %v = inttoptr i64 {write_w} to ptr
  store ptr %v, ptr %c
  %r = inttoptr i64 0 to ptr
  ret ptr %r
}}
'''
FRAME_A='''declare ptr @ext_diag(ptr)
@alias_diag = alias ptr (ptr), ptr @ext_diag
define i64 @main() {
entry:
  %p = inttoptr i64 77 to ptr
  %r = call ptr @alias_diag(ptr %p)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''
def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0057')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','tools/run_lean_alias_typecheck_0049.py','tools/run_lean_decl_alias_frames_0050.py','tools/run_lean_decl_alias_link_0051.py','tools/run_lean_decl_alias_actual_0052.py','tools/run_lean_auto_forwarder_0053.py','tools/run_lean_forwarder_void_link_0054.py','tools/run_lean_link_vararg_0055.py','tools/run_lean_multilink_collision_0056.py','tools/run_lean_link_alias_frame_0057.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','patches/lean_nano_llvm_alias_types_0047.patch','patches/lean_nano_llvm_alias_typecheck_0049.patch','patches/lean_nano_llvm_decl_alias_0050.patch','patches/lean_nano_llvm_explicit_alias_0052.patch','patches/lean_nano_llvm_auto_forwarder_0053.patch','patches/lean_nano_llvm_forwarder_void_0054.patch','patches/lean_nano_llvm_link_vararg_0055.patch','patches/lean_nano_llvm_multilink_collision_0056.patch','patches/lean_nano_llvm_link_alias_type_0057.patch','out/maru_socket_normalized_0039.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt','out/lean_alias_types_frame_0047_report.txt','out/lean_external_tag_0048_report.txt','out/lean_alias_typecheck_0049_report.txt','out/lean_decl_alias_frames_0050_report.txt','out/lean_decl_alias_link_0051_report.txt','out/lean_decl_alias_actual_0052_report.txt','out/lean_auto_forwarder_0053_report.txt','out/lean_forwarder_void_link_0054_report.txt','out/lean_link_vararg_0055_report.txt','out/lean_multilink_collision_0056_report.txt','out/lean_link_alias_frame_0057_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0058.sh').exists() and (ROOT/'00-prereg-0058.sha256').exists() and (ROOT/'00-prereg-0058.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0058.sh')
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={name:th(tree_files(path)) for name,path in [('unpatched',VENDOR),('v0044',VENDOR44),('v0045',VENDOR45),('v0046',VENDOR46),('v0047',VENDOR47),('v0049',VENDOR49),('v0050',VENDOR50),('v0052',VENDOR52),('v0053',VENDOR53),('v0054',VENDOR54),('v0055',VENDOR55),('v0056',VENDOR56),('v0057',VENDOR57),('v0058',VENDOR58)]}
    base_h={name:th(tree_files(BASE/'vendor'/rel)) for name,rel in [('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),('v0050','lean-nano-llvm-alias-0050'),('v0052','lean-nano-llvm-alias-0052'),('v0053','lean-nano-llvm-alias-0053'),('v0054','lean-nano-llvm-alias-0054'),('v0055','lean-nano-llvm-alias-0055'),('v0056','lean-nano-llvm-alias-0056'),('v0057','lean-nano-llvm-alias-0057')]}
    v58_files=tree_files(VENDOR58); diff58=sorted(k for k in set(ref_files)|set(v58_files) if ref_files.get(k)!=v58_files.get(k))
    run_differs_v57=v58_files.get('LeanNanoLlvm/Run.lean')!=tree_files(VENDOR57).get('LeanNanoLlvm/Run.lean')
    module_same_v57=v58_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==tree_files(VENDOR57).get('LeanNanoLlvm/AST/Parser/Module.lean')
    patch=ROOT/'patches/lean_nano_llvm_link_signature_policy_0058.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR58,timeout=900)
    exe=VENDOR58/'.lake/build/bin/lean-nano-llvm'
    th_path=LEAN/'MaruFrameModel0058.lean'; th_path.write_text(THEOREM_FILE)
    tr=run([TOOLCHAIN/'lake','env','lean',str(th_path)],cwd=VENDOR58,timeout=600)
    tout=(tr['stdout']+tr['stderr']).strip(); (OUT/'lean_frame_model_0058.log').write_text(tout+'\n')
    ax={}
    for m in re.finditer(r"'([^']+)' (?:depends on axioms: \[(.*?)\]|does not depend on any axioms)",tout):
        ax[m.group(1)]=[a.strip() for a in m.group(2).split(',') if a.strip()] if m.group(2) is not None else []
    axioms_ok=(tr['returncode']==0 and set(ax)==set(THEOREMS) and all(set(v)<=ALLOWED_AXIOMS for v in ax.values()) and 'sorryAx' not in tout and 'Lean.ofReduceBool' not in tout and 'trustCompiler' not in tout)
    dirp=LEAN/'link_policy_frame_0058'; dirp.mkdir(parents=True,exist_ok=True)
    files={}; results={}; passed=0; total=0
    def put(name,content):
        p=dirp/f'{name}.ll'; p.write_text(content); files[name]={'path':f'lean/link_policy_frame_0058/{name}.ll','sha256':sha(p)}; return str(p)
    # 1 positive matching declaration + definition
    a1=put('match_A','''declare ptr @ext(ptr)
@alias_ext = alias ptr (ptr), ptr @ext
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_ext(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
''')
    b1=put('match_B','''define ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}
''')
    rr=run([exe,'run','--deterministic','--link',b1,'--entry','main',a1],cwd=VENDOR58,timeout=120)
    outtxt=(rr['stdout']+rr['stderr']).strip(); ok1=(rr['returncode']==0 and outtxt=='OK: i64 42'); total+=1; passed+=ok1
    results['match']={'expected':42,'returncode':rr['returncode'],'output':outtxt[:200],'pass':ok1}
    # 2 conflicting declaration negative
    b2=put('conf_decl_B','declare ptr @ext(ptr)\n')
    c2=put('conf_decl_C','''declare ptr @ext()
define i64 @main() {
entry:
  %r = call ptr @ext()
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
''')
    rr=run([exe,'run','--deterministic','--link',b2,'--entry','main',c2],cwd=VENDOR58,timeout=120)
    out2=(rr['stdout']+rr['stderr']).strip(); conf_decl=(rr['returncode']==4 and 'LINK_ERROR' in out2 and 'conflicting declaration @ext' in out2)
    # 3 signature mismatch negative
    b3=put('sig_mismatch_B','declare ptr @ext()\n')
    c3=put('sig_mismatch_C','''define ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 1 to ptr
  ret ptr %r
}
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @ext(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
''')
    rr=run([exe,'run','--deterministic','--link',b3,'--entry','main',c3],cwd=VENDOR58,timeout=120)
    out3=(rr['stdout']+rr['stderr']).strip(); sig_mismatch=(rr['returncode']==4 and 'LINK_ERROR' in out3 and 'definition/declaration signature mismatch @ext' in out3)
    # 4 linked actual diag frame positive after policy
    allf=extract_functions(NOALIAS.read_text())
    diag=rename_func(allf['@"m_platform/diag-print-char.code"'],'@"m_platform/diag-print-char.code"','@ext_diag')
    fa=put('frame_A',FRAME_A)
    for w in (0,555):
        fb=put(f'frame_B_{w}',diag+'\n'+frame_b(w))
        rr=run([exe,'run','--deterministic','--link',fb,'--entry','main',fa],cwd=VENDOR58,timeout=120)
        outtxt=(rr['stdout']+rr['stderr']).strip(); exp=f'OK: i64 {w}'
        ok=(rr['returncode']==0 and outtxt==exp); total+=1; passed+=ok
        results[f'frame_{w}']={'expected':w,'returncode':rr['returncode'],'output':outtxt[:200],'pass':ok}
    summary={'version':'maru_v0.0058','gate':'G-MARU-LEAN-LINK-POLICY-FRAME-THEOREM-0058',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'tree_hashes':vh,'base_tree_hashes':base_h,'v58_diff_files':diff58,'module_same_as_v57':module_same_v57,'run_differs_from_v57':run_differs_v57,
        'patch_path':'patches/lean_nano_llvm_link_signature_policy_0058.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'theorems':{'file':'lean/MaruFrameModel0058.lean','sha256':sha(th_path),'returncode':tr['returncode'],'axioms':ax,'expected_names':THEOREMS,'allowed_axioms':sorted(ALLOWED_AXIOMS),'axioms_ok':axioms_ok},
      'cases':{'count':total,'pass':passed,'results':results,'files':files},
      'negatives':{'conflicting_declaration':{'returncode':rr['returncode'] if False else 4 if conf_decl else None,'output':out2[:300],'rejected':conf_decl},
        'signature_mismatch':{'returncode':4 if sig_mismatch else None,'output':out3[:300],'rejected':sig_mismatch}},
      'lean_cli_executions':total+2,'elapsed_s':None}
    out_path=OUT/'lean_link_policy_frame_theorem_0058.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN58 toolchain',summary['toolchain']['lean_version'],'v58 diff',diff58,'build',build['returncode'])
    print('LEAN58 theorems rc',tr['returncode'],'axioms',ax,'axioms_ok',axioms_ok)
    print('LEAN58 cases',passed,'/',total,'confdecl',conf_decl,out2[:80],'sigmis',sig_mismatch,out3[:80])
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and all(vh[k]==base_h[k] for k in ('v0044','v0045','v0046','v0047','v0049','v0050','v0052','v0053','v0054','v0055','v0056','v0057')))
    checks['v58_diff_module_and_run']=diff58==['LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and module_same_v57 and run_differs_v57
    checks['signature_policy_patch_saved']=patch.exists() and patch.stat().st_size>0 and 'checkLinkSignatures' in patch.read_text() and 'conflicting declaration' in patch.read_text() and 'definition/declaration signature mismatch' in patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v58_build_ok']=build['returncode']==0 and exe.exists()
    checks['theorems_3_compile']=tr['returncode']==0 and set(ax)==set(THEOREMS) and len(ax)==3
    checks['theorems_axioms_standard_only']=axioms_ok
    checks['cases_3_of_3']=total==3 and passed==3 and all(r['pass'] and r['returncode']==0 and r['output']==f"OK: i64 {r['expected']}" for r in results.values())
    checks['matching_plus_frames']=(results['match']['pass'] and results['frame_0']['pass'] and results['frame_555']['pass'])
    checks['conflicting_declaration_rejected']=conf_decl
    checks['signature_mismatch_rejected']=sig_mismatch
    checks['lean_cli_executions_5']=summary['lean_cli_executions']==5
    report_lines=[
      '# maru_v0.0058 — link declaration/signature compatibility policy + quantified external-frame precondition Lean theorems',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044-v0057 untouched; v58 diff {diff58}; build RC {build['returncode']}; patch `patches/lean_nano_llvm_link_signature_policy_0058.patch`",
      f"- Lean frame model theorems: RC {tr['returncode']}, axioms {ax} (standard-only {axioms_ok})",
      f"- positive cases: {passed}/{total} exact (matching decl+def=42; linked diag frames write0=0, write555=555)",
      f"- conflicting declaration: `{out2}` (rejected={conf_decl})",
      f"- definition/declaration mismatch: `{out3}` (rejected={sig_mismatch})",
      f"- total Lean CLI executions: {summary['lean_cli_executions']}",
      '- scope: link-time declaration/signature compatibility policy; Lean abstract frame model quantifies all Nat external returns and frame actions (noWrite/write w), proven with standard axioms; linked diag matrix remains actual IR execution evidence.',
    ]
    report=OUT/'lean_link_policy_frame_theorem_0058_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0058','gate':'G-MARU-LEAN-LINK-POLICY-FRAME-THEOREM-0058',
      'runner':{'path':'tools/run_lean_link_policy_frame_theorem_0058.py','sha256':sha(ROOT/'tools/run_lean_link_policy_frame_theorem_0058.py')},
      'patch':{'path':'patches/lean_nano_llvm_link_signature_policy_0058.patch','sha256':sha(patch)},
      'theorem_file':{'path':'lean/MaruFrameModel0058.lean','sha256':sha(th_path)},
      'case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0058.sh','sha256':sha(ROOT/'00-prereg-0058.sh')},
      'frozen_base':'/research/maru_v0.0057'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_link_policy_frame_theorem_0058_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_link_policy_frame_theorem_0058.py'),
      manifest['patch']['sha256']==sha(patch),manifest['theorem_file']['sha256']==sha(th_path),
      all(sha(ROOT/v['path'])==v['sha256'] for v in files.values()),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0058.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r2=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_link_alias_frame_0057.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0057_includes_v0036_to_v0056']={'returncode':r2.returncode,'stdout_tail':(r2.stdout or '')[-700:]}
    checks['retained_v0057_gate']=r2.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py'),('v0048','tools/run_lean_external_tag_0048.py'),('v0049','tools/run_lean_alias_typecheck_0049.py'),('v0050','tools/run_lean_decl_alias_frames_0050.py'),('v0051','tools/run_lean_decl_alias_link_0051.py'),('v0052','tools/run_lean_decl_alias_actual_0052.py'),('v0053','tools/run_lean_auto_forwarder_0053.py'),('v0054','tools/run_lean_forwarder_void_link_0054.py'),('v0055','tools/run_lean_link_vararg_0055.py'),('v0056','tools/run_lean_multilink_collision_0056.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0058','gate':'G-MARU-LEAN-LINK-POLICY-FRAME-THEOREM-0058','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_link_policy_frame_theorem_0058_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU58 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-LINK-POLICY-FRAME-THEOREM-0058','PASS' if ok else 'FAIL')
    if ok: print('V0058-MARU-LEAN-LINK-POLICY-FRAME-THEOREM-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
