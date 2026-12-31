#!/usr/bin/env python3
"""maru_v0.0069 — native Maru DLM atom assertion/query/avalues trace with
independent Python oracle."""
import hashlib, json, os, re, select, subprocess, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; BASE=Path('/research/maru_v0.0068')
MARU=Path('/research/maru_v0.0034'); REFERENCE=Path('/research/lean-nano-llvm')
DLM=Path('/research/dlm_v0.0883')
TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
VERS=[('unpatched','lean-nano-llvm'),('v0044','lean-nano-llvm-alias-0044'),('v0045','lean-nano-llvm-alias-0045'),('v0046','lean-nano-llvm-alias-0046'),('v0047','lean-nano-llvm-alias-0047'),('v0049','lean-nano-llvm-alias-0049'),('v0050','lean-nano-llvm-alias-0050'),('v0052','lean-nano-llvm-alias-0052'),('v0053','lean-nano-llvm-alias-0053'),('v0054','lean-nano-llvm-alias-0054'),('v0055','lean-nano-llvm-alias-0055'),('v0056','lean-nano-llvm-alias-0056'),('v0057','lean-nano-llvm-alias-0057'),('v0058','lean-nano-llvm-alias-0058'),('v0059','lean-nano-llvm-alias-0059'),('v0060','lean-nano-llvm-alias-0060'),('v0061','lean-nano-llvm-alias-0061'),('v0062','lean-nano-llvm-alias-0062'),('v0063','lean-nano-llvm-alias-0063'),('v0064','lean-nano-llvm-alias-0064'),('v0065','lean-nano-llvm-alias-0065'),('v0066','lean-nano-llvm-alias-0066'),('v0067','lean-nano-llvm-alias-0067')]
EXPECTED_FILES={
 'src/dlm/atoms.l':'118f2684cd6bf9fb73307cc58b57087f65ff9b6e44a3dc7c707562374f670745',
 'src/dlm/repl.l':'82277cc750d3ceeb62a2c7f8afa3fe24a0fea7b78eafcbc09e8d61283921d5c1',
 'src/agent/run_grammar.l':'6f0e69d4281e21cf4c60f7fca328e41baddeb6a6070a50699b88d83485e84db5',
 'channel_guide.lst':'e9e488eaf32986e05e4560c08e94e6443deb4269541b47ee02cb28fb6af32149'}
EXPECTED_RUNTIME='ad48cdf85e670c7a4061faddf3aee1ee3044edb0f26fc5c1f1c7529837c2152f'
COMMANDS=[
 (':areset','@@CMD (areset ok)@@'),
 (':aassert (Fact (alpha))','@@CMD (aassert Fact|1)@@'),
 (':aassert (Fact (beta))','@@CMD (aassert Fact|2)@@'),
 (':aquery (Fact ?x)','@@CMD (aquery 2|bind(?x=(beta));atoms((Fact (beta)))~bind(?x=(alpha));atoms((Fact (alpha))))@@'),
 (':aassert (Fact (gamma))','@@CMD (aassert Fact|3)@@'),
 (':aquery (Fact ?x)','@@CMD (aquery 3|bind(?x=(gamma));atoms((Fact (gamma)))~bind(?x=(beta));atoms((Fact (beta)))~bind(?x=(alpha));atoms((Fact (alpha))))@@'),
 (':astatus','@@CMD (astatus 3|3|0|0|0)@@'),
 (':avalues status (Fact ?x)','@@CMD (avalues status|3|asserted;asserted;asserted)@@')]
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
def parse_query(line):
    m=re.match(r'@@CMD \(aquery (\d+)\|(.*)\)@@$',line)
    if not m: return None
    n=int(m.group(1)); body=m.group(2)
    items=[] if body=='none' else body.split('~')
    binds=[]; atoms=[]
    for it in items:
        mb=re.match(r'bind\((.*)\);atoms\((.*)\)$',it)
        if not mb: return None
        binds.append(mb.group(1)); atoms.append(mb.group(2))
    return {'count':n,'items':items,'bindings':binds,'atoms':atoms}
def parse_status(line):
    m=re.match(r'@@CMD \(astatus (\d+)\|(\d+)\|(\d+)\|(\d+)\|(\d+)\)@@$',line)
    return [int(m.group(i)) for i in range(1,6)] if m else None
def parse_values(line):
    m=re.match(r'@@CMD \(avalues status\|(\d+)\|(.*)\)@@$',line)
    if not m: return None
    return int(m.group(1)),m.group(2).split(';')
def oracle_status(facts): return [len(facts),len(facts),0,0,0]
def main():
    t0=time.time()
    frozen=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll']
    for v,desc in [('0042','lean_backend'),('0043','lean_actual_functions'),('0044','lean_alias_callgraph'),('0045','lean_alias_entry_env'),('0046','lean_alias_frame'),('0047','lean_alias_types_frame'),('0048','lean_external_tag'),('0049','lean_alias_typecheck'),('0050','lean_decl_alias_frames'),('0051','lean_decl_alias_link'),('0052','lean_decl_alias_actual'),('0053','lean_auto_forwarder'),('0054','lean_forwarder_void_link'),('0055','lean_link_vararg'),('0056','lean_multilink_collision'),('0057','lean_link_alias_frame'),('0058','lean_link_policy_frame_theorem'),('0059','lean_link_visibility_frame'),('0060','lean_link_visibility_semantics'),('0061','lean_link_decl_visibility'),('0062','lean_alias_visibility_refines'),('0063','lean_export_trace_pass'),('0064','lean_export_preemption_trace'),('0065','lean_global_visibility_writes'),('0066','lean_global_const_frame'),('0067','lean_init_const_dedup'),('0068','dlm_primitive_parity')]:
        frozen += [f'tools/run_{desc}_{v}.py',f'out/{desc}_{v}_report.txt']
    frozen += ['patches/lean_nano_llvm_init_const_dedup_0067.patch']
    checks={}
    for f in frozen: checks['frozen_'+f.replace('/','_')]=(ROOT/f).exists() and sha(ROOT/f)==sha(BASE/f)
    checks['prereg_present_and_sha']=(ROOT/'00-prereg-0069.sh').exists() and (ROOT/'00-prereg-0069.sha256').exists() and (ROOT/'00-prereg-0069.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0069.sh')
    dlm_hashes={k:sha(DLM/k) for k in EXPECTED_FILES}
    checks['dlm_sources_frozen_hash']=dlm_hashes==EXPECTED_FILES
    rt=MARU/'runtime/maru-socket'; rt_sha=sha(rt)
    checks['native_runtime_hash']=rt_sha==EXPECTED_RUNTIME
    ref_files=tree_files(REFERENCE); ref_h=th(ref_files)
    vh={n:th(tree_files(ROOT/'vendor'/r)) for n,r in VERS}
    base_h={n:th(tree_files(BASE/'vendor'/r)) for n,r in VERS}
    checks['vendors_untouched']=(ref_h==vh['unpatched']==base_h['unpatched'] and all(vh[k]==base_h[k] for k in base_h if k!='unpatched'))
    checks['v0069_no_new_vendor']=not (ROOT/'vendor/lean-nano-llvm-alias-0069').exists()
    # run native DLM trace
    files=[str(MARU/l.strip()) for l in (MARU/'channel.lst').read_text().splitlines() if l.strip()]
    files+=[str(DLM/l.strip()) for l in (DLM/'channel_guide.lst').read_text().splitlines() if l.strip()]
    files+=[str(DLM/'src/agent/run_grammar.l')]
    env=dict(os.environ); env['MARU_ROOT']=str(MARU)
    p=subprocess.Popen([str(rt)]+files,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1,cwd=str(DLM),env=env)
    def rl(t=2):
        r,_,_=select.select([p.stdout],[],[],t)
        return p.stdout.readline() if r else ''
    ready=''
    end=time.time()+30
    while time.time()<end:
        ln=rl(2)
        if '@@DLM-READY' in ln: ready=ln.strip(); break
    def cmd(c,t=20):
        p.stdin.write(c+'\n'); p.stdin.flush(); end=time.time()+t
        while time.time()<end:
            ln=rl(1)
            if ln.startswith('@@CMD ('): return ln.strip()
        return ''
    actual=[]
    try:
        for c,_ in COMMANDS:
            actual.append({'cmd':c,'output':cmd(c)})
    finally:
        try: p.stdin.close(); p.terminate(); p.wait(timeout=5)
        except Exception: pass
    checks['native_ready']=ready.startswith('@@DLM-READY grammar-v0823@@')
    checks['commands_8_executed']=len(actual)==8
    exact=[r['output']==exp for r,(_,exp) in zip(actual,COMMANDS)]
    checks['commands_8_exact_lines']=all(exact) and len(exact)==8
    # independent oracle
    facts=[]; oracle_ok=True; oracle_log=[]
    for r,(c,exp) in zip(actual,COMMANDS):
        out=r['output']
        if c.startswith(':aassert'):
            m=re.match(r':aassert \(Fact \((\w+)\)\)',c)
            if m: facts.append(m.group(1))
            if out!=f'@@CMD (aassert Fact|{len(facts)})@@': oracle_ok=False
        elif c==':aquery (Fact ?x)':
            q=parse_query(out)
            exp_set=set(facts)
            ok=q is not None and q['count']==len(facts) and set(q['bindings'])=={f'?x=({x})' for x in exp_set}
            oracle_log.append({'query_count':q['count'] if q else None,'oracle_facts':list(facts),'ok':ok})
            if not ok: oracle_ok=False
        elif c==':astatus':
            st=parse_status(out)
            ok=st==oracle_status(facts)
            oracle_log.append({'status':st,'oracle_status':oracle_status(facts),'ok':ok})
            if not ok: oracle_ok=False
        elif c==':avalues status (Fact ?x)':
            av=parse_values(out)
            ok=av is not None and av==(len(facts),['asserted']*len(facts))
            oracle_log.append({'avalues':av,'ok':ok})
            if not ok: oracle_ok=False
    checks['independent_oracle_checks']=oracle_ok
    # retained v0068 gate
    r=subprocess.run(['python3',str(ROOT/'tools/run_dlm_primitive_parity_0068.py')],cwd=str(ROOT),capture_output=True,text=True,timeout=700)
    checks['retained_v0068_gate']=r.returncode==0 and 'G-MARU-DLM-PRIMITIVE-PARITY-0068 PASS' in (r.stdout+r.stderr)
    deviations=[]
    summary={'version':'maru_v0.0069','gate':'G-MARU-DLM-ATOM-TRACE-0069','dlm_files':dlm_hashes,'native_runtime':{'path':str(rt),'sha256':rt_sha},
      'vendor_tree_hashes':vh,'base_vendor_tree_hashes':base_h,'ready':ready,'commands':actual,'oracle_log':oracle_log,'prereg_deviations':deviations,'elapsed_s':None}
    summary['elapsed_s']=round(time.time()-t0,2); (OUT/'dlm_atom_trace_0069.json').write_text(json.dumps(summary,indent=2))
    lines=['maru_v0.0069 — DLM atom assertion/query/avalues trace on native Maru runtime',
      f"ready: {ready}",f"DLM files sha256: {dlm_hashes}",f"native runtime sha256: {rt_sha}"]
    for r in actual: lines.append(f"{r['cmd']} => {r['output']}")
    lines.append(f"independent oracle: {oracle_ok}")
    lines.append('G-MARU-DLM-ATOM-TRACE-0069 '+('PASS' if all(checks.values()) else 'FAIL'))
    (OUT/'dlm_atom_trace_0069_report.txt').write_text('\n'.join(lines)+'\n')
    manifest={'version':'maru_v0.0069','gate':'G-MARU-DLM-ATOM-TRACE-0069',
      'runner':{'path':'tools/run_dlm_atom_trace_0069.py','sha256':sha(ROOT/'tools/run_dlm_atom_trace_0069.py')},
      'prereg':{'path':'00-prereg-0069.sh','sha256':sha(ROOT/'00-prereg-0069.sh')},
      'native_runtime':{'path':str(rt),'sha256':rt_sha},'dlm_files':dlm_hashes,
      'frozen_file_count':len(frozen),'checks':{k:bool(v) for k,v in checks.items()}}
    mp=OUT/'dlm_atom_trace_0069_manifest.json'; mp.write_text(json.dumps(manifest,indent=2,sort_keys=True))
    manifest['manifest_sha256']=sha(mp); mp.write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all(manifest[k]['sha256']==sha(ROOT/manifest[k]['path']) for k in ['runner','prereg'])
    checks['manifest_runtime_hash']=manifest['native_runtime']['sha256']==sha(rt)
    checks['manifest_dlm_file_hashes']=manifest['dlm_files']=={k:sha(DLM/k) for k in EXPECTED_FILES}
    checks['manifest_frozen_count']=manifest['frozen_file_count']==len(frozen) and len(frozen)>0
    ok=all(checks.values())
    audit={'version':'maru_v0.0069','gate':'G-MARU-DLM-ATOM-TRACE-0069','manifest_sha256':sha(mp),'checks':{k:bool(v) for k,v in checks.items()},'pass':ok,'prereg_deviations':deviations,'elapsed_s':summary['elapsed_s']}
    (OUT/'dlm_atom_trace_0069_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU69 checks',sum(checks.values()),'/',len(checks))
    print('G-MARU-DLM-ATOM-TRACE-0069','PASS' if ok else 'FAIL')
    if ok: print('V0069-MARU-DLM-ATOM-TRACE-ALL-PASS')
if __name__=='__main__': main()
