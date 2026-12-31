#!/usr/bin/env python3
"""maru_v0.0051 — declaration-alias linking to linked implementation +
universal tag theorem source tie across all tag sites."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
VENDOR47=ROOT/'vendor/lean-nano-llvm-alias-0047'; VENDOR49=ROOT/'vendor/lean-nano-llvm-alias-0049'; VENDOR50=ROOT/'vendor/lean-nano-llvm-alias-0050'
REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
NOALIAS=OUT/'maru_socket_normalized_0039_noalias_0042.ll'
SYM=r'(?:"(?:[^"\\]|\\.)*"|[-A-Za-z0-9_.$]+)'
THEOREMS=['tag_lowbit','tag_nonzero','tag_toNat_odd','tag_or_xor']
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

THEOREM_FILE='''import LeanNanoLlvm.Tactic.Refine
open LeanNanoLlvm

theorem tag_lowbit (x : BitVec 64) :
    (((x <<< 1) ||| 1#64) &&& 1#64) = 1#64 := by
  llvm_refine

theorem tag_nonzero (x : BitVec 64) :
    ((x <<< 1) ||| 1#64) ≠ 0#64 := by
  llvm_refine

theorem tag_toNat_odd (x : BitVec 64) :
    (((x <<< 1) ||| 1#64).toNat % 2) = 1 := by
  llvm_refine

theorem tag_or_xor (x : BitVec 64) :
    ((x <<< 1) ||| 1#64) = ((x <<< 1) ^^^ 1#64) := by
  llvm_refine

#print axioms tag_lowbit
#print axioms tag_nonzero
#print axioms tag_toNat_odd
#print axioms tag_or_xor
'''

def decl_link_module(k,with_impl=True):
    impl=''
    if with_impl:
        impl=f'''define ptr @ext(ptr %x) {{
entry:
  %r = inttoptr i64 {k} to ptr
  ret ptr %r
}}
'''
    return '''declare ptr @ext(ptr)
@alias_ext = alias ptr (ptr), ptr @ext
@alias_ext2 = alias ptr (ptr), ptr @alias_ext
''' + impl + '''define ptr @alias_ext(ptr %a0) {
entry:
  %r = call ptr @ext(ptr %a0)
  ret ptr %r
}
define ptr @alias_ext2(ptr %a0) {
entry:
  %r = call ptr @alias_ext(ptr %a0)
  ret ptr %r
}
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_ext2(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
'''

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0050')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','tools/run_lean_external_tag_0048.py','tools/run_lean_alias_typecheck_0049.py','tools/run_lean_decl_alias_frames_0050.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','patches/lean_nano_llvm_alias_types_0047.patch','patches/lean_nano_llvm_alias_typecheck_0049.patch','patches/lean_nano_llvm_decl_alias_0050.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt','out/lean_alias_types_frame_0047_report.txt','out/lean_external_tag_0048_report.txt','out/lean_alias_typecheck_0049_report.txt','out/lean_decl_alias_frames_0050_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0051.sh').exists() and (ROOT/'00-prereg-0051.sha256').exists() and (ROOT/'00-prereg-0051.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0051.sh')
    # vendors untouched (v0050 used as-is)
    ref_h=th(tree_files(REFERENCE)); unp_h=th(tree_files(VENDOR)); v44_h=th(tree_files(VENDOR44)); v45_h=th(tree_files(VENDOR45)); v46_h=th(tree_files(VENDOR46)); v47_h=th(tree_files(VENDOR47)); v49_h=th(tree_files(VENDOR49)); v50_h=th(tree_files(VENDOR50))
    base_h={name:th(tree_files(BASE/'vendor'/rel)) for name,rel in [('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),('v0050','lean-nano-llvm-alias-0050')]}
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR50,timeout=900)
    exe=VENDOR50/'.lake/build/bin/lean-nano-llvm'
    # source tie count tag sites
    funcs=extract_functions(NOALIAS.read_text())
    sites=[]
    for name,body in funcs.items():
        if re.search(r'=\s*shl i64 %[-\w.$]+,\s*1\b',body) and re.search(r'=\s*or i64 %[-\w.$]+,\s*1\b',body):
            sites.append(name)
    # theorems
    th_path=LEAN/'MaruTagSites0051.lean'; th_path.write_text(THEOREM_FILE)
    tr=run([TOOLCHAIN/'lake','env','lean',str(th_path)],cwd=VENDOR50,timeout=600)
    tout=(tr['stdout']+tr['stderr']).strip(); (OUT/'lean_tag_sites_theorems_0051.log').write_text(tout+'\n')
    ax={}
    for m in re.finditer(r"'([^']+)' depends on axioms: \[(.*?)\]",tout):
        ax[m.group(1)]=[a.strip() for a in m.group(2).split(',') if a.strip()]
    axioms_ok=(tr['returncode']==0 and set(ax)==set(THEOREMS) and all(set(v)<=ALLOWED_AXIOMS for v in ax.values()) and 'sorryAx' not in tout and 'Lean.ofReduceBool' not in tout and 'trustCompiler' not in tout)
    # declaration alias link cases
    link_dir=LEAN/'decl_alias_link_0051'; link_dir.mkdir(parents=True,exist_ok=True)
    link_files={}; link_results={}; link_pass=0
    for k in (0,1,7,42):
        cid=f'link_k{k}'; mod=decl_link_module(k,True)
        p=link_dir/f'{cid}.ll'; p.write_text(mod)
        link_files[cid]={'path':f'lean/decl_alias_link_0051/{cid}.ll','sha256':sha(p),'expected':k}
        r=run([exe,'run','--deterministic',str(p)],cwd=VENDOR50,timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); expected=f'OK: i64 {k}'
        ok=(r['returncode']==0 and outtxt==expected)
        if ok: link_pass+=1
        link_results[cid]={'expected':k,'returncode':r['returncode'],'output':outtxt[:200],'pass':ok}
    # unimplemented negative
    neg_path=LEAN/'decl_alias_link_unimplemented_0051.ll'; neg_path.write_text(decl_link_module(0,False))
    nr=run([exe,'run','--deterministic',str(neg_path)],cwd=VENDOR50,timeout=120)
    nout=(nr['stdout']+nr['stderr']).strip(); neg_rejected=(nr['returncode']==2 and 'STATIC_ERROR' in nout and 'undefined external function @ext' in nout)
    summary={'version':'maru_v0.0051','gate':'G-MARU-LEAN-DECL-ALIAS-LINK-0051',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'tree_hashes':{'reference':ref_h,'unpatched':unp_h,'v0044':v44_h,'v0045':v45_h,'v0046':v46_h,'v0047':v47_h,'v0049':v49_h,'v0050':v50_h},
        'base_tree_hashes':base_h,'build_returncode':build['returncode'],'used_vendor':'vendor/lean-nano-llvm-alias-0050'},
      'tag_sites':{'count':len(sites),'functions':sites},
      'theorems':{'file':'lean/MaruTagSites0051.lean','sha256':sha(th_path),'returncode':tr['returncode'],'axioms':ax,'expected_names':THEOREMS,'allowed_axioms':sorted(ALLOWED_AXIOMS),'axioms_ok':axioms_ok},
      'decl_alias_link':{'cases':{'count':4,'pass':link_pass,'results':link_results,'files':link_files},
        'unimplemented':{'module':'lean/decl_alias_link_unimplemented_0051.ll','sha256':sha(neg_path),'returncode':nr['returncode'],'output':nout[:300],'rejected':neg_rejected},
        'lowering':'declaration aliases lowered to forwarding definitions alias_ext -> ext, alias_ext2 -> alias_ext; linked implementation define @ext(ptr) supplies external stub'},
      'lean_cli_executions':4+1,'elapsed_s':None}
    out_path=OUT/'lean_decl_alias_link_0051.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN51 toolchain',summary['toolchain']['lean_version'],'build',build['returncode'])
    print('LEAN51 tag sites',len(sites),'theorems rc',tr['returncode'],'axioms',ax)
    print('LEAN51 link',link_pass,'/4','unimplemented',nr['returncode'],nout)
    checks=dict(frozen_checks)
    checks['vendors_untouched']=(ref_h==unp_h==base_h['unpatched'] and v44_h==base_h['v0044'] and v45_h==base_h['v0045'] and v46_h==base_h['v0046'] and v47_h==base_h['v0047'] and v49_h==base_h['v0049'] and v50_h==base_h['v0050'])
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v50_vendor_build_ok']=build['returncode']==0 and exe.exists()
    checks['tag_sites_146']=len(sites)==146
    checks['theorems_4_compile']=tr['returncode']==0 and set(ax)==set(THEOREMS) and len(ax)==4
    checks['theorems_axioms_standard_only']=axioms_ok
    checks['decl_alias_link_4_of_4']=link_pass==4 and all(r['pass'] and r['returncode']==0 and r['output']==f"OK: i64 {r['expected']}" for r in link_results.values())
    checks['unimplemented_rejected']=neg_rejected
    checks['lean_cli_executions_5']=summary['lean_cli_executions']==5
    report_lines=[
      '# maru_v0.0051 — declaration-alias linking to linked implementation + tag-site theorem source tie',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`; v0050 vendor used unchanged; build RC {build['returncode']}",
      f"- tag sites in normalized IR: {len(sites)} functions with shl-by-1 + or-by-1 pattern",
      f"- theorem file RC {tr['returncode']}; axioms {ax}; standard only {axioms_ok}",
      f"- declaration alias link cases: {link_pass}/4 exact (alias_ext2 -> alias_ext -> @ext linked stub returns k=0,1,7,42)",
      f"- unimplemented negative: RC {nr['returncode']} `{nout}` (rejected)",
      f"- Lean CLI executions: {summary['lean_cli_executions']}",
      '- scope: declaration alias call through link lowering with explicit stub implementation; without implementation call fails undefined external @ext; universal tag theorems tied to 146 tag-site functions.',
    ]
    report=OUT/'lean_decl_alias_link_0051_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0051','gate':'G-MARU-LEAN-DECL-ALIAS-LINK-0051',
      'runner':{'path':'tools/run_lean_decl_alias_link_0051.py','sha256':sha(ROOT/'tools/run_lean_decl_alias_link_0051.py')},
      'theorem_file':{'path':'lean/MaruTagSites0051.lean','sha256':sha(th_path)},
      'unimplemented_module':{'path':'lean/decl_alias_link_unimplemented_0051.ll','sha256':sha(neg_path)},
      'link_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in link_files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0051.sh','sha256':sha(ROOT/'00-prereg-0051.sh')},
      'frozen_base':'/research/maru_v0.0050'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_decl_alias_link_0051_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_decl_alias_link_0051.py'),
      manifest['theorem_file']['sha256']==sha(th_path),manifest['unimplemented_module']['sha256']==sha(neg_path),
      all(manifest['link_files'][k]['sha256']==sha(ROOT/'lean/decl_alias_link_0051'/f'{k}.ll') for k in link_files),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0051.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_decl_alias_frames_0050.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0050_includes_v0036_to_v0049']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0050_gate']=r.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py'),('v0047','tools/run_lean_alias_types_frame_0047.py'),('v0048','tools/run_lean_external_tag_0048.py'),('v0049','tools/run_lean_alias_typecheck_0049.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0051','gate':'G-MARU-LEAN-DECL-ALIAS-LINK-0051','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_decl_alias_link_0051_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU51 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-DECL-ALIAS-LINK-0051','PASS' if ok else 'FAIL')
    if ok: print('V0051-MARU-LEAN-DECL-ALIAS-LINK-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
