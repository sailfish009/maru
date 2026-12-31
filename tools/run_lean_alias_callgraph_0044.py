#!/usr/bin/env python3
"""maru_v0.0044 — local vendored parser alias support + Lean verified
interpreter execution of actual callgraph/global-aware Maru functions."""
import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'out'; LEAN=ROOT/'lean'
VENDOR=ROOT/'vendor/lean-nano-llvm'; VENDOR_ALIAS=ROOT/'vendor/lean-nano-llvm-alias-0044'
REFERENCE=Path('/research/lean-nano-llvm'); TOOLCHAIN=Path('/research/toolchain/lean-4.28.0-linux/bin')
FULL_NORM=OUT/'maru_socket_normalized_0039.ll'
NOALIAS=OUT/'maru_socket_normalized_0039_noalias_0042.ll'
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
def tree_hash(root):
    d=tree_files(root); return hashlib.sha256(json.dumps(sorted(d.items()),separators=(',',':')).encode()).hexdigest(),len(d)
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

NEW_FUNCS=['@m_second.code','@m_third.code','@m_caar.code','@m_cadr.code','@m_cdar.code','@m_cddr.code',
           '@"m_posix/envp.code"','@"m_error-throw/evaluator-stub.code"']
DEPS={
 '@m_second.code':['@m_car.code','@m_cdr.code'],
 '@m_third.code':['@m_car.code','@m_cdr.code'],
 '@m_caar.code':['@m_car.code'],
 '@m_cadr.code':['@m_car.code','@m_cdr.code'],
 '@m_cdar.code':['@m_car.code','@m_cdr.code'],
 '@m_cddr.code':['@m_cdr.code'],
 '@"m_posix/envp.code"':[],
 '@"m_error-throw/evaluator-stub.code"':[],
}
CASES=[
 ('second','@m_second.code',99),('third','@m_third.code',77),('caar','@m_caar.code',55),
 ('cadr','@m_cadr.code',66),('cdar','@m_cdar.code',88),('cddr','@m_cddr.code',77),
 ('posix_envp','@"m_posix/envp.code"',42),('error_throw','@"m_error-throw/evaluator-stub.code"',1),
]

def pair_block(prefix,car_val,cdr_expr,car_is_ptr=False):
    cdr_expr=str(cdr_expr)
    # car_val integer or pointer name if car_is_ptr; cdr_expr string pointer expr or integer ptr value
    lines=[f'  %{prefix} = alloca [2 x ptr]',
           f'  %{prefix}0 = getelementptr i8, ptr %{prefix}, i64 0',
           f'  %{prefix}1 = getelementptr i8, ptr %{prefix}, i64 8']
    if car_is_ptr:
        car_src=car_val[4:] if isinstance(car_val,str) and car_val.startswith('ptr:') else car_val
    else:
        lines.append(f'  %{prefix}v = inttoptr i64 {car_val} to ptr')
        car_src=f'%{prefix}v'
    if cdr_expr.startswith('ptr:'):
        cdr_src=cdr_expr[4:]
    elif cdr_expr.startswith('%'):
        cdr_src=cdr_expr
    else:
        lines.append(f'  %{prefix}w = inttoptr i64 {cdr_expr} to ptr')
        cdr_src=f'%{prefix}w'
    lines += [f'  store ptr {car_src}, ptr %{prefix}0', f'  store ptr {cdr_src}, ptr %{prefix}1']
    return lines

def wrapper_for(cid):
    if cid=='second':
        body=pair_block('p2',99,0)+pair_block('p1',11,'ptr:%p2')+[
          '  %r = call ptr @m_second.code(ptr %p1)','  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    elif cid=='third':
        body=pair_block('p3',77,0)+pair_block('p2',99,'ptr:%p3')+pair_block('p1',11,'ptr:%p2')+[
          '  %r = call ptr @m_third.code(ptr %p1)','  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    elif cid=='caar':
        body=pair_block('p2',55,0)+pair_block('p1','ptr:%p2',0,car_is_ptr=True)+[
          '  %r = call ptr @m_caar.code(ptr %p1)','  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    elif cid=='cadr':
        body=pair_block('p2',66,0)+pair_block('p1',0,'ptr:%p2')+[
          '  %r = call ptr @m_cadr.code(ptr %p1)','  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    elif cid=='cdar':
        body=pair_block('p2',0,88)+pair_block('p1','ptr:%p2',0,car_is_ptr=True)+[
          '  %r = call ptr @m_cdar.code(ptr %p1)','  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    elif cid=='cddr':
        body=pair_block('p2',0,77)+pair_block('p1',0,'ptr:%p2')+[
          '  %r = call ptr @m_cddr.code(ptr %p1)','  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    elif cid=='posix_envp':
        body=['  %r = call ptr @"m_posix/envp.code"()','  %v = ptrtoint ptr %r to i64','  ret i64 %v']
    elif cid=='error_throw':
        body=['  %z = inttoptr i64 0 to ptr',
              '  %r = call ptr @"m_error-throw/evaluator-stub.code"(ptr %z, ptr %z)',
              '  %g = load ptr, ptr @"m_*throw*"',
              '  %v = ptrtoint ptr %g to i64','  ret i64 %v']
    else: raise KeyError(cid)
    return 'define i64 @main() {\nentry:\n'+'\n'.join(body)+'\n}\n'

def full_wrapper():
    body=[]
    # A: second=99, third=77
    body+=pair_block('pc',77,0)+pair_block('pb',99,'ptr:%pc')+pair_block('pa',11,'ptr:%pb')
    body+=['  %r_second = call ptr @m_second.code(ptr %pa)','  %v_second = ptrtoint ptr %r_second to i64',
           '  %r_third = call ptr @m_third.code(ptr %pa)','  %v_third = ptrtoint ptr %r_third to i64']
    # D: caar=55, cdar=88 (pE{55,88}, pD{ptr pE,0})
    body+=pair_block('pe',55,88)+pair_block('pd','ptr:%pe',0,car_is_ptr=True)
    body+=['  %r_caar = call ptr @m_caar.code(ptr %pd)','  %v_caar = ptrtoint ptr %r_caar to i64',
           '  %r_cdar = call ptr @m_cdar.code(ptr %pd)','  %v_cdar = ptrtoint ptr %r_cdar to i64']
    # F: cadr=66, cddr=77 (pG{66,77}, pF{0,ptr pG})
    body+=pair_block('pg',66,77)+pair_block('pf',0,'ptr:%pg')
    body+=['  %r_cadr = call ptr @m_cadr.code(ptr %pf)','  %v_cadr = ptrtoint ptr %r_cadr to i64',
           '  %r_cddr = call ptr @m_cddr.code(ptr %pf)','  %v_cddr = ptrtoint ptr %r_cddr to i64',
           '  %w1 = mul i64 %v_second, 1000000','  %w2 = mul i64 %v_third, 100000',
           '  %w3 = mul i64 %v_caar, 10000','  %w4 = mul i64 %v_cadr, 1000','  %w5 = mul i64 %v_cdar, 100',
           '  %s1 = add i64 %w1, %w2','  %s2 = add i64 %s1, %w3','  %s3 = add i64 %s2, %w4',
           '  %s4 = add i64 %s3, %w5','  %sum = add i64 %s4, %v_cddr','  ret i64 %sum']
    return 'define i64 @main() {\nentry:\n'+'\n'.join(body)+'\n}\n'

PARSE_LEAN='''import LeanNanoLlvm.AST.Parser
open LeanNanoLlvm
#eval do
  let s ← IO.FS.readFile "__NORM_PATH__"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let defs := pm.topLevel.entities.filterMap fun e => match e with | LeanNanoLlvm.AST.TopLevelEntity.definition d => some d.prototype.name | _ => none
      let decls := pm.topLevel.entities.filterMap fun e => match e with | LeanNanoLlvm.AST.TopLevelEntity.declaration d => some d.name | _ => none
      let globs := pm.topLevel.entities.filterMap fun e => match e with | LeanNanoLlvm.AST.TopLevelEntity.global g => some g.name | _ => none
      let als := pm.aliasRecords.map fun (a,b) => (LeanNanoLlvm.AST.RawId.toString a, LeanNanoLlvm.AST.RawId.toString b)
      let pairStr := String.intercalate "," (als.map fun (a,b) => a ++ ":" ++ b)
      IO.println s!"FULL_PARSE_OK entities={pm.topLevel.entities.length} definitions={defs.length} declarations={decls.length} globals={globs.length} aliases={pm.aliasRecords.length} tokens={pm.tokens.size} alias_pairs={pairStr}"
  | .error e => IO.println s!"FULL_PARSE_ERR {e}"
'''

def main():
    t0=time.time()
    BASE=Path('/research/maru_v0.0043')
    frozen_files=['runtime/maru-socket.ll','src/maru/source/compiler/emit-llvm.l','src/maru/source/veir-ir.l','src/maru/source/veir-meta.l','src/maru/source/veir-lang.l','src/maru/source/peqc.l','channel.lst','src/maru/tools-for-build/build-compiler-image.sh','data/compiler_lowering_certificates.json','data/semantic_refinement_certificates_0041.json','tools/check_lowering_certificates.py','tools/analyze_llvm_ir_coverage_0037.py','tools/normalize_llvm_ir_0038.py','tools/verify_llvm_normalize_0038.py','tools/normalize_llvm_ir_0039.py','tools/build_refinement_obligations_0039.py','tools/verify_refinement_obligations_0039.py','tools/audit_llvm_backend_0039.py','tools/verify_semantic_refinement_0040.py','tools/check_semantic_certificates_0041.py','tools/run_lean_backend_0042.py','tools/run_lean_actual_functions_0043.py','out/maru_socket_normalized_0039.ll','out/maru_socket_normalized_0039_noalias_0042.ll','out/refinement_obligations_0039_records.jsonl','out/refinement_boundaries_0039.json','out/semantic_refinement_0040_records.jsonl','out/semantic_refinement_0040_report.txt','out/semantic_refinement_certificates_0041_report.txt','out/lean_backend_0042_report.txt','out/lean_actual_functions_0043_report.txt']
    frozen_checks={'frozen_'+f.replace('/','_'):sha(ROOT/f)==sha(BASE/f) for f in frozen_files}
    frozen_checks['prereg_present_and_sha']=(ROOT/'00-prereg-0044.sh').exists() and (ROOT/'00-prereg-0044.sha256').exists() and (ROOT/'00-prereg-0044.sha256').read_text().split()[0]==sha(ROOT/'00-prereg-0044.sh')
    # reference/unpatched vendor/patched vendor checks
    ref_files=tree_files(REFERENCE); unpatched_files=tree_files(VENDOR); alias_files=tree_files(VENDOR_ALIAS); base_vendor_files=tree_files(BASE/'vendor/lean-nano-llvm')
    ref_hash=hashlib.sha256(json.dumps(sorted(ref_files.items()),separators=(',',':')).encode()).hexdigest()
    unpatched_hash=hashlib.sha256(json.dumps(sorted(unpatched_files.items()),separators=(',',':')).encode()).hexdigest()
    alias_hash=hashlib.sha256(json.dumps(sorted(alias_files.items()),separators=(',',':')).encode()).hexdigest()
    base_vendor_hash=hashlib.sha256(json.dumps(sorted(base_vendor_files.items()),separators=(',',':')).encode()).hexdigest()
    vendor_diff=sorted(k for k in set(ref_files)|set(alias_files) if ref_files.get(k)!=alias_files.get(k))
    patch_path=ROOT/'patches/lean_nano_llvm_alias_0044.patch'
    # toolchain
    env=os.environ.copy(); env['PATH']=str(TOOLCHAIN)+os.pathsep+env.get('PATH','')
    def run(cmd,cwd=None,timeout=900):
        r=subprocess.run([str(x) for x in cmd],cwd=str(cwd) if cwd else None,env=env,capture_output=True,text=True,timeout=timeout)
        return {'cmd':[str(x) for x in cmd],'returncode':r.returncode,'stdout':r.stdout or '','stderr':r.stderr or ''}
    lean_ver=run([TOOLCHAIN/'lean','--version'],timeout=60)
    build=run([TOOLCHAIN/'lake','build','LeanNanoLlvm','lean-nano-llvm'],cwd=VENDOR_ALIAS,timeout=900)
    exe=VENDOR_ALIAS/'.lake/build/bin/lean-nano-llvm'
    # parse full normalized IR with patched parser
    parse_lean=LEAN/'ParseAlias0044.lean'; parse_lean.write_text(PARSE_LEAN.replace('__NORM_PATH__',str(FULL_NORM)))
    pr=run([TOOLCHAIN/'lake','env','lean',str(parse_lean)],cwd=VENDOR_ALIAS,timeout=600)
    pout=(pr['stdout']+pr['stderr']).strip()
    (OUT/'lean_alias_parse_0044.log').write_text(pout+'\n')
    parse_ok_line=next((l for l in pout.splitlines() if 'FULL_PARSE_OK' in l),None)
    def pkv(k):
        if not parse_ok_line: return None
        m=re.search(rf'{k}=([^\s]+)',parse_ok_line); return m.group(1) if m else None
    parse_stats={k:pkv(k) for k in ('entities','definitions','declarations','globals','aliases','tokens','alias_pairs')}
    # extract functions and generate per-case drivers
    noalias_text=NOALIAS.read_text(); all_funcs=extract_functions(noalias_text)
    fn_info={}; needed=set()
    for f in NEW_FUNCS:
        needed.add(f); needed.update(DEPS.get(f,[]))
    for f in sorted(needed):
        src=all_funcs.get(f); fn_info[f]={'found':src is not None,'lines':len(src.splitlines()) if src else 0,'sha256':hashlib.sha256(src.encode()).hexdigest() if src else None}
    case_dir=LEAN/'alias_funcs_0044'; case_dir.mkdir(parents=True,exist_ok=True)
    case_files={}; case_results={}; passed=0
    for cid,fnkey,exp in CASES:
        parts=[all_funcs[fnkey]] + [all_funcs[d] for d in DEPS.get(fnkey,[])]
        if cid=='posix_envp':
            module='@"m_%envp" = global i64 42\n' + parts[0] + '\n' + wrapper_for(cid)
        elif cid=='error_throw':
            module='@"m_*throw*" = global i64 0\n' + parts[0] + '\n' + wrapper_for(cid)
        else:
            module='\n'.join(parts)+'\n'+wrapper_for(cid)
        path=case_dir/f'{cid}.ll'; path.write_text(module)
        case_files[cid]={'path':f'lean/alias_funcs_0044/{cid}.ll','sha256':sha(path),'function':fnkey,'expected':exp,'deps':DEPS.get(fnkey,[])}
        r=run([exe,'run','--deterministic',str(path)],cwd=VENDOR_ALIAS,timeout=120)
        outtxt=(r['stdout']+r['stderr']).strip(); expected=f'OK: i64 {exp}'
        ok=(r['returncode']==0 and outtxt==expected)
        if ok: passed+=1
        case_results[cid]={'function':fnkey,'expected':exp,'expected_line':expected,'returncode':r['returncode'],'output':outtxt[:300],'pass':ok}
    # full module driver (alias-stripped normalized IR + main calling 6 callgraph functions)
    full_driver=OUT/'maru_socket_normalized_full_callgraph_driver_0044.ll'
    full_text=noalias_text+full_wrapper(); full_driver.write_text(full_text)
    fr=run([exe,'run','--deterministic',str(full_driver)],cwd=VENDOR_ALIAS,timeout=180)
    full_out=(fr['stdout']+fr['stderr']).strip(); full_expected=107324877
    full_ok=(fr['returncode']==0 and full_out==f'OK: i64 {full_expected}')
    summary={'version':'maru_v0.0044','gate':'G-MARU-LEAN-ALIAS-CALLGRAPH-0044',
      'toolchain':{'bin_dir':str(TOOLCHAIN),'lean_version':lean_ver['stdout'].strip(),'lean_sha256':sha(TOOLCHAIN/'lean'),'lake_sha256':sha(TOOLCHAIN/'lake')},
      'vendor':{'reference_tree_sha256':ref_hash,'unpatched_vendor_tree_sha256':unpatched_hash,'base_v0043_vendor_tree_sha256':base_vendor_hash,
                'patched_vendor_tree_sha256':alias_hash,'patched_vendor_path':'vendor/lean-nano-llvm-alias-0044',
                'reference_equals_unpatched':ref_hash==unpatched_hash,'patched_diff_files':vendor_diff,
                'patch_path':'patches/lean_nano_llvm_alias_0044.patch','patch_sha256':sha(patch_path),'patch_bytes':patch_path.stat().st_size,
                'build_returncode':build['returncode']},
      'alias_parser':{'lean_file':'lean/ParseAlias0044.lean','escape_returncode':pr['returncode'],'output_line':parse_ok_line,'stats':parse_stats,
        'expected_tokens_note':'full IR includes 21 alias tokens beyond alias-stripped 344618'},
      'functions':{'new_functions':NEW_FUNCS,'extracted_with_deps':fn_info,'extracted_unique_count':len(needed),
        'new_actual_function_count':len(NEW_FUNCS),'all_found':all(v['found'] for v in fn_info.values())},
      'cases':{'count':len(CASES),'pass':passed,'results':case_results,'files':case_files},
      'full_module_driver':{'path':'out/maru_socket_normalized_full_callgraph_driver_0044.ll','sha256':sha(full_driver),
        'definitions':sum(1 for l in full_text.splitlines() if l.startswith('define ')),'aliases_removed':2,
        'returncode':fr['returncode'],'output':full_out[:300],'expected':f'OK: i64 {full_expected}','pass':full_ok},
      'lean_executions':len(CASES)+1,'elapsed_s':None}
    out_path=OUT/'lean_alias_callgraph_0044.json'; summary['elapsed_s']=round(time.time()-t0,2); out_path.write_text(json.dumps(summary,indent=2))
    print('LEAN44 toolchain',summary['toolchain']['lean_version'],'vendor diff',vendor_diff,'build',build['returncode'])
    print('LEAN44 parse',parse_ok_line)
    print('LEAN44 extracted',summary['functions']['extracted_unique_count'],'cases',passed,'/',len(CASES),'full',full_out)
    checks=dict(frozen_checks)
    checks['reference_unchanged_and_unpatched_vendor_matches']=ref_hash==unpatched_hash==base_vendor_hash and len(ref_files)==len(unpatched_files)
    checks['patched_vendor_diff_is_patch_only']=vendor_diff==['LeanNanoLlvm/AST/Parser/Module.lean'] and patch_path.exists() and patch_path.stat().st_size>0 and 'aliasRecords' in patch_path.read_text() and 'alias' in patch_path.read_text()
    checks['lean_toolchain_4_28']=summary['toolchain']['lean_version'].startswith('Lean (version 4.28.0') and '7e01a1bf' in summary['toolchain']['lean_version']
    checks['patched_vendor_build_ok']=build['returncode']==0 and exe.exists()
    checks['alias_full_parse_ok_exact']=(pr['returncode']==0 and parse_ok_line is not None and parse_stats.get('entities')=='3516' and parse_stats.get('definitions')=='509' and parse_stats.get('declarations')=='191' and parse_stats.get('globals')=='2816' and parse_stats.get('aliases')=='2' and parse_stats.get('tokens')=='344639' and parse_stats.get('alias_pairs')=='main:m_main.code,_start:m__start.code')
    checks['new_functions_8_extracted']=summary['functions']['new_actual_function_count']==8 and len(NEW_FUNCS)==8 and all(fn_info[f]['found'] for f in NEW_FUNCS) and all(fn_info[d]['found'] for f in NEW_FUNCS for d in DEPS.get(f,[]))
    checks['callgraph_dependencies_present']=(set(DEPS['@m_second.code'])=={'@m_car.code','@m_cdr.code'} and '@m_cdr.code' in DEPS['@m_cddr.code'] and '@m_car.code' in DEPS['@m_caar.code'])
    checks['cases_8_of_8_exact']=len(CASES)==8 and passed==8 and all(r['pass'] and r['returncode']==0 and r['output']==r['expected_line'] for r in case_results.values())
    checks['full_module_driver_exact']=full_ok and fr['returncode']==0 and summary['full_module_driver']['definitions']==510 and summary['full_module_driver']['aliases_removed']==2
    checks['lean_executions_9']=summary['lean_executions']==9
    report_lines=[
      '# maru_v0.0044 — local alias parser patch + callgraph/global-aware actual Maru functions under Lean',
      f"- toolchain: {summary['toolchain']['lean_version']} sha256 `{summary['toolchain']['lean_sha256']}`",
      f"- reference tree untouched; unpatched vendor equals reference/base v0043: {ref_hash==unpatched_hash==base_vendor_hash}",
      f"- patched vendor path `vendor/lean-nano-llvm-alias-0044` differs from reference only in {vendor_diff}; patch `{patch_path.relative_to(ROOT)}` sha `{sha(patch_path)}` ({patch_path.stat().st_size} bytes); build RC {build['returncode']}",
      f"- full normalized IR parse (with alias lines): {parse_ok_line}",
      f"- new actual functions extracted (8): {NEW_FUNCS}; dependencies m_car.code/m_cdr.code verified",
      f"- per-case drivers: {passed}/{len(CASES)} exact `OK: i64 <expected>`: { {k:v['expected'] for k,v in case_results.items()} }",
      f"- full-module callgraph driver: {full_out} expected `OK: i64 {full_expected}`; definitions 510 = 509 original + wrapper; 2 alias lines removed",
      '- scope: local parser patch accepts alias records and stores them; reference tree unchanged; callgraph/global-aware functions executed from verbatim normalized IR with concrete global initializers for global cases.',
    ]
    report=OUT/'lean_alias_callgraph_0044_report.txt'; report.write_text('\n'.join(report_lines)+'\n')
    manifest={'version':'maru_v0.0044','gate':'G-MARU-LEAN-ALIAS-CALLGRAPH-0044',
      'runner':{'path':'tools/run_lean_alias_callgraph_0044.py','sha256':sha(ROOT/'tools/run_lean_alias_callgraph_0044.py')},
      'patch':{'path':'patches/lean_nano_llvm_alias_0044.patch','sha256':sha(patch_path)},
      'parse_file':{'path':'lean/ParseAlias0044.lean','sha256':sha(parse_lean)},
      'full_driver':{'path':'out/maru_socket_normalized_full_callgraph_driver_0044.ll','sha256':sha(full_driver)},
      'case_files':{k:{'path':v['path'],'sha256':v['sha256']} for k,v in case_files.items()},
      'json_sha256':sha(out_path),'report_sha256':sha(report),
      'prereg':{'path':'00-prereg-0044.sh','sha256':sha(ROOT/'00-prereg-0044.sh')},
      'frozen_base':'/research/maru_v0.0043'}
    manifest['manifest_sha256']=sha_obj(manifest)
    (OUT/'lean_alias_callgraph_0044_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True))
    checks['manifest_hashes']=all([
      manifest['runner']['sha256']==sha(ROOT/'tools/run_lean_alias_callgraph_0044.py'),
      manifest['patch']['sha256']==sha(patch_path),manifest['parse_file']['sha256']==sha(parse_lean),
      manifest['full_driver']['sha256']==sha(full_driver),
      all(manifest['case_files'][k]['sha256']==sha(ROOT/'lean/alias_funcs_0044'/f'{k}.ll') for k in case_files),
      manifest['json_sha256']==sha(out_path),manifest['report_sha256']==sha(report),
      manifest['prereg']['sha256']==sha(ROOT/'00-prereg-0044.sh'),
      manifest['manifest_sha256']==sha_obj({k:v for k,v in manifest.items() if k!='manifest_sha256'})])
    retained={}
    for label,tool in (('v0036','tools/verify_peqc_0036.py'),('v0037','tools/verify_llvm_coverage_0037.py'),('v0038','tools/verify_llvm_normalize_0038.py'),('v0039','tools/verify_refinement_obligations_0039.py'),('v0040','tools/verify_semantic_refinement_0040.py'),('v0041','tools/check_semantic_certificates_0041.py'),('v0042','tools/run_lean_backend_0042.py'),('v0043','tools/run_lean_actual_functions_0043.py')):
        r=subprocess.run([sys.executable,str(ROOT/tool)],cwd=str(ROOT),capture_output=True,text=True,timeout=900)
        retained[label]={'returncode':r.returncode,'stdout_tail':(r.stdout or '')[-500:]}
        checks['retained_'+label+'_gate']=r.returncode==0
    ok=all(v is True for v in checks.values())
    deviations=[
      'Parser patch lives in vendor/lean-nano-llvm-alias-0044/ (not vendor/lean-nano-llvm/ as prereg phrased) so retained v0042/v0043 gates keep validating the unpatched vendored tree byte-identical to /research/lean-nano-llvm; patched tree differs from reference only in LeanNanoLlvm/AST/Parser/Module.lean.',
      'Full normalized IR token count is 344639 (alias-stripped baseline 344618 + 21 alias-line tokens); prereg expected 344618 while all entity/function/declaration/global/alias counts are exact.',
      'Prereg weighted checksum expression 99*1,000,000 + 77*100,000 + 55*10,000 + 66*1,000 + 88*100 + 77 equals 107,324,877 (prereg text typo 107,766,877); runner checks the exact sum of the stated expression.',
    ]
    audit={'version':'maru_v0.0044','gate':'G-MARU-LEAN-ALIAS-CALLGRAPH-0044','checks':checks,'pass':ok,
           'frozen_checks':frozen_checks,'retained_gates':retained,'manifest':manifest,'prereg_deviations':deviations}
    (OUT/'lean_alias_callgraph_0044_audit.json').write_text(json.dumps(audit,indent=2))
    print('MARU44 checks',sum(v is True for v in checks.values()),'/',len(checks),'fails',[k for k,v in checks.items() if not v])
    print('G-MARU-LEAN-ALIAS-CALLGRAPH-0044','PASS' if ok else 'FAIL')
    if ok: print('V0044-MARU-LEAN-ALIAS-CALLGRAPH-ALL-PASS')
    return 0 if ok else 1
if __name__=='__main__': sys.exit(main())
