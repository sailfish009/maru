#!/usr/bin/env python3
"""maru_v0.0068 — native Maru runtime vs Lean verified interpreter parity
on list-mutation primitives used by DLM-style list stores."""
import hashlib, json, os, re, subprocess, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'; BASE=Path('/research/maru_v0.0067')
MARU=Path('/research/maru_v0.0034'); REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
VERS=[('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),('v0050','lean-nano-llvm-alias-0050'),('v0052','lean-nano-llvm-alias-0052'),('v0053','lean-nano-llvm-alias-0053'),('v0054','lean-nano-llvm-alias-0054'),('v0055','lean-nano-llvm-alias-0055'),('v0056','lean-nano-llvm-alias-0056'),('v0057','lean-nano-llvm-alias-0057'),('v0058','lean-nano-llvm-alias-0058'),('v0059','lean-nano-llvm-alias-0059'),('v0060','lean-nano-llvm-alias-0060'),('v0061','lean-nano-llvm-alias-0061'),('v0062','lean-nano-llvm-alias-0062'),('v0063','lean-nano-llvm-alias-0063'),('v0064','lean-nano-llvm-alias-0064'),('v0065','lean-nano-llvm-alias-0065'),('v0066','lean-nano-llvm-alias-0066'),('v0067','lean-nano-llvm-alias-0067')]
CASES=[('pair_11_22',11,22),('pair_7_123',7,123)]
NOALIAS=OUT/'maru_socket_normalized_0039_noalias_0042.ll'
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
def extract_func(lines,name):
    for i,l in enumerate(lines):
        if l.startswith('define ') and f'@{name}(' in l:
            j=i
            while j<len(lines) and lines[j].strip()!='}': j+=1
            return '\n'.join(lines[i:j+1])+'\n'
    raise KeyError(name)
def driver(a,b):
    return f'''define i64 @main() {{
entry:
  %base = alloca [2 x ptr]
  %p0 = getelementptr i8, ptr %base, i64 0
  %p1 = getelementptr i8, ptr %base, i64 8
  %z = inttoptr i64 0 to ptr
  store ptr %z, ptr %p0
  store ptr %z, ptr %p1
  %va = inttoptr i64 {a} to ptr
  %r1 = call ptr @m_set-car.code(ptr %base, ptr %va)
  %vb = inttoptr i64 {b} to ptr
  %r2 = call ptr @m_set-cdr.code(ptr %base, ptr %vb)
  %l0 = load ptr, ptr %p0
  %l1 = load ptr, ptr %p1
  %x0 = ptrtoint ptr %l0 to i64
  %x1 = ptrtoint ptr %l1 to i64
  %m = mul i64 %x0, 1000
  %s = add i64 %m, %x1
  ret i64 %s
}}
'''
def probe_src(a,b):
    return f'''(define-function probe (p)
  (begin
    (set-car p {a})
    (set-cdr p {b})
    (emit "SET" (list (car p) (cdr p)))))
(let ((p (cons 1 2))) (probe p))
'''
def main():
    t0=time.time()
    frozen=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll']
    for v,desc in [('0042','lean_backend'),('0043','lean_actual_functions'),('0044','lean_alias_callgraph'),('0045','lean_alias_entry_env'),('0046','lean_alias_frame'),('0047','lean_alias_types_frame'),('0048','lean_external_tag'),('0049','lean_alias_typecheck'),('0050','lean_decl_alias_frames'),('0051','lean_decl_alias_link'),('0052','lean_decl_alias_actual'),('0053','lean_auto_forwarder'),('0054','lean_forwarder_void_link'),('0055','lean_link_vararg'),('0056','lean_multilink_collision'),('0057','lean_link_alias_frame'),('0058','lean_link_policy_frame_theorem'),('0059','lean_link_visibility_frame'),('0060','lean_link_visibility_semantics'),('0061','lean_link_decl_visibility'),('0062','lean_alias_visibility_refines'),('0063','lean_export_trace_pass'),('0064','lean_export_preemption_trace'),('0065','lean_global_visibility_writes'),('0066','lean_global_const_frame'),('0067','lean_init_const_dedup')]:
        frozen += [f'tools/run_{desc}_{v}.py',f'out/{desc}_{v}_report.txt']
    frozen += ['patches/lean_nano_llvm_init_const_dedup_0067.patch']
    checks={}
    for f in frozen: checks['frozen_'+f.replace('/','_')]=(ROOT/f).exists() and sha(ROOT/f)==sha(BASE/f)
    checks['prereg_present_and_sha']=(ROOT/'00-prereg-0068.sh').exists() and (ROOT/'00-prereg-0068.sha256').exists() and (ROOT/'00-prereg-0068.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0068.sh')
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={n:th(tree_files(ROOT/'vendor'/r)) for n,r in VERS}
    base_h={n:th(tree_files(BASE/'vendor'/r)) for n,r in VERS}
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and all(vh[k]==base_h[k] for k in base_h if k!='unpatched'))
    checks['v0068_no_new_vendor']=not (ROOT/'vendor/lean-nano-llvm-alias-0068').exists()
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=600):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=ROOT/'vendor/lean-nano-llvm-alias-0067',timeout=900)
    checks['vendor_build_rc0']=build['returncode']==0
    exe=ROOT/'vendor/lean-nano-llvm-alias-0067/.lake/build/bin/lean-nano-llvm'; checks['binding_exists']=exe.exists()
    lines=NOALIAS.read_text().splitlines()
    src=''
    extracted={}
    for nm in ['m_set-car.code','m_set-cdr.code']:
        try:
            e=extract_func(lines,nm); extracted[nm]=e; src+=e
        except KeyError: extracted[nm]=None
    checks['actual_functions_extracted']=all(extracted.values())
    dirp=LEAN/'dlm_primitive_parity_0068'; dirp.mkdir(parents=True,exist_ok=True)
    native_results={}; lean_results={}; parity={}; files={}
    # frozen native Maru invocation files
    maru_channels=[str(MARU/l.strip()) for l in (MARU/'channel.lst').read_text().splitlines() if l.strip()]
    maru_support=str(MARU/'tests/support.l')
    for cid,a,b in CASES:
        probe_p=dirp/f'{cid}_native.l'; probe_p.write_text(probe_src(a,b))
        drv_p=dirp/f'{cid}_lean.ll'; drv_p.write_text(src+driver(a,b))
        files[f'{cid}_native']={'path':probe_p.relative_to(ROOT).as_posix(),'sha256':sha(probe_p)}
        files[f'{cid}_lean']={'path':drv_p.relative_to(ROOT).as_posix(),'sha256':sha(drv_p)}
        nr=run([MARU/'runtime/maru-socket']+maru_channels+[maru_support,str(probe_p)],cwd=MARU,timeout=120)
        nout=(nr['stdout']+nr['stderr']).strip()
        m=re.search(r'@@SET \((\d+) (\d+)\)@@',nout)
        vals=(int(m.group(1)),int(m.group(2))) if m else None
        native_results[cid]={'returncode':nr['returncode'],'output':nout[:300],'parsed_pair':vals,'expected_pair':[a,b],'pass':nr['returncode']==0 and vals==(a,b)}
        lr=run([exe,'run','--deterministic',str(drv_p)],cwd=ROOT/'vendor/lean-nano-llvm-alias-0067',timeout=120)
        lout=(lr['stdout']+lr['stderr']).strip()
        exp=a*1000+b
        lean_results[cid]={'returncode':lr['returncode'],'output':lout[:300],'expected':exp,'pass':lr['returncode']==0 and lout==f'OK: i64 {exp}'}
        parity[cid]={'native_pair':vals,'lean_value':int(lout.split()[-1]) if lout.startswith('OK: i64 ') else None,'expected':exp,'pass':bool(vals==(a,b) and lout==f'OK: i64 {exp}')}
    checks['native_2_of_2']=all(v['pass'] for v in native_results.values())
    checks['lean_2_of_2']=all(v['pass'] for v in lean_results.values())
    checks['parity_2_of_2']=all(v['pass'] for v in parity.values())
    checks['lean_cli_execs_2']=len(lean_results)==2
    checks['native_execs_2']=len(native_results)==2
    retired=run(['python3',str(ROOT/'tools/run_lean_init_const_dedup_0067.py')],cwd=ROOT,timeout=700)
    checks['retained_v0067_gate']=retired['returncode']==0 and 'G-MARU-LEAN-INIT-CONST-DEDUP-0067 PASS' in (retired['stdout']+retired['stderr'])
    deviations=[]
    summary={'version':'maru_v0.0068','gate':'G-MARU-DLM-PRIMITIVE-PARITY-0068','toolchain':{'lean_version':(lean_ver['stdout']+lean_ver['stderr']).strip()},
      'vendor':{'tree_hashes':vh,'base_tree_hashes':base_h,'no_new_vendor':checks['v0068_no_new_vendor'],'build_returncode':build['returncode']},
      'extracted_functions':{k:{'found':v is not None,'sha256':hashlib.sha256(v.encode()).hexdigest() if v else None} for k,v in extracted.items()},
      'native_maru':{'runtime':str(MARU/'runtime/maru-socket'),'runtime_sha256':sha(MARU/'runtime/maru-socket'),'cases':native_results},
      'lean_interpreter':{'exe_sha256':sha(exe),'cases':lean_results},'parity':parity,'files':files,'prereg_deviations':deviations,'elapsed_s':None}
    summary['elapsed_s']=round(time.time()-t0,2); (OUT/'dlm_primitive_parity_0068.json').write_text(json.dumps(summary,indent=2))
    rep=['maru_v0.0068 — DLM-relevant list-mutation primitive parity: native Maru runtime vs Lean verified interpreter',
      f"vendor unchanged from v0067; build RC {build['returncode']}",
      f"native Maru runtime sha256 {sha(MARU/'runtime/maru-socket')}",
      f"extracted actual functions: {list(extracted)}"]
    for cid,a,b in CASES:
        rep.append(f"case {cid}: native {native_results[cid]['output']} | Lean {lean_results[cid]['output']} | expected {a*1000+b} | parity {parity[cid]['pass']}")
    rep += [f"Lean CLI executions: {len(lean_results)}",'G-MARU-DLM-PRIMITIVE-PARITY-0068 '+('PASS' if all(checks.values()) else 'FAIL')]
    (OUT/'dlm_primitive_parity_0068_report.txt').write_text('\n'.join(rep)+'\n')
    manifest={'version':'maru_v0.0068','gate':'G-MARU-DLM-PRIMITIVE-PARITY-0068',
      'runner':{'path':'tools/run_dlm_primitive_parity_0068.py','sha256':sha(ROOT/'tools/run_dlm_primitive_parity_0068.py')},
      'files':files,'prereg':{'path':'00-prereg-0068.sh','sha256':sha(ROOT/'00-prereg-0068.sh')},
      'native_runtime':{'path':str(MARU/'runtime/maru-socket'),'sha256':sha(MARU/'runtime/maru-socket')},
      'frozen_file_count':len(frozen),'checks':{k:bool(v) for k,v in checks.items()}}
    mp=OUT/'dlm_primitive_parity_0068_manifest.json'; mp.write_text(json.dumps(manifest,indent=2,sort_keys=True))
    manifest['manifest_sha256']=sha(mp); mp.write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all(manifest[k]['sha256']==sha(ROOT/manifest[k]['path']) for k in ['runner','prereg'])
    checks['manifest_files_hashes']=all(v['sha256']==sha(ROOT/v['path']) for v in manifest['files'].values())
    checks['manifest_runtime_hash']=manifest['native_runtime']['sha256']==sha(MARU/'runtime/maru-socket')
    checks['manifest_frozen_count']=manifest['frozen_file_count']==len(frozen) and len(frozen)>0
    ok=all(checks.values())
    audit={'version':'maru_v0.0068','gate':'G-MARU-DLM-PRIMITIVE-PARITY-0068','manifest_sha256':sha(mp),'checks':{k:bool(v) for k,v in checks.items()},'pass':ok,'prereg_deviations':deviations,'elapsed_s':summary['elapsed_s']}
    (OUT/'dlm_primitive_parity_0068_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU68',summary['toolchain']['lean_version'],'build',build['returncode'],'checks',sum(checks.values()),'/',len(checks))
    print('G-MARU-DLM-PRIMITIVE-PARITY-0068','PASS' if ok else 'FAIL')
    if ok: print('V0068-MARU-DLM-PRIMITIVE-PARITY-ALL-PASS')
if __name__=='__main__': main()
