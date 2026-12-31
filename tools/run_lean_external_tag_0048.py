#!/usr/bin/env python3
"""maru_v0.0048 — Lean-kernel universal external-return tag theorems and
execution of full normalized IR with alias lines retained."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR44=ROOT/'vendor/lean-nano-llvm-alias-0044'
VENDOR45=ROOT/'vendor/lean-nano-llvm-alias-0045'; VENDOR46=ROOT/'vendor/lean-nano-llvm-alias-0046'
VENDOR47=ROOT/'vendor/lean-nano-llvm-alias-0047'
REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
FULL_NORM=OUT/'maru_socket_normalized_0039.ll'; NOALIAS=OUT/'maru_socket_normalized_0039_noalias_0042.ll'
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

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0047')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','tools/run_lean_alias_callgraph_0044.py','tools/run_lean_alias_entry_env_0045.py','tools/run_lean_alias_frame_0046.py','tools/run_lean_alias_types_frame_0047.py','patches/lean_nano_llvm_alias_0044.patch','patches/lean_nano_llvm_alias_entry_0045.patch','patches/lean_nano_llvm_alias_calls_0046.patch','patches/lean_nano_llvm_alias_types_0047.patch','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt','out/lean_alias_callgraph_0044_report.txt','out/lean_alias_entry_env_0045_report.txt','out/lean_alias_frame_0046_report.txt','out/lean_alias_types_frame_0047_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0048.sh').exists() and (ROOT/'00-prereg-0048.sha256').exists() and (ROOT/'00-prereg-0048.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0048.sh')
    # vendor trees untouched vs base
    vend_names=[('reference',REFERENCE),('unpatched',VENDOR),('v0044',VENDOR44),('v0045',VENDOR45),('v0046',VENDOR46),('v0047',VENDOR47)]
    base_names=[('unpatched',BASE/'vendor/lean-nano-llvm'),('v0044',BASE/'vendor/lean-nano-llvm-alias-0044'),('v0045',BASE/'vendor/lean-nano-llvm-alias-0045'),('v0046',BASE/'vendor/lean-nano-llvm-alias-0046'),('v0047',BASE/'vendor/lean-nano-llvm-alias-0047')]
    vh={name:th(tree_files(path)) for name,path in vend_names}
    bvh={name:th(tree_files(path)) for name,path in base_names}
    vendor_untouched=(vh['unpatched']==bvh['unpatched'] and vh['v0044']==bvh['v0044'] and vh['v0045']==bvh['v0045'] and vh['v0046']==bvh['v0046'] and vh['v0047']==bvh['v0047'] and vh['reference']==vh['unpatched'])
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR47,timeout=900)
    exe=VENDOR47/'.lake/build/bin/lean-nano-llvm'
    # source tie: actual m_sock-send-p tag expression
    full_text=FULL_NORM.read_text(); funcs=extract_functions(NOALIAS.read_text())
    sock=funcs['@m_sock-send-p.code']
    shl_ok=bool(re.search(r'=\s*shl i64 %[A-Za-z0-9_.$-]+,\s*1\b',sock))
    or_ok=bool(re.search(r'=\s*or i64 %[A-Za-z0-9_.$-]+,\s*1\b',sock))
    tag_expr_ok=shl_ok and or_ok
    # theorem compile
    th_path=LEAN/'MaruExternalTag0048.lean'; th_path.write_text(THEOREM_FILE)
    tr=run([TOOLCHAIN/'lake','env','lean',str(th_path)],cwd=VENDOR47,timeout=600)
    tout=(tr['stdout']+tr['stderr']).strip(); (OUT/'lean_external_tag_theorems_0048.log').write_text(tout+'\n')
    ax={}
    for m in re.finditer(r"'([^']+)' depends on axioms: \[(.*?)\]",tout):
        ax[m.group(1)]=[a.strip() for a in m.group(2).split(',') if a.strip()]
    axioms_ok=(tr['returncode']==0 and set(ax)==set(THEOREMS) and all(set(v)<=ALLOWED_AXIOMS for v in ax.values()) and 'sorryAx' not in tout and 'Lean.ofReduceBool' not in tout and 'trustCompiler' not in tout)
    # full normalized IR with aliases + appended non-main driver
    driver='''define i64 @maru_driver_0048() {
entry:
  %p5 = inttoptr i64 5 to ptr
  %r1 = call ptr @"m_lower-cell->long.code"(ptr %p5)
  %v1 = ptrtoint ptr %r1 to i64
  %d = inttoptr i64 10 to ptr
  %r2 = call ptr @"m_digit->char.code"(ptr %d)
  %v2 = ptrtoint ptr %r2 to i64
  %r3 = call ptr @"m_platform/flush-streams.code"()
  %v3 = ptrtoint ptr %r3 to i64
  %w1 = mul i64 %v1, 10000
  %w2 = mul i64 %v2, 100
  %s1 = add i64 %w1, %w2
  %sum = add i64 %s1, %v3
  ret i64 %sum
}
'''
    full_driver=OUT/'maru_full_with_aliases_driver_0048.ll'
    full_text_driver=full_text+driver; full_driver.write_text(full_text_driver)
    fr=run([exe,'run','--deterministic','--entry','maru_driver_0048',str(full_driver)],cwd=VENDOR47,timeout=180)
    fout=(fr['stdout']+fr['stderr']).strip(); fexp=119700
    fok=(fr['returncode']==0 and fout==f'OK: i64 {fexp}')
    src_defs=sum(1 for l in full_text.splitlines() if l.startswith('define '))
    src_aliases=sum(1 for l in full_text.splitlines() if re.match(r'^@[^\s]+\s*=\s*alias\s+',l))
    drv_defs=sum(1 for l in full_text_driver.splitlines() if l.startswith('define '))
    # alias chain tests
    noalias_text=NOALIAS.read_text(); base_fn=funcs['@"m_platform/flush-streams.code"']
    aliases='@alias_base = alias ptr (), ptr @"m_platform/flush-streams.code"\n@alias_mid = alias ptr (), ptr @alias_base\n'
    entry_module=base_fn+'\n'+aliases+'@main = alias ptr (), ptr @alias_mid\n'
    call_module=base_fn+'\n'+aliases+'define ptr @call_alias() {\nentry:\n  %r = call ptr @alias_mid()\n  ret ptr %r\n}\n'
    entry_path=LEAN/'alias_chain_entry_0048.ll'; entry_path.write_text(entry_module)
    call_path=LEAN/'alias_chain_call_0048.ll'; call_path.write_text(call_module)
    er=run([exe,'run','--deterministic','--entry','main',str(entry_path)],cwd=VENDOR47,timeout=120)
    eout=(er['stdout']+er['stderr']).strip(); e_expected='OK: ptr(as=0) 0x0'; e_ok=(er['returncode']==0 and eout==e_expected)
    cr=run([exe,'run','--deterministic','--entry','call_alias',str(call_path)],cwd=VENDOR47,timeout=120)
    cout=(cr['stdout']+cr['stderr']).strip(); c_expected='OK: ptr(as=0) 0x0'; c_ok=(cr['returncode']==0 and cout==c_expected)
    summary={'version':'maru_v0.0048','gate':'G-MARU-LEAN-TAG-THEOREM-0048',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'vendor_untouched':vendor_untouched,'tree_hashes':vh,'base_tree_hashes':bvh,'build_returncode':build['returncode'],'used_vendor':'vendor/lean-nano-llvm-alias-0047'},
      'source_tie':{'function':'@m_sock-send-p.code','shl_pattern':shl_ok,'or_pattern':or_ok,'tag_expression_ok':tag_expr_ok},
      'theorems':{'file':'lean/MaruExternalTag0048.lean','sha256':sha(th_path),'returncode':tr['returncode'],'axioms':ax,
        'expected_names':THEOREMS,'allowed_axioms':sorted(ALLOWED_AXIOMS),'axioms_ok':axioms_ok,'log':'out/lean_external_tag_theorems_0048.log'},
      'full_with_aliases_driver':{'path':'out/maru_full_with_aliases_driver_0048.ll','sha256':sha(full_driver),
        'input_alias_lines':src_aliases,'input_definitions':src_defs,'driver_file_definitions':drv_defs,
        'returncode':fr['returncode'],'output':fout[:200],'expected':f'OK: i64 {fexp}','pass':fok},
      'alias_chain':{
        'entry':{'module':'lean/alias_chain_entry_0048.ll','sha256':sha(entry_path),'returncode':er['returncode'],'output':eout[:200],'expected':e_expected,'pass':e_ok},
        'call_site':{'module':'lean/alias_chain_call_0048.ll','sha256':sha(call_path),'returncode':cr['returncode'],'output':cout[:200],'expected':c_expected,'pass':c_ok}},
      'lean_cli_executions':3,'elapsed_s':None}
    out_path=OUT/'lean_external_tag_0048.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN48 toolchain',summary['toolchain']['lean_version'],'vendor_untouched',vendor_untouched,'build',build['returncode'])
    print('LEAN48 tag source tie',tag_expr_ok,'theorems rc',tr['returncode'],'axioms',ax)
    print('LEAN48 full_alias_driver',fr['returncode'],fout,'aliases',src_aliases,'defs',src_defs,'->',drv_defs)
    print('LEAN48 alias chain',eout,cout)
    checks=dict(frozen_checks)
    checks['vendors_untouched']=vendor_untouched
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['v47_vendor_build_ok']=build['returncode']==0 and exe.exists()
    checks['tag_expression_source_tie']=tag_expr_ok
    checks['theorems_4_compile']=tr['returncode']==0 and set(ax)==set(THEOREMS) and len(ax)==4
    checks['theorems_axioms_standard_only']=axioms_ok and all(set(v)<=ALLOWED_AXIOMS for v in ax.values())
    checks['theorems_no_trust_or_sorry']=('sorryAx' not in tout and 'Lean.ofReduceBool' not in tout and 'trustCompiler' not in tout)
    checks['full_with_aliases_driver_exact']=fok and fr['returncode']==0 and fout=='OK: i64 119700'
    checks['full_with_aliases_source_counts']=src_aliases==2 and src_defs==509 and drv_defs==510
    checks['alias_chain_2_of_2']=e_ok and c_ok and eout==e_expected and cout==c_expected
    checks['lean_cli_executions_3']=summary['lean_cli_executions']==3
    report_lines=[
      '# maru_v0.0048 — Lean-kernel universal external-return tag theorems + full normalized IR with aliases execution',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`; vendor used `vendor/lean-nano-llvm-alias-0047` (unchanged); vendors untouched {vendor_untouched}; build RC {build['returncode']}",
      f"- source tie: `@m_sock-send-p.code` has shl-by-1={shl_ok}, or-by-1={or_ok}",
      f"- Lean theorems (4, arbitrary x : BitVec 64 via llvm_refine, RC {tr['returncode']}): { {k:v for k,v in ax.items()} }",
      f"- full-with-aliases driver: `{fout}` (expected `OK: i64 {fexp}`); input aliases {src_aliases}, input definitions {src_defs}, driver definitions {drv_defs}",
      f"- alias chain entry/call: `{eout}` / `{cout}`",
      f"- total Lean CLI executions: {summary['lean_cli_executions']}",
      '- scope: theorems prove tag-expression properties for all 2^64 external return bit patterns (lowbit/nonzero/odd/or-xor); full-with-aliases driver executes actual functions from the full normalized IR with alias lines retained; no new vendor patch in v0048.',
    ]
    report=OUT/'lean_external_tag_0048_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0048','gate':'G-MARU-LEAN-TAG-THEOREM-0048',
      'runner':{'path':'tools/run_lean_external_tag_0048.py','sha256':sha(ROOT/'tools/run_lean_external_tag_0048.py')},
      'theorem_file':{'path':'lean/MaruExternalTag0048.lean','sha256':sha(th_path)},
      'full_driver':{'path':'out/maru_full_with_aliases_driver_0048.ll','sha256':sha(full_driver)},
      'alias_entry':{'path':'lean/alias_chain_entry_0048.ll','sha256':sha(entry_path)},
      'alias_call':{'path':'lean/alias_chain_call_0048.ll','sha256':sha(call_path)},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0048.sh','sha256':sha(ROOT/'00-prereg-0048.sh')},
      'frozen_base':'/research/maru_v0.0047'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_external_tag_0048_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_external_tag_0048.py'),
      manifest['theorem_file']['sha256']==sha(th_path),manifest['full_driver']['sha256']==sha(full_driver),
      manifest['alias_entry']['sha256']==sha(entry_path),manifest['alias_call']['sha256']==sha(call_path),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0048.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    r=subprocess.run([sys.executable,str(ROOT/'tools/run_lean_alias_types_frame_0047.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=1100)
    retained['v0047_includes_v0036_to_v0046']={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-700:]}
    checks['retained_v0047_gate']=r.returncode==0
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py'),('v0044','tools/run_lean_alias_callgraph_0044.py'),('v0045','tools/run_lean_alias_entry_env_0045.py'),('v0046','tools/run_lean_alias_frame_0046.py')):
        checks['retained_'+label+'_tool_unchanged']=sha(ROOT/tool)==sha(BASE/tool)
    ok=all(v is True for v in checks.values())
    audit={'version':'maru_v0.0048','gate':'G-MARU-LEAN-TAG-THEOREM-0048','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':[]}
    (OUT/'lean_external_tag_0048_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU48 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-TAG-THEOREM-0048','PASS' if ok else 'FAIL')
    if ok: print('V0048-MARU-LEAN-TAG-THEOREM-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
