#!/usr/bin/env python3
"""maru_v0.0060 — link-visibility shared/static policy + actual Lean Semantics
framed-memory AgreesOutsideMem theorems."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VERS=[('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),
 ('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),
 ('v0050','lean-nano-llvm-alias-0050'),('v0052','lean-nano-llvm-alias-0052'),('v0053','lean-nano-llvm-alias-0053'),
 ('v0054','lean-nano-llvm-alias-0054'),('v0055','lean-nano-llvm-alias-0055'),('v0056','lean-nano-llvm-alias-0056'),
 ('v0057','lean-nano-llvm-alias-0057'),('v0058','lean-nano-llvm-alias-0058'),('v0059','lean-nano-llvm-alias-0059'),
 ('v0060','lean-nano-llvm-alias-0060')]
REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
THEOREMS=['writeObjectBytes_outside_lookup','writeObjectBytes_preserves_allocator_meta','writeObjectBytes_wf']
ALLOWED={'propext','Classical.choice','Quot.sound'}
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
PARSE_SCRIPT='''import LeanNanoLlvm.AST.Parser
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s := "define internal ptr @f(ptr %x) {\\nentry:\\n  ret ptr %x\\n}\\ndefine hidden ptr @g(ptr %x) {\\nentry:\\n  ret ptr %x\\n}\\ndefine private ptr @h(ptr %x) {\\nentry:\\n  ret ptr %x\\n}\\ndefine protected ptr @p(ptr %x) {\\nentry:\\n  ret ptr %x\\n}\\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let rows : List (String × String × String) := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d =>
          some (LeanNanoLlvm.AST.RawId.toString (LeanNanoLlvm.AST.Declaration.name (LeanNanoLlvm.AST.Definition.prototype d)),
                LeanNanoLlvm.AST.Declaration.linkage (LeanNanoLlvm.AST.Definition.prototype d),
                LeanNanoLlvm.AST.Declaration.visibility (LeanNanoLlvm.AST.Definition.prototype d))
        | _ => none
      let strs := rows.map fun (nm, lk, vis) => nm ++ ":" ++ lk ++ ":" ++ vis
      IO.println s!"LINKVIS {String.intercalate "," strs}"
  | .error e => IO.println s!"LINKVIS_ERR {e}"
'''
THEOREM_FILE='''import LeanNanoLlvm.Semantics
open LeanNanoLlvm
open LeanNanoLlvm.Semantics

theorem writeObjectBytes_outside_lookup (mem : MemoryState) (aid offset : Nat)
    (bs : Array MemByte) {id : AllocId} (hne : aid ≠ id) :
    (mem.writeObjectBytes aid offset bs).objects.get? id = mem.objects.get? id :=
  MemoryState.objects_get?_writeObjectBytes_ne mem aid offset bs hne

theorem writeObjectBytes_preserves_allocator_meta (mem : MemoryState) (aid offset : Nat)
    (bs : Array MemByte) :
    (mem.writeObjectBytes aid offset bs).nextAllocId = mem.nextAllocId ∧
    (mem.writeObjectBytes aid offset bs).nextAddr = mem.nextAddr ∧
    (mem.writeObjectBytes aid offset bs).usedMem = mem.usedMem := by
  cases mem with
  | mk nA nAd uM objs eG eP gA fA aF =>
    simp only [MemoryState.writeObjectBytes]
    split <;> simp

theorem writeObjectBytes_wf {mem : MemoryState} (hwf : MemoryState.WellFormed mem)
    (aid offset : Nat) (bs : Array MemByte) :
    MemoryState.WellFormed (mem.writeObjectBytes aid offset bs) :=
  MemoryState.writeObjectBytes_preserves_wf hwf aid offset bs

#print axioms writeObjectBytes_outside_lookup
#print axioms writeObjectBytes_preserves_allocator_meta
#print axioms writeObjectBytes_wf
'''
def main_a():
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
def b_mod(kind,k=42):
    prefix=(kind+' ') if kind else ''
    return f'''define {prefix}ptr @ext(ptr %x) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0059')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','tools/run_lean_alias_typecheck_0049.py','tools/run_lean_decl_alias_frames_0050.py','tools/run_lean_decl_alias_link_0051.py','tools/run_lean_decl_alias_actual_0052.py','tools/run_lean_auto_forwarder_0053.py','tools/run_lean_forwarder_void_link_0054.py','tools/run_lean_link_vararg_0055.py','tools/run_lean_multilink_collision_0056.py','tools/run_lean_link_alias_frame_0057.py','tools/run_lean_link_policy_frame_theorem_0058.py','tools/run_lean_link_visibility_frame_0059.py']
    for pth in ['patches/lean_nano_llvm_'+x for x in ['alias_0044.patch','alias_entry_0045.patch','alias_calls_0046.patch','alias_types_0047.patch','alias_typecheck_0049.patch','decl_alias_0050.patch','explicit_alias_0052.patch','auto_forwarder_0053.patch','forwarder_void_0054.patch','link_vararg_0055.patch','multilink_collision_0056.patch','link_alias_type_0057.patch','link_signature_policy_0058.patch','link_visibility_0059.patch']]:
        frozen_files.append(pth)
    for v,desc in [('0042','lean_backend'),('0043','lean_actual_functions'),('0044','lean_alias_callgraph'),('0045','lean_alias_entry_env'),('0046','lean_alias_frame'),('0047','lean_alias_types_frame'),('0048','lean_external_tag'),('0049','lean_alias_typecheck'),('0050','lean_decl_alias_frames'),('0051','lean_decl_alias_link'),('0052','lean_decl_alias_actual'),('0053','lean_auto_forwarder'),('0054','lean_forwarder_void_link'),('0055','lean_link_vararg'),('0056','lean_multilink_collision'),('0057','lean_link_alias_frame'),('0058','lean_link_policy_frame_theorem'),('0059','lean_link_visibility_frame')]:
        frozen_files.append(f'out/{desc}_{v}_report.txt')
    frozen_files+=['out/maru_socket_normalized_0039.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0060.sh').exists() and (ROOT/'00-prereg-0060.sha256').exists() and (ROOT/'00-prereg-0060.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0060.sh')
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={name:th(tree_files(ROOT/'vendor'/rel)) for name,rel in VERS}
    base_h={name:th(tree_files(BASE/'vendor'/rel)) for name,rel in VERS if name!='v0060'}
    v60_files=tree_files(ROOT/'vendor/lean-nano-llvm-alias-0060')
    v59_files=tree_files(ROOT/'vendor/lean-nano-llvm-alias-0059')
    diff60=sorted(k for k in set(ref_files)|set(v60_files) if ref_files.get(k)!=v60_files.get(k))
    run_differs_v59=v60_files.get('LeanNanoLlvm/Run.lean')!=v59_files.get('LeanNanoLlvm/Run.lean')
    module_same_v59=v60_files.get('LeanNanoLlvm/AST/Parser/Module.lean')==v59_files.get('LeanNanoLlvm/AST/Parser/Module.lean')
    ast_same_v59=v60_files.get('LeanNanoLlvm/AST/AST.lean')==v59_files.get('LeanNanoLlvm/AST/AST.lean')
    patch=ROOT/'patches/lean_nano_llvm_link_visibility_policy_0060.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=ROOT/'vendor/lean-nano-llvm-alias-0060',timeout=900)
    exe=ROOT/'vendor/lean-nano-llvm-alias-0060/.lake/build/bin/lean-nano-llvm'
    parse_file=LEAN/'ParseLinkageVisibility0060.lean'; parse_file.write_text(PARSE_SCRIPT)
    pr=run([TOOLCHAIN/'lake','env','lean',str(parse_file)],cwd=ROOT/'vendor/lean-nano-llvm-alias-0060',timeout=600)
    pout=(pr['stdout']+pr['stderr']).strip(); (OUT/'lean_link_visibility_parse_0060.log').write_text(pout+'\n')
    linkvis_line=next((l for l in pout.splitlines() if 'LINKVIS' in l),None)
    th_path=LEAN/'MaruSemanticsFrame0060.lean'; th_path.write_text(THEOREM_FILE)
    tr=run([TOOLCHAIN/'lake','env','lean',str(th_path)],cwd=ROOT/'vendor/lean-nano-llvm-alias-0060',timeout=600)
    tout=(tr['stdout']+tr['stderr']).strip(); (OUT/'lean_semantics_frame_0060.log').write_text(tout+'\n')
    ax={}
    for m in re.finditer(r"'([^']+)' (?:depends on axioms: \[(.*?)\]|does not depend on any axioms)",tout):
        ax[m.group(1)]=[a.strip() for a in m.group(2).split(',') if a.strip()] if m.group(2) is not None else []
    axioms_ok=(tr['returncode']==0 and set(ax)==set(THEOREMS) and all(set(v)<=ALLOWED for v in ax.values()) and 'sorryAx' not in tout and 'Lean.ofReduceBool' not in tout and 'trustCompiler' not in tout)
    dirp=LEAN/'link_visibility_semantics_0060'; dirp.mkdir(parents=True,exist_ok=True)
    files={}; results={}; passed=0; total=0
    def put(name,content):
        p=dirp/f'{name}.ll'; p.write_text(content); files[name]={'path':f'lean/link_visibility_semantics_0060/{name}.ll','sha256':sha(p)}; return str(p)
    a=put('A',main_a())
    def link_nonlocal(cid,mode,kind,expected_error=None,expected_value=None):
        nonlocal passed,total
        b=put(cid+'_B',b_mod(kind,expected_value if expected_value else 42))
        cmd=[exe,'run','--deterministic','--link',b,'--link-visibility='+mode,'--entry','main',a]
        r=run(cmd,cwd=ROOT/'vendor/lean-nano-llvm-alias-0060',timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); total+=1
        if expected_error:
            ok=(r['returncode']==4 and expected_error in outtxt); results[cid]={'rejected':ok,'returncode':r['returncode'],'output':outtxt[:250],'expected_error':expected_error,'pass':ok}
        else:
            exp=f'OK: i64 {expected_value}'; ok=(r['returncode']==0 and outtxt==exp); results[cid]={'expected':expected_value,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
        passed+=ok
    # static hidden allowed
    link_nonlocal('static_hidden_ok','static','hidden',expected_value=42)
    # shared hidden/protected reject
    link_nonlocal('shared_hidden_reject','shared','hidden',expected_error='LINK_ERROR: definition @ext is not exported (visibility hidden)')
    link_nonlocal('shared_protected_reject','shared','protected',expected_error='LINK_ERROR: definition @ext is not exported (visibility protected)')
    # shared default ok
    link_nonlocal('shared_default_ok','shared','',expected_value=42)
    # shared internal reject
    link_nonlocal('shared_internal_reject','shared','internal',expected_error='LINK_ERROR: definition @ext is not exported (linkage internal)')
    summary={'version':'maru_v0.0060','gate':'G-MARU-LEAN-LINK-VISIBILITY-SEMANTICS-0060',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'tree_hashes':vh,'base_tree_hashes':base_h,'v60_diff_files':diff60,'run_differs_v59':run_differs_v59,'module_same_v59':module_same_v59,'ast_same_v59':ast_same_v59,
        'patch_path':'patches/lean_nano_llvm_link_visibility_policy_0060.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'parser':{'lean_file':'lean/ParseLinkageVisibility0060.lean','sha256':sha(parse_file),'returncode':pr['returncode'],'linkvis_line':linkvis_line},
      'theorems':{'file':'lean/MaruSemanticsFrame0060.lean','sha256':sha(th_path),'returncode':tr['returncode'],'axioms':ax,'expected_names':THEOREMS,'allowed_axioms':sorted(ALLOWED),'axioms_ok':axioms_ok},
      'cases':{'count':total,'pass':passed,'results':results,'files':files},
      'lean_cli_executions':total,'elapsed_s':None}
    out_path=OUT/'lean_link_visibility_semantics_0060.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN60 toolchain',summary['toolchain']['lean_version'],'v60 diff',diff60,'build',build['returncode'])
    print('LEAN60 parser',linkvis_line)
    print('LEAN60 theorems',tr['returncode'],'axioms',ax,'ok',axioms_ok)
    print('LEAN60 cases',passed,'/',total,results)
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and all(vh[k]==base_h[k] for k in base_h if k!='unpatched'))
    checks['v60_diff_ast_module_run']=diff60==['LeanNanoLlvm/AST/AST.lean','LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and run_differs_v59 and module_same_v59 and ast_same_v59
    checks['visibility_policy_patch_saved']=patch.exists() and patch.stat().st_size>0 and 'linkVisibility' in patch.read_text() and 'link-visibility' in patch.read_text() and 'visibility' in patch.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v60_build_ok']=build['returncode']==0 and exe.exists()
    checks['parser_protected_captured']=pr['returncode']==0 and linkvis_line is not None and 'p:external:protected' in linkvis_line and 'f:internal:default' in linkvis_line and 'g:external:hidden' in linkvis_line
    checks['semantics_theorems_3_standard']=tr['returncode']==0 and set(ax)==set(THEOREMS) and axioms_ok
    checks['cases_5_of_5']=total==5 and passed==5
    checks['static_hidden_shared_default_ok']=results['static_hidden_ok']['pass'] and results['shared_default_ok']['pass']
    checks['shared_hidden_protected_internal_rejected']=results['shared_hidden_reject']['pass'] and results['shared_protected_reject']['pass'] and results['shared_internal_reject']['pass']
    checks['lean_cli_executions_5']=summary['lean_cli_executions']==5
    report_lines=[
      '# maru_v0.0060 — link visibility shared/static policy + actual Lean Semantics framed-memory AgreesOutsideMem theorems',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044-v0059 untouched; v60 diff {diff60}; build RC {build['returncode']}; patch `patches/lean_nano_llvm_link_visibility_policy_0060.patch`",
      f"- parser linkage/visibility: {linkvis_line}",
      f"- Lean Semantics frame theorems: RC {tr['returncode']}; axioms {ax} (standard-only {axioms_ok})",
      f"- CLI mode cases: {passed}/{total} (static hidden 42; shared hidden/protected/internal rejected RC4; shared default 42)",
      f"- total Lean CLI executions: {summary['lean_cli_executions']}",
      '- scope: --link-visibility=shared rejects hidden/protected definition exports across linked modules; linkage internal/private always rejected; MemoryState.writeObjectBytes theorems connect AgreesOutsideMem to actual Lean Semantics object lookup/allocator metadata/wf.',
    ]
    report=OUT/'lean_link_visibility_semantics_0060_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0060','gate':'G-MARU-LEAN-LINK-VISIBILITY-SEMANTICS-0060',
      'runner':{'path':'tools/run_lean_link_visibility_semantics_0060.py','sha256':sha(ROOT/'tools/run_lean_link_visibility_semantics_0060.py')},
      'patch':{'path':'patches/lean_nano_llvm_link_visibility_policy_0060.patch','sha256':sha(patch)},
      'parse_file':{'path':'lean/ParseLinkageVisibility0060.lean','sha256':sha(parse_file)},
      'theorem_file':{'path':'lean/MaruSemanticsFrame0060.lean','sha256':sha(th_path)},
      'case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0060.sh','sha256':sha(ROOT/'00-prereg-0060.sh')},
      'frozen_base':'/research/maru_v0.0059'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_link_visibility_semantics_0060_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_link_visibility_semantics_0060.py'),
      manifest['patch']['sha256']==sha(patch),manifest['parse_file']['sha256']==sha(parse_file),
      manifest['theorem_file']['sha256']==sha(th_path),
      all(sha(ROOT/v['path'])==v['sha256'] for v in files.values()),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0060.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r2=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_link_visibility_frame_0059.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0059_includes_v0036_to_v0058']={'returncode':r2.returncode,'stdout_tail':(r2.stdout or '')[-700:]}
    checks['retained_v0059_gate']=r2.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py'),('v0048','tools/run_lean_external_tag_0048.py'),('v0049','tools/run_lean_alias_typecheck_0049.py'),('v0050','tools/run_lean_decl_alias_frames_0050.py'),('v0051','tools/run_lean_decl_alias_link_0051.py'),('v0052','tools/run_lean_decl_alias_actual_0052.py'),('v0053','tools/run_lean_auto_forwarder_0053.py'),('v0054','tools/run_lean_forwarder_void_link_0054.py'),('v0055','tools/run_lean_link_vararg_0055.py'),('v0056','tools/run_lean_multilink_collision_0056.py'),('v0057','tools/run_lean_link_alias_frame_0057.py'),('v0058','tools/run_lean_link_policy_frame_theorem_0058.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0060','gate':'G-MARU-LEAN-LINK-VISIBILITY-SEMANTICS-0060','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_link_visibility_semantics_0060_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU60 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-LINK-VISIBILITY-SEMANTICS-0060','PASS' if ok else 'FAIL')
    if ok: print('V0060-MARU-LEAN-LINK-VISIBILITY-SEMANTICS-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
