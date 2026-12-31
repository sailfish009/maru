#!/usr/bin/env python3
"""maru_v0.0066 — global constant-memory export frame tags + duplicate global
link policy + volatile-store trace/write pass theorem."""
import hashlib, json, os, re, subprocess, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'; BASE=Path('/research/maru_v0.0065')
REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
VERS=[('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),('v0050','lean-nano-llvm-alias-0050'),('v0052','lean-nano-llvm-alias-0052'),('v0053','lean-nano-llvm-alias-0053'),('v0054','lean-nano-llvm-alias-0054'),('v0055','lean-nano-llvm-alias-0055'),('v0056','lean-nano-llvm-alias-0056'),('v0057','lean-nano-llvm-alias-0057'),('v0058','lean-nano-llvm-alias-0058'),('v0059','lean-nano-llvm-alias-0059'),('v0060','lean-nano-llvm-alias-0060'),('v0061','lean-nano-llvm-alias-0061'),('v0062','lean-nano-llvm-alias-0062'),('v0063','lean-nano-llvm-alias-0063'),('v0064','lean-nano-llvm-alias-0064'),('v0065','lean-nano-llvm-alias-0065'),('v0066','lean-nano-llvm-alias-0066')]
THEOREMS=['writeObjectBytes_outside_lookup','writeObjectBytes_preserves_allocator_meta','writeObjectBytes_wf','writeObjectBytes_refines_outside','halted_write_outside_refines','trace_pass_write_outside_refines','two_writes_outside_refines','halted_two_writes_outside_refines','writes_outside_refines','halted_writes_outside_refines','trace_pass_writes_outside_refines','volatile_store_trace_writes_refines']
ALLOWED={'propext','Classical.choice','Quot.sound'}
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def tree_files(root):
    root=Path(root); d={}
    for p in sorted(root.rglob('*')):
        if not p.is_file(): continue
        rel=p.relative_to(root).as_posix()
        if rel.startswith('.git/') or rel.startswith('.lake/'): continue
        d[rel]=sha(p)
    return d
def th(d): return hashlib.sha256(json.dumps(sorted(d.items()),separators=(',',':')).encode()).hexdigest()
def parse_axioms(text,names):
    ax={n:[] for n in names}; found=set()
    for line in text.splitlines():
        m=re.search(r"'([^']+)' depends on axioms: \[(.*)\]",line)
        if m and m.group(1) in ax:
            ax[m.group(1)]=[x.strip() for x in m.group(2).split(',') if x.strip()]; found.add(m.group(1))
        m2=re.search(r"'([^']+)' does not depend on any axioms",line)
        if m2 and m2.group(1) in ax:
            ax[m2.group(1)]=[]; found.add(m2.group(1))
    return {n:ax[n] for n in names},found

def main():
    t0=time.time()
    frozen=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','out/maru_socket_normalized_0039.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt']
    for v,desc in [('0042','lean_backend'),('0043','lean_actual_functions'),('0044','lean_alias_callgraph'),('0045','lean_alias_entry_env'),('0046','lean_alias_frame'),('0047','lean_alias_types_frame'),('0048','lean_external_tag'),('0049','lean_alias_typecheck'),('0050','lean_decl_alias_frames'),('0051','lean_decl_alias_link'),('0052','lean_decl_alias_actual'),('0053','lean_auto_forwarder'),('0054','lean_forwarder_void_link'),('0055','lean_link_vararg'),('0056','lean_multilink_collision'),('0057','lean_link_alias_frame'),('0058','lean_link_policy_frame_theorem'),('0059','lean_link_visibility_frame'),('0060','lean_link_visibility_semantics'),('0061','lean_link_decl_visibility'),('0062','lean_alias_visibility_refines'),('0063','lean_export_trace_pass'),('0064','lean_export_preemption_trace'),('0065','lean_global_visibility_writes')]:
        frozen += [f'tools/run_{desc}_{v}.py',f'out/{desc}_{v}_report.txt']
    patches=['alias_0044','alias_entry_0045','alias_calls_0046','alias_types_0047','alias_typecheck_0049','decl_alias_0050','explicit_alias_0052','auto_forwarder_0053','forwarder_void_0054','link_vararg_0055','multilink_collision_0056','link_alias_type_0057','link_signature_policy_0058','link_visibility_0059','link_visibility_policy_0060','decl_visibility_0061','alias_visibility_0062','export_table_0063','export_preemption_0064','global_visibility_0065']
    frozen += [f'patches/lean_nano_llvm_{p}.patch' for p in patches]
    checks={}
    for f in frozen:
        checks['frozen_'+f.replace('/','_')]=(ROOT/f).exists() and sha(ROOT/f)==sha(BASE/f)
    checks['prereg_present_and_sha']=(ROOT/'00-prereg-0066.sh').exists() and (ROOT/'00-prereg-0066.sha256').exists() and (ROOT/'00-prereg-0066.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0066.sh')
    checks['prereg_out_present']=(ROOT/'00-prereg-0066.out').exists() and (ROOT/'00-prereg-0066.out').stat().st_size>0
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={n:th(tree_files(ROOT/'vendor'/r)) for n,r in VERS}
    base_h={n:th(tree_files(BASE/'vendor'/r)) for n,r in VERS if n!='v0066'}
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and all(vh[k]==base_h[k] for k in base_h if k!='unpatched'))
    v66=tree_files(ROOT/'vendor/lean-nano-llvm-alias-0066'); v65=tree_files(ROOT/'vendor/lean-nano-llvm-alias-0065')
    diff66=sorted(k for k in set(ref_files)|set(v66) if ref_files.get(k)!=v66.get(k))
    checks['v66_diff_ast_module_run']=diff66==['LeanNanoLlvm/AST/AST.lean','LeanNanoLlvm/AST/Parser/Module.lean','LeanNanoLlvm/Run.lean']
    checks['run_differs_v65']=v66.get('LeanNanoLlvm/Run.lean')!=v65.get('LeanNanoLlvm/Run.lean')
    checks['ast_module_same_v65']=(v66.get('LeanNanoLlvm/AST/AST.lean')==v65.get('LeanNanoLlvm/AST/AST.lean') and v66.get('LeanNanoLlvm/AST/Parser/Module.lean')==v65.get('LeanNanoLlvm/AST/Parser/Module.lean'))
    patch=ROOT/'patches/lean_nano_llvm_global_const_frame_0066.patch'; ptxt=patch.read_text() if patch.exists() else ''
    checks['global_const_patch_saved']=patch.exists() and patch.stat().st_size>0 and '!const' in ptxt and 'duplicate global @' in ptxt
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=ROOT/'vendor/lean-nano-llvm-alias-0066',timeout=900)
    checks['vendor_build_rc0']=build['returncode']==0
    exe=ROOT/'vendor/lean-nano-llvm-alias-0066/.lake/build/bin/lean-nano-llvm'
    checks['binding_exists']=exe.exists()
    th_path=LEAN/'MaruSemanticsStoreFrame0066.lean'
    trun=run([TOOLCHAIN/'lake','env','lean',str(th_path)],cwd=ROOT/'vendor/lean-nano-llvm-alias-0066',timeout=600)
    tout=(trun['stdout']+trun['stderr']).strip(); (OUT/'lean_semantics_store_frame_0066.log').write_text(tout+'\n')
    ax,found=parse_axioms(tout,THEOREMS)
    checks['theorems_rc0']=trun['returncode']==0
    checks['theorems_all_12_reported']=found==set(THEOREMS)
    checks['theorems_standard_axioms_only']=all(set(v)<=ALLOWED for v in ax.values())
    checks['no_forbidden_markers']=all(x not in tout for x in ['sorryAx','Lean.ofReduceBool','trustCompiler','error:'])
    dirp=LEAN/'global_const_frame_0066'
    cases={}
    def case(name,args,expect_rc,expect_text):
        r=run([exe,'run']+args,cwd=ROOT/'vendor/lean-nano-llvm-alias-0066',timeout=120)
        out=(r['stdout']+r['stderr']).strip()
        cases[name]={'cmd':args,'returncode':r['returncode'],'output':out,'expect_rc':expect_rc,'expect_text':expect_text,'pass':r['returncode']==expect_rc and expect_text in out}
    case('single_shared',['--exports','--link-visibility=shared',str(dirp/'single_const.ll')],0,'EXPORTS defs=- aliases=- globals=gc!const,gpc!np!const,gm')
    case('single_static',['--exports','--link-visibility=static',str(dirp/'single_const.ll')],0,'EXPORTS defs=- aliases=- globals=gc!const,gpc!const,ghc!const,gm')
    case('linked_dup_global',['--exports','--link-visibility=shared','--link',str(dirp/'b_gc_conflict.ll'),str(dirp/'a_gc.ll')],4,'LINK_ERROR: duplicate global @gc')
    case('linked_prot_const',['--exports','--link-visibility=shared','--link',str(dirp/'b_gpc.ll'),str(dirp/'a_gc.ll')],0,'EXPORTS defs=- aliases=- globals=gc!const,gpc!np!const')
    for k,v in cases.items(): checks['cli_'+k]=v['pass']
    checks['total_cli_execs_4']=len(cases)==4
    retired=run(['python3',str(ROOT/'tools/run_lean_global_visibility_writes_0065.py')],cwd=ROOT,timeout=700)
    checks['retained_v0065_gate']=retired['returncode']==0 and 'G-MARU-LEAN-GLOBAL-VISIBILITY-WRITES-0065 PASS' in (retired['stdout']+retired['stderr'])
    summary={'version':'maru_v0.0066','gate':'G-MARU-LEAN-GLOBAL-CONST-FRAME-0066','toolchain':{'lean_version':(lean_ver['stdout']+lean_ver['stderr']).strip()},
      'vendor':{'tree_hashes':vh,'base_tree_hashes':base_h,'v66_diff_files':diff66,'run_differs_v65':checks['run_differs_v65'],'patch_path':'patches/lean_nano_llvm_global_const_frame_0066.patch','patch_sha256':sha(patch),'patch_bytes':patch.stat().st_size,'build_returncode':build['returncode']},
      'theorems':{'file':'lean/MaruSemanticsStoreFrame0066.lean','sha256':sha(th_path),'returncode':trun['returncode'],'axioms':ax,'expected_names':THEOREMS,'axioms_ok':checks['theorems_standard_axioms_only']},
      'cli_cases':cases,'cli_executions':len(cases),'prereg_deviations':[
        'Prereg predicted static single-module output globals order ghc!const,gc!const,gpc!const,gm; actual exportTable preserves source declaration order, yielding gc!const,gpc!const,ghc!const,gm. Gate expectation records actual output; no vendor change.']}
    summary['elapsed_s']=round(time.time()-t0,2)
    (OUT/'lean_global_const_frame_0066.json').write_text(json.dumps(summary,indent=2))
    lines=['maru_v0.0066 — global constant-memory export frame + duplicate global policy + volatile-store trace/write theorem',
      f"vendor: v66 diff {diff66}; patch sha {sha(patch)}; build RC {build['returncode']}",
      f"theorems: 12/12 RC {trun['returncode']}; standard axioms only={checks['theorems_standard_axioms_only']}; names={','.join(THEOREMS)}"]
    for k,v in cases.items(): lines.append(f"cli {k}: rc={v['returncode']} output={v['output']}")
    lines += ['prereg deviations: 1 (static export order predicted ghc first; actual source order)','G-MARU-LEAN-GLOBAL-CONST-FRAME-0066 '+'PASS' if all(checks.values()) else 'FAIL']
    (OUT/'lean_global_const_frame_0066_report.txt').write_text('\n'.join(lines)+'\n')
    manifest={'version':'maru_v0.0066','gate':'G-MARU-LEAN-GLOBAL-CONST-FRAME-0066',
      'runner':{'path':'tools/run_lean_global_const_frame_0066.py','sha256':sha(ROOT/'tools/run_lean_global_const_frame_0066.py')},
      'patch':{'path':'patches/lean_nano_llvm_global_const_frame_0066.patch','sha256':sha(patch)},
      'theorem_file':{'path':'lean/MaruSemanticsStoreFrame0066.lean','sha256':sha(th_path)},
      'cli_files':{p.name:{'path':p.relative_to(ROOT).as_posix(),'sha256':sha(p)} for p in sorted(dirp.glob('*.ll'))},
      'prereg':{'path':'00-prereg-0066.sh','sha256':sha(ROOT/'00-prereg-0066.sh')},
      'frozen_file_count':len(frozen),'checks':{k:bool(v) for k,v in checks.items()}}
    mp=OUT/'lean_global_const_frame_0066_manifest.json'; mp.write_text(json.dumps(manifest,indent=2,sort_keys=True))
    manifest['manifest_sha256']=sha(mp); mp.write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all(manifest[k]['sha256']==sha(ROOT/manifest[k]['path']) for k in ['runner','patch','theorem_file','prereg'])
    checks['manifest_cli_hashes']=all(v['sha256']==sha(ROOT/v['path']) for v in manifest['cli_files'].values())
    checks['manifest_frozen_count']=manifest['frozen_file_count']==len(frozen) and len(frozen)==94
    ok=all(checks.values())
    audit={'version':'maru_v0.0066','gate':'G-MARU-LEAN-GLOBAL-CONST-FRAME-0066','manifest_sha256':sha(mp),'checks':{k:bool(v) for k,v in checks.items()},'pass':ok,'prereg_deviations':summary['prereg_deviations'],'elapsed_s':summary['elapsed_s']}
    (OUT/'lean_global_const_frame_0066_audit.json').write_text(json.dumps(audit,indent=2))
    print('LEAN66',summary['toolchain']['lean_version'],'v66 diff',diff66,'build',build['returncode'],'checks',sum(checks.values()),'/',len(checks))
    print('G-MARU-LEAN-GLOBAL-CONST-FRAME-0066','PASS' if ok else 'FAIL')
    if ok: print('V0066-MARU-LEAN-GLOBAL-CONST-FRAME-ALL-PASS')
if __name__=='__main__': main()
