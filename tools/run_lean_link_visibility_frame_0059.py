#!/usr/bin/env python3
"""maru_v0.0059 — parser linkage/visibility + link export policy +
framed-memory AgreesOutsideMem abstract Lean theorems."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'
VERS=[('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),
 ('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),
 ('v0050','lean-nano-llvm-alias-0050'),('v0052','lean-nano-llvm-alias-0052'),('v0053','lean-nano-llvm-alias-0053'),
 ('v0054','lean-nano-llvm-alias-0054'),('v0055','lean-nano-llvm-alias-0055'),('v0056','lean-nano-llvm-alias-0056'),
 ('v0057','lean-nano-llvm-alias-0057'),('v0058','lean-nano-llvm-alias-0058'),('v0059','lean-nano-llvm-alias-0059')]
REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
FULL=OUT/'maru_socket_normalized_0039.ll'
THEOREMS=['frameWrite_agrees_outside','frameDiag_noWrite_local_preserved','frameDiag_write_local_equals_w','frameDiag_outside_preserved','frameDiag_result_noWrite','frameDiag_result_write']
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
  let s := "define internal ptr @f(ptr %x) {\\nentry:\\n  ret ptr %x\\n}\\ndefine hidden ptr @g(ptr %x) {\\nentry:\\n  ret ptr %x\\n}\\ndefine private ptr @h(ptr %x) {\\nentry:\\n  ret ptr %x\\n}\\n"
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
#eval do
  let s ← IO.FS.readFile "__FULL_PATH__"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let defs := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition _ => some 1
        | _ => none
      let decls := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.declaration _ => some 1
        | _ => none
      let globs := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.global _ => some 1
        | _ => none
      IO.println s!"FULL_PARSE_OK entities={pm.topLevel.entities.length} definitions={defs.length} declarations={decls.length} globals={globs.length} aliases={pm.aliasRecords.length} alias_types={pm.aliasTypes.length} tokens={pm.tokens.size}"
  | .error e => IO.println s!"FULL_PARSE_ERR {e}"
'''
THEOREM_FILE='''structure FrameMem where
  localMem : Nat
  outside : Nat

inductive ExtFrameAction
  | noWrite
  | write (value : Nat)

def frameWrite (m : FrameMem) (w : Nat) : FrameMem :=
  { m with localMem := w }

def frameDiag (input extReturn : Nat) (m : FrameMem) : ExtFrameAction → FrameMem × Nat
  | .noWrite => (m, input)
  | .write w => (frameWrite m w, w)

theorem frameWrite_agrees_outside (m : FrameMem) (w : Nat) :
    (frameWrite m w).outside = m.outside := rfl

theorem frameDiag_noWrite_local_preserved (input extReturn : Nat) (m : FrameMem) :
    (frameDiag input extReturn m .noWrite).1.localMem = m.localMem := rfl

theorem frameDiag_write_local_equals_w (input extReturn : Nat) (m : FrameMem) (w : Nat) :
    (frameDiag input extReturn m (.write w)).1.localMem = w := rfl

theorem frameDiag_outside_preserved (input extReturn : Nat) (m : FrameMem)
    (act : ExtFrameAction) :
    (frameDiag input extReturn m act).1.outside = m.outside := by
  cases act <;> rfl

theorem frameDiag_result_noWrite (input extReturn : Nat) (m : FrameMem) :
    (frameDiag input extReturn m .noWrite).2 = input := rfl

theorem frameDiag_result_write (input extReturn : Nat) (m : FrameMem) (w : Nat) :
    (frameDiag input extReturn m (.write w)).2 = w := rfl

#print axioms frameWrite_agrees_outside
#print axioms frameDiag_noWrite_local_preserved
#print axioms frameDiag_write_local_equals_w
#print axioms frameDiag_outside_preserved
#print axioms frameDiag_result_noWrite
#print axioms frameDiag_result_write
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
def direct_mod(linkage,k):
    return f'''define {linkage} ptr @ext(ptr %x) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
define i64 @main() {{
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @ext(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}}
'''
def link_b(linkage,k):
    prefix=(linkage+' ') if linkage else ''
    return f'''define {prefix}ptr @ext(ptr %x) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0058')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','tools/run_lean_alias_typecheck_0049.py','tools/run_lean_decl_alias_frames_0050.py','tools/run_lean_decl_alias_link_0051.py','tools/run_lean_decl_alias_actual_0052.py','tools/run_lean_auto_forwarder_0053.py','tools/run_lean_forwarder_void_link_0054.py','tools/run_lean_link_vararg_0055.py','tools/run_lean_multilink_collision_0056.py','tools/run_lean_link_alias_frame_0057.py','tools/run_lean_link_policy_frame_theorem_0058.py']
    # add stable patches/out reports up to v58
    for pth in ['patches/lean_nano_llvm_'+x for x in ['alias_0044.patch','alias_entry_0045.patch','alias_calls_0046.patch','alias_types_0047.patch','alias_typecheck_0049.patch','decl_alias_0050.patch','explicit_alias_0052.patch','auto_forwarder_0053.patch','forwarder_void_0054.patch','link_vararg_0055.patch','multilink_collision_0056.patch','link_alias_type_0057.patch','link_signature_policy_0058.patch']]:
        frozen_files.append(pth)
    for v in ['0042','0043','0044','0045','0046','0047','0048','0049','0050','0051','0052','0053','0054','0055','0056','0057','0058']:
        name={'0042':'lean_backend','0043':'lean_actual_functions','0044':'lean_alias_callgraph','0045':'lean_alias_entry_env','0046':'lean_alias_frame','0047':'lean_alias_types_frame','0048':'lean_external_tag','0049':'lean_alias_typecheck','0050':'lean_decl_alias_frames','0051':'lean_decl_alias_link','0052':'lean_decl_alias_actual','0053':'lean_auto_forwarder','0054':'lean_forwarder_void_link','0055':'lean_link_vararg','0056':'lean_multilink_collision','0057':'lean_link_alias_frame','0058':'lean_link_policy_frame_theorem'}[v]
        frozen_files.append(f'out/{name}_{v}_report.txt')
    frozen_files+=['out/maru_socket_normalized_0039.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0059.sh').exists() and (ROOT/'00-prereg-0059.sha256').exists() and (ROOT/'00-prereg-0059.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0059.sh')
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={name:th(tree_files(ROOT/'vendor'/rel)) for name,rel in VERS}
    base_h={name:th(tree_files(BASE/'vendor'/rel)) for name,rel in VERS if name!='v0059'}
    v59_files=tree_files(ROOT/'vendor/lean-nano-llvm-alias-0059')
    diff59=sorted(k for k in set(ref_files)|set(v59_files) if ref_files.get(k)!=v59_files.get(k))
    v58_files=tree_files(ROOT/'vendor/lean-nano-llvm-alias-0058')
    run_differs_v58=v59_files.get('LeanNanoLlvm/Run.lean')!=v58_files.get('LeanNanoLlvm/Run.lean')
    module_differs_v58=v59_files.get('LeanNanoLlvm/AST/Parser/Module.lean')!=v58_files.get('LeanNanoLlvm/AST/Parser/Module.lean')
    ast_differs_v58=v59_files.get('LeanNanoLlvm/AST/AST.lean')!=v58_files.get('LeanNanoLlvm/AST/AST.lean')
    patch=ROOT/'patches/lean_nano_llvm_link_visibility_0059.patch'
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=ROOT/'vendor/lean-nano-llvm-alias-0059',timeout=900)
    exe=ROOT/'vendor/lean-nano-llvm-alias-0059/.lake/build/bin/lean-nano-llvm'
    # parser script
    parse_file=LEAN/'ParseLinkageVisibility0059.lean'; parse_file.write_text(PARSE_SCRIPT.replace('__FULL_PATH__',str(FULL)))
    pr=run([TOOLCHAIN/'lake','env','lean',str(parse_file)],cwd=ROOT/'vendor/lean-nano-llvm-alias-0059',timeout=600)
    pout=(pr['stdout']+pr['stderr']).strip(); (OUT/'lean_linkage_visibility_parse_0059.log').write_text(pout+'\n')
    linkvis_line=next((l for l in pout.splitlines() if 'LINKVIS' in l),None)
    full_line=next((l for l in pout.splitlines() if 'FULL_PARSE_OK' in l),None)
    # theorem file
    th_path=LEAN/'MaruFrameAgree0059.lean'; th_path.write_text(THEOREM_FILE)
    tr=run([TOOLCHAIN/'lake','env','lean',str(th_path)],cwd=ROOT/'vendor/lean-nano-llvm-alias-0059',timeout=600)
    tout=(tr['stdout']+tr['stderr']).strip(); (OUT/'lean_frame_agree_0059.log').write_text(tout+'\n')
    ax={}
    for m in re.finditer(r"'([^']+)' (?:depends on axioms: \[(.*?)\]|does not depend on any axioms)",tout):
        ax[m.group(1)]=[a.strip() for a in m.group(2).split(',') if a.strip()] if m.group(2) is not None else []
    axioms_ok=(tr['returncode']==0 and set(ax)==set(THEOREMS) and all(set(v)<=ALLOWED for v in ax.values()) and 'sorryAx' not in tout and 'Lean.ofReduceBool' not in tout and 'trustCompiler' not in tout)
    dirp=LEAN/'link_visibility_frame_0059'; dirp.mkdir(parents=True,exist_ok=True)
    files={}; results={}; passed=0; total=0
    def put(name,content):
        p=dirp/f'{name}.ll'; p.write_text(content); files[name]={'path':f'lean/link_visibility_frame_0059/{name}.ll','sha256':sha(p)}; return str(p)
    # direct internal/private
    for linkv,k in (('internal',42),('private',43)):
        cid=f'direct_{linkv}'; p=put(cid,direct_mod(linkv,k)); rr=run([exe,'run','--deterministic',str(p)],cwd=ROOT/'vendor/lean-nano-llvm-alias-0059',timeout=120)
        outtxt=(rr['stdout']+rr['stderr']).strip(); exp=f'OK: i64 {k}'; ok=(rr['returncode']==0 and outtxt==exp); total+=1; passed+=ok
        results[cid]={'expected':k,'returncode':rr['returncode'],'output':outtxt[:200],'pass':ok}
    # link A
    a=put('link_A',main_a())
    # internal/private link rejection
    for linkv in ('internal','private'):
        cid=f'link_{linkv}_reject'; b=put(cid+'_B',link_b(linkv,42))
        rr=run([exe,'run','--deterministic','--link',b,'--entry','main',a],cwd=ROOT/'vendor/lean-nano-llvm-alias-0059',timeout=120)
        outtxt=(rr['stdout']+rr['stderr']).strip()
        msg=f'LINK_ERROR: definition @ext is not exported (linkage {linkv})'
        rej=(rr['returncode']==4 and msg in outtxt); total+=1; passed+=rej
        results[cid]={'rejected':rej,'returncode':rr['returncode'],'output':outtxt[:200],'expected_error':msg,'pass':rej}
    # external default and hidden positive links
    for cid,linkv,k in (('link_external_ok','',42),('link_hidden_ok','hidden',42)):
        b=put(cid+'_B',link_b(linkv,k))
        rr=run([exe,'run','--deterministic','--link',b,'--entry','main',a],cwd=ROOT/'vendor/lean-nano-llvm-alias-0059',timeout=120)
        outtxt=(rr['stdout']+rr['stderr']).strip(); exp=f'OK: i64 {k}'; ok=(rr['returncode']==0 and outtxt==exp); total+=1; passed+=ok
        results[cid]={'expected':k,'returncode':rr['returncode'],'output':outtxt[:200],'pass':ok}
    summary={'version':'maru_v0.0059','gate':'G-MARU-LEAN-LINK-VISIBILITY-0059',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'tree_hashes':vh,'base_tree_hashes':base_h,'v59_diff_files':diff59,'run_differs_v58':run_differs_v58,'module_differs_v58':module_differs_v58,'ast_differs_v58':ast_differs_v58,
        'patch_path':'patches/lean_nano_llvm_link_visibility_0059.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'parser':{'lean_file':'lean/ParseLinkageVisibility0059.lean','sha256':sha(parse_file),'returncode':pr['returncode'],'linkvis_line':linkvis_line,'full_line':full_line},
      'theorems':{'file':'lean/MaruFrameAgree0059.lean','sha256':sha(th_path),'returncode':tr['returncode'],'axioms':ax,'expected_names':THEOREMS,'allowed_axioms':sorted(ALLOWED),'axioms_ok':axioms_ok},
      'cases':{'count':total,'pass':passed,'results':results,'files':files},
      'lean_cli_executions':total,'elapsed_s':None}
    out_path=OUT/'lean_link_visibility_frame_0059.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN59 toolchain',summary['toolchain']['lean_version'],'v59 diff',diff59,'build',build['returncode'])
    print('LEAN59 parser',linkvis_line); print('LEAN59 full',full_line)
    print('LEAN59 theorems',tr['returncode'],'axioms',ax)
    print('LEAN59 cases',passed,'/',total,results)
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and all(vh[k]==base_h[k] for k in base_h if k!='unpatched'))
    checks['v59_diff_ast_module_run']=diff59==['LeanNanoLlvm/AST/AST.lean','LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean'] and ast_differs_v58 and module_differs_v58 and run_differs_v58
    checks['visibility_patch_saved']=patch.exists() and patch.stat().st_size>0 and all(s in patch.read_text() for s in ['linkage      : String','takeLinkageVis','is not exported'])
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v59_build_ok']=build['returncode']==0 and exe.exists()
    checks['parser_linkvis_captured']=pr['returncode']==0 and linkvis_line is not None and 'f:internal:default' in linkvis_line and 'g:external:hidden' in linkvis_line and 'h:private:default' in linkvis_line
    checks['full_normalized_parse_unchanged']=full_line is not None and 'entities=3516' in full_line and 'definitions=509' in full_line and 'declarations=191' in full_line and 'globals=2816' in full_line and 'aliases=2' in full_line and 'alias_types=2' in full_line and 'tokens=344639' in full_line
    checks['theorems_6_compile_standard']=tr['returncode']==0 and set(ax)==set(THEOREMS) and axioms_ok
    checks['cases_6_of_6']=total==6 and passed==6
    checks['direct_internal_private_2']=results['direct_internal']['pass'] and results['direct_private']['pass']
    checks['linked_internal_private_rejected_2']=results['link_internal_reject']['pass'] and results['link_private_reject']['pass']
    checks['linked_external_hidden_ok_2']=results['link_external_ok']['pass'] and results['link_hidden_ok']['pass']
    checks['lean_cli_executions_6']=summary['lean_cli_executions']==6
    report_lines=[
      '# maru_v0.0059 — parser linkage/visibility + link export policy + framed-memory AgreesOutsideMem abstract theorems',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- vendor: reference/unpatched/v0044-v0058 untouched; v59 diff {diff59}; build RC {build['returncode']}; patch `patches/lean_nano_llvm_link_visibility_0059.patch`",
      f"- parser linkage/visibility: {linkvis_line}",
      f"- full normalized parse: {full_line}",
      f"- frame theorems: RC {tr['returncode']}; axioms {ax}",
      f"- CLI cases: {passed}/{total} (direct internal 42, direct private 43; linked internal/private rejected; linked external/hidden 42)",
      f"- total Lean CLI executions: {summary['lean_cli_executions']}",
      '- scope: Declaration records linkage/visibility; internal/private definitions cannot satisfy cross-module references; hidden visibility definition links; abstract FrameMem AgreesOutsideMem theorems quantify all Nat values with standard/no axioms.',
    ]
    report=OUT/'lean_link_visibility_frame_0059_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0059','gate':'G-MARU-LEAN-LINK-VISIBILITY-0059',
      'runner':{'path':'tools/run_lean_link_visibility_frame_0059.py','sha256':sha(ROOT/'tools/run_lean_link_visibility_frame_0059.py')},
      'patch':{'path':'patches/lean_nano_llvm_link_visibility_0059.patch','sha256':sha(patch)},
      'parse_file':{'path':'lean/ParseLinkageVisibility0059.lean','sha256':sha(parse_file)},
      'theorem_file':{'path':'lean/MaruFrameAgree0059.lean','sha256':sha(th_path)},
      'case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0059.sh','sha256':sha(ROOT/'00-prereg-0059.sh')},
      'frozen_base':'/research/maru_v0.0058'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_link_visibility_frame_0059_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_link_visibility_frame_0059.py'),
      manifest['patch']['sha256']==sha(patch),manifest['parse_file']['sha256']==sha(parse_file),
      manifest['theorem_file']['sha256']==sha(th_path),
      all(sha(ROOT/v['path'])==v['sha256'] for v in files.values()),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0059.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r2=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_link_policy_frame_theorem_0058.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0058_includes_v0036_to_v0057']={'returncode':r2.returncode,'stdout_tail':(r2.stdout or '')[-700:]}
    checks['retained_v0058_gate']=r2.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py'),('v0048','tools/run_lean_external_tag_0048.py'),('v0049','tools/run_lean_alias_typecheck_0049.py'),('v0050','tools/run_lean_decl_alias_frames_0050.py'),('v0051','tools/run_lean_decl_alias_link_0051.py'),('v0052','tools/run_lean_decl_alias_actual_0052.py'),('v0053','tools/run_lean_auto_forwarder_0053.py'),('v0054','tools/run_lean_forwarder_void_link_0054.py'),('v0055','tools/run_lean_link_vararg_0055.py'),('v0056','tools/run_lean_multilink_collision_0056.py'),('v0057','tools/run_lean_link_alias_frame_0057.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0059','gate':'G-MARU-LEAN-LINK-VISIBILITY-0059','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,
           'prereg_deviations':['FrameMem field renamed local -> localMem because `local` is a reserved keyword in Lean; theorem statements use localMem equivalent to prereg local field.']}
    (OUT/'lean_link_visibility_frame_0059_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU59 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-LINK-VISIBILITY-0059','PASS' if ok else 'FAIL')
    if ok: print('V0059-MARU-LEAN-LINK-VISIBILITY-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
